#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../differential/fixtures/arithmetic/operand.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>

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
extern "C" void probe_stos_fault(forge_rt_execution *view, uint64_t address, uint32_t size,
                                 uint32_t access, uint32_t stack) {
    constexpr size_t boundary = FORGE_RT_ENTRY_RSP - FORGE_RT_STACK_BASE;
    uint64_t stored = 0, protectedSlot = 0;
    std::memcpy(&stored, view->stackBytes + boundary - 8, sizeof(stored));
    std::memcpy(&protectedSlot, view->stackBytes + boundary, sizeof(protectedSlot));
    require(address == FORGE_RT_ENTRY_RSP && size == 8 && access == FORGE_RT_WRITE && stack,
            "repeated store faulting qword");
    require(stored == UINT64_C(0x123456789abcdef0) && protectedSlot == FORGE_RT_RETURN_MARKER,
            "repeated store commits only preceding qword");
    require(view->registers[1] == 2 && view->registers[11] == address,
            "repeated store restart RCX and RDI");
    forge_rt_report_scalar_boundary(view, address, size, access, stack);
}

int main(int argc, char **argv) {
    require(argc >= 4 && argc % 2 == 0, "arguments");
    failGetter = std::string_view(argv[1]) == "fail-get";
    simulateContention = std::string_view(argv[1]) == "section-contention";
    const bool console = std::string_view(argv[1]) == "console";
    const bool guestArgs = std::string_view(argv[1]) == "argv";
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
        report(result);

        // Observe the managed CRT state after guest execution and before close retires it.
        if (mathErrorInstance) {
            const std::lock_guard lock(mathErrorInstance->mutex);
            require(mathErrorInstance->windows, "live Windows state");
            std::printf("retained %#" PRIx64 "\n", mathErrorInstance->windows->mathErrorHandler);
            mathErrorInstance = nullptr;
        }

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
