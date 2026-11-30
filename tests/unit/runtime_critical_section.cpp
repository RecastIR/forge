#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "forge/msvcrt_process.h"
#include "forge/process.h"
#include "forge/service_signature.h"

#include <algorithm>
#include <array>
#include <barrier>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <thread>

namespace {
    using forge::runtime::CriticalSection;
    using Bytes = std::array<uint8_t, forge::win64::criticalSectionSize>;
    constexpr uint64_t base = 0x140000000, data = base + 0x1000, size = 0x30000;
    constexpr uint64_t readOnly = data + size + 8;
    constexpr forge_rt_backing backings[]{
        {size, nullptr, nullptr, 0}, {40, "0123456789012345678901234567890123456789", nullptr, 0}};
    constexpr forge_rt_region_template regions[]{{data, size, 0, 0, FORGE_RT_READ | FORGE_RT_WRITE},
                                                 {readOnly, 40, 1, 0, FORGE_RT_READ}};
    constexpr forge_rt_import services[]{{"kernel32.dll", "InitializeCriticalSection"},
                                         {"kernel32.dll", "EnterCriticalSection"},
                                         {"kernel32.dll", "LeaveCriticalSection"},
                                         {"kernel32.dll", "DeleteCriticalSection"}};

    void require(bool ok, const char *expr, int line) {
        if (!ok) {
            std::fprintf(stderr, "runtime_critical_section.cpp:%d: %s\n", line, expr);
            std::abort();
        }
    }

#define CHECK(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    using Adapter = decltype(&forge_rt_enter_critical_section);
    constexpr Adapter init = forge_rt_initialize_critical_section,
                      enter = forge_rt_enter_critical_section,
                      leave = forge_rt_leave_critical_section,
                      retire = forge_rt_delete_critical_section;

    struct Probe {
        forge_rt_execution &e;
        forge_rt_memory_fault fault{};

        forge_rt_status call(Adapter service, uint64_t address) {
            return service(e.instance, e.thread, address, &fault);
        }

        void state(uint64_t address, CriticalSection expected) {
            const auto &section = e.instance->windows->criticalSections.at(address);
            CHECK(section.owner == expected.owner && section.depth == expected.depth);
        }

        void lifecycle(uint64_t address) {
            auto &registry = e.instance->windows->criticalSections;
            CHECK(call(enter, address) == FORGE_RT_CRITICAL_SECTION_UNINITIALIZED);
            CHECK(call(init, address) == FORGE_RT_OK);
            state(address, {0, 0});
            CHECK(call(init, address) == FORGE_RT_CRITICAL_SECTION_ALREADY_INITIALIZED);
            CHECK(call(leave, address) == FORGE_RT_CRITICAL_SECTION_UNOWNED);
            CHECK(call(enter, address) == FORGE_RT_OK);
            state(address, {e.thread, 1});
            CHECK(call(enter, address) == FORGE_RT_OK);
            state(address, {e.thread, 2});
            CHECK(call(retire, address) == FORGE_RT_CRITICAL_SECTION_OWNED);
            state(address, {e.thread, 2});
            CHECK(call(leave, address) == FORGE_RT_OK);
            state(address, {e.thread, 1});
            CHECK(call(leave, address) == FORGE_RT_OK);
            state(address, {0, 0});
            CHECK(call(retire, address) == FORGE_RT_OK);
            CHECK(!registry.contains(address));
        }

        void memoryFailure(Adapter service, uint64_t address, forge_rt_memory_fault expected) {
            CHECK(call(service, address) == FORGE_RT_GUEST_FAULT);
            CHECK(fault.address == expected.address && fault.reason == expected.reason &&
                  fault.access == expected.access);
        }
    };

