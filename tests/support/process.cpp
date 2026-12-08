#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../differential/fixtures/arithmetic/operand.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <span>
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

    // Atomic alignment mode appends writable backing templates to the linked artifact. Their
    // rows lie in the final 256 bytes of the image, after every linked row, so the generated
    // table finds none of them and each access reaches the runtime's scalar resolver. Each case
    // has its own template. The row's guest start and the template-relative offset of its
    // first byte set the guest and native phases of the qword that the guest addresses.
    struct AtomicCase {
        uint64_t windowOffset;
        uint64_t templateOffset;
    };

    constexpr uint64_t atomicWindow = 0x100, atomicTemplateSize = 0x20, atomicRowSize = 0x10;
    constexpr AtomicCase atomicCases[]{
        {0x00, 8},  // Guest and native addresses naturally aligned.
        {0x10, 12}, // Guest aligned, native four bytes past alignment.
        {0x24, 8},  // Guest four bytes past alignment, native aligned.
        {0x34, 12}, // Both four bytes past alignment.
    };
    constexpr uint8_t atomicInitial[8]{0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff};
    constexpr size_t atomicCount = std::size(atomicCases);

    struct AtomicArtifact {
        forge_rt_pe_artifact descriptor;
        std::vector<forge_rt_fragment> fragments;
        std::vector<forge_rt_backing> backings;
        std::vector<forge_rt_region_template> regions;
    };

    bool observeAtomic = false;
    size_t atomicRegionCount = 0;
    uint64_t atomicAddress = 0;
    // The native qword that the current case addresses, recorded at entry. The occurrence
    // owns it until close.
    const uint8_t *atomicTarget = nullptr;

    // EXEC.2b observes the production entry and its existing return edges. These
    // records carry no execution authority and never perform production cleanup.
    struct ObservedFrame {
        uint64_t id = 0;
        uint64_t body = 0;
    };

    struct RetirementObservation {
        forge_rt_pe_artifact artifact{};
        void (*entry)(forge_rt_execution *) = nullptr;
        uint64_t effectsAddress = 0;
        const uint8_t *effects = nullptr;
        forge_rt_invocation_token invocation = 0;
        size_t execution = 0;
        size_t entered = 0;
        size_t returned = 0;
        size_t depth = 0;
        size_t maximumDepth = 0;
        std::array<ObservedFrame, 32> frames{};
        bool boundaryReturned = false;
    };

    bool observeRetirement = false;
    RetirementObservation retirement;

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

    // The linked descriptor stays unchanged. The copy borrows its tables, names and entry.
    void appendAtomicBackings(const forge_rt_artifact &linked, AtomicArtifact &out) {
        require(linked.version == FORGE_RT_PE_ARTIFACT_VERSION && linked.size >= atomicWindow,
                "atomic artifact version");
        const auto window = linked.base + linked.size - atomicWindow;
        const auto rows = std::span(linked.regions, static_cast<size_t>(linked.regionCount));
        require(rows.empty() || rows.back().start + rows.back().size <= window, "vacant window");

        out.descriptor = *reinterpret_cast<const forge_rt_pe_artifact *>(&linked);
        out.backings.assign(linked.backings, linked.backings + linked.backingCount);
        out.regions.assign(rows.begin(), rows.end());
        out.fragments.reserve(atomicCount);

        for (const auto &atomic : atomicCases) {
            out.fragments.push_back({atomic.templateOffset, sizeof(atomicInitial), atomicInitial});
            out.regions.push_back({window + atomic.windowOffset, atomicRowSize, out.backings.size(),
                                   atomic.templateOffset, FORGE_RT_READ | FORGE_RT_WRITE});
            out.backings.push_back({atomicTemplateSize, nullptr, &out.fragments.back(), 1});
        }

        auto &artifact = out.descriptor.functions.crt.named.artifact;
        artifact.backings = out.backings.data();
        artifact.backingCount = out.backings.size();
        artifact.regions = out.regions.data();
        artifact.regionCount = out.regions.size();
    }

    uint64_t loadQword(const uint8_t *bytes) {
        uint64_t value = 0;
        std::memcpy(&value, bytes, sizeof(value));
        return value;
    }

    void printResultFields(const forge_rt_process_result &result) {
        std::printf("[%u,%u,%" PRIu64 ",%u,%" PRIu64 ",%u,%u]", result.kind, result.status,
                    result.value, result.fault, result.memory.address, result.memory.access,
                    result.memory.reason);
    }

    void printEvent(const char *event) {
        std::printf("{\"event\":\"%s\",\"execution\":%zu,\"invocation\":%" PRIu64, event,
                    retirement.execution, retirement.invocation);
    }

    // Snapshot the actual argument while its occurrence still owns the invocation.
    // Pending/terminal checks belong to trace validation: this observer must not
    // suppress an entry or supply a missing production propagation edge.
    forge_rt_process_result snapshotNativeResult(const forge_rt_execution *view) {
        require(observeRetirement && view && view->instance && observedView == view &&
                    !retirement.boundaryReturned,
                "native event belongs to active execution");
        auto &instance = *view->instance;
        const std::lock_guard lock(instance.mutex);
        require(instance.managedExecution == view &&
                    forge::runtime::checkManagedInvocation(instance, view->thread) == FORGE_RT_OK &&
                    retirement.invocation == forge::runtime::executingInvocation,
                "native event matches managed invocation");
        return view->result;
    }

    // The copied descriptor changes only entry. Its forwarding wrapper calls the
    // original production entry once, without editing the unobserved generated IR.
    void observeEntry(forge_rt_execution *view) {
        require(view && view->instance && observedView == nullptr && retirement.depth == 0,
                "fresh execution observer");
        observedView = view;
        retirement.effects = nullptr;
        retirement.entered = retirement.returned = retirement.maximumDepth = 0;
        retirement.boundaryReturned = false;
        ++retirement.execution;

        {
            const std::lock_guard lock(view->instance->mutex);
            const auto thread = view->instance->threads.find(view->thread);
            require(view->instance->managedExecution == view &&
                        thread != view->instance->threads.end(),
                    "admitted primary execution");
            retirement.invocation = thread->second.invocation;
            require(retirement.invocation != 0 &&
                        retirement.invocation == forge::runtime::executingInvocation,
                    "admitted execution identity");
        }

        const auto &artifact = retirement.artifact.functions.crt.named.artifact;
        constexpr uint64_t effectsSize = 8 * sizeof(uint64_t);

        for (const auto &row :
             std::span(view->regions, static_cast<size_t>(artifact.regionCount))) {
            if (retirement.effectsAddress >= row.start && row.size >= effectsSize &&
                retirement.effectsAddress - row.start <= row.size - effectsSize) {
                retirement.effects = static_cast<const uint8_t *>(row.bytes) +
                                     (retirement.effectsAddress - row.start);
                break;
            }
        }

        require(retirement.effects != nullptr, "retained sentinel backing");

        for (size_t slot = 0; slot < 8; ++slot) {
            require(loadQword(retirement.effects + slot * sizeof(uint64_t)) == 0,
                    "independent execution starts with fresh effects");
        }

        const auto admittedResult = snapshotNativeResult(view);
        printEvent("admitted");
        std::printf(",\"result\":");
        printResultFields(admittedResult);
        std::puts("}");
        retirement.entry(view);
        require(retirement.depth == 0 && retirement.entered == retirement.returned,
                "all observed native activations returned");
        const auto boundaryResult = snapshotNativeResult(view);
        retirement.boundaryReturned = true;
        printEvent("boundary");
        std::printf(",\"result\":");
        printResultFields(boundaryResult);
        std::puts("}");
    }

    void printRetirement(const forge_rt_process_result &result) {
        require(observedView && retirement.effects && retirement.boundaryReturned,
                "production entry returned to its native caller");
        const auto &view = *observedView;
        const std::lock_guard lock(view.instance->mutex);
        const auto thread = view.instance->threads.find(view.thread);
        require(thread != view.instance->threads.end(), "retained primary thread");
        const auto stacks = std::ranges::count_if(
            view.instance->addressSpace.allocations(),
            [](const auto &allocation) { return allocation.stackOwner != nullptr; });
        require(thread->second.invocation == 0 && forge::runtime::executingInvocation == 0 &&
                    forge::runtime::callbackInvocation == 0 && stacks == 0,
                "execution authority retired before public return");

        printEvent("retired");
        std::printf(",\"active\":%" PRIu64 ",\"routing\":%" PRIu64 ",\"callback\":%" PRIu64
                    ",\"stacks\":%td,\"entered\":%zu,\"returned\":%zu"
                    ",\"depth\":%zu,\"last_error\":%u,\"effects\":[",
                    thread->second.invocation, forge::runtime::executingInvocation,
                    forge::runtime::callbackInvocation, stacks, retirement.entered,
                    retirement.returned, retirement.maximumDepth, thread->second.lastError);

        for (size_t slot = 0; slot < 8; ++slot) {
            std::printf("%s%" PRIu64, slot ? "," : "",
                        loadQword(retirement.effects + slot * sizeof(uint64_t)));
        }

        std::printf("],\"stack\":[");

        for (size_t slot = 0; slot < stackWindowSlots; ++slot) {
            const auto offset = stackWindow + slot * sizeof(uint64_t);
            std::printf("%s[%" PRIu64 ",%" PRIu64 "]", slot ? "," : "",
                        loadQword(view.stackBytes + offset), loadQword(view.stackMarks + offset));
        }

        std::printf(
            "],\"progress\":[%" PRIu64 ",%" PRIu64 ",%u],\"result\":", view.registers[rcxSlot],
            view.registers[rdiSlot], static_cast<unsigned>(view.directionFlag));
        printResultFields(result);
        std::puts("}");
    }

    // Record the native qword behind the case's guest address before any guest instruction.
    // Its phase is observed from the materialized template, not assumed from an allocator.
    void printAtomicTarget(const forge_rt_execution &view) {
        const std::span rows(view.regions, atomicRegionCount);

        for (const auto &row : rows) {
            if (atomicAddress >= row.start && atomicAddress - row.start < row.size) {
                atomicTarget =
                    static_cast<const uint8_t *>(row.bytes) + (atomicAddress - row.start);
                break;
            }
        }

        require(atomicTarget != nullptr, "atomic target row");
        const auto native = reinterpret_cast<uintptr_t>(atomicTarget);
        std::printf("guest %" PRIu64 " native %" PRIuPTR " before %" PRIx64 " ", atomicAddress % 8,
                    native % 8, loadQword(atomicTarget));
    }

    // In atomic alignment mode, the case's native qword after the run and before close.
    void printAtomicOutcome() {
        if (!observeAtomic) {
            return;
        }

        require(atomicTarget != nullptr, "observed atomic target");
        std::printf("after %" PRIx64 " ", loadQword(atomicTarget));
    }

    // The linked artifact, or in atomic alignment mode a copy with the appended templates.
    const forge_rt_artifact *selectArtifact(AtomicArtifact &atomic) {
        const auto *linked = forge_lifted_artifact();
        require(linked && linked == forge_lifted_artifact(), "stable artifact");

        if (observeRetirement) {
            require(linked->version == FORGE_RT_PE_ARTIFACT_VERSION, "observed artifact version");
            retirement.artifact = *reinterpret_cast<const forge_rt_pe_artifact *>(linked);
            retirement.entry = linked->entry;
            auto &artifact = retirement.artifact.functions.crt.named.artifact;
            artifact.entry = observeEntry;
            return &artifact;
        }

        if (!observeAtomic) {
            return linked;
        }

        appendAtomicBackings(*linked, atomic);
        atomicRegionCount = atomic.regions.size();
        return &atomic.descriptor.functions.crt.named.artifact;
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
extern "C" void probe_process_view(forge_rt_execution *view) {
    observedView = view;

    if (observeAtomic) {
        printAtomicTarget(*view);
    }
}

// These hooks are inserted after selecting baseline/O2, at existing native
// function entry and return edges. A return event is completed by the following
// caller event or the forwarding wrapper regaining control; no hook unwinds.
// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" void probe_native_enter(forge_rt_execution *view, uint64_t body, uint64_t target) {
    const auto result = snapshotNativeResult(view);
    require(retirement.depth < retirement.frames.size(), "bounded observation depth");
    const auto parent = retirement.depth ? retirement.frames[retirement.depth - 1].id : 0;
    const auto id = ++retirement.entered;
    retirement.frames[retirement.depth++] = {id, body};
    retirement.maximumDepth = std::max(retirement.maximumDepth, retirement.depth);
    printEvent("enter");
    std::printf(",\"activation\":%zu,\"parent\":%" PRIu64 ",\"body\":%" PRIu64
                ",\"target\":%" PRIu64 ",\"result\":",
                id, parent, body, target);
    printResultFields(result);
    std::puts("}");
}

