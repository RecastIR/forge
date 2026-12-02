#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "forge/msvcrt_process.h"
#include "forge/process.h"

#include <barrier>
#include <cstdio>
#include <cstdlib>
#include <thread>

namespace {
    constexpr uint32_t seed = 0xa5f73173, invalidParameter = 87;
    constexpr uint64_t firstValue = 0xfedcba9876543210, secondValue = 0x12345678abcdef05;
    constexpr uint64_t tableAddress = 0x400000;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_dynamic_tls.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    struct Probe {
        forge_rt_instance *instance;
        forge_rt_thread_token thread;

        uint32_t lastError() const {
            uint32_t actual{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &actual) == FORGE_RT_OK);
            return actual;
        }

        void seedError() const {
            REQUIRE(forge_rt_set_last_error(instance, thread, seed) == FORGE_RT_OK);
        }

        uint32_t allocate(uint32_t error = seed) const {
            seedError();
            uint32_t index{};
            REQUIRE(forge_rt_tls_alloc(instance, thread, &index) == FORGE_RT_OK);
            REQUIRE(lastError() == error);
            return index;
        }

        void release(uint32_t index, bool success = true) const {
            seedError();
            int32_t result = -1;
            REQUIRE(forge_rt_tls_free(instance, thread, index, &result) == FORGE_RT_OK);
            REQUIRE(result == success && lastError() == (success ? seed : invalidParameter));
        }

        void set(uint32_t index, uint64_t value, bool success = true) const {
            seedError();
            int32_t result = -1;
            REQUIRE(forge_rt_tls_set_value(instance, thread, index, value, &result) == FORGE_RT_OK);
            REQUIRE(result == success && lastError() == (success ? seed : invalidParameter));
        }

        uint64_t get(uint32_t index, bool success = true) const {
            seedError();
            uint64_t value = UINT64_MAX;
            REQUIRE(forge_rt_tls_get_value(instance, thread, index, &value) == FORGE_RT_OK);
            REQUIRE(lastError() == (success ? 0 : invalidParameter));
            return value;
        }

