#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../support/allocation_injection.h"

#include <forge/msvcrt_process.h>
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {
    using namespace forge::runtime;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_retirement.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    constexpr uint64_t imageBase = 0x400000, faultAddress = 0x80000000;
    constexpr uint64_t sentinel = 0x1122334455667788, stackOffset = 128;

    enum class Outcome : uint8_t {
        Returned,
        ScalarFault,
        InitializerFault,
        TerminationFault,
        Exit
    };

    // This borrows the occurrence only until close. These snapshots observe production
    // admission/retirement; they neither release resources nor implement propagation.
    struct RetirementProbe {
        forge_rt_execution *view = nullptr;
        forge_rt_invocation_token invocation = 0;
        uint64_t heap = 0;
        AllocationId stack{};
        BackingId stackBacking{};
        size_t allocations = 0, backings = 0, views = 0, runs = 0, heapUsage = 0;
        uint64_t committed = 0;
        unsigned callbacks = 0;
    };

    thread_local RetirementProbe *retirementProbe = nullptr;

    void faultCallback(forge_rt_execution *execution, uint64_t target) noexcept {
        auto &probe = *retirementProbe;
        REQUIRE(execution == probe.view && callbackInvocation == probe.invocation);
        REQUIRE(executingInvocation == probe.invocation && !execution->result.kind);
        ++probe.callbacks;

        if (target == 1) {
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_initterm(execution->instance, execution->thread, imageBase + 8,
                                             imageBase + 16, &fault, faultCallback) == FORGE_RT_OK);
            REQUIRE(callbackInvocation == probe.invocation);
        } else {
            REQUIRE(target == 2);
            REQUIRE(forge_rt_resolve_process_scalar(execution, faultAddress, 8, FORGE_RT_READ) ==
                    nullptr);
        }

        REQUIRE(execution->result.kind == FORGE_RT_EXECUTION_FAULT &&
                execution->result.memory.address == faultAddress);
        REQUIRE(forge_rt_exit_process(execution->instance, execution->thread, 99) ==
                FORGE_RT_INVALID_STATE);
    }

    void faultTermination(forge_rt_execution *execution, uint64_t site, uint64_t target) noexcept {
        REQUIRE(site == 42 && target == 2);
        faultCallback(execution, target);
    }

    void prepareRetirement(forge_rt_execution *execution) {
        auto &probe = *retirementProbe;
        probe.view = execution;
        auto &instance = *execution->instance;
        REQUIRE(!execution->result.kind && !callbackInvocation);
        REQUIRE(forge_rt_current_invocation(&instance, execution->thread, &probe.invocation) ==
                FORGE_RT_OK);
        REQUIRE(executingInvocation == probe.invocation);

        uint64_t initial = UINT64_MAX;
        forge_rt_memory_fault fault{};
        const auto copy = [&](uint64_t address, const uint64_t &value) {
            REQUIRE(forge_rt_write_guest(&instance, execution->thread, probe.invocation, address,
                                         sizeof(value), &value, sizeof(value),
                                         &fault) == FORGE_RT_OK);
        };
        REQUIRE(forge_rt_read_guest(&instance, execution->thread, probe.invocation, imageBase + 16,
                                    sizeof(initial), &initial, sizeof(initial),
                                    &fault) == FORGE_RT_OK &&
                !initial);
        copy(imageBase + 16, sentinel);
        copy(FORGE_RT_STACK_BASE + stackOffset, sentinel);
        REQUIRE(forge_rt_msvcrt_malloc(&instance, execution->thread, 24, &probe.heap) ==
                    FORGE_RT_OK &&
                probe.heap);
        copy(probe.heap, sentinel);

        for (const auto target : {uint64_t{1}, uint64_t{2}}) {
            uint64_t registered = 0;
            REQUIRE(forge_rt_msvcrt_onexit(&instance, execution->thread, target, &registered, 42) ==
                        FORGE_RT_OK &&
                    registered == target);
        }

        const std::lock_guard lock(instance.mutex);
        const auto &space = instance.addressSpace;
        const auto *stack = space.allocationAt(FORGE_RT_STACK_BASE);
        REQUIRE(stack && stack->kind == AllocationKind::ActiveStack &&
                space.views(*stack).size() == 1);
        probe.stack = stack->id;
        probe.stackBacking = space.views(*stack).front().backing;
        probe.allocations = space.allocations().size();
        probe.backings = space.backings().size();
        probe.views = space.views().size();
        probe.runs = space.pageRuns().size();
        probe.committed = space.committed();
        probe.heapUsage = instance.windows->heapUsage;
        REQUIRE(probe.heapUsage >= 24);
        REQUIRE(instance.windows->standardHandles.has_value());
    }

    void retireEntry(forge_rt_execution *execution) {
        prepareRetirement(execution);
        forge::test::resetAllocationCount();
        forge::test::rejectAllocations(true);
        forge_rt_memory_fault fault{};

        switch (static_cast<Outcome>(execution->rcx)) {
        case Outcome::Returned:
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
            break;
        case Outcome::ScalarFault:
            REQUIRE(forge_rt_resolve_process_scalar(execution, faultAddress, 8, FORGE_RT_READ) ==
                    nullptr);
            break;
        case Outcome::InitializerFault:
            REQUIRE(forge_rt_msvcrt_initterm(execution->instance, execution->thread, imageBase,
                                             imageBase + 16, &fault, faultCallback) == FORGE_RT_OK);
            REQUIRE(retirementProbe->callbacks == 2 && !callbackInvocation);
            break;
        case Outcome::TerminationFault:
            REQUIRE(forge_rt_msvcrt_cexit(execution->instance, execution->thread,
                                          faultTermination) == FORGE_RT_OK);
            REQUIRE(retirementProbe->callbacks == 1 && !callbackInvocation);
            break;
        case Outcome::Exit:
            REQUIRE(forge_rt_exit_process(execution->instance, execution->thread, 83) ==
                    FORGE_RT_OK);
            break;
        }
    }

    void inspectRetirement(const RetirementProbe &probe, Outcome outcome) {
        const auto *execution = probe.view;
        auto &instance = *execution->instance;
        const std::lock_guard lock(instance.mutex);
        const auto &thread = instance.threads.at(execution->thread);
        const auto &space = instance.addressSpace;
        REQUIRE(!thread.invocation && !thread.parent && !thread.image && !thread.stack.bytes);
        REQUIRE(!executingInvocation && !callbackInvocation);
        REQUIRE(space.allocations().size() + 1 == probe.allocations);
        REQUIRE(space.backings().size() + 1 == probe.backings);
        REQUIRE(space.views().size() + 1 == probe.views);
        REQUIRE(space.pageRuns().size() + 1 == probe.runs);
        REQUIRE(space.committed() + FORGE_RT_STACK_SIZE == probe.committed);
        REQUIRE(!space.allocationAt(FORGE_RT_STACK_BASE) && !space.backing(probe.stackBacking));
        REQUIRE(std::ranges::none_of(space.allocations(), [&](const auto &allocation) {
            return allocation.id == probe.stack || allocation.kind == AllocationKind::ActiveStack;
        }));

        // Occurrence storage remains owned after native execution retirement. Checked
        // guest access no longer has authority; private observation does not restore it.
        uint64_t image = 0, stack = 0, heap = 0;
        std::memcpy(&image, static_cast<const uint8_t *>(execution->regions[0].bytes) + 16, 8);
        std::memcpy(&stack, execution->stackBytes + stackOffset, 8);
        std::memcpy(&heap, instance.heap.at(probe.heap).bytes.data(), 8);
        REQUIRE(image == sentinel && stack == sentinel && heap == sentinel);
        REQUIRE(execution->stackMarks[stackOffset] == FORGE_RT_MARK_CONCRETE);
        REQUIRE(instance.heap.size() == 1 && instance.windows->heapUsage == probe.heapUsage);
        REQUIRE(!instance.windows->standardHandles);
        const auto &registry = instance.windows->termination;
        REQUIRE(!registry.depth && !registry.completed);
        REQUIRE(registry.entries.size() == (outcome == Outcome::TerminationFault ? 1U : 2U));
    }

    void rejectRetiredUse(forge_rt_process *process, const RetirementProbe &probe) {
        const auto *execution = probe.view;
        uint64_t byte = sentinel;
        forge_rt_memory_fault fault{31, 32, 33};
        REQUIRE(forge_rt_read_guest(execution->instance, execution->thread, probe.invocation,
                                    imageBase, sizeof(byte), &byte, sizeof(byte),
                                    &fault) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(byte == sentinel && fault.address == 31 && fault.access == 32 &&
                fault.reason == 33);
        REQUIRE(forge_rt_exit_process(execution->instance, execution->thread, 99) ==
                FORGE_RT_INVALID_INVOCATION);
        forge_rt_process_result unchanged{11, 12, 13, {14, 15, 16}, 17};
        REQUIRE(forge_rt_process_run(process, nullptr, &unchanged) == FORGE_RT_INVALID_STATE);
        REQUIRE(unchanged.kind == 11 && unchanged.status == 12 && unchanged.value == 13 &&
                unchanged.memory.address == 14 && unchanged.memory.access == 15 &&
                unchanged.memory.reason == 16 && unchanged.fault == 17);
    }

    void checkRetirementOutcome(forge_rt_process *process, const forge_rt_process_result &result,
                                Outcome outcome) {
        forge_rt_process_state state = 0;
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK);

        if (outcome == Outcome::Returned || outcome == Outcome::Exit) {
            REQUIRE(state == FORGE_RT_PROCESS_EXITED);
            REQUIRE(result.kind ==
                    (outcome == Outcome::Returned ? FORGE_RT_RETURNED : FORGE_RT_EXIT_PROCESS));
            REQUIRE(result.status == FORGE_RT_OK &&
                    result.value == (outcome == Outcome::Returned ? 42U : 83U));
        } else {
            REQUIRE(state == FORGE_RT_PROCESS_FAULTED && result.kind == FORGE_RT_EXECUTION_FAULT);
            REQUIRE(result.status == FORGE_RT_GUEST_FAULT &&
                    result.fault == FORGE_RT_FAULT_MEMORY && result.value == 0 &&
                    result.memory.address == faultAddress &&
                    result.memory.access == FORGE_RT_READ &&
                    result.memory.reason == FORGE_RT_FAULT_UNMAPPED);
        }
    }
} // namespace