// NOLINTNEXTLINE(readability-identifier-naming)
extern "C" void probe_native_return(forge_rt_execution *view, uint64_t body, uint32_t normal) {
    const auto result = snapshotNativeResult(view);
    require(retirement.depth != 0, "native return has an admission");
    const auto frame = retirement.frames[retirement.depth - 1];
    require(frame.body == body, "native returns follow admission ownership");
    --retirement.depth;
    ++retirement.returned;
    printEvent("return");
    std::printf(",\"activation\":%" PRIu64 ",\"body\":%" PRIu64 ",\"normal\":%u,\"result\":",
                frame.id, body, normal);
    printResultFields(result);
    std::puts("}");
}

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
    } else if (observeAtomic) {
        // The runtime resolved every byte. Report the native phase that generated code checks.
        std::printf("resolve %u %" PRIuPTR " ", access, reinterpret_cast<uintptr_t>(bytes) % 8);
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
    observeAtomic = std::string_view(argv[1]) == "atomic-backing";
    auto mode = std::string_view(argv[1]);
    observeRetirement = mode.starts_with("retirement:");

    if (observeRetirement) {
        int64_t address = 0;
        require(parse_operand(argv[1] + std::string_view("retirement:").size(), &address) &&
                    address > 0,
                "sentinel address");
        retirement.effectsAddress = static_cast<uint64_t>(address);
    }

    AtomicArtifact atomic;
    const auto *artifact = selectArtifact(atomic);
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
        atomicAddress = inputs.rcx;
        atomicTarget = nullptr;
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

        if (observeRetirement) {
            printRetirement(result);
        }

        printAtomicOutcome();
        report(result);

        // Observe the managed CRT state after guest execution and before close retires it.
        if (mathErrorInstance) {
            const std::lock_guard lock(mathErrorInstance->mutex);
            require(mathErrorInstance->windows, "live Windows state");
            std::printf("retained %#" PRIx64 "\n", mathErrorInstance->windows->mathErrorHandler);
            mathErrorInstance = nullptr;
        }

        observedView = nullptr;
        retirement.effects = nullptr;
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
