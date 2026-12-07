#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../differential/fixtures/arithmetic/operand.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string_view>
#include <vector>

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" const forge_rt_artifact *forge_lifted_artifact();

namespace {
    bool failGetter = false;
    bool simulateContention = false;
    // The occurrence whose math-error registration the current run reached.
    forge_rt_instance *mathErrorInstance = nullptr;
    using Process = std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)>;

    // Fault/effect observation records memory; progress adds the REP STOSQ registers.
    bool observeMemory = false;
    bool observeProgress = false;
    // The entry view of the current run. Its process handle owns the view, stack bytes and
    // marks until close, so main may read them after the run and clears this before close.
    forge_rt_execution *observedView = nullptr;
    // Qwords below the entry RSP, in the outer return slot and in the first two home slots.
    constexpr size_t stackWindow = FORGE_RT_ENTRY_RSP - FORGE_RT_STACK_BASE - sizeof(uint64_t);
    constexpr size_t stackWindowSlots = 4;
    constexpr size_t rcxSlot = 1, rdiSlot = 11;

    void require(bool passed, const char *operation) {
        if (!passed) {
            std::fprintf(stderr, "Process harness failed at %s\n", operation);
            std::abort();
        }
    }

    void report(const forge_rt_process_result &result) {
        switch (result.kind) {
        case FORGE_RT_RETURNED:
            require(result.status == FORGE_RT_OK, "return status");
            std::printf("return %" PRIu64 "\n", result.value);
            break;
        case FORGE_RT_EXIT_PROCESS:
            require(result.status == FORGE_RT_OK && result.value <= UINT32_MAX &&
                        result.fault == 0 && result.memory.address == 0 &&
                        result.memory.access == 0 && result.memory.reason == 0,
                    "ExitProcess result");
            std::printf("exit %" PRIu64 "\n", result.value);
            break;
        case FORGE_RT_EXECUTION_FAULT:
            require(result.status == FORGE_RT_GUEST_FAULT, "fault status");
            if (result.fault == FORGE_RT_FAULT_MEMORY) {
                std::printf("memory %" PRIu64 " %u %u\n", result.memory.address,
                            result.memory.access, result.memory.reason);
            } else {
                std::printf("guard %u\n", result.fault);
            }

            break;
        case FORGE_RT_RUNTIME_FAILURE:
            std::printf("runtime %u\n", result.status);
            break;
        case FORGE_RT_UNSUPPORTED:
            require((result.status == FORGE_RT_OK ||
                     result.status == FORGE_RT_CRITICAL_SECTION_CONTENTION ||
                     result.status == FORGE_RT_UNSUPPORTED_CRT_ERROR_ROUTING) &&
                        result.value == 0 && result.fault == 0 && result.memory.address == 0 &&
                        result.memory.access == 0 && result.memory.reason == 0,
                    "unsupported result");
            if (result.status == FORGE_RT_CRITICAL_SECTION_CONTENTION) {
                std::puts("unsupported critical-section contention");
            } else {
                std::puts(result.status == FORGE_RT_OK ? "unsupported" : "unsupported CRT routing");
            }
            break;
        default:
            require(false, "unexpected outcome");
        }
    }

    // Each slot prints its bytes and marks as little-endian qwords.
    void printStack(const forge_rt_execution &view) {
        std::printf("stack");

        for (size_t slot = 0; slot < stackWindowSlots; ++slot) {
            const auto offset = stackWindow + slot * sizeof(uint64_t);
            uint64_t value = 0, marks = 0;
            std::memcpy(&value, view.stackBytes + offset, sizeof(value));
            std::memcpy(&marks, view.stackMarks + offset, sizeof(marks));
            std::printf(" %" PRIx64 "/%" PRIx64, value, marks);
        }
    }

    void printProgress(const forge_rt_execution &view) {
        std::printf(" rcx %" PRIu64 " rdi %" PRIu64 " df %u", view.registers[rcxSlot],
                    view.registers[rdiSlot], static_cast<unsigned>(view.directionFlag));
    }

    // Called by a failure producer after it published the tagged result and before the
    // generated caller propagates it. The view is the producer's live argument.
    void printEdge(const char *producer, const forge_rt_execution &view, uint64_t address,
                   uint32_t size, uint32_t access, uint32_t stack) {
        const auto &result = view.result;
        std::printf("edge %s %" PRIu64 " %u %u %u result %u %u %" PRIu64 " %u %" PRIu64 " %u %u ",
                    producer, address, size, access, stack, result.kind, result.status,
                    result.value, result.fault, result.memory.address, result.memory.access,
                    result.memory.reason);
        printStack(view);

        if (observeProgress) {
            printProgress(view);
        }

        std::putchar(' ');
    }

    // Called after the run left its invocation and before close retires the occurrence.
    // Retained storage is observed here; it confers no access to the faulted process.
    void printRetired(const forge_rt_process_result &result) {
        require(observedView != nullptr, "captured entry view");
        const auto &view = *observedView;
        auto &instance = *view.instance;
        const std::lock_guard lock(instance.mutex);

        const auto thread = instance.threads.find(view.thread);
        require(instance.managedExecution == &view && thread != instance.threads.end(),
                "retained execution");

        const auto stacks =
            std::ranges::count_if(instance.addressSpace.allocations(), [](const auto &allocation) {
                return allocation.stackOwner != nullptr;
            });
        std::printf("retired invocation %" PRIu64 " routing %" PRIu64 " stacks %td ",
                    thread->second.invocation, forge::runtime::executingInvocation, stacks);
        printStack(view);

        // Progress is meaningful only where a fault stopped the instruction.
        if (observeProgress && result.kind == FORGE_RT_EXECUTION_FAULT) {
            printProgress(view);
        }

        std::putchar(' ');
    }
} // namespace

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" forge_rt_status probe_process_get(forge_rt_instance *instance,
                                             forge_rt_thread_token thread, uint32_t *out) {
    std::putchar('G');
    return failGetter ? FORGE_RT_RESOURCE_EXHAUSTED
                      : forge_rt_get_last_error(instance, thread, out);
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" forge_rt_status probe_section_checkpoint(forge_rt_instance *instance,
                                                    forge_rt_thread_token thread, uint32_t *out) {
    const auto status = forge_rt_get_last_error(instance, thread, out);
    require(status == FORGE_RT_OK, "live checkpoint");
    const std::lock_guard lock(instance->mutex);
    auto &sections = instance->windows->criticalSections;
    if (sections.empty()) {
        std::printf("%u:absent ", *out);
    } else {
        require(sections.size() == 1, "one critical section");
        auto &section = sections.begin()->second;
        require(section.owner == (section.depth ? thread : 0), "checkpoint guest owner");
        std::printf("%u:%u ", *out, section.depth);
        // The negative control lets the callback encounter a foreign owner without
        // admitting another guest thread. The ordinary checkpoint only observes state.
        if (simulateContention && *out == 902) {
            section.owner = thread + 1;
        }
    }
    return status;
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" forge_rt_status probe_process_set_app_type(forge_rt_instance *instance,
                                                      forge_rt_thread_token thread, int32_t type) {
    std::printf("app_type %" PRId32 " ", type);
    return forge_rt_msvcrt_set_app_type(instance, thread, type);
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" forge_rt_status probe_process_setusermatherr(forge_rt_instance *instance,
                                                        forge_rt_thread_token thread,
                                                        uint64_t handler) {
    std::printf("matherr %#" PRIx64 "\n", handler);
    mathErrorInstance = instance;
    return forge_rt_msvcrt_setusermatherr(instance, thread, handler);
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" void probe_process_view(forge_rt_execution *view) { observedView = view; }

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" void probe_scalar_boundary(forge_rt_execution *view, uint64_t address, uint32_t size,
                                      uint32_t access, uint32_t stack) {
    forge_rt_report_scalar_boundary(view, address, size, access, stack);
    printEdge("boundary", *view, address, size, access, stack);
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" void *probe_resolve_scalar(forge_rt_execution *view, uint64_t address, uint32_t size,
                                      uint32_t access) {
    auto *bytes = forge_rt_resolve_process_scalar(view, address, size, access);

    if (!bytes) {
        printEdge("resolve", *view, address, size, access, 0);
    }

    return bytes;
}

