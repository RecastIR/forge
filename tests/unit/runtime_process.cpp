#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/service_signature.h>

#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <latch>
#include <memory>
#include <string>
#include <string_view>
#include <thread>

namespace {
    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_process.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)
    using Process = std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)>;
    constexpr uint64_t base = 0x2100;
    constexpr uint8_t initial = 37;
    constexpr forge_rt_fragment fragment{2, 1, &initial};
    constexpr forge_rt_backing backings[]{{4, nullptr, &fragment, 1}, {1, &initial, nullptr, 0}};
    constexpr forge_rt_region_template regions[]{
        {base, 4, 0, 0, FORGE_RT_READ | FORGE_RT_WRITE},
        {base + 8, 1, 0, 2, FORGE_RT_READ},
        {base + 9, 1, 1, 0, FORGE_RT_READ},
    };

    forge_rt_artifact artifactWith(void (*entry)(forge_rt_execution *)) {
        return {FORGE_RT_ARTIFACT_VERSION,
                base,
                16,
                14,
                15,
                backings,
                std::size(backings),
                regions,
                std::size(regions),
                nullptr,
                0,
                entry};
    }

    Process create() {
        forge_rt_process *raw = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK);
        return {raw, forge_rt_process_destroy};
    }

    void expectState(forge_rt_process *process, forge_rt_process_state expected) {
        forge_rt_process_state state = 0;
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK && state == expected);
    }

    void rejectRun(forge_rt_process *process, forge_rt_status expected) {
        forge_rt_process_result result{11, 12, 13, {14, 15, 16}, 17};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == expected);
        REQUIRE(result.kind == 11 && result.status == 12 && result.value == 13 &&
                result.memory.address == 14 && result.memory.access == 15 &&
                result.memory.reason == 16 && result.fault == 17);
    }

    struct RunningProbe {
        forge_rt_process *process;
        std::latch entered{1}, resume{1};
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 0;
    };

    thread_local RunningProbe *activeProbe = nullptr;

    void checkInitialMemory(forge_rt_execution &execution, forge_rt_invocation_token invocation) {
        auto *instance = execution.instance;
        const auto thread = execution.thread;
        std::array<uint8_t, 4> bytes{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, base, 4, bytes.data(), 4,
                                    &fault) == FORGE_RT_OK);
        REQUIRE((bytes == std::array<uint8_t, 4>{0, 0, initial, 0}));
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, base + 8, 1, bytes.data(), 1,
                                     &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == base + 8 && fault.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, FORGE_RT_ENTRY_RSP, 1,
                                    bytes.data(), 1, &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == FORGE_RT_ENTRY_RSP && fault.reason == FORGE_RT_FAULT_STACK);
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, FORGE_RT_ENTRY_RSP + 8, 1,
                                    bytes.data(), 1, &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == FORGE_RT_ENTRY_RSP + 8 && fault.reason == FORGE_RT_FAULT_STACK);

        // A borrowed read-only alias of private bytes must carry its owner's claim.
        forge_rt_instance *other = nullptr;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &other) == FORGE_RT_OK);
        const forge_rt_image contender{base, 16, execution.regions + 1, 1};
        REQUIRE(forge_rt_register_image(other, &contender) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(forge_rt_destroy(other) == FORGE_RT_OK);
    }

    void runIsolated(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token invocation = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &invocation) == FORGE_RT_OK);
        checkInitialMemory(*execution, invocation);
        uint32_t lastError = 999;
        REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                lastError == 0);
        const auto tag = static_cast<uint8_t>(execution->rcx);
        REQUIRE(forge_rt_set_last_error(instance, thread, tag) == FORGE_RT_OK);
        const auto filter = UINT64_C(0x180000000) + tag;
        uint64_t previous = UINT64_MAX;
        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, thread, filter, &previous) ==
                    FORGE_RT_OK &&
                previous == 0);
        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, thread, 0, nullptr) ==
                FORGE_RT_INVALID_ARGUMENT);
        previous = UINT64_MAX;
        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, 0, 0, &previous) ==
                    FORGE_RT_INVALID_THREAD &&
                previous == UINT64_MAX);

        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, base + 2, 1, &tag, 1, &fault) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, FORGE_RT_ENTRY_RSP + 8, 1, &tag,
                                     1, &fault) == FORGE_RT_OK);

        uint64_t cell = 0;
        uint32_t error = UINT32_MAX;
        REQUIRE(forge_rt_msvcrt_errno(instance, thread, &cell) == FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, cell, 4, &error, 4, &fault) ==
                    FORGE_RT_OK &&
                error == 0);

        if (activeProbe) {
            auto &probe = *activeProbe;
            expectState(probe.process, FORGE_RT_PROCESS_RUNNING);
            rejectRun(probe.process, FORGE_RT_BUSY);
            REQUIRE(forge_rt_process_close(probe.process) == FORGE_RT_BUSY);
            REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_INVALID_STATE);
            probe.instance = instance;
            probe.thread = thread;
            probe.invocation = invocation;
            probe.entered.count_down();
            probe.resume.wait();
        } else {
            int32_t result = 0;
            REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, cell, 0, &result, &fault) ==
                        FORGE_RT_OK &&
                    result == INT32_MAX);
        }

        REQUIRE(forge_rt_read_guest(instance, thread, invocation, cell, 4, &error, 4, &fault) ==
                    FORGE_RT_OK &&
                error == (activeProbe ? 0u : 22u));

        // Both occurrences have the same VA but hold different bytes.
        uint64_t match = 0;
        REQUIRE(forge_rt_msvcrt_strchr(instance, thread, base + 2, tag, &match, &fault) ==
                    FORGE_RT_OK &&
                match == base + 2);

        for (const auto address : {base + 8, FORGE_RT_ENTRY_RSP + 8}) {
            uint8_t observed = 0;
            REQUIRE(forge_rt_read_guest(instance, thread, invocation, address, 1, &observed, 1,
                                        &fault) == FORGE_RT_OK &&
                    observed == tag);
        }

        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, thread, 0, &previous) ==
                    FORGE_RT_OK &&
                previous == filter);
        // Leave a nonzero filter installed through teardown.
        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, thread, filter + 1, &previous) ==
                    FORGE_RT_OK &&
                previous == 0);
        REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                lastError == tag);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, execution->rdx, {}, 0};
    }

    void checkIsolation() {
        const auto artifact = artifactWith(runIsolated);
        const auto first = create(), second = create();
        REQUIRE(forge_rt_process_register(first.get(), &artifact) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(second.get(), &artifact) == FORGE_RT_OK);
        RunningProbe probe{first.get()};
        std::thread running([&] {
            activeProbe = &probe;
            const forge_rt_entry_inputs inputs{51, UINT64_MAX};
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(first.get(), &inputs, &result) == FORGE_RT_OK);
            REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == UINT64_MAX);
            activeProbe = nullptr;
        });

        probe.entered.wait();
        expectState(first.get(), FORGE_RT_PROCESS_RUNNING);
        rejectRun(first.get(), FORGE_RT_BUSY);
        REQUIRE(forge_rt_process_close(first.get()) == FORGE_RT_BUSY);
        uint8_t observed = 0;
        forge_rt_memory_fault fault{};
        uint64_t previous = UINT64_MAX;
        REQUIRE(forge_rt_set_unhandled_exception_filter(probe.instance, probe.thread, 0,
                                                        &previous) == FORGE_RT_INVALID_INVOCATION &&
                previous == UINT64_MAX);
        int32_t order = 17;
        uint32_t length = 17;
        REQUIRE(forge_rt_msvcrt_strchr(probe.instance, probe.thread, base + 2, 51, &previous,
                                       &fault) == FORGE_RT_INVALID_INVOCATION &&
                previous == UINT64_MAX);
        REQUIRE(forge_rt_get_environment_variable_w(probe.instance, probe.thread, 0, 0, 0, &length,
                                                    &fault) == FORGE_RT_INVALID_INVOCATION &&
                length == 17);
        REQUIRE(forge_rt_msvcrt_stricmp(probe.instance, probe.thread, 0, 0, &order, &fault) ==
                    FORGE_RT_INVALID_INVOCATION &&
                order == 17);
        REQUIRE(forge_rt_msvcrt_strtol(probe.instance, probe.thread, 0, 0, 1, &order, &fault) ==
                    FORGE_RT_INVALID_INVOCATION &&
                order == 17);
        REQUIRE(forge_rt_exit_process(probe.instance, probe.thread, 17) ==
                FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_msvcrt_abort(probe.instance, probe.thread) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_msvcrt_amsg_exit(probe.instance, probe.thread, 31) ==
                FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_msvcrt_initterm(probe.instance, probe.thread, 0, 0, &fault,
                                         [](forge_rt_execution *, uint64_t) noexcept {
                                             std::abort();
                                         }) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_sleep(probe.instance, probe.thread, UINT32_MAX) ==
                FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_read_guest(probe.instance, probe.thread, probe.invocation, base, 1,
                                    &observed, 1, &fault) == FORGE_RT_INVALID_INVOCATION);
        forge_rt_process_result result{};
        const forge_rt_entry_inputs inputs{73, 31};
        REQUIRE(forge_rt_process_run(second.get(), &inputs, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 31);
        REQUIRE(forge_rt_process_close(second.get()) == FORGE_RT_OK);
        // Reusing this native thread must start with an empty registration.
        const auto fresh = create();
        REQUIRE(forge_rt_process_register(fresh.get(), &artifact) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_run(fresh.get(), &inputs, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 31);
        probe.resume.count_down();
        running.join();
        REQUIRE(forge_rt_msvcrt_strchr(probe.instance, probe.thread, base + 2, 51, &previous,
                                       &fault) == FORGE_RT_INVALID_INVOCATION &&
                previous == UINT64_MAX);
        REQUIRE(forge_rt_msvcrt_abort(probe.instance, probe.thread) == FORGE_RT_INVALID_INVOCATION);
        REQUIRE(forge_rt_msvcrt_stricmp(probe.instance, probe.thread, 0, 0, &order, &fault) ==
                    FORGE_RT_INVALID_INVOCATION &&
                order == 17);
        REQUIRE(forge_rt_msvcrt_strtol(probe.instance, probe.thread, 0, 0, 1, &order, &fault) ==
                    FORGE_RT_INVALID_INVOCATION &&
                order == 17);
        expectState(first.get(), FORGE_RT_PROCESS_EXITED);
        rejectRun(first.get(), FORGE_RT_INVALID_STATE);
    }

    void checkUnmanagedExceptionFilter() {
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 0;
        const forge_rt_image image{base, 16, nullptr, 0};
        uint64_t previous = UINT64_MAX;
        REQUIRE(forge_rt_set_unhandled_exception_filter(nullptr, 0, 0, &previous) ==
                    FORGE_RT_INVALID_ARGUMENT &&
                previous == UINT64_MAX);
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        REQUIRE(forge_rt_enter(instance, thread, &image, nullptr, &invocation) == FORGE_RT_OK);
        uint32_t length = 17;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_get_environment_variable_w(instance, thread, 0, 0, 0, &length, &fault) ==
                    FORGE_RT_INVALID_STATE &&
                length == 17);
        REQUIRE(forge_rt_set_unhandled_exception_filter(instance, thread, 0, &previous) ==
                    FORGE_RT_INVALID_STATE &&
                previous == UINT64_MAX);
        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
    }

    void checkInitializerStackBound(forge_rt_execution *view) {
        constexpr size_t slot = 256;
        constexpr size_t lastHomeByte = slot + FORGE_RT_INITIALIZER_HOME_END - 1;
        constexpr auto address = FORGE_RT_STACK_BASE + lastHomeByte;
        std::memset(view->stackMarks + slot, FORGE_RT_MARK_CALLBACK_RETURN, sizeof(uint64_t));
        std::memset(view->stackMarks + lastHomeByte, FORGE_RT_MARK_CONCRETE, 2);
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(view->instance, view->thread, &token) == FORGE_RT_OK);
        forge_rt_memory_fault fault{};
        const uint8_t source[]{31, 32};
        uint8_t destination[]{41, 42};
        constexpr auto beforeReturn = FORGE_RT_STACK_BASE + slot - 1;
        view->stackMarks[slot - 1] = FORGE_RT_MARK_CONCRETE;
        REQUIRE(forge_rt_write_guest(view->instance, view->thread, token, beforeReturn, 2, source,
                                     2, &fault) == FORGE_RT_UNSUPPORTED_CALLBACK_RETURN);
        REQUIRE(view->stackBytes[slot - 1] == 0 &&
                view->stackMarks[slot] == FORGE_RT_MARK_CALLBACK_RETURN);
        int32_t length = 17;
        REQUIRE(forge_rt_lstrlen_a(view->instance, view->thread, beforeReturn, &length, &fault) ==
                FORGE_RT_OK);
        REQUIRE(length == 0);
        view->stackBytes[slot - 1] = 'x';
        REQUIRE(forge_rt_lstrlen_a(view->instance, view->thread, beforeReturn, &length, &fault) ==
                FORGE_RT_UNSUPPORTED_CALLBACK_RETURN);

        REQUIRE(forge_rt_write_guest(view->instance, view->thread, token, address, 2, source, 2,
                                     &fault) == FORGE_RT_UNSUPPORTED_CALLBACK_ARGUMENT);
        REQUIRE(forge_rt_read_guest(view->instance, view->thread, token, address, 2, destination, 2,
                                    &fault) == FORGE_RT_UNSUPPORTED_CALLBACK_ARGUMENT);
        REQUIRE(destination[0] == 41 && destination[1] == 42);
        REQUIRE(view->stackBytes[lastHomeByte] == 0 && view->stackBytes[lastHomeByte + 1] == 0);

        // The chunked string reader may finish at a NUL in the last accessible byte.
        REQUIRE(forge_rt_lstrlen_a(view->instance, view->thread, address, &length, &fault) ==
                FORGE_RT_OK);
        REQUIRE(length == 0);
        view->stackBytes[lastHomeByte] = 'x';
        REQUIRE(forge_rt_lstrlen_a(view->instance, view->thread, address, &length, &fault) ==
                FORGE_RT_UNSUPPORTED_CALLBACK_ARGUMENT);
        std::memset(view->stackMarks + slot, FORGE_RT_MARK_UNINITIALIZED, sizeof(uint64_t));
        REQUIRE(forge_rt_lstrlen_a(view->instance, view->thread, address, &length, &fault) ==
                FORGE_RT_OK);
        REQUIRE(length == 1);
    }

    void checkInitializerTable() {
        const auto entry = [](forge_rt_execution *execution) {
            const auto dispatch = [](forge_rt_execution *view, uint64_t target) noexcept {
                if (target == 1) {
                    checkInitializerStackBound(view);
                }

                view->registers[0] = view->registers[0] * 10 + target;
            };
            forge_rt_memory_fault fault{17, 18, 19};
            const auto call = [&](uint64_t first, uint64_t last) {
                return forge_rt_msvcrt_initterm(execution->instance, execution->thread, first, last,
                                                &fault, dispatch);
            };
            REQUIRE(call(0, 0) == FORGE_RT_OK);
            REQUIRE(call(base + 32, base + 32) == FORGE_RT_OK);
            REQUIRE(call(base + 1, base + 1) == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
            REQUIRE(call(base, base + 7) == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
            REQUIRE(call(base + 8, base) == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
            REQUIRE(call(UINT64_MAX - 7, 0) == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
            REQUIRE(call(base, base + 1025 * 8) == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
            REQUIRE(fault.address == 17 && fault.access == 18 && fault.reason == 19);

            // The first two callback effects precede the failed read of the fourth slot.
            REQUIRE(call(base, base + 32) == FORGE_RT_GUEST_FAULT);
            REQUIRE(execution->registers[0] == 12 && fault.address == base + 24 &&
                    fault.access == FORGE_RT_READ && fault.reason == FORGE_RT_FAULT_UNMAPPED);

            // A legacy managed entry may use this byte as an opaque save outside dispatch.
            forge_rt_invocation_token token = 0;
            REQUIRE(forge_rt_current_invocation(execution->instance, execution->thread, &token) ==
                    FORGE_RT_OK);
            execution->stackMarks[0] = FORGE_RT_MARK_CALLBACK_RETURN;
            constexpr uint8_t byte = 53;
            REQUIRE(forge_rt_write_guest(execution->instance, execution->thread, token,
                                         FORGE_RT_STACK_BASE, 1, &byte, 1, &fault) == FORGE_RT_OK);
            REQUIRE(execution->stackBytes[0] == byte &&
                    execution->stackMarks[0] == FORGE_RT_MARK_CONCRETE);

            const auto exit = [](forge_rt_execution *view, uint64_t target) noexcept {
                REQUIRE(target == 1);
                REQUIRE(forge_rt_exit_process(view->instance, view->thread, 83) == FORGE_RT_OK);
            };
            REQUIRE(forge_rt_msvcrt_initterm(execution->instance, execution->thread, base,
                                             base + 32, &fault, exit) == FORGE_RT_OK);
            REQUIRE(call(0, 0) == FORGE_RT_INVALID_STATE);
        };
        constexpr uint64_t values[]{1, 0, 2};
        const forge_rt_backing backing{sizeof(values), values, nullptr, 0};
        const forge_rt_region_template row{base, sizeof(values), 0, 0, FORGE_RT_READ};
        const forge_rt_artifact artifact{
            FORGE_RT_ARTIFACT_VERSION, base, 32, 0, 0, &backing, 1, &row, 1, nullptr, 0, entry};
        const auto process = create();
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_EXIT_PROCESS && result.value == 83);
    }

    void checkExitProcess() {
        constexpr uint32_t exitCode = UINT32_C(0xf123452a);
        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            REQUIRE(forge_rt_exit_process(execution->instance, 0, 1) == FORGE_RT_INVALID_THREAD);
            REQUIRE(forge_rt_exit_process(execution->instance, execution->thread, exitCode) ==
                    FORGE_RT_OK);
            REQUIRE(forge_rt_exit_process(execution->instance, execution->thread, 2) ==
                    FORGE_RT_INVALID_STATE);
            uint64_t previous = UINT64_MAX;
            REQUIRE(forge_rt_set_unhandled_exception_filter(execution->instance, execution->thread,
                                                            0,
                                                            &previous) == FORGE_RT_INVALID_STATE &&
                    previous == UINT64_MAX);
        });
        const auto process = create();
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_EXIT_PROCESS && result.status == FORGE_RT_OK &&
                result.value == exitCode);
        expectState(process.get(), FORGE_RT_PROCESS_EXITED);
        rejectRun(process.get(), FORGE_RT_INVALID_STATE);
    }

    constexpr const char *parameterCases[]{R"("C:\Real Guest.exe" "" "two words" a\"b "sp ace\\")",
                                           R"(Z:\second.exe mutable)"};

    void inspectParameters(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        const auto teb = forge_rt_primary_teb(execution);
        REQUIRE(teb != 0 && teb != FORGE_RT_STACK_BASE);
        // This test's PE occupies the initial parameter base. Inspect its relocated thread anchor.
        REQUIRE(teb >= UINT64_C(0x20000));
        forge_rt_memory_fault fault{};
        uint64_t actual = 0;
        REQUIRE(forge_rt_read_guest(instance, thread, token, teb + 0x30, 8, &actual, 8, &fault) ==
                    FORGE_RT_OK &&
                actual == teb);
        REQUIRE(forge_rt_read_guest(instance, thread, token, teb + 8, 8, &actual, 8, &fault) ==
                    FORGE_RT_OK &&
                actual == FORGE_RT_STACK_BASE + FORGE_RT_STACK_SIZE);
        const uint64_t tag = 19;
        REQUIRE(forge_rt_write_guest(instance, thread, token, teb + 0x30, 8, &tag, 8, &fault) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_primary_teb(execution) == teb);
        REQUIRE(forge_rt_read_guest(instance, thread, token, teb + 0x30, 8, &actual, 8, &fault) ==
                    FORGE_RT_OK &&
                actual == tag);
        REQUIRE(forge_rt_read_guest(instance, thread, token, teb + 0x20, 8, &actual, 8, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.reason == FORGE_RT_FAULT_UNMAPPED);

        uint64_t narrow = 0, wide = 0;
        REQUIRE(forge_rt_set_last_error(instance, thread, 94) == FORGE_RT_OK);
        REQUIRE(forge_rt_get_command_line_a(instance, thread, &narrow) == FORGE_RT_OK);
        REQUIRE(forge_rt_get_command_line_w(instance, thread, &wide) == FORGE_RT_OK);
        uint32_t lastError = 0;
        REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                lastError == 94);
        const std::string expected(parameterCases[execution->rcx]);
        std::string bytes(expected.size() + 1, '?');
        REQUIRE(forge_rt_read_guest(instance, thread, token, narrow, bytes.size(), bytes.data(),
                                    bytes.size(), &fault) == FORGE_RT_OK);
        REQUIRE(bytes == expected + '\0');
        std::u16string chars(bytes.size(), u'?');
        REQUIRE(forge_rt_read_guest(instance, thread, token, wide, chars.size() * 2, chars.data(),
                                    chars.size() * 2, &fault) == FORGE_RT_OK);
        REQUIRE(chars == std::u16string(bytes.begin(), bytes.end()));
        REQUIRE(forge_rt_write_guest(instance, thread, token, narrow, 1, &tag, 1, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(forge_rt_get_command_line_a(instance, thread, &actual) == FORGE_RT_OK &&
                actual == narrow);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, actual, {}, 0};
    }

    void checkParameters() {
        const forge_rt_import bindings[]{{"Kernel32.DLL", "GetCommandLineA"},
                                         {"KERNEL32.dll", "GetCommandLineW"}};
        const forge_rt_named_artifact descriptor{{FORGE_RT_NAMED_ARTIFACT_VERSION, 0x10000, 0x1000,
                                                  16, 16, nullptr, 0, nullptr, 0, bindings, 2,
                                                  inspectParameters},
                                                 "Real Guest.exe"};
        auto first = create(), second = create();
        const char *args[]{"", "two words", "a\"b", "sp ace\\"};
        forge_rt_process_startup invalid{nullptr, std::size(args), nullptr, 0, nullptr};
        REQUIRE(forge_rt_process_register_with_startup(first.get(), &descriptor.artifact,
                                                       &invalid) == FORGE_RT_INVALID_ARGUMENT);
        invalid = {"bad\"name.exe", 0, nullptr, 0, nullptr};
        REQUIRE(forge_rt_process_register_with_startup(first.get(), &descriptor.artifact,
                                                       &invalid) == FORGE_RT_INVALID_ARGUMENT);
        expectState(first.get(), FORGE_RT_PROCESS_CREATED);
        const forge_rt_process_startup startup{nullptr, std::size(args), args, 0, nullptr};
        REQUIRE(forge_rt_process_register_with_startup(first.get(), &descriptor.artifact,
                                                       &startup) == FORGE_RT_OK);
        char owned[] = "mutable";
        const char *overrideArgs[]{owned};
        const forge_rt_process_startup other{R"(Z:\second.exe)", 1, overrideArgs, 0, nullptr};
        REQUIRE(forge_rt_process_register_with_startup(second.get(), &descriptor.artifact,
                                                       &other) == FORGE_RT_OK);
        owned[0] = 'X';
        forge_rt_process_result result{};
        const forge_rt_entry_inputs tag{1, 0};
        REQUIRE(forge_rt_process_run(first.get(), nullptr, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED);
        REQUIRE(forge_rt_process_run(second.get(), &tag, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED);
    }

    void inspectComparison(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        uint64_t cell = 0;
        REQUIRE(forge_rt_msvcrt_errno(instance, thread, &cell) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        forge_rt_memory_fault detail{};
        const auto seed = [&] {
            const uint32_t word = 0x007a41; // "Az"
            REQUIRE(forge_rt_write_guest(instance, thread, token, cell, 4, &word, 4, &detail) ==
                    FORGE_RT_OK);
        };
        const auto errors = [&](int32_t expected) {
            int32_t observed = 0;
            uint32_t last = 0;
            REQUIRE(forge_rt_read_guest(instance, thread, token, cell, 4, &observed, 4, &detail) ==
                        FORGE_RT_OK &&
                    observed == expected);
            REQUIRE(forge_rt_get_last_error(instance, thread, &last) == FORGE_RT_OK && last == 73);
        };

        seed();
        int32_t result = -987;
        forge_rt_memory_fault fault{31, 32, 33};
        REQUIRE(forge_rt_msvcrt_stricmp(nullptr, thread, 0, 0, &result, &fault) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_stricmp(instance, 0, 0, 0, &result, &fault) ==
                FORGE_RT_INVALID_THREAD);
        REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, 0, 0, nullptr, &fault) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, 0, 0, &result, nullptr) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(result == -987 && fault.address == 31 && fault.access == 32 && fault.reason == 33);
        errors(0x007a41);

        const auto bad = [&](uint64_t address, uint32_t reason) {
            REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, address, address, &result, &fault) ==
                    FORGE_RT_GUEST_FAULT);
            REQUIRE(result == -987 && fault.address == address && fault.access == FORGE_RT_READ &&
                    fault.reason == reason);
            errors(0x007a41);
        };
        bad(FORGE_RT_ENTRY_RSP - 32, FORGE_RT_FAULT_STACK);
        bad(base + 4, FORGE_RT_FAULT_UNMAPPED);
        bad(base + 5, FORGE_RT_FAULT_PERMISSION);
        uint64_t freed = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 4, &freed) == FORGE_RT_OK && freed);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, freed) == FORGE_RT_OK);
        bad(freed, FORGE_RT_FAULT_UNMAPPED);

        // The mixed null/unreadable pairs are Forge policy. The readable aliases
        // demonstrate both an input-only use and the permitted change to input bytes.
        for (const auto other : {cell, cell + 1, freed, uint64_t{0}}) {
            for (const bool left : {false, true}) {
                seed();
                REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, cell, cell + 1, &result,
                                                &fault) == FORGE_RT_OK &&
                        result == -25);
                errors(0x007a41);
                REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, left ? 0 : other,
                                                left ? other : 0, &result, &fault) == FORGE_RT_OK &&
                        result == INT32_MAX);
                errors(22);
                REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, cell, base, &result, &fault) ==
                            FORGE_RT_OK &&
                        result == 22);
                errors(22);
            }
        }

        seed();
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
        REQUIRE(forge_rt_msvcrt_stricmp(instance, thread, 0, 0, &result, &fault) ==
                    FORGE_RT_INVALID_STATE &&
                result == 22);
        errors(0x007a41);
    }

    void checkComparison() {
        const auto process = create();
        auto artifact = artifactWith(inspectComparison);
        const forge_rt_region_template rows[]{regions[0], {base + 5, 1, 0, 0, FORGE_RT_WRITE}};
        artifact.regions = rows;
        artifact.regionCount = std::size(rows);
        const forge_rt_import service{"msvcrt.dll", "_stricmp"};
        artifact.imports = &service;
        artifact.importCount = 1;
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 42);
    }

    namespace integers {
        constexpr uint64_t image = 0x140000000, input = image + 0x1000, guard = input + 4096;
        constexpr uint64_t output = input + 129, split = guard + 4096;
        constexpr uint64_t sentinel = 0xfedcba9876543210;
        constexpr uint32_t lastError = 0x87654321;
        constexpr int32_t seed = 91;

        struct Guest {
            forge_rt_instance *instance;
            forge_rt_thread_token thread;
            forge_rt_invocation_token token = 0;
            uint64_t cell = 0;

            explicit Guest(const forge_rt_execution &execution)
                : instance(execution.instance), thread(execution.thread) {
                REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
                REQUIRE(forge_rt_msvcrt_errno(instance, thread, &cell) == FORGE_RT_OK);
                REQUIRE(read<int32_t>(cell) == 0);
                REQUIRE(forge_rt_set_last_error(instance, thread, lastError) == FORGE_RT_OK);
            }

            template <typename T> T read(uint64_t address) const {
                T value{};
                forge_rt_memory_fault fault{};
                REQUIRE(forge_rt_read_guest(instance, thread, token, address, sizeof(value), &value,
                                            sizeof(value), &fault) == FORGE_RT_OK);
                return value;
            }

            void write(uint64_t address, const void *bytes, size_t size) const {
                forge_rt_memory_fault fault{};
                REQUIRE(forge_rt_write_guest(instance, thread, token, address, size, bytes, size,
                                             &fault) == FORGE_RT_OK);
            }

            void prepare(uint64_t address, std::string_view bytes) const {
                write(cell, &seed, sizeof(seed));
                write(address, bytes.data(), bytes.size());
            }

            void errors(int32_t expected) const {
                uint32_t last = 0;
                REQUIRE(forge_rt_get_last_error(instance, thread, &last) == FORGE_RT_OK);
                REQUIRE(last == lastError && read<int32_t>(cell) == expected);
            }
        };

        void margins(const Guest &guest) {
            struct Margin {
                const char *text;
                int32_t value;
            };

            // qrenc.c checks margin < 0 after atoi(optarg) in S02, S03 and S07.
            constexpr Margin cases[]{{"0", 0}, {"1", 1}, {"-1", -1}};
            unsigned rejected = 0;

            for (size_t index = 0; index < std::size(cases); ++index) {
                const auto &test = cases[index];
                guest.prepare(input, {test.text, std::strlen(test.text) + 1});
                int32_t margin = 123;
                forge_rt_memory_fault fault{31, 32, 33};
                REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, input, &margin,
                                             &fault) == FORGE_RT_OK);
                REQUIRE(margin == test.value);
                REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
                guest.errors(seed);

                if (margin < 0) {
                    rejected |= 1u << index;
                }
            }

            REQUIRE(rejected == 0b100);
        }

        int32_t atoiValue(const Guest &guest, uint64_t address) {
            int32_t value = -987;
            forge_rt_memory_fault fault{31, 32, 33};
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, address, &value, &fault) ==
                    FORGE_RT_OK);
            REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
            return value;
        }

        uint64_t find(const Guest &guest, uint64_t address, int32_t character) {
            uint64_t result = sentinel;
            forge_rt_memory_fault fault{31, 32, 33};
            REQUIRE(forge_rt_msvcrt_strchr(guest.instance, guest.thread, address, character,
                                           &result, &fault) == FORGE_RT_OK);
            REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
            guest.errors(seed);
            return result;
        }

        void sizeOptions(const Guest &guest) {
            // qrenc.c's optstring and its required-argument "size" record (index 4).
            constexpr char options[] = "ho:r:l:s:v:m:d:t:Skci8MV";
            guest.prepare(input, {options, sizeof(options)});
            const auto letter = find(guest, input, 's');
            REQUIRE(letter == input + 7 && guest.read<uint8_t>(letter + 1) == ':');

            constexpr char size[] = "size=0";
            const auto start = guard - sizeof(size);
            guest.prepare(start, {size, sizeof(size)});
            using Page = std::array<uint8_t, guard - input>;
            const auto before = guest.read<Page>(input);
            const auto separator = find(guest, start, '=');
            REQUIRE(separator == start + 4 && guest.read<uint8_t>(separator + 1) == '0');
            REQUIRE(atoiValue(guest, separator + 1) == 0);
            REQUIRE(guest.read<Page>(input) == before);

            guest.write(separator + 1, "7", 1);
            REQUIRE(atoiValue(guest, separator + 1) == 7);

            constexpr char name[] = "size";
            const auto bare = guard - sizeof(name);
            guest.prepare(bare, {name, sizeof(name)});
            REQUIRE(find(guest, bare, '=') == 0);
            REQUIRE(find(guest, bare, 0) == guard - 1);
            uint64_t length = sentinel;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_strlen(guest.instance, guest.thread, bare, &length, &fault) ==
                        FORGE_RT_OK &&
                    length == 4);
            guest.errors(seed);
        }

        void borrowedMatch(const Guest &guest) {
            // The little-endian errno seed is itself a one-byte string.
            guest.write(guest.cell, &seed, sizeof(seed));
            REQUIRE(find(guest, guest.cell, seed) == guest.cell);
            REQUIRE(find(guest, guest.cell, 0) == guest.cell + 1);
            guest.prepare(guard - 2, "x!");
            REQUIRE(find(guest, guard - 2, '!') == guard - 1);
            uint64_t result = sentinel;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_strchr(guest.instance, guest.thread, guard - 2, '?', &result,
                                           &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(result == sentinel && fault.address == guard && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_UNMAPPED);
            guest.errors(seed);

            constexpr char pair[] = "a=b";
            uint64_t block = 0;
            REQUIRE(forge_rt_msvcrt_malloc(guest.instance, guest.thread, sizeof(pair), &block) ==
                        FORGE_RT_OK &&
                    block != 0);
            guest.prepare(block, {pair, sizeof(pair)});
            const auto match = find(guest, block, '=');
            REQUIRE(match == block + 1);
            guest.write(match, "!", 1);
            REQUIRE(guest.read<uint8_t>(block + 1) == '!');
            guest.write(block + 1, "?", 1);
            REQUIRE(guest.read<uint8_t>(match) == '?');
            REQUIRE(forge_rt_msvcrt_free(guest.instance, guest.thread, block) == FORGE_RT_OK);

            // Query before any allocator reuse. A VA carries no allocation generation.
            uint8_t byte = 42;
            REQUIRE(forge_rt_read_guest(guest.instance, guest.thread, guest.token, match, 1, &byte,
                                        1, &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(byte == 42 && fault.address == match &&
                    fault.reason == FORGE_RT_FAULT_UNMAPPED);
            fault = {};
            REQUIRE(forge_rt_msvcrt_strchr(guest.instance, guest.thread, match, '?', &result,
                                           &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(result == sentinel && fault.address == match && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_UNMAPPED);
            guest.errors(seed);
        }

        void atoiReturns(const Guest &guest) {
            struct Case {
                std::string_view text;
                int32_t value, error;
            };

            constexpr Case cases[]{{" \t+42!", 42, seed},
                                   {" -!", 0, seed},
                                   {"2147483647!", INT32_MAX, seed},
                                   {"-2147483648!", INT32_MIN, seed},
                                   {"2147483648!", INT32_MAX, 34},
                                   {"-2147483649!", INT32_MIN, 34}};

            for (const auto &test : cases) {
                // The delimiter is the last readable byte. Check the entire writable page.
                const auto start = guard - test.text.size();
                guest.prepare(start, test.text);
                guest.write(output, &sentinel, sizeof(sentinel));
                using Page = std::array<uint8_t, guard - input>;
                const auto before = guest.read<Page>(input);
                REQUIRE(atoiValue(guest, start) == test.value);
                guest.errors(test.error);
                REQUIRE(guest.read<Page>(input) == before);
            }

            // Without a command line the byte following errno is unmapped.
            guest.prepare(guest.cell, "2147");
            int32_t value = 17;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, guest.cell, &value,
                                         &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(value == 17 && fault.address == guest.cell + 4 &&
                    fault.access == FORGE_RT_READ && fault.reason == FORGE_RT_FAULT_UNMAPPED);
            guest.errors(0x37343132); // "2147" in the little-endian cell.
        }

        void atoiStack(const Guest &guest, const forge_rt_execution &execution) {
            constexpr uint64_t offset = 64;
            constexpr auto start = FORGE_RT_STACK_BASE + offset;
            guest.prepare(start, "2147483648");
            std::array<uint8_t, FORGE_RT_STACK_SIZE> marks{};
            std::memcpy(marks.data(), execution.stackMarks, marks.size());
            REQUIRE(marks[offset + 10] == FORGE_RT_MARK_UNINITIALIZED);

            // Saturation cannot turn a missing stop byte into a returning error.
            int32_t value = 17;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, start, &value, &fault) ==
                    FORGE_RT_GUEST_FAULT);
            REQUIRE(value == 17 && fault.address == start + 10 && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_STACK);
            guest.errors(seed);
            REQUIRE(!std::memcmp(marks.data(), execution.stackMarks, marks.size()));

            guest.write(start + 10, "!", 1);
            std::memcpy(marks.data(), execution.stackMarks, marks.size());
            REQUIRE(atoiValue(guest, start) == INT32_MAX);
            guest.errors(34);
            REQUIRE(!std::memcmp("2147483648!", execution.stackBytes + offset, 11));
            REQUIRE(!std::memcmp(marks.data(), execution.stackMarks, marks.size()));
        }

        void inspectAtoiAlias(forge_rt_execution *execution) {
            const Guest guest(*execution);
            uint64_t line = 0;
            REQUIRE(forge_rt_get_command_line_a(guest.instance, guest.thread, &line) ==
                    FORGE_RT_OK);
            REQUIRE(line == guest.cell + 4);
            using Suffix = std::array<char, 8>;
            const auto before = guest.read<Suffix>(line);
            REQUIRE(!std::memcmp(before.data(), "483648!", before.size()));

            // Start inside errno, then at its first byte. Only the latter overflows.
            guest.prepare(guest.cell, "2147");
            REQUIRE(atoiValue(guest, guest.cell + 1) == 147483648);
            guest.errors(0x37343132);
            REQUIRE(atoiValue(guest, guest.cell) == INT32_MAX);
            guest.errors(34);
            REQUIRE(guest.read<Suffix>(line) == before);
            REQUIRE(guest.read<uint8_t>(base + 2) == initial);

            int32_t value = 17;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, base + 5, &value, &fault) ==
                    FORGE_RT_GUEST_FAULT);
            REQUIRE(value == 17 && fault.address == base + 5 && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_PERMISSION);
            guest.errors(34);
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
        }

        void checkAtoiAlias() {
            const forge_rt_import imports[]{{"msvcrt.dll", "atoi"},
                                            {"msvcrt.dll", "_errno"},
                                            {"kernel32.dll", "GetCommandLineA"}};
            auto artifact = artifactWith(inspectAtoiAlias);
            const forge_rt_region_template rows[]{regions[0], {base + 5, 1, 0, 0, FORGE_RT_WRITE}};
            artifact.regions = rows;
            artifact.regionCount = std::size(rows);
            artifact.imports = imports;
            artifact.importCount = std::size(imports);
            const forge_rt_process_startup startup{"483648!", 0, nullptr, 0, nullptr};
            const auto process = create();
            REQUIRE(forge_rt_process_register_with_startup(process.get(), &artifact, &startup) ==
                    FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                    result.kind == FORGE_RT_RETURNED && result.value == 42);
        }

        void readBoundaries(const Guest &guest) {
            int32_t result = -987;
            forge_rt_memory_fault fault{31, 32, 33};
            guest.prepare(guard - 12, "-2147483649!");
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, guard - 12, &result,
                                         &fault) == FORGE_RT_OK);
            REQUIRE(result == INT32_MIN);
            guest.errors(34);

            guest.prepare(guard - 10, "2147483648");
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, guard - 10, &result,
                                         &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(result == INT32_MIN && fault.address == guard &&
                    fault.access == FORGE_RT_READ && fault.reason == FORGE_RT_FAULT_UNMAPPED);
            guest.errors(seed);

            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, 0, &result, &fault) ==
                    FORGE_RT_GUEST_FAULT);
            REQUIRE(result == INT32_MIN && !fault.address && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_UNMAPPED);
            guest.errors(seed);

            // The first non-digit is the last readable byte. Preserve all 64 bits of
            // its address, even through an unaligned output.
            guest.prepare(guard - 8, "  -0x2a!");
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, guard - 8, output, 0,
                                           &result, &fault) == FORGE_RT_OK);
            REQUIRE(result == -42 && guest.read<uint64_t>(output) == guard - 1);
            guest.errors(seed);

            uint32_t value = 17;
            constexpr char terminated[] = "4294967295";
            guest.prepare(guard - sizeof(terminated), {terminated, sizeof(terminated)});
            REQUIRE(forge_rt_msvcrt_strtoul(guest.instance, guest.thread,
                                            guard - sizeof(terminated), output, 10, &value,
                                            &fault) == FORGE_RT_OK);
            REQUIRE(value == UINT32_MAX && guest.read<uint64_t>(output) == guard - 1);
            guest.errors(seed);

            // A required prefix lookahead or digit following overflow cannot be skipped.
            for (const std::string_view text : {" ", "-", "0x", "4294967296"}) {
                const auto address = guard - text.size();
                guest.prepare(address, text);
                guest.write(output, &sentinel, sizeof(sentinel));
                value = 17;
                fault = {};
                REQUIRE(forge_rt_msvcrt_strtoul(guest.instance, guest.thread, address, output, 0,
                                                &value, &fault) == FORGE_RT_GUEST_FAULT);
                REQUIRE(value == 17 && guest.read<uint64_t>(output) == sentinel);
                REQUIRE(fault.address == guard && fault.access == FORGE_RT_READ &&
                        fault.reason == FORGE_RT_FAULT_UNMAPPED);
                guest.errors(seed);
            }
        }

        void endPointers(const Guest &guest) {
            int32_t result = 17;
            forge_rt_memory_fault fault{31, 32, 33};
            guest.prepare(input, "123456789!_");
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, input, input + 1, 10,
                                           &result, &fault) == FORGE_RT_OK);
            REQUIRE(result == 123456789 && guest.read<uint64_t>(input + 1) == input + 9);
            REQUIRE(guest.read<uint8_t>(input) == '1' && guest.read<uint8_t>(input + 9) == '!');
            guest.errors(seed);

            // The existing errno cell can itself supply digits. A successful call
            // must neither clear it before parsing nor overwrite it afterwards.
            constexpr char cellText[] = "17!";
            guest.write(guest.cell, cellText, sizeof(cellText));
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, guest.cell, output, 10,
                                           &result, &fault) == FORGE_RT_OK);
            REQUIRE(result == 17 && guest.read<uint64_t>(output) == guest.cell + 2);
            guest.errors(0x00213731); // "17!\0" in the little-endian cell.

            guest.prepare(input, "4294967296x");
            uint32_t value = 17;
            REQUIRE(forge_rt_msvcrt_strtoul(guest.instance, guest.thread, input, 0, 10, &value,
                                            &fault) == FORGE_RT_OK);
            REQUIRE(value == UINT32_MAX && fault.address == 31 && fault.access == 32 &&
                    fault.reason == 33);
            guest.errors(34);

            // A four-byte writable prefix is insufficient. Even a pending EINVAL or
            // ERANGE must not leak out before the other four bytes have been checked.
            guest.write(split, &seed, sizeof(seed));
            const auto before = guest.read<uint64_t>(split);

            for (const int32_t radix : {1, 10, 2}) {
                guest.prepare(input, "4294967296x");
                value = 17;
                fault = {};
                REQUIRE(forge_rt_msvcrt_strtoul(guest.instance, guest.thread, input, split, radix,
                                                &value, &fault) == FORGE_RT_GUEST_FAULT);
                REQUIRE(fault.address == split + 4 && fault.access == FORGE_RT_WRITE &&
                        fault.reason == FORGE_RT_FAULT_PERMISSION);
                REQUIRE(value == 17 && guest.read<uint64_t>(split) == before);
                guest.errors(seed);
            }

            // An attempted eight-byte store starting on errno must also fail atomically.
            result = -123;
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, input, guest.cell, 10,
                                           &result, &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == guest.cell + 4 && fault.access == FORGE_RT_WRITE &&
                    fault.reason == FORGE_RT_FAULT_UNMAPPED && result == -123);
            guest.errors(seed);
        }

        void radices(const Guest &guest) {
            int32_t value = 0;
            forge_rt_memory_fault fault{31, 32, 33};
            constexpr char digits[] = "0123456789abcdefghijklmnopqrstuvwxyz!";

            for (int32_t radix = 2; radix <= 36; ++radix) {
                // One, the largest allowed digit, then the first excluded byte.
                const char text[]{'1', digits[radix - 1], digits[radix]};
                guest.prepare(input, {text, sizeof(text)});
                REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, input, output, radix,
                                               &value, &fault) == FORGE_RT_OK);
                REQUIRE(value == 2 * radix - 1 && guest.read<uint64_t>(output) == input + 2);
                guest.errors(seed);
            }

            // Invalid bases consume no input, even with no readable source byte.
            for (const auto radix : {INT32_MIN, -1, 1, 37, INT32_MAX}) {
                guest.prepare(input, "1");
                REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, guard, output, radix,
                                               &value, &fault) == FORGE_RT_OK);
                REQUIRE(!value && guest.read<uint64_t>(output) == guard);
                guest.errors(22);
            }

            guest.prepare(input, "0");
            guest.write(output, &sentinel, sizeof(sentinel));

            for (const auto address : {uint64_t{0}, FORGE_RT_ENTRY_RSP}) {
                REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, address, output, 0,
                                               &value, &fault) == FORGE_RT_GUEST_FAULT);
                REQUIRE(fault.address == address && fault.access == FORGE_RT_READ);
                REQUIRE(fault.reason == (address ? FORGE_RT_FAULT_STACK : FORGE_RT_FAULT_UNMAPPED));
                REQUIRE(!value && guest.read<uint64_t>(output) == sentinel);
                guest.errors(seed);
            }
        }

        void scanBudget(const Guest &guest) {
            constexpr auto limit = forge::win64::crtIntegerString.size;
            uint64_t digits = 0;
            REQUIRE(forge_rt_msvcrt_malloc(guest.instance, guest.thread, limit + 1, &digits) ==
                        FORGE_RT_OK &&
                    digits);
            std::string text(limit, '9');
            text.back() = '!';
            guest.prepare(digits, text);
            REQUIRE(atoiValue(guest, digits) == INT32_MAX);
            guest.errors(34);

            guest.write(guest.cell, &seed, sizeof(seed));
            int32_t value = 17;
            forge_rt_memory_fault fault{31, 32, 33};
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, digits, output, 10, &value,
                                           &fault) == FORGE_RT_OK);
            REQUIRE(value == INT32_MAX && guest.read<uint64_t>(output) == digits + limit - 1);
            guest.errors(34);

            guest.prepare(digits + limit - 1, "9!");
            guest.write(output, &sentinel, sizeof(sentinel));
            value = 17;
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, digits, &value, &fault) ==
                    FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(value == 17 && guest.read<uint64_t>(output) == sentinel);
            REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
            guest.errors(seed);

            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, digits, output, 10, &value,
                                           &fault) == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(value == 17 && guest.read<uint64_t>(output) == sentinel);
            REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
            guest.errors(seed);
            REQUIRE(forge_rt_msvcrt_free(guest.instance, guest.thread, digits) == FORGE_RT_OK);
        }

        void topOfAddressSpace(forge_rt_execution *execution) {
            const Guest guest(*execution);
            constexpr uint64_t destination = FORGE_RT_STACK_BASE + 64;
            guest.prepare(UINT64_MAX - 1, "7!");
            REQUIRE(atoiValue(guest, UINT64_MAX - 1) == 7);
            guest.errors(seed);

            int32_t value = 17;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, UINT64_MAX - 1,
                                           destination, 0, &value, &fault) == FORGE_RT_OK);
            REQUIRE(value == 7 && guest.read<uint64_t>(destination) == UINT64_MAX);
            guest.errors(seed);

            guest.prepare(UINT64_MAX - 3, "1234");
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, UINT64_MAX - 3, &value,
                                         &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(value == 7 && fault.address == UINT64_MAX - 3 &&
                    fault.access == FORGE_RT_READ && fault.reason == FORGE_RT_FAULT_OVERFLOW);
            guest.errors(seed);
            fault = {};

            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, UINT64_MAX - 3,
                                           destination, 0, &value, &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == UINT64_MAX - 3 && fault.access == FORGE_RT_READ &&
                    fault.reason == FORGE_RT_FAULT_OVERFLOW);
            REQUIRE(value == 7 && guest.read<uint64_t>(destination) == UINT64_MAX);
            guest.errors(seed);

            const auto before = guest.read<uint32_t>(UINT64_MAX - 3);
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, destination,
                                           UINT64_MAX - 3, 37, &value,
                                           &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == UINT64_MAX - 3 && fault.access == FORGE_RT_WRITE &&
                    fault.reason == FORGE_RT_FAULT_OVERFLOW);
            REQUIRE(value == 7 && guest.read<uint32_t>(UINT64_MAX - 3) == before);
            guest.errors(seed);

            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, destination, 0, 37, &value,
                                           &fault) == FORGE_RT_OK &&
                    !value);
            guest.errors(22);
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
        }

        void inspect(forge_rt_execution *execution) {
            const Guest guest(*execution);
            const auto a = guest.read<uint64_t>(image + 0x293c8);
            const auto b = guest.read<uint64_t>(image + 0x294c0);
            const auto c = guest.read<uint64_t>(image + 0x294c8);
            REQUIRE(a && b && c && a != b && b != c && c != a);
            const auto search = guest.read<uint64_t>(image + 0x29490);
            REQUIRE(search && search != a && search != b && search != c);
            sizeOptions(guest);
            borrowedMatch(guest);
            margins(guest);
            atoiReturns(guest);
            atoiStack(guest, *execution);
            readBoundaries(guest);
            endPointers(guest);
            radices(guest);
            scanBudget(guest);
            checkAtoiAlias();
            guest.errors(seed);

            // Suspend this occurrence while another uses the same host thread,
            // starts with clean errno, and sets EINVAL in its own cell.
            const forge_rt_backing storage{4, nullptr, nullptr, 0};
            const forge_rt_region_template row{UINT64_MAX - 3, 4, 0, 0,
                                               FORGE_RT_READ | FORGE_RT_WRITE};
            constexpr forge_rt_import services[]{{"msvcrt.dll", "strtol"}, {"msvcrt.dll", "atoi"}};
            const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                             UINT64_MAX - 3,
                                             4,
                                             0,
                                             0,
                                             &storage,
                                             1,
                                             &row,
                                             1,
                                             services,
                                             std::size(services),
                                             topOfAddressSpace};
            const auto other = create();
            REQUIRE(forge_rt_process_register(other.get(), &artifact) == FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(other.get(), nullptr, &result) == FORGE_RT_OK &&
                    result.kind == FORGE_RT_RETURNED && result.value == 42);
            guest.errors(seed);

            int32_t value = 17;
            forge_rt_memory_fault fault{31, 32, 33};
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, 0, input, output, 0, &value, &fault) ==
                    FORGE_RT_INVALID_THREAD);
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, input, output, 0, nullptr,
                                           &fault) == FORGE_RT_INVALID_ARGUMENT);
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, input, &value, nullptr) ==
                    FORGE_RT_INVALID_ARGUMENT);
            guest.prepare(input, "2147483648!");
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
            REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, input, &value, &fault) ==
                    FORGE_RT_INVALID_STATE);
            REQUIRE(forge_rt_msvcrt_strtol(guest.instance, guest.thread, input, output, 1, &value,
                                           &fault) == FORGE_RT_INVALID_STATE);
            REQUIRE(value == 17 && guest.read<uint64_t>(output) == sentinel);
            REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
            guest.errors(seed);
        }

        void checkSignatures() {
            using namespace forge::win64;
            static_assert(crtAtoi.name == "atoi" &&
                          crtAtoi.nativeSymbol == "forge_rt_msvcrt_atoi" &&
                          crtAtoi.result == Value::I32 && crtAtoi.arguments.size() == 1 &&
                          crtAtoi.returningEffects == ReturningEffects::ReadOnlyInputsExceptErrno);
            static_assert(crtStrtol.name == "strtol" &&
                          crtStrtol.nativeSymbol == "forge_rt_msvcrt_strtol" &&
                          crtStrtol.result == Value::I32);
            static_assert(crtStrtoul.name == "strtoul" &&
                          crtStrtoul.nativeSymbol == "forge_rt_msvcrt_strtoul" &&
                          crtStrtoul.result == Value::U32);

            for (const auto &service : {crtAtoi, crtStrtol, crtStrtoul}) {
                REQUIRE(service.dll == "msvcrt.dll" &&
                        service.requirement == Requirement::Process &&
                        service.control == Control::Returns &&
                        service.lastError == LastError::Preserve);
                REQUIRE(service.arguments[0].access == Access::Input &&
                        service.arguments[0].extent == Extent::CString &&
                        !service.arguments[0].optional);
            }

            for (const auto &service : {crtStrtol, crtStrtoul}) {
                REQUIRE(service.returningEffects == ReturningEffects::Unknown);
                REQUIRE(service.arguments.size() == 3 && service.arguments[2].type == Value::I32);
                const auto end = service.arguments[1];
                REQUIRE(end.access == Access::Output && end.extent == Extent::Fixed &&
                        end.size == 8 && end.optional);
            }
        }

        void checkImports() {
            checkSignatures();

            // Synthetic managed artifact using the retained Debug IAT RVAs. Registration of
            // an observed slot requires a catalogue match even without a generated entry.
            constexpr forge_rt_import imports[]{{"msvcrt.dll", "atoi"},
                                                {"msvcrt.dll", "strtol"},
                                                {"msvcrt.dll", "strtoul"},
                                                {"msvcrt.dll", "_errno"},
                                                {"msvcrt.dll", "strchr"}};
            forge_rt_function_import functions[]{{0x293c8, imports[0]},
                                                 {0x29490, imports[4]},
                                                 {0x294c0, imports[1]},
                                                 {0x294c8, imports[2]}};
            const forge_rt_backing storage{4096 + 40, nullptr, nullptr, 0};
            const forge_rt_region_template rows[]{
                {input, 4096, 0, 0, FORGE_RT_READ | FORGE_RT_WRITE},
                {split, 4, 0, 4096, FORGE_RT_READ | FORGE_RT_WRITE},
                {split + 4, 4, 0, 4100, FORGE_RT_READ},
                {image + 0x293c8, 8, 0, 4104, FORGE_RT_READ},
                {image + 0x29490, 8, 0, 4128, FORGE_RT_READ},
                {image + 0x294c0, 16, 0, 4112, FORGE_RT_READ}};
            const forge_rt_function_import_artifact descriptor{
                {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, image, 0x30000, 0, 0, &storage, 1,
                   rows, std::size(rows), imports, std::size(imports), inspect},
                  "integers.exe"},
                 nullptr,
                 0},
                functions,
                std::size(functions)};
            const auto &artifact = descriptor.crt.named.artifact;
            const auto process = create();
            functions[0].target.name = "atoI";
            REQUIRE(forge_rt_process_register(process.get(), &artifact) ==
                    FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
            functions[0].target = {"ucrtbase.dll", "atoi"};
            REQUIRE(forge_rt_process_register(process.get(), &artifact) ==
                    FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
            functions[0].target = imports[0];

            for (const forge_rt_import wrong : {forge_rt_import{"msvcrt.dll", "strchR"},
                                                forge_rt_import{"ucrtbase.dll", "strchr"}}) {
                functions[1].target = wrong;
                REQUIRE(forge_rt_process_register(process.get(), &artifact) ==
                        FORGE_RT_INVALID_ARGUMENT);
                expectState(process.get(), FORGE_RT_PROCESS_CREATED);
            }

            functions[1].target = imports[4];
            REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                    result.kind == FORGE_RT_RETURNED && result.value == 42);
        }
    } // namespace integers

    void inspectHeap(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        uint64_t block = 0, zero = 0, errnoAddress = 0;
        REQUIRE(forge_rt_msvcrt_calloc(instance, thread, 2, 4, &block) == FORGE_RT_OK && block &&
                block % 16 == 0);
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 0, &zero) == FORGE_RT_OK && zero &&
                zero != block && zero % 16 == 0);
        REQUIRE(forge_rt_msvcrt_errno(instance, thread, &errnoAddress) == FORGE_RT_OK);
        uint32_t error = UINT32_MAX;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, 4, &error, 4, &fault) ==
                    FORGE_RT_OK &&
                error == 0);
        uint64_t bytes = UINT64_MAX;
        REQUIRE(forge_rt_read_guest(instance, thread, token, block, 8, &bytes, 8, &fault) ==
                    FORGE_RT_OK &&
                bytes == 0);
        auto *native = forge_rt_resolve_process_scalar(execution, block, 8, FORGE_RT_WRITE);
        REQUIRE(native != nullptr);
        std::memcpy(native, &zero, 8);
        REQUIRE(forge_rt_read_guest(instance, thread, token, block, 8, &bytes, 8, &fault) ==
                    FORGE_RT_OK &&
                bytes == zero);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, block + 1) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, block) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, block) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_read_guest(instance, thread, token, block, 1, &bytes, 1, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.reason == FORGE_RT_FAULT_UNMAPPED);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, 0) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(instance, thread, 4) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_calloc(instance, thread, UINT64_MAX, 2, &block) == FORGE_RT_OK &&
                block == 0);
        REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, 4, &error, 4, &fault) ==
                    FORGE_RT_OK &&
                error == 12);
        REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK && error == 4);
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, UINT64_MAX, &block) == FORGE_RT_OK &&
                block == 0);
        // Leave the zero-size allocation to process destruction.
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void checkHeap() {
        const auto descriptor = artifactWith(inspectHeap);
        const auto first = create(), second = create();

        for (const auto *owner : {&first, &second}) {
            REQUIRE(forge_rt_process_register(owner->get(), &descriptor) == FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(owner->get(), nullptr, &result) == FORGE_RT_OK &&
                    result.kind == FORGE_RT_RETURNED && result.value == 42);
        }
    }

    void checkHeapBudgetRefund() {
        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            auto *instance = execution->instance;
            const auto thread = execution->thread;
            const auto allocate = [&](uint64_t size) {
                uint64_t address = UINT64_MAX;
                REQUIRE(forge_rt_msvcrt_malloc(instance, thread, size, &address) == FORGE_RT_OK);
                return address;
            };
            constexpr auto budget = uint64_t{64} * 1024 * 1024;
            constexpr uint64_t charge = 256;
            constexpr uint64_t anchorSize = 1;
            constexpr uint64_t remainingPayload = budget - (anchorSize + charge) - charge;
            const auto anchor = allocate(anchorSize);
            const auto probe = allocate(17);
            REQUIRE(anchor && probe && anchor != probe);

            // The live anchor keeps both boundary requests below the per-allocation maximum.
            REQUIRE(forge_rt_msvcrt_free(instance, thread, probe) == FORGE_RT_OK);
            REQUIRE(allocate(remainingPayload + 1) == 0);
            uint64_t errnoAddress = 0;
            forge_rt_invocation_token token = 0;
            forge_rt_memory_fault fault{};
            int32_t error = 0;
            REQUIRE(forge_rt_msvcrt_errno(instance, thread, &errnoAddress) == FORGE_RT_OK);
            REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
            REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, sizeof(error),
                                        &error, sizeof(error), &fault) == FORGE_RT_OK &&
                    error == 12);

            const auto block = allocate(remainingPayload);
            REQUIRE(block != 0);
            REQUIRE(forge_rt_msvcrt_free(instance, thread, block) == FORGE_RT_OK);
            REQUIRE(forge_rt_msvcrt_free(instance, thread, anchor) == FORGE_RT_OK);
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 0, {}, 0};
        });
        const auto process = create();
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED);
    }

    constexpr forge_rt_import getEnvironment{"KeRnEl32.dll", "GetEnvironmentVariableW"};
    constexpr uint64_t envBase = 0x20000, envEnd = envBase + 65536;

    struct EnvironmentProbe {
        forge_rt_instance *instance;
        forge_rt_thread_token thread;
        forge_rt_invocation_token token = 0;
        forge_rt_memory_fault fault{};
        static constexpr uint32_t seed = 0xbaad1234;

        explicit EnvironmentProbe(forge_rt_execution *view)
            : instance(view->instance), thread(view->thread) {
            REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        }

        void put(uint64_t address, const auto &data) {
            REQUIRE(forge_rt_write_guest(instance, thread, token, address, sizeof(data), &data,
                                         sizeof(data), &fault) == FORGE_RT_OK);
        }

        void expect(uint64_t address, const auto &data) {
            std::array<uint8_t, sizeof(data)> bytes{};
            REQUIRE(forge_rt_read_guest(instance, thread, token, address, bytes.size(),
                                        bytes.data(), bytes.size(), &fault) == FORGE_RT_OK);
            REQUIRE(std::memcmp(bytes.data(), &data, sizeof(data)) == 0);
        }

        void query(uint64_t name, uint64_t output, uint32_t capacity, uint32_t expected,
                   uint32_t error = seed, forge_rt_status status = FORGE_RT_OK) {
            uint32_t result = UINT32_MAX, observed = 0;
            fault = {11, 12, 13};
            REQUIRE(forge_rt_set_last_error(instance, thread, seed) == FORGE_RT_OK);
            REQUIRE(forge_rt_get_environment_variable_w(instance, thread, name, output, capacity,
                                                        &result, &fault) == status);
            REQUIRE(forge_rt_get_last_error(instance, thread, &observed) == FORGE_RT_OK);
            REQUIRE(result == expected && observed == error);
            if (status != FORGE_RT_GUEST_FAULT) {
                REQUIRE(fault.address == 11 && fault.access == 12 && fault.reason == 13);
            }
        }

        void fails(uint64_t name, uint64_t output, uint64_t address, uint32_t access,
                   uint32_t reason) {
            query(name, output, 4, UINT32_MAX, seed, FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == address && fault.access == access && fault.reason == reason);
        }
    };

    void checkEnvironmentBounds(EnvironmentProbe &probe) {
        // A unit straddles the boundary between two writable image rows and pages.
        constexpr auto edge = envBase + 4096;
        probe.put(edge - 1, u"forge_a2");
        probe.query(edge - 1, envEnd - 8, UINT32_MAX, 3);
        probe.expect(envEnd - 8, u"A=B");
        probe.put(envEnd - 18, u"forge_a2");
        probe.query(envEnd - 18, edge - 1, 4, 3);
        probe.expect(edge - 1, u"A=B");

        probe.put(envBase, u"FORGE_A2");
        probe.fails(envBase, 0, 0, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED);
        probe.fails(envBase, envEnd + 8, envEnd + 8, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION);
        probe.fails(envBase, UINT64_MAX - 2, UINT64_MAX - 2, FORGE_RT_WRITE,
                    FORGE_RT_FAULT_OVERFLOW);
        probe.fails(0, envBase, 0, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED);
        probe.fails(UINT64_MAX, envBase, UINT64_MAX, FORGE_RT_READ, FORGE_RT_FAULT_OVERFLOW);

        constexpr uint64_t guard = 0x4343434343434343;
        probe.put(envEnd - 8, guard);
        probe.fails(envBase, envEnd - 7, envEnd, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED);
        probe.expect(envEnd - 8, guard);
        probe.fails(envEnd - 1, envBase, envEnd, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED);
        probe.put(envEnd - 2, u'X');
        probe.fails(envEnd - 2, envBase, envEnd, FORGE_RT_READ, FORGE_RT_FAULT_UNMAPPED);
        probe.expect(envBase, u"FORGE_A2");

        probe.query(envBase, envBase, 4, 3);
        probe.expect(envBase, u"A=B");
        for (const auto invalid : {u'\0', u'=', u'\u0100', u'\xd800'}) {
            probe.put(envBase, invalid);
            probe.query(envBase, envEnd, 4, UINT32_MAX, probe.seed,
                        FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME);
        }

        std::u16string limit(32767, u'X');
        const auto size = limit.size() * sizeof(char16_t);
        REQUIRE(forge_rt_write_guest(probe.instance, probe.thread, probe.token, envBase, size,
                                     limit.data(), size, &probe.fault) == FORGE_RT_OK);
        probe.query(envBase, 0, 0, UINT32_MAX, probe.seed, FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME);
        probe.put(envBase + size - 2, u'\0');
        probe.query(envBase, 0, 0, 0, 203);
    }

    void inspectEnvironment(forge_rt_execution *execution) {
        EnvironmentProbe probe(execution);
        uint32_t length = 17;
        REQUIRE(forge_rt_get_environment_variable_w(probe.instance, 0, 0, 0, 0, &length,
                                                    &probe.fault) == FORGE_RT_INVALID_THREAD);
        REQUIRE(forge_rt_get_environment_variable_w(probe.instance, probe.thread, 0, 0, 0, nullptr,
                                                    &probe.fault) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_get_environment_variable_w(probe.instance, probe.thread, 0, 0, 0, &length,
                                                    nullptr) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(length == 17);

        constexpr auto output = envBase + 64;
        probe.put(envBase, u"forge_a2");
        if (execution->rcx == 1) {
            probe.query(envBase, output, 8, 5);
            probe.expect(output, u"OtHer");
        } else if (execution->rcx == 2) {
            probe.query(envBase, output, 8, 0, 203);
        } else {
            probe.query(envBase, 0, 0, 4);
            probe.query(envBase, envEnd, 3, 4);
            for (const auto capacity : {3u, 4u, 8u}) {
                probe.put(output - 2, u"#########");
                probe.query(envBase, output, capacity, capacity == 3 ? 4 : 3);
                if (capacity == 3) {
                    probe.expect(output - 2, u"#########");
                } else {
                    probe.expect(output - 2, u"#A=B\0####");
                }
            }

            probe.put(envBase, u"EMPTY");
            probe.query(envBase, 0, 0, 1);
            probe.query(envBase, output, 1, 0);
            probe.expect(output - 2, u"#\0=B\0####");
            probe.put(envBase, u"FORGE_A");
            probe.query(envBase, output, 8, 0, 203);
            probe.expect(output - 2, u"#\0=B\0####");
            checkEnvironmentBounds(probe);
        }

        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
        probe.query(0, 0, 0, UINT32_MAX, probe.seed, FORGE_RT_INVALID_STATE);
    }

    void checkEnvironment() {
        const forge_rt_backing storage{65544, nullptr, nullptr, 0};
        constexpr auto writable = FORGE_RT_READ | FORGE_RT_WRITE;
        const forge_rt_region_template rows[]{{envBase, 4096, 0, 0, writable},
                                              {envBase + 4096, 61440, 0, 4096, writable},
                                              {envEnd + 8, 8, 0, 65536, FORGE_RT_READ}};
        forge_rt_function_import slot{0, getEnvironment};
        const forge_rt_function_import_artifact descriptor{
            {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, envBase, 65552, 1, 1, &storage, 1, rows,
               std::size(rows), &getEnvironment, 1, inspectEnvironment},
              "env.exe"},
             nullptr,
             0},
            &slot,
            1};
        const auto &artifact = descriptor.crt.named.artifact;
        const auto first = create(), second = create(), empty = create();
        {
            char text[] = "FORGE_A2=old";
            const char *entries[]{text, "EMPTY=", "forge_a2=ignored"};
            const forge_rt_process_startup startup{nullptr, 1, nullptr, std::size(entries),
                                                   entries};
            // A writable IAT slot fails after staging the snapshot. Retry with new bytes.
            REQUIRE(forge_rt_process_register_with_startup(first.get(), &artifact, &startup) ==
                    FORGE_RT_INVALID_ARGUMENT);
            expectState(first.get(), FORGE_RT_PROCESS_CREATED);
            slot.slotRva = 65544;
            std::memcpy(text + 9, "A=B", sizeof("A=B"));
            REQUIRE(forge_rt_process_register_with_startup(first.get(), &artifact, &startup) ==
                    FORGE_RT_OK);
            entries[0] = "forge_A2=OtHer";
            REQUIRE(forge_rt_process_register_with_startup(second.get(), &artifact, &startup) ==
                    FORGE_RT_OK);
            std::memset(text, 0, sizeof(text));
            entries[0] = nullptr;
        }
        REQUIRE(forge_rt_process_register(empty.get(), &artifact) == FORGE_RT_OK);

        uint64_t index = 0;
        for (auto *process : {first.get(), second.get(), empty.get()}) {
            const forge_rt_entry_inputs inputs{index++, 0};
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process, &inputs, &result) == FORGE_RT_OK);
            REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);
        }
    }

    constexpr uint64_t argvSlot = base + 32, argumentOutputs = FORGE_RT_ENTRY_RSP - 64;

    void checkArgumentCopyAndRefresh(forge_rt_execution *execution, const auto &pointer,
                                     const auto &string) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        forge_rt_memory_fault fault{};
        int32_t result = 17;
        constexpr auto out = argumentOutputs;
        const auto cell = pointer(argvSlot);
        const auto argv = pointer(cell);

        // The application owns a copy of argv[2], including its NUL. Read the CRT
        // argument again through the IAT after mutating that separate allocation.
        constexpr auto length = sizeof("two words");
        uint64_t copy = 0, copied = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, length, &copy) == FORGE_RT_OK && copy);
        const auto original = pointer(argv + 16);
        REQUIRE(copy != original && original == pointer(pointer(out + 8) + 16));
        REQUIRE(forge_rt_msvcrt_memcpy(instance, thread, copy, original, length, &copied, &fault) ==
                    FORGE_RT_OK &&
                copied == copy);
        string(copy, "two words");
        const char changed = '!';
        REQUIRE(forge_rt_write_guest(instance, thread, token, copy, 1, &changed, 1, &fault) ==
                FORGE_RT_OK);
        string(copy, "!wo words");
        const auto crtView = pointer(pointer(argvSlot));
        REQUIRE(crtView == argv && pointer(crtView + 16) == original);
        string(pointer(crtView + 16), "two words");

        // Overwrite the exported pointer with an application address. Failure leaves it
        // alone. Success replaces it without following or freeing the supplied value.
        REQUIRE(forge_rt_write_guest(instance, thread, token, cell, 8, &copy, 8, &fault) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, argvSlot, 0, 0, &result,
                                            &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(result == 17 && fault.address == argvSlot && pointer(cell) == copy &&
                pointer(out + 8) == argv);

        // The next call reads the changed environment pointer and reconstructs
        // independent argument strings from the initial command.
        const uint64_t changedEnv = pointer(out + 16) + 8;
        REQUIRE(forge_rt_write_guest(instance, thread, token, pointer(base + 8), 8, &changedEnv, 8,
                                     &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_write_guest(instance, thread, token, pointer(argv + 16), 1, &changed, 1,
                                     &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, out + 16, 0, 0, &result,
                                            &fault) == FORGE_RT_OK &&
                result == 0);
        REQUIRE(pointer(out + 16) == changedEnv);
        const uint64_t otherArgs = pointer(pointer(argvSlot));
        REQUIRE(pointer(argvSlot) == cell && otherArgs == pointer(out + 8) &&
                !pointer(otherArgs + 40));
        string(copy, "!wo words");
        REQUIRE(forge_rt_msvcrt_free(instance, thread, copy) == FORGE_RT_OK);
        REQUIRE(otherArgs != argv && pointer(otherArgs + 16) != pointer(argv + 16));
        string(pointer(otherArgs + 16), "two words");
        string(pointer(argv + 16), "!wo words");
    }

    constexpr uint64_t isolatedArguments = 1, combinedEnvironment = 2;

    void checkEnvironmentMutation(forge_rt_execution *execution, uint64_t entry) {
        EnvironmentProbe probe(execution);
        probe.expect(entry, "FORGE=a b");
        probe.put(entry + 6, '!');
        probe.expect(entry, "FORGE=! b");

        constexpr auto name = argumentOutputs + 32, buffer = argumentOutputs + 48;
        probe.put(name, u"forge");
        probe.put(buffer, u"#####");
        probe.query(name, buffer, 4, 3);
        probe.expect(buffer, u"a b\0#");
    }

    // Match the qrencode S07 and S02 command lines, including the program identity.
    constexpr char qrProgram[] = R"(Z:\input\qrencode.exe)";
    constexpr const char *qrArguments[][5]{{"-t", "ASCII", "-m", "-1", "Forge"},
                                           {"-t", "ASCII", "-m", "0", "1234567890"}};

    void inspectMargin(forge_rt_execution *execution) {
        const integers::Guest guest(*execution);
        const auto pointer = [&](uint64_t address) { return guest.read<uint64_t>(address); };
        const auto cell = pointer(argvSlot);
        REQUIRE(cell && !pointer(cell));
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_write_guest(guest.instance, guest.thread, guest.token, argvSlot, 8, &cell,
                                     8, &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == argvSlot && fault.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(pointer(base) && pointer(base + 8) && pointer(base + 16));

        constexpr auto out = argumentOutputs;
        int32_t result = 17;
        REQUIRE(forge_rt_msvcrt_getmainargs(guest.instance, guest.thread, out, out + 8, out + 16, 0,
                                            0, &result, &fault) == FORGE_RT_OK);
        REQUIRE(result == 0 && guest.read<int32_t>(out) == 6);
        const auto argv = pointer(pointer(argvSlot));
        REQUIRE(pointer(argvSlot) == cell && argv && argv == pointer(out + 8));
        REQUIRE(!pointer(argv + 6 * sizeof(uint64_t)));

        REQUIRE(execution->rcx < std::size(qrArguments));
        const auto &args = qrArguments[execution->rcx];
        const auto checkString = [&](uint64_t address, std::string_view text) {
            for (char byte : text) {
                REQUIRE(guest.read<char>(address) == byte);
                ++address;
            }

            REQUIRE(guest.read<char>(address) == '\0');
        };
        checkString(pointer(argv), qrProgram);
        for (size_t i = 0; i < std::size(args); ++i) {
            checkString(pointer(argv + (i + 1) * sizeof(uint64_t)), args[i]);
        }

        // Pass optarg itself. The branch must use the signed Windows int result.
        const auto optarg = pointer(argv + 4 * sizeof(uint64_t));
        int32_t margin = 17;
        REQUIRE(forge_rt_msvcrt_atoi(guest.instance, guest.thread, optarg, &margin, &fault) ==
                FORGE_RT_OK);
        REQUIRE(margin == (execution->rcx == 0 ? -1 : 0));
        guest.errors(0);
        const bool rejected = margin < 0;

        const auto env = pointer(out + 16);
        REQUIRE(env && !pointer(env + 8));
        checkEnvironmentMutation(execution, pointer(env));
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, rejected, {}, 0};
    }

    void checkManagedMargins() {
        constexpr forge_rt_import services[]{
            {"msvcrt.dll", "__getmainargs"}, {"msvcrt.dll", "atoi"}, getEnvironment};
        constexpr forge_rt_function_import functions[]{
            {0, services[0]}, {8, services[1]}, {16, services[2]}};
        constexpr forge_rt_data_import data{32, FORGE_RT_CRT_ARGV};
        const forge_rt_backing storage{40, nullptr, nullptr, 0};
        const forge_rt_region_template slots{base, 40, 0, 0, FORGE_RT_READ};
        const forge_rt_function_import_artifact descriptor{
            {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, base, 64, 48, 48, &storage, 1, &slots, 1,
               services, std::size(services), inspectMargin},
              "qrencode.exe"},
             &data,
             1},
            functions,
            std::size(functions)};
        const auto &artifact = descriptor.crt.named.artifact;

        for (size_t index = 0; index < std::size(qrArguments); ++index) {
            const auto process = create();
            const auto &args = qrArguments[index];
            const char *env[]{"missing-separator"};
            const forge_rt_process_startup startup{qrProgram, std::size(args), args, 1, env};
            REQUIRE(forge_rt_process_register_with_startup(process.get(), &artifact, &startup) ==
                    FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);

            env[0] = "FORGE=a b";
            REQUIRE(forge_rt_process_register_with_startup(process.get(), &artifact, &startup) ==
                    FORGE_RT_OK);
            const forge_rt_entry_inputs inputs{index, 0};
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process.get(), &inputs, &result) == FORGE_RT_OK);
            REQUIRE(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK);
            REQUIRE(result.value == (index == 0));
        }
    }

    void inspectCrtArguments(forge_rt_execution *execution) {
        const auto thread = execution->thread;
        auto *instance = execution->instance;
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        forge_rt_memory_fault fault{};
        const auto read = [&](uint64_t address, auto &value) {
            REQUIRE(forge_rt_read_guest(instance, thread, token, address, sizeof(value), &value,
                                        sizeof(value), &fault) == FORGE_RT_OK);
        };
        const auto pointer = [&](uint64_t address) {
            uint64_t value = 0;
            read(address, value);
            return value;
        };
        const auto string = [&](uint64_t address, std::string expected) {
            expected.push_back('\0');
            std::string bytes(expected.size(), '?');
            REQUIRE(forge_rt_read_guest(instance, thread, token, address, bytes.size(),
                                        bytes.data(), bytes.size(), &fault) == FORGE_RT_OK &&
                    bytes == expected);
        };

        constexpr auto out = argumentOutputs;
        const auto cell = pointer(argvSlot);
        REQUIRE(cell && cell != argvSlot && cell % 8 == 0 && pointer(cell) == 0);
        REQUIRE(forge_rt_write_guest(instance, thread, token, argvSlot, 8, &cell, 8, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.address == argvSlot && fault.reason == FORGE_RT_FAULT_PERMISSION);

        int32_t result = 17;
        const int32_t newMode = 1;
        REQUIRE(forge_rt_write_guest(instance, thread, token, out + 32, 4, &newMode, 4, &fault) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, out + 16, 0, out + 32,
                                            &result, &fault) == FORGE_RT_UNSUPPORTED_CRT_NEW_MODE);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, out + 16, 1, 0, &result,
                                            &fault) == FORGE_RT_UNSUPPORTED_CRT_WILDCARDS);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, 1, 0, 0, &result,
                                            &fault) == FORGE_RT_GUEST_FAULT);
        REQUIRE(result == 17 && fault.address == 1 && pointer(cell) == 0);
        uint32_t count = 0;
        REQUIRE(forge_rt_read_guest(instance, thread, token, out, 4, &count, 4, &fault) ==
                FORGE_RT_GUEST_FAULT);
        REQUIRE(forge_rt_msvcrt_getmainargs(instance, thread, out, out + 8, out + 16, 0, 0, &result,
                                            &fault) == FORGE_RT_OK &&
                result == 0);
        read(out, count);
        const uint64_t argv = pointer(pointer(argvSlot));
        REQUIRE(pointer(argvSlot) == cell && argv && argv != cell && argv == pointer(out + 8));

        if (execution->rcx == isolatedArguments) {
            REQUIRE(count == 2 && pointer(argv + 16) == 0);
            string(pointer(argv + 8), "other");
            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 43, {}, 0};
            return;
        }

        REQUIRE(count == 5);
        string(pointer(argv), R"(C:\Real Guest.exe)");
        string(pointer(argv + 8), "");
        string(pointer(argv + 16), "two words");
        string(pointer(argv + 24), "a\"b");
        string(pointer(argv + 32), "sp ace\\");
        REQUIRE(pointer(argv + 40) == 0);
        const uint64_t env = pointer(out + 16);
        string(pointer(env), "FORGE=a b");
        REQUIRE(pointer(env + 8) == 0);
        const auto cmd = pointer(pointer(base));
        string(cmd, parameterCases[0]);
        const auto initialEnv = pointer(pointer(base + 8));
        REQUIRE(initialEnv == env);

        checkArgumentCopyAndRefresh(execution, pointer, string);

        uint64_t completed = 42;
        if (execution->rcx == combinedEnvironment) {
            checkEnvironmentMutation(execution, pointer(env));
            completed = 44;
        } else {
            REQUIRE(execution->rcx == 0);
        }

        uint32_t mode = 0;
        read(pointer(base + 16), mode);
        REQUIRE(mode == 0x4000);
        read(pointer(base + 24), mode);
        REQUIRE(mode == 0);
        REQUIRE(forge_rt_write_guest(instance, thread, token, base, 4, &mode, 4, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.reason == FORGE_RT_FAULT_PERMISSION);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, completed, {}, 0};
    }

    void checkCrtArguments() {
        const forge_rt_backing storage{44, nullptr, nullptr, 0};
        forge_rt_region_template rows[]{{base, 16, 0, 0, FORGE_RT_READ},
                                        {base + 16, 24, 0, 16, FORGE_RT_READ},
                                        {base + 40, 1, 0, 39, FORGE_RT_READ},
                                        {base + 48, 4, 0, 40, FORGE_RT_READ | FORGE_RT_WRITE}};
        const forge_rt_import getMainArgs{"msvcrt.dll", "__getmainargs"};
        const forge_rt_data_import imports[]{{0, FORGE_RT_CRT_ACMDLN},
                                             {8, FORGE_RT_CRT_INITENV},
                                             {16, FORGE_RT_CRT_FMODE},
                                             {24, FORGE_RT_CRT_COMMODE},
                                             {32, FORGE_RT_CRT_ARGV}};
        forge_rt_crt_artifact descriptor{
            {{FORGE_RT_CRT_ARTIFACT_VERSION, base, 64, 56, 56, &storage, 1, rows, std::size(rows),
              &getMainArgs, 1, inspectCrtArguments},
             "Real Guest.exe"},
            imports,
            std::size(imports)};
        const auto process = create();
        const char *args[]{"", "two words", "a\"b", "sp ace\\"};
        const char *env[]{"FORGE=a b"};
        const forge_rt_process_startup startup{nullptr, std::size(args), args, std::size(env), env};
        const auto reject = [&] {
            REQUIRE(forge_rt_process_register_with_startup(process.get(),
                                                           &descriptor.named.artifact,
                                                           &startup) == FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
        };
        forge_rt_data_import invalid[]{{0, FORGE_RT_CRT_ACMDLN}, {4, FORGE_RT_CRT_COMMODE}};
        descriptor.dataImports = invalid;
        descriptor.dataImportCount = 2;
        reject();
        invalid[1].kind = FORGE_RT_CRT_ARGV;
        reject();

        forge_rt_data_import malformed{36, FORGE_RT_CRT_ARGV};
        descriptor.dataImports = &malformed;
        descriptor.dataImportCount = 1;
        reject(); // The slot straddles two rows.
        malformed = {60, FORGE_RT_CRT_ARGV};
        reject(); // The slot exceeds the image.
        malformed = {32, UINT32_MAX};
        reject();
        descriptor.dataImports = imports;
        descriptor.dataImportCount = std::size(imports);
        rows[1].offset = 0;
        reject();
        rows[1].offset = 12;
        reject();
        rows[1].offset = 16;
        rows[1].permissions |= FORGE_RT_WRITE;
        reject();
        rows[1].permissions = FORGE_RT_READ;
        rows[2].permissions |= FORGE_RT_WRITE;
        reject();
        rows[2].permissions = FORGE_RT_READ;
        REQUIRE(forge_rt_process_register_with_startup(process.get(), &descriptor.named.artifact,
                                                       &startup) == FORGE_RT_OK);

        // Both occurrences are live before either entry runs. Guest VAs may coincide.
        const auto second = create();
        const char *other[]{"other"};
        const forge_rt_process_startup separate{nullptr, 1, other, 0, nullptr};
        REQUIRE(forge_rt_process_register_with_startup(second.get(), &descriptor.named.artifact,
                                                       &separate) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 42);
        const forge_rt_entry_inputs inputs{isolatedArguments, 0};
        REQUIRE(forge_rt_process_run(second.get(), &inputs, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 43);

        const forge_rt_import services[]{getMainArgs, getEnvironment};
        auto combined = descriptor;
        combined.named.artifact.imports = services;
        combined.named.artifact.importCount = std::size(services);
        const auto third = create();
        const forge_rt_entry_inputs combinedInputs{combinedEnvironment, 0};
        REQUIRE(forge_rt_process_register_with_startup(third.get(), &combined.named.artifact,
                                                       &startup) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_run(third.get(), &combinedInputs, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 44);
    }

    void inspectFunctionImports(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token = 0;
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);

        std::array<uint64_t, 4> pointers{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_read_guest(instance, thread, token, base, sizeof(pointers),
                                    pointers.data(), sizeof(pointers), &fault) == FORGE_RT_OK);
        REQUIRE(pointers[0] && pointers[0] == pointers[1]);
        REQUIRE(pointers[2] && pointers[2] != pointers[0]);
        REQUIRE(pointers[3] && pointers[3] != pointers[0] && pointers[3] != pointers[2]);
        uint64_t alias = 0;
        REQUIRE(forge_rt_read_guest(instance, thread, token, base + sizeof(pointers), sizeof(alias),
                                    &alias, sizeof(alias), &fault) == FORGE_RT_OK &&
                alias == pointers[1]);

        uint64_t allocation = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 4096, &allocation) == FORGE_RT_OK &&
                allocation);
        uint8_t byte = 0;
        for (const auto address : {pointers[0], pointers[2]}) {
            REQUIRE(address < allocation || address - allocation >= 4096);
            REQUIRE(forge_rt_read_guest(instance, thread, token, address, 1, &byte, 1, &fault) ==
                    FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.reason == FORGE_RT_FAULT_UNMAPPED && fault.address == address);
        }
        REQUIRE(forge_rt_msvcrt_free(instance, thread, allocation) == FORGE_RT_OK);

        REQUIRE(forge_rt_write_guest(instance, thread, token, base, 1, &byte, 1, &fault) ==
                FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(forge_rt_read_guest(instance, thread, token, pointers[3], 1, &byte, 1, &fault) ==
                FORGE_RT_OK);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void checkFunctionImports() {
        const forge_rt_backing storage{32, nullptr, nullptr, 0};
        forge_rt_region_template rows[]{{base, 32, 0, 0, FORGE_RT_READ},
                                        {base + 32, 8, 0, 8, FORGE_RT_READ}};
        forge_rt_function_import functions[]{{0, {"kernel32.dll", "GetLastError"}},
                                             {8, {"KERNEL32.DLL", "GetLastError"}},
                                             {16, {"KERNEL32.dll", "GetCommandLineA"}}};
        const forge_rt_data_import data{24, FORGE_RT_CRT_FMODE};
        const forge_rt_function_import_artifact descriptor{
            {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, base, 64, 40, 40, &storage, 1, rows,
               std::size(rows), nullptr, 0, inspectFunctionImports},
              "functions.exe"},
             &data,
             1},
            functions,
            std::size(functions)};
        // Observing a function address consumes neither arguments nor environment.
        const char *arguments[] = {"café"};
        const forge_rt_process_startup startup{nullptr, 1, arguments, 1, nullptr};
        auto process = create();
        const auto registerArtifact = [&] {
            return forge_rt_process_register_with_startup(process.get(),
                                                          &descriptor.crt.named.artifact, &startup);
        };
        const auto reject = [&] {
            REQUIRE(registerArtifact() == FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
        };

        functions[2].target.name = "getcommandlinea";
        reject();
        functions[2].target.name = "GetCommandLineA";
        functions[2].slotRva = 24;
        reject();
        functions[2].slotRva = 32;
        reject();
        functions[2].slotRva = 16;
        rows[1].permissions |= FORGE_RT_WRITE;
        reject();
        rows[1].permissions = FORGE_RT_READ;

        for (unsigned i = 0; i < 3; ++i) {
            if (i == 2) {
                functions[2].target = getEnvironment;
            }

            REQUIRE(registerArtifact() == FORGE_RT_OK);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                    result.kind == FORGE_RT_RETURNED && result.value == 42);
            process = create();
        }

        forge_rt_pe_artifact pe{descriptor, 3};
        auto &artifact = pe.functions.crt.named.artifact;
        artifact.version = FORGE_RT_PE_ARTIFACT_VERSION;
        pe.functions.functionImports = nullptr;
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_INVALID_ARGUMENT);
        pe.functions.functionImports = functions;
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                result.kind == FORGE_RT_RETURNED && result.value == 42);
        process.reset();
    }

    void dataOnlyEntry(forge_rt_execution *execution) {
        int32_t result = 17;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_msvcrt_getmainargs(execution->instance, execution->thread, 0, 0, 0, 0, 0,
                                            &result, &fault) == FORGE_RT_INVALID_STATE);
        REQUIRE(result == 17);
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void inspectArgvOnly(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        uint64_t cell = 0, value = UINT64_MAX;
        REQUIRE(forge_rt_read_guest(instance, thread, token, base, 8, &cell, 8, &fault) ==
                    FORGE_RT_OK &&
                cell);
        REQUIRE(forge_rt_read_guest(instance, thread, token, cell, 8, &value, 8, &fault) ==
                    FORGE_RT_OK &&
                value == 0);
        REQUIRE(forge_rt_write_guest(instance, thread, token, cell, 8, &base, 8, &fault) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(instance, thread, token, cell, 8, &value, 8, &fault) ==
                    FORGE_RT_OK &&
                value == base);
        dataOnlyEntry(execution);
    }

    void checkCrtInputConsumers() {
        const forge_rt_backing storage{8, nullptr, nullptr, 0};
        const forge_rt_region_template slot{base, 8, 0, 0, FORGE_RT_READ};
        forge_rt_data_import binding{0, FORGE_RT_CRT_FMODE};
        forge_rt_crt_artifact descriptor{{{FORGE_RT_CRT_ARTIFACT_VERSION, base, 16, 8, 8, &storage,
                                           1, &slot, 1, nullptr, 0, dataOnlyEntry},
                                          "input.exe"},
                                         &binding,
                                         1};
        const char *unicodeArg[]{"café"};
        const char *unicodeEnv[]{"LANG_VALUE=café"};
        forge_rt_process_startup startup{nullptr, 1, unicodeArg, 1, unicodeEnv};
        const auto check = [&](forge_rt_status expected) {
            const auto process = create();
            REQUIRE(forge_rt_process_register_with_startup(
                        process.get(), &descriptor.named.artifact, &startup) == expected);
            expectState(process.get(), expected == FORGE_RT_OK ? FORGE_RT_PROCESS_READY
                                                               : FORGE_RT_PROCESS_CREATED);

            if (expected == FORGE_RT_OK && !descriptor.named.artifact.importCount) {
                forge_rt_process_result result{};
                REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK &&
                        result.kind == FORGE_RT_RETURNED && result.value == 42);
            }
        };

        check(FORGE_RT_OK);
        binding.kind = FORGE_RT_CRT_COMMODE;
        check(FORGE_RT_OK);
        binding.kind = FORGE_RT_CRT_ARGV;
        descriptor.named.artifact.entry = inspectArgvOnly;
        check(FORGE_RT_OK);
        descriptor.named.artifact.entry = dataOnlyEntry;
        binding.kind = FORGE_RT_CRT_ACMDLN;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.argumentCount = 0;
        check(FORGE_RT_OK);
        binding.kind = FORGE_RT_CRT_INITENV;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.argumentCount = 1;
        startup.environmentCount = 0;
        check(FORGE_RT_OK);
        descriptor.dataImportCount = 0;
        startup.environmentCount = 1;
        check(FORGE_RT_OK);

        const forge_rt_import getCommand{"Kernel32.DLL", "GetCommandLineA"};
        descriptor.named.artifact.imports = &getCommand;
        descriptor.named.artifact.importCount = 1;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.argumentCount = 0;
        check(FORGE_RT_OK);

        descriptor.named.artifact.imports = &getEnvironment;
        check(FORGE_RT_INVALID_ARGUMENT);
        const char *invalid[]{nullptr};
        startup.environment = invalid;
        check(FORGE_RT_INVALID_ARGUMENT);
        invalid[0] = "=empty-key";
        check(FORGE_RT_INVALID_ARGUMENT);
        invalid[0] = "no-separator";
        check(FORGE_RT_INVALID_ARGUMENT);
        invalid[0] = "KEY=";
        startup.environmentCount = 131073;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.environmentCount = 1;
        check(FORGE_RT_OK);
        startup.environment = unicodeEnv;

        const forge_rt_import getMainArgs{"MSVCRT.DLL", "__getmainargs"};
        descriptor.named.artifact.imports = &getMainArgs;
        startup.argumentCount = 1;
        startup.environmentCount = 0;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.argumentCount = 0;
        startup.environmentCount = 1;
        check(FORGE_RT_INVALID_ARGUMENT);
        startup.environmentCount = 0;
        check(FORGE_RT_OK);
    }

    void checkRegistration() {
        const auto artifact = artifactWith(runIsolated);
        const auto process = create();
        expectState(process.get(), FORGE_RT_PROCESS_CREATED);
        rejectRun(process.get(), FORGE_RT_INVALID_STATE);
        auto invalid = artifact;
        invalid.version = UINT32_MAX;
        REQUIRE(forge_rt_process_register(process.get(), &invalid) == FORGE_RT_ABI_MISMATCH);
        invalid = artifact;
        invalid.base = FORGE_RT_STACK_BASE;
        invalid.regions = nullptr;
        invalid.regionCount = 0;
        REQUIRE(forge_rt_process_register(process.get(), &invalid) == FORGE_RT_MAPPING_CONFLICT);
        invalid = artifact;
        auto broken = std::to_array(regions);
        broken.back().permissions = FORGE_RT_READ | FORGE_RT_WRITE;
        invalid.regions = broken.data();
        REQUIRE(forge_rt_process_register(process.get(), &invalid) == FORGE_RT_INVALID_ARGUMENT);

        // MEM.G10: executable rows must view the immutable template that was translated. A
        // per-process copy is writable storage, and no row may combine write with execute.
        broken = std::to_array(regions);
        broken[1].permissions = FORGE_RT_READ | FORGE_RT_EXECUTE; // Mutable backing 0.
        REQUIRE(forge_rt_process_register(process.get(), &invalid) == FORGE_RT_INVALID_ARGUMENT);
        broken = std::to_array(regions);
        broken.front().permissions = FORGE_RT_READ | FORGE_RT_WRITE | FORGE_RT_EXECUTE;
        REQUIRE(forge_rt_process_register(process.get(), &invalid) == FORGE_RT_INVALID_ARGUMENT);
        expectState(process.get(), FORGE_RT_PROCESS_CREATED);
        rejectRun(process.get(), FORGE_RT_INVALID_STATE);

        // Executable rows over the immutable template remain valid.
        broken = std::to_array(regions);
        broken.back().permissions = FORGE_RT_READ | FORGE_RT_EXECUTE;
        const auto executable = create();
        REQUIRE(forge_rt_process_register(executable.get(), &invalid) == FORGE_RT_OK);

        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        const auto other = artifact;
        REQUIRE(forge_rt_process_register(process.get(), &other) == FORGE_RT_MAPPING_CONFLICT);
        expectState(process.get(), FORGE_RT_PROCESS_READY);
        REQUIRE(forge_rt_process_close(process.get()) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_close(process.get()) == FORGE_RT_OK);
        expectState(process.get(), FORGE_RT_PROCESS_CLOSED);
        rejectRun(process.get(), FORGE_RT_INVALID_STATE);
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_INVALID_STATE);
    }

    void checkCloseCreated() {
        const auto process = create();
        REQUIRE(forge_rt_process_close(process.get()) == FORGE_RT_OK);
        expectState(process.get(), FORGE_RT_PROCESS_CLOSED);
        REQUIRE(forge_rt_process_close(process.get()) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_allow_host_output_signals(process.get()) ==
                FORGE_RT_INVALID_STATE);
        rejectRun(process.get(), FORGE_RT_INVALID_STATE);
    }

    // Versions 1-8 all reach the same bindRegions and address-space admission. Extended
    // metadata supplies valid prerequisites, so only executable backing differs on refusal.
    void checkExecutableBackingVersions() {
        constexpr uint64_t imageBase = 0x150000000;
        const std::array<uint8_t, 8> code{0xc3};
        const forge_rt_fragment contents{0, code.size(), code.data()};
        const forge_rt_section_protection sections[]{
            {0x1000, 0x1000, FORGE_RT_READ | FORGE_RT_EXECUTE},
            {0x2000, 0x1000, FORGE_RT_READ | FORGE_RT_WRITE | FORGE_RT_LOADER_MAY_WRITE},
        };
        const forge_rt_loader_pages pages{0x2000, 0x2000};
        const forge_rt_region_template rows[]{
            {imageBase + 0x1000, 8, 0, 0, FORGE_RT_READ | FORGE_RT_EXECUTE},
            {imageBase + 0x2000, 8, 1, 0, FORGE_RT_READ | FORGE_RT_WRITE},
        };

        for (uint32_t version = FORGE_RT_ARTIFACT_VERSION;
             version <= FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION; ++version) {
            forge_rt_backing templates[]{{8, nullptr, &contents, 1}, {8, nullptr, nullptr, 0}};
            forge_rt_loader_pages_artifact extended{};
            auto &protection = extended.header.protection;
            auto &named = protection.pe.functions.crt.named;
            auto &artifact = named.artifact;
            artifact = {version,
                        imageBase,
                        0x3000,
                        0x1000,
                        0x1000,
                        templates,
                        2,
                        rows,
                        2,
                        nullptr,
                        0,
                        [](forge_rt_execution *execution) {
                            execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
                        }};
            named.executableName = "executable-backing.exe";
            protection.pe.subsystem = 3;
            protection.sections = sections;
            protection.sectionCount = std::size(sections);
            extended.header.sizeOfHeaders = 0x200;
            extended.pages = &pages;
            extended.pageRunCount = 1;
            const auto process = create();

            REQUIRE(forge_rt_process_register(process.get(), &artifact) ==
                    FORGE_RT_INVALID_ARGUMENT);
            expectState(process.get(), FORGE_RT_PROCESS_CREATED);
            rejectRun(process.get(), FORGE_RT_INVALID_STATE);
            REQUIRE(code[0] == 0xc3);

            // The same process and descriptor retry after correcting the unborrowed backing.
            templates[0] = {8, code.data(), nullptr, 0};
            REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
            expectState(process.get(), FORGE_RT_PROCESS_READY);
            forge_rt_process_result result{};
            REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
            REQUIRE(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK &&
                    result.value == 42 && code[0] == 0xc3);
        }
    }

    void checkInvalidExitCode() {
        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            execution->result = {FORGE_RT_EXIT_PROCESS, FORGE_RT_OK, UINT64_C(0x100000000), {}, 0};
        });
        const auto process = create();
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RUNTIME_FAILURE &&
                result.status == FORGE_RT_INTERNAL_ERROR);
        expectState(process.get(), FORGE_RT_PROCESS_FAULTED);
    }

    void checkScalarBoundaries() {
        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            constexpr auto address = FORGE_RT_ENTRY_RSP - 1;
            execution->stackMarks[address - FORGE_RT_STACK_BASE] = 1; // Opaque saved-register byte.
            auto &result = execution->result;

            forge_rt_report_scalar_boundary(execution, address, 2, FORGE_RT_READ, 1);
            REQUIRE(result.kind == FORGE_RT_EXECUTION_FAULT && result.memory.address == address);
            forge_rt_report_scalar_boundary(execution, address, 2, FORGE_RT_SCALAR_READ_SAVED, 1);
            REQUIRE(result.kind == FORGE_RT_EXECUTION_FAULT &&
                    result.memory.address == FORGE_RT_ENTRY_RSP &&
                    result.memory.access == FORGE_RT_READ &&
                    result.memory.reason == FORGE_RT_FAULT_STACK);

            forge_rt_invocation_token invocation = 0;
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_current_invocation(execution->instance, execution->thread,
                                                &invocation) == FORGE_RT_OK);
            REQUIRE(forge_rt_validate_guest(execution->instance, execution->thread, invocation,
                                            address, 2, FORGE_RT_READ,
                                            &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == address && fault.reason == FORGE_RT_FAULT_STACK);

            forge_rt_report_scalar_boundary(execution, base + 8, 2, FORGE_RT_READ, 0);
            REQUIRE(result.kind == FORGE_RT_UNSUPPORTED);

            // A stale thread must remain a runtime failure even on a failed guest guard.
            auto stale = *execution;
            stale.thread = 0;
            forge_rt_report_scalar_boundary(&stale, address, 2, FORGE_RT_READ, 1);
            REQUIRE(stale.result.kind == FORGE_RT_RUNTIME_FAILURE &&
                    stale.result.status == FORGE_RT_INVALID_THREAD);
        });
        const auto process = create();
        REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_UNSUPPORTED);
        expectState(process.get(), FORGE_RT_PROCESS_FAULTED);
    }

    void checkTerminationRegistry() {
        static constexpr auto dispatch =
            +[](forge_rt_execution *execution, uint64_t site, uint64_t target) noexcept {
                REQUIRE(target == base + 14 && site == execution->rcx);
                ++execution->rdx;
            };

        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            const auto instance = execution->instance;
            const auto thread = execution->thread;
            uint64_t errnoAddress = 0;
            forge_rt_invocation_token token = 0;
            forge_rt_memory_fault detail{};
            REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
            REQUIRE(forge_rt_msvcrt_errno(instance, thread, &errnoAddress) == FORGE_RT_OK);
            int32_t error = 37;
            REQUIRE(forge_rt_write_guest(instance, thread, token, errnoAddress, sizeof(error),
                                         &error, sizeof(error), &detail) == FORGE_RT_OK);
            REQUIRE(forge_rt_set_last_error(instance, thread, 91) == FORGE_RT_OK);
            REQUIRE(forge_rt_msvcrt_cexit(instance, thread, dispatch) == FORGE_RT_OK);

            uint64_t out = 99;
            REQUIRE(forge_rt_msvcrt_onexit(instance, thread, 0, &out, execution->rcx) ==
                        FORGE_RT_OK &&
                    !out);
            uint32_t lastError = 0;
            REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                    lastError == 91);
            REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, sizeof(error),
                                        &error, sizeof(error), &detail) == FORGE_RT_OK &&
                    error == 37);

            if (execution->rcx == 1) {
                REQUIRE(forge_rt_msvcrt_onexit(instance, thread, base + 14, &out, 1) ==
                            FORGE_RT_OK &&
                        out == base + 14);
                REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                        lastError == 91);
                REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, sizeof(error),
                                            &error, sizeof(error), &detail) == FORGE_RT_OK &&
                        error == 37);
                execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 1, {}, 0};
                return;
            }

            // Exercise the guest-visible failure, then verify every successful registration.
            unsigned accepted = 0;
            do {
                REQUIRE(forge_rt_msvcrt_onexit(instance, thread, base + 14, &out, execution->rcx) ==
                        FORGE_RT_OK);
                if (out) {
                    REQUIRE(out == base + 14 && ++accepted <= 4096);
                }
            } while (out);
            REQUIRE(accepted == 4096);
            REQUIRE(forge_rt_get_last_error(instance, thread, &lastError) == FORGE_RT_OK &&
                    lastError == 8);
            REQUIRE(forge_rt_read_guest(instance, thread, token, errnoAddress, sizeof(error),
                                        &error, sizeof(error), &detail) == FORGE_RT_OK &&
                    error == 12);
            REQUIRE(forge_rt_msvcrt_cexit(instance, thread, dispatch) == FORGE_RT_OK);
            REQUIRE(execution->rdx == accepted && !execution->result.kind);
            REQUIRE(forge_rt_msvcrt_onexit(instance, thread, base + 14, &out, execution->rcx) ==
                        FORGE_RT_OK &&
                    out == base + 14);
            REQUIRE(forge_rt_msvcrt_exit(instance, thread, -2, dispatch) == FORGE_RT_OK);
            REQUIRE(execution->rdx == accepted + 1);
            REQUIRE(forge_rt_msvcrt_onexit(instance, thread, base + 14, &out, 1) ==
                    FORGE_RT_INVALID_STATE);
        });

        const auto first = create(), second = create();
        for (auto *process : {first.get(), second.get()}) {
            REQUIRE(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
        }

        forge_rt_process_result result{};
        const forge_rt_entry_inputs one{1, 0}, two{2, 0};
        REQUIRE(forge_rt_process_run(first.get(), &one, &result) == FORGE_RT_OK &&
                result.value == 1);
        REQUIRE(forge_rt_process_run(second.get(), &two, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_EXIT_PROCESS && result.value == UINT32_C(0xfffffffe));
        REQUIRE(forge_rt_process_close(first.get()) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_close(second.get()) == FORGE_RT_OK);
    }

    void checkFaultCleanup() {
        const auto artifact = artifactWith([](forge_rt_execution *execution) {
            if (execution->rcx) {
                execution->result.kind = FORGE_RT_UNSUPPORTED;
            }
        });

        for (uint64_t i = 0; i < 32; ++i) {
            const auto process = create();
            REQUIRE(forge_rt_process_register(process.get(), &artifact) == FORGE_RT_OK);
            forge_rt_process_result result{};
            const forge_rt_entry_inputs inputs{i % 2, 0};
            REQUIRE(forge_rt_process_run(process.get(), &inputs, &result) == FORGE_RT_OK);

            if (i % 2 == 0) {
                REQUIRE(result.kind == FORGE_RT_RUNTIME_FAILURE &&
                        result.status == FORGE_RT_INTERNAL_ERROR);
            } else {
                REQUIRE(result.kind == FORGE_RT_UNSUPPORTED);
            }

            expectState(process.get(), FORGE_RT_PROCESS_FAULTED);
            rejectRun(process.get(), FORGE_RT_INVALID_STATE);
            REQUIRE(forge_rt_process_close(process.get()) == FORGE_RT_OK);
        }
    }
} // namespace

void testRuntimeProcess() {
    checkCloseCreated();
    checkRegistration();
    checkExecutableBackingVersions();
    checkParameters();
    checkComparison();
    integers::checkImports();
    checkHeap();
    checkHeapBudgetRefund();
    checkEnvironment();
    checkCrtArguments();
    checkManagedMargins();
    checkFunctionImports();
    checkCrtInputConsumers();
    checkIsolation();
    checkUnmanagedExceptionFilter();
    checkInitializerTable();
    checkTerminationRegistry();
    checkExitProcess();
    checkInvalidExitCode();
    checkScalarBoundaries();
    checkFaultCleanup();
}