        void reject(forge_rt_thread_token candidate, forge_rt_status status) const {
            uint32_t index = 113;
            uint64_t value = 114;
            int32_t result = 115;
            REQUIRE(forge_rt_tls_alloc(instance, candidate, &index) == status && index == 113);
            REQUIRE(forge_rt_tls_get_value(instance, candidate, 0, &value) == status &&
                    value == 114);
            REQUIRE(forge_rt_tls_set_value(instance, candidate, 0, 0, &result) == status &&
                    result == 115);
            REQUIRE(forge_rt_tls_free(instance, candidate, 0, &result) == status && result == 115);
        }
    };

    void checkCallbacks(const Probe &probe) {
        const auto outer = [](forge_rt_execution *execution, uint64_t target) noexcept {
            const Probe callback{execution->instance, execution->thread};
            REQUIRE(target == 1 && callback.get(0) == firstValue && callback.get(1) == secondValue);
            callback.set(0, secondValue);
            callback.set(1, 0);

            const auto inner = [](forge_rt_execution *view, uint64_t nestedTarget) noexcept {
                const Probe nested{view->instance, view->thread};
                REQUIRE(nestedTarget == 2 && nested.get(0) == secondValue && nested.get(1) == 0);
                nested.set(0, firstValue);
            };
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_msvcrt_initterm(callback.instance, callback.thread, tableAddress + 8,
                                             tableAddress + 16, &fault, inner) == FORGE_RT_OK);
            REQUIRE(callback.get(0) == firstValue && callback.get(1) == 0);
        };
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_msvcrt_initterm(probe.instance, probe.thread, tableAddress,
                                         tableAddress + 8, &fault, outer) == FORGE_RT_OK);
        REQUIRE(probe.get(0) == firstValue && probe.get(1) == 0);
    }

    void checkHeap(const Probe &probe, uint32_t index) {
        uint64_t heap{};
        REQUIRE(forge_rt_msvcrt_malloc(probe.instance, probe.thread, 8, &heap) == FORGE_RT_OK &&
                heap != 0);
        forge_rt_invocation_token invocation{};
        REQUIRE(forge_rt_current_invocation(probe.instance, probe.thread, &invocation) ==
                FORGE_RT_OK);
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_write_guest(probe.instance, probe.thread, invocation, heap, 8, &firstValue,
                                     8, &fault) == FORGE_RT_OK);

        probe.set(index, heap);
        const auto retrieved = probe.get(index);
        REQUIRE(retrieved == heap);
        probe.release(index);
        uint64_t data{};
        REQUIRE(forge_rt_read_guest(probe.instance, probe.thread, invocation, retrieved, 8, &data,
                                    8, &fault) == FORGE_RT_OK &&
                data == firstValue);
        REQUIRE(forge_rt_msvcrt_free(probe.instance, probe.thread, heap) == FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(probe.instance, probe.thread, invocation, retrieved, 8, &data,
                                    8, &fault) == FORGE_RT_GUEST_FAULT);
    }

    void checkBounds(const Probe &probe) {
        REQUIRE(probe.get(64) == 0 && probe.get(1087) == 0);
        probe.set(64, firstValue);
        probe.set(1087, secondValue);
        REQUIRE(probe.get(64) == firstValue && probe.get(1087) == secondValue);
        probe.release(64, false);
        REQUIRE(probe.get(64) == firstValue);

        for (const uint32_t index : {1088U, UINT32_MAX}) {
            REQUIRE(probe.get(index, false) == 0);
            probe.set(index, secondValue, false);
            probe.release(index, false);
        }

        for (uint32_t index = 1; index < 1088; ++index) {
            REQUIRE(probe.allocate() == index);
            REQUIRE(probe.get(index) == 0);
        }

        probe.set(63, firstValue);
        probe.set(64, secondValue);
        probe.set(1087, firstValue);
        REQUIRE(probe.allocate(8) == UINT32_MAX);
        probe.release(64);
        REQUIRE(probe.get(64) == 0);
        probe.set(64, secondValue);
        REQUIRE(probe.allocate() == 64 && probe.get(64) == 0);
        REQUIRE(probe.allocate(8) == UINT32_MAX);
        REQUIRE(probe.get(63) == firstValue && probe.get(1087) == firstValue);
    }

    void exercise(forge_rt_execution *execution) {
        const Probe probe{execution->instance, execution->thread};
        REQUIRE(probe.get(0) == 0 && probe.allocate() == 0 && probe.allocate() == 1);
        REQUIRE(probe.get(1) == 0);
        probe.set(0, firstValue);
        probe.set(1, secondValue);
        REQUIRE(probe.get(0) == firstValue && probe.get(1) == secondValue);
        checkCallbacks(probe);
        probe.release(1);
        REQUIRE(probe.get(1) == 0);
        probe.set(1, secondValue);
        REQUIRE(probe.get(1) == secondValue);
        probe.release(1, false);
        REQUIRE(probe.allocate() == 1 && probe.get(1) == 0);
        checkHeap(probe, 1);
        checkBounds(probe);

        probe.seedError();
        probe.reject(0, FORGE_RT_INVALID_THREAD);
        std::thread other([&] { probe.reject(probe.thread, FORGE_RT_INVALID_INVOCATION); });
        other.join();
        REQUIRE(probe.lastError() == seed && probe.get(0) == firstValue);
        // Leave one index available so an improperly admitted allocation would be visible.
        probe.release(64);
        probe.seedError();
        REQUIRE(forge_rt_exit_process(probe.instance, probe.thread, 42) == FORGE_RT_OK);
        probe.reject(probe.thread, FORGE_RT_INVALID_STATE);
        const auto &tls = probe.instance->windows->tls;
        REQUIRE(tls.allocated[0] && !tls.allocated[64] && tls.primary.read(0) == firstValue);
        REQUIRE(probe.lastError() == seed);
    }

    void interleave(forge_rt_execution *execution) {
        static std::barrier simultaneous(2);
        const Probe probe{execution->instance, execution->thread};
        const auto value = execution->rcx ? firstValue : secondValue;
        REQUIRE(probe.get(0) == 0 && probe.allocate() == 0);
        probe.set(0, value);
        probe.set(64, value);
        simultaneous.arrive_and_wait();
        REQUIRE(probe.get(0) == value && probe.get(64) == value);
        simultaneous.arrive_and_wait();
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void run(void (*entry)(forge_rt_execution *), uint64_t role = 0) {
        constexpr uint64_t table[]{1, 2};
        const forge_rt_backing backing{sizeof(table), table, nullptr, 0};
        const forge_rt_region_template region{tableAddress, sizeof(table), 0, 0, FORGE_RT_READ};
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         tableAddress,
                                         32,
                                         16,
                                         16,
                                         &backing,
                                         1,
                                         &region,
                                         1,
                                         nullptr,
                                         0,
                                         entry};
        forge_rt_process *process{};
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{role, 0};
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, &inputs, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == (entry == exercise ? FORGE_RT_EXIT_PROCESS : FORGE_RT_RETURNED));
        REQUIRE(result.status == FORGE_RT_OK && result.value == 42);
        REQUIRE(forge_rt_process_close(process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }
} // namespace

void testRuntimeDynamicTls() {
    std::thread other([] { run(interleave, 1); });
    run(interleave);
    other.join();
    run(exercise);
}