void testRuntimeRetirement() {
    constexpr uint64_t initial[]{1, 2, 0};
    const forge_rt_fragment fragment{0, sizeof(initial), initial};
    const forge_rt_backing backing{sizeof(initial), nullptr, &fragment, 1};
    const forge_rt_region_template row{imageBase, sizeof(initial), 0, 0,
                                       FORGE_RT_READ | FORGE_RT_WRITE};
    constexpr forge_rt_import imports[]{{"msvcrt.dll", "malloc"},
                                        {"msvcrt.dll", "_onexit"},
                                        {"msvcrt.dll", "_initterm"},
                                        {"msvcrt.dll", "_cexit"},
                                        {"kernel32.dll", "GetStdHandle"}};
    const forge_rt_artifact artifact{
        FORGE_RT_ARTIFACT_VERSION, imageBase,  32, 24, 24, &backing, 1, &row, 1, imports,
        std::size(imports),        retireEntry};
    constexpr Outcome sequence[]{
        Outcome::Returned, Outcome::ScalarFault,      Outcome::ScalarFault,
        Outcome::Returned, Outcome::InitializerFault, Outcome::TerminationFault,
        Outcome::Exit,     Outcome::Returned};
    forge_rt_invocation_token previous = 0;
    const auto baseline = forge::test::liveAllocations();

    for (unsigned iteration = 0; iteration < 64; ++iteration) {
        RetirementProbe probe;
        retirementProbe = &probe;
        const auto outcome = sequence[iteration % std::size(sequence)];
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{static_cast<uint64_t>(outcome), 0};
        forge_rt_process_result result{};
        const auto status = forge_rt_process_run(process, &inputs, &result);
        forge::test::rejectAllocations(false);
        REQUIRE(status == FORGE_RT_OK && forge::test::allocationCount() == 0);
        REQUIRE(probe.invocation > previous);
        previous = probe.invocation;
        checkRetirementOutcome(process, result, outcome);
        inspectRetirement(probe, outcome);
        rejectRetiredUse(process, probe);

        // Release the private borrow before destruction. Close is idempotent and runs
        // no retained guest handlers. Track real operator-new ownership across every cycle.
        probe.view = nullptr;
        const auto callbacks = probe.callbacks;
        REQUIRE(forge_rt_process_close(process) == FORGE_RT_OK);
        const auto closed = forge::test::liveAllocations();
        REQUIRE(closed == baseline + 1);
        REQUIRE(forge_rt_process_close(process) == FORGE_RT_OK);
        REQUIRE(forge::test::liveAllocations() == closed && probe.callbacks == callbacks);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        REQUIRE(forge::test::liveAllocations() == baseline && probe.callbacks == callbacks);
        retirementProbe = nullptr;
    }
}