    void stackStorage(Probe &p) {
        constexpr size_t offset = 256;
        constexpr uint64_t address = FORGE_RT_STACK_BASE + offset;
        auto *marks = p.e.stackMarks + offset;
        auto *bytes = p.e.stackBytes + offset;
        std::fill_n(bytes - 1, Bytes{}.size() + 2, 0xa5);
        CHECK(std::all_of(marks, marks + Bytes{}.size(), [](auto mark) { return !mark; }));
        CHECK(p.call(init, address) == FORGE_RT_OK);
        CHECK(std::all_of(bytes, bytes + Bytes{}.size(), [](auto byte) { return byte == 0; }));
        CHECK(std::all_of(marks, marks + Bytes{}.size(),
                          [](auto mark) { return mark == FORGE_RT_MARK_CONCRETE; }));
        CHECK(bytes[-1] == 0xa5 && bytes[Bytes{}.size()] == 0xa5);

        // A later operation requires readable, writable bytes through the last byte.
        CHECK(p.call(enter, address) == FORGE_RT_OK);
        marks[39] = FORGE_RT_MARK_UNINITIALIZED;
        p.memoryFailure(leave, address,
                        {address + 39, FORGE_RT_READ | FORGE_RT_WRITE, FORGE_RT_FAULT_STACK});
        p.state(address, {p.e.thread, 1});
        marks[39] = FORGE_RT_MARK_CONCRETE;

        // Model the innermost translated callback frame on the same active invocation.
        p.e.stackMarks[64] = FORGE_RT_MARK_CALLBACK_RETURN;
        forge::runtime::dispatchGuestCallback([&] {
            CHECK(p.call(leave, address) == FORGE_RT_UNSUPPORTED_CALLBACK_ARGUMENT);
            CHECK(p.call(init, FORGE_RT_STACK_BASE + 64) == FORGE_RT_UNSUPPORTED_CALLBACK_RETURN);
        });
        p.e.stackMarks[64] = FORGE_RT_MARK_UNINITIALIZED;
        p.state(address, {p.e.thread, 1});
        CHECK(p.call(leave, address) == FORGE_RT_OK);
        CHECK(p.call(retire, address) == FORGE_RT_OK);
        p.memoryFailure(init, FORGE_RT_ENTRY_RSP - 8,
                        {FORGE_RT_ENTRY_RSP, FORGE_RT_WRITE, FORGE_RT_FAULT_STACK});
    }