int main(int argc, char **argv) {
    require(argc >= 4 && argc % 2 == 0, "arguments");
    failGetter = std::string_view(argv[1]) == "fail-get";
    simulateContention = std::string_view(argv[1]) == "section-contention";
    const bool console = std::string_view(argv[1]) == "console";
    const bool guestArgs = std::string_view(argv[1]) == "argv";
    observeProgress = std::string_view(argv[1]) == "observe-repeat";
    observeMemory = observeProgress || std::string_view(argv[1]) == "observe-store";
    const auto *artifact = forge_lifted_artifact();
    require(artifact && artifact == forge_lifted_artifact(), "stable artifact");
    std::printf("entry %" PRIu64 " %" PRIu64 " %" PRIu64 "\n", artifact->base, artifact->entryRva,
                artifact->peEntryRva);

    for (uint64_t i = 0; i < artifact->importCount; ++i) {
        std::printf("import %s %s\n", artifact->imports[i].dll, artifact->imports[i].name);
    }

    // All instances register the single linked artifact before any guest writes occur.
    std::vector<Process> processes;
    for (int i = 2; i < argc; i += 2) {
        forge_rt_process *raw = nullptr;
        require(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK, "create");
        processes.emplace_back(raw, forge_rt_process_destroy);
        const forge_rt_process_startup startup{nullptr, 2, &argv[i], 0, nullptr};
        const auto status = guestArgs
                                ? forge_rt_process_register_with_startup(raw, artifact, &startup)
                                : forge_rt_process_register(raw, artifact);
        require(status == FORGE_RT_OK, "register");
    }

    for (size_t i = 0; i < processes.size(); ++i) {
        int64_t rcx = 0, rdx = 0;

        if (!guestArgs) {
            require(parse_operand(argv[2 + 2 * i], &rcx) && parse_operand(argv[3 + 2 * i], &rdx),
                    "input pair");
        }

        const forge_rt_entry_inputs inputs{static_cast<uint64_t>(rcx), static_cast<uint64_t>(rdx)};
        forge_rt_process_result result{};
        require(forge_rt_process_run(processes[i].get(), rcx || rdx ? &inputs : nullptr, &result) ==
                    FORGE_RT_OK,
                "run");
        forge_rt_process_state state = 0;
        const auto normal =
            result.kind == FORGE_RT_RETURNED || result.kind == FORGE_RT_EXIT_PROCESS;
        const auto terminal = normal ? FORGE_RT_PROCESS_EXITED : FORGE_RT_PROCESS_FAULTED;
        require(forge_rt_process_get_state(processes[i].get(), &state) == FORGE_RT_OK &&
                    state == terminal,
                "terminal state");

        if (observeMemory) {
            printRetired(result);
        }

        report(result);

        // Observe the managed CRT state after guest execution and before close retires it.
        if (mathErrorInstance) {
            const std::lock_guard lock(mathErrorInstance->mutex);
            require(mathErrorInstance->windows, "live Windows state");
            std::printf("retained %#" PRIx64 "\n", mathErrorInstance->windows->mathErrorHandler);
            mathErrorInstance = nullptr;
        }

        observedView = nullptr;
        require(forge_rt_process_close(processes[i].get()) == FORGE_RT_OK, "close");
        processes[i].reset();

        if (console) {
            // Exercise all three host streams after releasing the guest's references.
            require(std::fgetc(stdin) == 's', "borrowed stdin");
            require(std::fflush(stdout) == 0, "borrowed stdout");
            require(std::fputc('!', stderr) != EOF && std::fflush(stderr) == 0, "borrowed stderr");
        }
    }
}