    void imageStorage(Probe &p) {
        forge_rt_invocation_token token{};
        CHECK(forge_rt_current_invocation(p.e.instance, p.e.thread, &token) == FORGE_RT_OK);
        p.lifecycle(data);
        CHECK(p.call(init, data) == FORGE_RT_OK);
        CHECK(p.call(enter, data) == FORGE_RT_OK);
        Bytes copy{};
        CHECK(forge_rt_read_guest(p.e.instance, p.e.thread, token, data, copy.size(), copy.data(),
                                  copy.size(), &p.fault) == FORGE_RT_OK);
        const auto second = data + copy.size();
        CHECK(forge_rt_write_guest(p.e.instance, p.e.thread, token, second, copy.size(),
                                   copy.data(), copy.size(), &p.fault) == FORGE_RT_OK);
        p.lifecycle(second);
        p.state(data, {p.e.thread, 1});

        p.memoryFailure(init, 0, {0, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        p.memoryFailure(init, UINT64_MAX - 8,
                        {UINT64_MAX - 8, FORGE_RT_WRITE, FORGE_RT_FAULT_OVERFLOW});
        p.memoryFailure(init, readOnly, {readOnly, FORGE_RT_WRITE, FORGE_RT_FAULT_PERMISSION});
        constexpr auto end = data + size;
        uint64_t seed = UINT64_MAX, observed{};
        CHECK(forge_rt_write_guest(p.e.instance, p.e.thread, token, end - 8, 8, &seed, 8,
                                   &p.fault) == FORGE_RT_OK);
        p.memoryFailure(init, end - 8, {end, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED});
        CHECK(forge_rt_read_guest(p.e.instance, p.e.thread, token, end - 8, 8, &observed, 8,
                                  &p.fault) == FORGE_RT_OK);
        CHECK(observed == seed && p.e.instance->windows->criticalSections.size() == 1);
    }

    void invalidAndLimits(Probe &p) {
        auto &section = p.e.instance->windows->criticalSections.at(data);
        // Model a different guest owner without admitting another managed guest thread.
        const auto other = p.e.thread + 1;
        section.owner = other;
        CHECK(p.call(enter, data) == FORGE_RT_CRITICAL_SECTION_CONTENTION);
        CHECK(p.call(leave, data) == FORGE_RT_CRITICAL_SECTION_NONOWNER);
        p.state(data, {other, 1});
        section.owner = p.e.thread;
        section.depth = CriticalSection::maxDepth;
        CHECK(p.call(enter, data) == FORGE_RT_RESOURCE_EXHAUSTED);
        p.state(data, {p.e.thread, CriticalSection::maxDepth});

        for (size_t i = 1; i < CriticalSection::objectLimit; ++i) {
            CHECK(p.call(init, data + i * sizeof(Bytes)) == FORGE_RT_OK);
        }
        constexpr auto stack = FORGE_RT_STACK_BASE + 512;
        p.e.stackBytes[512] = 0xa5;
        CHECK(p.call(init, stack) == FORGE_RT_RESOURCE_EXHAUSTED);
        CHECK(p.e.stackBytes[512] == 0xa5 && p.e.stackMarks[512] == FORGE_RT_MARK_UNINITIALIZED);
        CHECK(p.e.instance->windows->criticalSections.size() == CriticalSection::objectLimit);
    }

    void exercise(forge_rt_execution *e) {
        Probe p{*e};
        CHECK(e->instance->windows->criticalSections.empty());
        CHECK(forge_rt_set_last_error(e->instance, e->thread, 0x85671234) == FORGE_RT_OK);
        stackStorage(p);
        uint64_t heap{};
        CHECK(forge_rt_msvcrt_malloc(e->instance, e->thread, sizeof(Bytes), &heap) == FORGE_RT_OK &&
              heap);
        p.lifecycle(heap);
        CHECK(forge_rt_msvcrt_free(e->instance, e->thread, heap) == FORGE_RT_OK);

        imageStorage(p);
        CHECK(leave(nullptr, e->thread, data, &p.fault) == FORGE_RT_INVALID_ARGUMENT);
        CHECK(leave(e->instance, e->thread, data, nullptr) == FORGE_RT_INVALID_ARGUMENT);
        CHECK(leave(e->instance, 0, data, &p.fault) == FORGE_RT_INVALID_THREAD);
        std::thread foreign([&] { CHECK(p.call(leave, data) == FORGE_RT_INVALID_INVOCATION); });
        foreign.join();
        p.state(data, {e->thread, 1});
        invalidAndLimits(p);
        uint32_t error = 0;
        CHECK(forge_rt_get_last_error(e->instance, e->thread, &error) == FORGE_RT_OK &&
              error == 0x85671234);

        CHECK(forge_rt_exit_process(e->instance, e->thread, 42) == FORGE_RT_OK);
        CHECK(p.call(leave, data) == FORGE_RT_INVALID_STATE);
        p.state(data, {e->thread, CriticalSection::maxDepth});
    }

    void concurrent(forge_rt_execution *e) {
        static std::barrier bothRunning(2);
        Probe p{*e};
        CHECK(e->instance->windows->criticalSections.empty());
        CHECK(p.call(init, data) == FORGE_RT_OK);
        if (e->rcx) {
            CHECK(p.call(enter, data) == FORGE_RT_OK);
        }
        bothRunning.arrive_and_wait();
        p.state(data, {e->rcx ? e->thread : 0, e->rcx ? 1u : 0u});
        bothRunning.arrive_and_wait();
        // Close will retire both records, including the still-owned one.
        e->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void run(void (*entry)(forge_rt_execution *), uint64_t role = 0) {
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         base,
                                         size + 0x2000,
                                         8,
                                         8,
                                         backings,
                                         2,
                                         regions,
                                         2,
                                         services,
                                         4,
                                         entry};
        forge_rt_process *raw{};
        CHECK(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK);
        std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)> process(
            raw, forge_rt_process_destroy);
        CHECK(forge_rt_process_register(raw, &artifact) == FORGE_RT_OK);
        const forge_rt_entry_inputs inputs{role, 0};
        forge_rt_process_result result{};
        CHECK(forge_rt_process_run(raw, &inputs, &result) == FORGE_RT_OK);
        CHECK(result.kind == (entry == exercise ? FORGE_RT_EXIT_PROCESS : FORGE_RT_RETURNED));
        CHECK(result.status == FORGE_RT_OK && result.value == 42);
    }
} // namespace

void testRuntimeCriticalSection() {
    std::thread other([] { run(concurrent, 1); });
    run(concurrent);
    other.join();
    run(exercise);
}
