#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "../../runtime/src/core/page_protection.h"
#include "../support/address_space_test_access.h"
#include "../support/allocation_injection.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/service_signature.h>

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <unistd.h>
#include <utility>
#include <vector>

void testRuntimeRetirement();

namespace {
    thread_local bool rejectAllocations = false;
    thread_local const uint8_t *publishedCount = nullptr;
    // Reject allocations once this heap table holds another block than it did when armed.
    thread_local const std::map<uint64_t, forge::runtime::HeapBlock> *grownHeap = nullptr;
    thread_local size_t heapBlockCount = 0;
    // Fail only the allocation with this ordinal, counted from one, and permit the others.
    thread_local unsigned failingAllocation = 0;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_process_admission.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    void returnToHost(forge_rt_execution *execution) {
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    void failProtectionAllocation(forge_rt_execution *execution) {
        constexpr auto address = uint64_t{0x400000};
        constexpr auto output = FORGE_RT_STACK_BASE + 128;
        int32_t result = -1;
        forge_rt_memory_fault fault{};
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token invocation{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &invocation) == FORGE_RT_OK);
        const uint32_t sentinel = 73;
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, output, 4, &sentinel, 4,
                                     &fault) == FORGE_RT_OK);
        rejectAllocations = true;
        const auto probe =
            forge_rt_virtual_protect(instance, thread, address, 0, 2, address, &result, &fault);
        rejectAllocations = false;
        REQUIRE(probe == FORGE_RT_RESOURCE_EXHAUSTED && result == -1);
        uint32_t old{};
        REQUIRE(forge_rt_virtual_protect(instance, thread, address, 1, 4, output, &result,
                                         &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, output, 4, &old, 4, &fault) ==
                    FORGE_RT_OK &&
                old == 8);
        // Fail each allocation of a change that also realizes its pristine image output, in
        // turn. Every failure leaves the DWORD, page state and realization as they were.
        using forge::runtime::PageAccess;
        constexpr auto target = address + 2 * uint64_t{FORGE_RT_GUEST_PAGE_SIZE};
        const auto &space = instance->addressSpace;
        const auto access = [&](uint64_t va) {
            const auto region = forge::runtime::queryImageRegion(space, va);
            REQUIRE(region.has_value());
            return region->access;
        };
        const auto readTarget = [&] {
            uint32_t value{};
            REQUIRE(forge_rt_read_guest(instance, thread, invocation, target, 4, &value, 4,
                                        &fault) == FORGE_RT_OK);
            return value;
        };
        const auto initial = readTarget();
        unsigned ordinal = 1;

        for (;; ++ordinal) {
            result = -1;
            failingAllocation = ordinal;
            const auto status =
                forge_rt_virtual_protect(instance, thread, address, 1, 2, target, &result, &fault);
            const auto pending = failingAllocation;
            failingAllocation = 0;

            if (status == FORGE_RT_OK) {
                REQUIRE(pending != 0);
                break;
            }

            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && pending == 0 && result == -1);
            REQUIRE(readTarget() == initial && space.realizedRanges().empty());
            REQUIRE(access(address) == PageAccess::ImageCopy);
            REQUIRE(access(target) == PageAccess::ImageCopy);
        }

        REQUIRE(ordinal > 1 && result == 1 && readTarget() == 8);
        REQUIRE(access(address) == PageAccess::ReadOnly && access(target) == PageAccess::ReadWrite);
        REQUIRE(forge_rt_virtual_protect(instance, thread, address, 1, 4, output, &result,
                                         &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(instance, thread, invocation, output, 4, &old, 4, &fault) ==
                    FORGE_RT_OK &&
                old == 2);
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, address, 4, &sentinel, 4,
                                     &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_virtual_protect(instance, thread, address, 1, 2, output, &result,
                                         &fault) == FORGE_RT_OK);
        REQUIRE(result == 1);
        returnToHost(execution);
    }

    constexpr uint64_t imageBase = 0x400000, page = FORGE_RT_GUEST_PAGE_SIZE;

    template <bool allocate> void failTlsExpansion(forge_rt_execution *execution) {
        constexpr uint32_t firstExpansion = 64, seed = 73;
        constexpr uint64_t value = 0xfedcba9876543210;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &tls = instance->windows->tls;
        uint32_t index = UINT32_MAX;
        int32_t result = -1;

        if constexpr (allocate) {
            for (uint32_t next = 0; next < firstExpansion; ++next) {
                REQUIRE(forge_rt_tls_alloc(instance, thread, &index) == FORGE_RT_OK &&
                        index == next);
            }
        }

        REQUIRE(forge_rt_tls_set_value(instance, thread, 63, value, &result) == FORGE_RT_OK &&
                result == 1);
        REQUIRE(forge_rt_set_last_error(instance, thread, seed) == FORGE_RT_OK);
        const auto before = tls.allocated;
        index = 147;
        result = -1;
        rejectAllocations = true;
        const auto status =
            allocate ? forge_rt_tls_alloc(instance, thread, &index)
                     : forge_rt_tls_set_value(instance, thread, firstExpansion, value, &result);
        rejectAllocations = false;
        REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && index == 147 && result == -1);
        REQUIRE(!tls.primary.expansion && tls.allocated == before && tls.primary.read(63) == value);
        uint32_t error{};
        REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK && error == seed);

        uint64_t observed = UINT64_MAX;
        if constexpr (allocate) {
            REQUIRE(forge_rt_tls_alloc(instance, thread, &index) == FORGE_RT_OK &&
                    index == firstExpansion);
        } else {
            REQUIRE(forge_rt_tls_set_value(instance, thread, firstExpansion, value, &result) ==
                        FORGE_RT_OK &&
                    result == 1);
            REQUIRE(tls.allocated == before);
        }

        REQUIRE(forge_rt_tls_get_value(instance, thread, firstExpansion, &observed) ==
                    FORGE_RT_OK &&
                observed == (allocate ? 0 : value));
        returnToHost(execution);
    }

    void failCriticalSectionAllocation(forge_rt_execution *execution) {
        constexpr auto size = forge::win64::criticalSectionSize;
        constexpr size_t offset = 160;
        constexpr uint64_t stack = FORGE_RT_STACK_BASE + offset;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &sections = instance->windows->criticalSections;
        forge_rt_memory_fault fault{};
        const auto failInitialization = [&](uint64_t address) {
            rejectAllocations = true;
            const auto status =
                forge_rt_initialize_critical_section(instance, thread, address, &fault);
            rejectAllocations = false;
            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && sections.empty());
        };

        // Stack storage needs only the registry node. Preserve its uninitialized marks.
        auto *bytes = execution->stackBytes + offset;
        std::fill_n(bytes, size, 0xa5);
        failInitialization(stack);

        for (size_t i = 0; i < size; ++i) {
            REQUIRE(bytes[i] == 0xa5 &&
                    execution->stackMarks[offset + i] == FORGE_RT_MARK_UNINITIALIZED);
        }

        // A first write to the image also needs sparse page-tracking storage.
        const auto *image = static_cast<const uint8_t *>(execution->regions[0].bytes);
        failInitialization(imageBase);
        REQUIRE(std::all_of(image, image + size, [](auto byte) { return byte == 0xa5; }));
        const auto region = forge::runtime::queryImageRegion(instance->addressSpace, imageBase);
        REQUIRE(region && region->access == forge::runtime::PageAccess::ImageCopy);

        for (const auto address : {stack, imageBase}) {
            REQUIRE(forge_rt_initialize_critical_section(instance, thread, address, &fault) ==
                    FORGE_RT_OK);
            const auto &section = sections.at(address);
            REQUIRE(section.owner == 0 && section.depth == 0);
            REQUIRE(forge_rt_delete_critical_section(instance, thread, address, &fault) ==
                    FORGE_RT_OK);
            REQUIRE(sections.empty());
        }

        returnToHost(execution);
    }

    void failQueryAllocation(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto *bytes = static_cast<const uint8_t *>(execution->regions[0].bytes);
        uint64_t result = UINT64_MAX;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);

        // A successful aliased result and an ordinary failing target both need
        // to record the output probe before publishing bytes, RAX or last error.
        const uint64_t targets[]{imageBase, UINT64_MAX};
        for (const auto target : targets) {
            rejectAllocations = true;
            const auto status =
                forge_rt_virtual_query(instance, thread, target, imageBase, 48, &result, &fault);
            rejectAllocations = false;
            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && result == UINT64_MAX);
            REQUIRE(std::all_of(bytes, bytes + 48, [](auto byte) { return byte == 0xa5; }));
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK &&
                    error == 73);
        }

        REQUIRE(forge_rt_virtual_query(instance, thread, imageBase, imageBase, 48, &result,
                                       &fault) == FORGE_RT_OK);
        REQUIRE(result == 48 && bytes[36] == 4);
        returnToHost(execution);
    }

    void queryOutsideWindowsAllocation(forge_rt_execution *execution) {
        uint64_t result = UINT64_MAX;
        forge_rt_memory_fault fault{};
        const auto address = execution->regions[0].start;
        REQUIRE(forge_rt_virtual_query(execution->instance, execution->thread, address,
                                       FORGE_RT_STACK_BASE + 128, 48, &result,
                                       &fault) == FORGE_RT_UNSUPPORTED_MEMORY_QUERY);
        REQUIRE(result == UINT64_MAX);
        returnToHost(execution);
    }

    constexpr uint64_t sentinel = 0xa5a5a5a5a5a5a5a5;

    void integerOutput(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        constexpr uint64_t source = FORGE_RT_STACK_BASE + 128;
        constexpr char digits[] = "4294967296!";
        forge_rt_invocation_token token{};
        forge_rt_memory_fault fault{31, 32, 33};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        REQUIRE(forge_rt_write_guest(instance, thread, token, source, sizeof(digits), digits,
                                     sizeof(digits), &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        instance->windows->crtErrno = 91;

        uint32_t value = 17;
        const auto convert = [&] {
            return forge_rt_msvcrt_strtoul(instance, thread, source, imageBase, 10, &value, &fault);
        };
        const auto end = [&] {
            uint64_t address{};
            REQUIRE(forge_rt_read_guest(instance, thread, token, imageBase, 8, &address, 8,
                                        &fault) == FORGE_RT_OK);
            return address;
        };

        // Realization of a pristine writable image page can fail even after validation.
        rejectAllocations = true;
        const auto failed = convert();
        rejectAllocations = false;
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED && value == 17 && end() == sentinel);
        REQUIRE(instance->windows->crtErrno == 91 &&
                instance->addressSpace.realizedRanges().empty());
        REQUIRE(fault.address == 31 && fault.access == 32 && fault.reason == 33);
        uint32_t last{};
        REQUIRE(forge_rt_get_last_error(instance, thread, &last) == FORGE_RT_OK && last == 73);

        REQUIRE(convert() == FORGE_RT_OK && value == UINT32_MAX && end() == source + 10);
        REQUIRE(instance->windows->crtErrno == 34);
        REQUIRE(forge_rt_get_last_error(instance, thread, &last) == FORGE_RT_OK && last == 73);
        returnToHost(execution);
    }

    void mainArgsOutputs(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        const auto read = [&](uint64_t address) {
            uint64_t value{};
            REQUIRE(forge_rt_read_guest(instance, thread, token, address, 8, &value, 8, &fault) ==
                    FORGE_RT_OK);
            return value;
        };
        constexpr auto count = FORGE_RT_STACK_BASE + 160;
        constexpr auto argv = imageBase, env = imageBase + 2 * page;
        std::fill_n(execution->stackBytes + 160, 4, 0xa5);
        int32_t result = 71;
        const auto invoke = [&] {
            return forge_rt_msvcrt_getmainargs(instance, thread, count, argv, env, 0, 0, &result,
                                               &fault);
        };
        const auto heapUsage = instance->windows->heapUsage;
        const auto blocks = instance->heap.size();
        rejectAllocations = true;
        const auto failed = invoke();
        rejectAllocations = false;
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED && result == 71);
        REQUIRE(instance->windows->heapUsage == heapUsage && instance->heap.size() == blocks);
        for (unsigned i = 160; i < 164; ++i) {
            REQUIRE(execution->stackBytes[i] == 0xa5 &&
                    execution->stackMarks[i] == FORGE_RT_MARK_UNINITIALIZED);
        }

        for (const auto address : {argv, env}) {
            REQUIRE(read(address) == sentinel);
            int32_t changed{};
            REQUIRE(forge_rt_virtual_protect(instance, thread, address, 1, 4, count + 16, &changed,
                                             &fault) == FORGE_RT_OK &&
                    changed == 1);
            uint32_t old{};
            REQUIRE(forge_rt_read_guest(instance, thread, token, count + 16, 4, &old, 4, &fault) ==
                        FORGE_RT_OK &&
                    old == 8);
        }

        // Reject host allocations after the first guest output. All remaining stores
        // must succeed, including the disjoint environment page.
        publishedCount = execution->stackBytes + 160;
        const auto retried = invoke();
        publishedCount = nullptr;
        REQUIRE(retried == FORGE_RT_OK && result == 0 && execution->stackBytes[160] == 1);
        const auto vector = read(argv);
        REQUIRE(vector && read(vector) && read(vector + 8) == 0);
        REQUIRE(read(env) && read(read(env)) == 0);
        REQUIRE(forge_rt_msvcrt_free(instance, thread, vector) == FORGE_RT_OK);
        REQUIRE(instance->windows->heapUsage == heapUsage && instance->heap.size() == blocks);
        returnToHost(execution);
    }

    template <bool ansi> void startupOutputs(forge_rt_execution *execution) {
        constexpr auto tail = FORGE_RT_STACK_SIZE - 4;
        constexpr auto address = FORGE_RT_STACK_BASE + tail;
        const auto query = ansi ? forge_rt_get_startup_info_a : forge_rt_get_startup_info_w;
        forge_rt_memory_fault fault{};
        // cb lies in the last four stack bytes. All later fields lie in the pristine PE.
        auto *count = execution->stackBytes + tail;
        std::fill_n(count, 4, 0xa5);
        const auto *image = static_cast<const uint8_t *>(execution->regions[0].bytes);
        rejectAllocations = true;
        const auto failed = query(execution->instance, execution->thread, address, &fault);
        rejectAllocations = false;
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(std::all_of(count, count + 4, [](auto byte) { return byte == 0xa5; }));
        REQUIRE(execution->stackMarks[tail] == FORGE_RT_MARK_UNINITIALIZED);
        REQUIRE(std::all_of(image, image + 100, [](auto byte) { return byte == 0xa5; }));

        REQUIRE(query(execution->instance, execution->thread, address, &fault) == FORGE_RT_OK);
        REQUIRE(count[0] == 104 && count[1] == 0);
        REQUIRE(execution->stackMarks[tail] == FORGE_RT_MARK_CONCRETE);
        REQUIRE(image[4 - 4] == 0xa5 && image[68 - 4] == 0xa5 && image[79 - 4] == 0);
        REQUIRE(image[80 - 4] == (ansi ? 0xff : 0xa5));
        returnToHost(execution);
    }

    void checkProtectionAllocation(void (*entry)(forge_rt_execution *), uint64_t base = imageBase,
                                   uint64_t pages = 3) {
        const auto size = pages * page;
        constexpr auto rw = FORGE_RT_READ | FORGE_RT_WRITE;
        const std::vector<uint8_t> initial(size, 0xa5);
        const forge_rt_fragment fragment{0, size, initial.data()};
        const forge_rt_backing backing{size, nullptr, &fragment, 1};
        constexpr forge_rt_import imports[]{{"msvcrt.dll", "__getmainargs"},
                                            {"kernel32.dll", "GetStartupInfoA"},
                                            {"kernel32.dll", "GetStartupInfoW"}};
        const forge_rt_region_template row{base, size, 0, 0, rw};
        const forge_rt_section_protection source{0, static_cast<uint32_t>(size), rw};
        const forge_rt_artifact descriptor{FORGE_RT_PROTECTION_ARTIFACT_VERSION,
                                           base,
                                           size,
                                           0,
                                           0,
                                           &backing,
                                           1,
                                           &row,
                                           1,
                                           imports,
                                           std::size(imports),
                                           entry};
        const forge_rt_protection_artifact artifact{
            {{{{descriptor, "memory.exe"}, nullptr, 0}, nullptr, 0}, 3}, &source, 1};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact.pe.functions.crt.named.artifact) ==
                FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    void streamAllocation(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        uint64_t base{}, result = 73;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_msvcrt_iob_func(instance, thread, &base) == FORGE_RT_OK);
        const auto put = [&] {
            return forge_rt_msvcrt_fwrite(instance, thread, imageBase, 1, 4097, base + 96, &result,
                                          &fault);
        };
        // A failed buffer leaves no allocation, backing or view behind.
        const auto records = [&] {
            const auto &space = instance->addressSpace;
            return std::array{space.allocations().size(), space.backings().size(),
                              space.views().size()};
        };
        const auto before = records();
        int32_t line = 73;
        const auto format = [&] {
            return forge_rt_msvcrt_vfprintf(instance, thread, base + 48, imageBase + 4095,
                                            UINT64_MAX, &line, &fault);
        };
        rejectAllocations = true;
        const auto formatted = format();
        rejectAllocations = false;
        REQUIRE(formatted == FORGE_RT_RESOURCE_EXHAUSTED && line == 73);
        REQUIRE(records() == before && !instance->windows->streams->buffers[1]);
        rejectAllocations = true;
        const auto putsStatus = forge_rt_msvcrt_puts(instance, thread, imageBase, &line, &fault);
        rejectAllocations = false;
        REQUIRE(putsStatus == FORGE_RT_RESOURCE_EXHAUSTED && line == 73);
        REQUIRE(records() == before && !instance->windows->streams->buffers[1]);
        REQUIRE(forge_rt_msvcrt_puts(instance, thread, imageBase, &line, &fault) == FORGE_RT_OK &&
                line == 0);
        REQUIRE(format() == FORGE_RT_OK && line == 1);

        const auto afterLine = records();
        REQUIRE(afterLine[1] == before[1] + 1 && afterLine[2] == before[2] + 1);
        rejectAllocations = true;
        const auto failed = put();
        rejectAllocations = false;
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED && result == 73);
        REQUIRE(records() == afterLine && !instance->windows->streams->files[2].base);
        REQUIRE(put() == FORGE_RT_OK && result == 4097);
        returnToHost(execution);
    }

    void checkStreamAllocation() {
        std::array<uint8_t, 4097> bytes;
        bytes.fill('T');
        bytes.back() = 0;
        const forge_rt_backing backing{bytes.size(), bytes.data(), nullptr, 0};
        const forge_rt_region_template row{imageBase, bytes.size(), 0, 0, FORGE_RT_READ};
        constexpr forge_rt_import streams[]{{"msvcrt.dll", "fwrite"}, {"msvcrt.dll", "puts"}};
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         imageBase,
                                         bytes.size(),
                                         8,
                                         8,
                                         &backing,
                                         1,
                                         &row,
                                         1,
                                         streams,
                                         std::size(streams),
                                         streamAllocation};
        auto *file = std::tmpfile();
        auto *out = std::tmpfile();
        REQUIRE(file && out);
        const auto savedOut = dup(1);
        REQUIRE(savedOut >= 0 && dup2(fileno(out), 1) == 1);
        const auto saved = dup(2);
        REQUIRE(saved >= 0 && dup2(fileno(file), 2) == 2);
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact) == FORGE_RT_OK);
        REQUIRE(dup2(savedOut, 1) == 1 && close(savedOut) == 0);
        REQUIRE(dup2(saved, 2) == 2 && close(saved) == 0);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
        std::array<uint8_t, bytes.size() + 2> actual{};
        REQUIRE(pread(fileno(file), actual.data(), actual.size(), 0) == bytes.size());
        REQUIRE(std::equal(bytes.begin(), bytes.end(), actual.begin()));
        REQUIRE(lseek(fileno(out), 0, SEEK_END) == 4099);
        REQUIRE(pread(fileno(out), actual.data(), actual.size(), 0) == 4099);
        REQUIRE(std::equal(bytes.begin(), bytes.end() - 1, actual.begin()));
        REQUIRE(actual[4096] == '\r' && actual[4097] == '\n' && actual[4098] == 'T');
        REQUIRE(std::fclose(file) == 0 && std::fclose(out) == 0);
    }

    // Identities in base order. Take them while allocation is permitted.
    std::vector<uint64_t> identities(const forge::runtime::AddressSpace &space) {
        std::vector<uint64_t> values;

        for (const auto &allocation : space.allocations()) {
            values.push_back(allocation.id.value);
        }

        return values;
    }

    std::vector<uint64_t> identities(const forge_rt_instance &instance) {
        return identities(instance.addressSpace);
    }

    // Enter a host image with a stack and return both identities. Injected allocation
    // failures must leave them exactly as they are without the failures.
    std::vector<uint64_t> admitHostImage(bool inject) {
        constexpr uint64_t base = 0x1000, stackBase = 0x5000;
        std::array<uint8_t, 16> bytes{};
        std::array<uint8_t, 64> stackBytes{}, marks{};
        uint64_t claim = 0;
        const forge_rt_image_region row{base, bytes.size(), bytes.data(),
                                        FORGE_RT_READ | FORGE_RT_WRITE, &claim};
        const forge_rt_image image{base, 0x100, &row, 1};
        const forge_rt_stack stack{stackBase, stackBytes.size(), stackBytes.data(), marks.data(),
                                   stackBase + stackBytes.size() - 8};
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        const auto &space = instance->addressSpace;
        forge_rt_invocation_token invocation = 91;

        const auto attach = [&] { return forge_rt_register_image(instance, &image); };
        const auto enter = [&] {
            return forge_rt_enter(instance, thread, &image, &stack, &invocation);
        };
        const auto rejected = [&](const auto &operation) {
            forge_rt_invocation_token current = 92;
            rejectAllocations = true;
            const auto status = operation();
            rejectAllocations = false;
            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && invocation == 91);
            REQUIRE(forge_rt_current_invocation(instance, thread, &current) ==
                        FORGE_RT_INVALID_INVOCATION &&
                    current == 92);
        };

        if (inject) {
            // The first record needs index storage. Neither path reaches the claim.
            rejected(attach);
            rejected(enter);
            REQUIRE(space.allocations().empty() && claim == 0);
        }

        REQUIRE(attach() == FORGE_RT_OK);
        const auto held = claim;
        const auto id = space.find(image)->id;
        REQUIRE(held != 0 && id.value != 0 && space.allocations().size() == 1);

        if (inject) {
            // The index is full. The stack of the attached image cannot be prepared.
            rejected(enter);
            REQUIRE(space.allocations().size() == 1 && space.find(image)->id == id);
            REQUIRE(claim == held);
        }

        REQUIRE(enter() == FORGE_RT_OK);
        REQUIRE(space.allocations().size() == 2 && space.find(image)->id == id && claim == held);
        const auto issued = identities(*instance);
        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance, &image) == FORGE_RT_OK);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
        return issued;
    }

    // The records of an entered host image and its stack. Pointers into the caller's storage
    // are left out, so that separate runs compare equal.
    struct HostRecords {
        std::vector<uint64_t> allocations, backings;
        std::vector<std::array<uint64_t, 3>> views; // Start, backing and offset.

        bool operator==(const HostRecords &) const = default;
    };

    HostRecords hostRecords(const forge::runtime::AddressSpace &space) {
        HostRecords records{identities(space), {}, {}};

        for (const auto &backing : space.backings()) {
            records.backings.push_back(backing.id.value);
        }

        for (const auto &view : space.views()) {
            records.views.push_back({view.start, view.backing.value, view.offset});
        }

        return records;
    }

    // Enter a host image of two rows with a stack, after first failing the allocation with this
    // ordinal unless it is zero. Each reservation fails before the claim and leaves nothing.
    HostRecords admitAfterFailure(unsigned ordinal) {
        constexpr uint64_t base = 0x1000, stackBase = 0x5000;
        std::array<uint8_t, 16> bytes{};
        std::array<uint8_t, 64> stackBytes{}, marks{};
        uint64_t claim = 0;
        const forge_rt_image_region rows[]{
            {base, 8, bytes.data(), FORGE_RT_READ | FORGE_RT_WRITE, &claim},
            {base + 8, 8, bytes.data() + 8, FORGE_RT_READ, &claim}};
        const forge_rt_image image{base, 0x100, rows, std::size(rows)};
        const forge_rt_stack stack{stackBase, stackBytes.size(), stackBytes.data(), marks.data(),
                                   stackBase + stackBytes.size() - 8};
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        const auto &space = instance->addressSpace;
        forge_rt_invocation_token invocation = 91;

        if (ordinal != 0) {
            failingAllocation = ordinal;
            const auto status = forge_rt_enter(instance, thread, &image, &stack, &invocation);
            const auto pending = failingAllocation;
            failingAllocation = 0;
            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && pending == 0 && invocation == 91);
            REQUIRE(space.allocations().empty() && space.backings().empty() &&
                    space.views().empty() && space.pageRuns().empty() && claim == 0);
        }

        REQUIRE(forge_rt_enter(instance, thread, &image, &stack, &invocation) == FORGE_RT_OK);
        REQUIRE(claim != 0);
        auto records = hostRecords(space);
        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance, &image) == FORGE_RT_OK);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
        return records;
    }

    struct HeapScenario {
        bool inject;
        // The guest address and the allocation identity of each block, in allocation order.
        std::vector<std::pair<uint64_t, uint64_t>> blocks;
    };

    HeapScenario *heapScenario = nullptr;

    void heapPublication(forge_rt_execution *execution) {
        constexpr int32_t enomem = 12;
        constexpr unsigned blocks = 8;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        auto &windows = *instance->windows;
        auto &scenario = *heapScenario;
        unsigned rolledBack = 0;

        // An exhausted host allocation is the guest's NULL with ENOMEM, never a runtime failure.
        const auto allocate = [&] {
            uint64_t address = 91;
            windows.crtErrno = 0;
            REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 24, &address) == FORGE_RT_OK);
            REQUIRE(address != 91 && windows.crtErrno == (address ? 0 : enomem));
            return address;
        };

        for (unsigned block = 0; block < blocks; ++block) {
            const auto records = identities(*instance);
            const auto count = instance->heap.size();
            const auto usage = windows.heapUsage;
            const auto hint = instance->nextHeapAddress;
            const auto unchanged = [&] {
                return identities(*instance) == records && instance->heap.size() == count &&
                       windows.heapUsage == usage && instance->nextHeapAddress == hint;
            };
            uint64_t address = 0;

            if (scenario.inject && block == 0) {
                // The block's own storage cannot be allocated.
                rejectAllocations = true;
                address = allocate();
                rejectAllocations = false;
                REQUIRE(!address && unchanged());
            }

            if (scenario.inject) {
                // The block enters the heap table first. Only index growth can then allocate,
                // and its failure must release the block again.
                heapBlockCount = count;
                grownHeap = &instance->heap;
                address = allocate();
                grownHeap = nullptr;
                REQUIRE(address || unchanged());
                rolledBack += address ? 0 : 1;
            }

            if (!address) {
                address = allocate();
                REQUIRE(address);
            }

            const auto allocations = instance->addressSpace.allocations();
            const auto record =
                std::ranges::find(allocations, address, &forge::runtime::Allocation::base);
            REQUIRE(record != allocations.end() && record->id.value != 0);
            scenario.blocks.emplace_back(address, record->id.value);
        }

        // Several blocks cross at least one growth of the index.
        REQUIRE(!scenario.inject || rolledBack != 0);
        returnToHost(execution);
    }

    // Managed entry publishes the primary stack within prepared capacity. Its records are read
    // here while every allocation is still rejected.
    void inspectAdmittedStack(forge_rt_execution *execution) {
        using namespace forge::runtime;
        auto &instance = *execution->instance;
        const std::lock_guard lock(instance.mutex);
        const auto &space = instance.addressSpace;
        const auto allocations = space.allocations();
        const auto stack =
            std::ranges::find(allocations, AllocationKind::ActiveStack, &Allocation::kind);
        REQUIRE(stack != allocations.end() && space.views(*stack).size() == 1);
        const auto &view = space.views(*stack).front();
        const auto *backing = space.backing(view.backing);
        REQUIRE(view.start == FORGE_RT_STACK_BASE && view.bytes == execution->stackBytes);
        REQUIRE(backing && backing->kind == BackingKind::AnonymousPrivate &&
                backing->owner == StorageOwner::Occurrence && backing->allocation == stack->id &&
                backing->bytes == execution->stackBytes);
        returnToHost(execution);
    }

    void checkAdmission(bool importFunction) {
        constexpr uint64_t base = 0x1000;
        const forge_rt_backing backing{8, nullptr, nullptr, 0};
        const forge_rt_region_template slot{base, 8, 0, 0, FORGE_RT_READ};
        const forge_rt_function_import binding{0, {"kernel32.dll", "GetLastError"}};
        const forge_rt_function_import_artifact artifact{
            {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, base, 16, 8, 8, &backing, 1, &slot, 1,
               nullptr, 0, inspectAdmittedStack},
              "admission.exe"},
             nullptr,
             0},
            &binding,
            importFunction ? 1U : 0U};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);

        // Verify the allocation gate against the linked runtime and retry the same process.
        rejectAllocations = true;
        const auto failed = forge_rt_process_register(process, &artifact.crt.named.artifact);
        rejectAllocations = false;
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(forge_rt_process_register(process, &artifact.crt.named.artifact) == FORGE_RT_OK);

        forge_rt_process_state state = 0;
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK &&
                state == FORGE_RT_PROCESS_READY);
        forge_rt_process_result result{};
        rejectAllocations = true;
        const auto status = forge_rt_process_run(process, nullptr, &result);
        rejectAllocations = false;
        REQUIRE(status == FORGE_RT_OK);

        if (result.kind != FORGE_RT_RETURNED) {
            std::fprintf(stderr, "function imports %u, result kind %u, runtime status %u\n",
                         importFunction ? 1U : 0U, result.kind, result.status);
        }

        REQUIRE(result.kind == FORGE_RT_RETURNED && result.status == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_get_state(process, &state) == FORGE_RT_OK &&
                state == FORGE_RT_PROCESS_EXITED);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    // The precedence image. Page 1 is RW, page 2 read-only, page 3 RW on its second half
    // only, page 4 committed RW without a row, page 5 RW, and page 6 one sealed read-only byte
    // in RW storage. Every row lends one zero-initialized writable template filled with 0xa5.
    constexpr uint64_t readOnlyPage = imageBase + 2 * page, partialPage = imageBase + 3 * page;
    constexpr uint64_t omittedPage = imageBase + 4 * page, sealedPage = imageBase + 6 * page;

    void runPrecedenceImage(void (*entry)(forge_rt_execution *),
                            std::span<const forge_rt_data_import> data = {}) {
        constexpr auto rw = FORGE_RT_READ | FORGE_RT_WRITE;
        constexpr uint64_t storage = 5 * page;
        std::array<uint8_t, storage> initial;
        initial.fill(0xa5);
        const forge_rt_fragment fragment{0, storage, initial.data()};
        const forge_rt_backing backing{storage, nullptr, &fragment, 1};
        constexpr forge_rt_import imports[]{{"msvcrt.dll", "__getmainargs"}};
        const forge_rt_region_template rows[]{
            {imageBase + page, page, 0, 0, rw},
            {readOnlyPage, page, 0, page, FORGE_RT_READ},
            {partialPage + page / 2, page / 2, 0, 2 * page + page / 2, rw},
            {imageBase + 5 * page, page, 0, 3 * page, rw},
            {sealedPage, 1, 0, 4 * page, FORGE_RT_READ}};
        const forge_rt_section_protection sections[]{
            {page, page, rw}, {2 * page, page, FORGE_RT_READ}, {3 * page, 4 * page, rw}};
        const forge_rt_artifact descriptor{FORGE_RT_PROTECTION_ARTIFACT_VERSION,
                                           imageBase,
                                           7 * page,
                                           0,
                                           0,
                                           &backing,
                                           1,
                                           rows,
                                           std::size(rows),
                                           imports,
                                           std::size(imports),
                                           entry};
        const forge_rt_protection_artifact artifact{
            {{{{descriptor, "precedence.exe"}, data.data(), data.size()}, nullptr, 0}, 3},
            sections,
            std::size(sections)};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact.pe.functions.crt.named.artifact) ==
                FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    // Every authoritative record a guest operation could change. Take it while allocation is
    // permitted.
    struct MemoryState {
        std::vector<std::array<uint64_t, 5>> runs;
        std::vector<std::array<uint64_t, 3>> realized, omitted;
        std::vector<uint64_t> allocations, backings, views;

        bool operator==(const MemoryState &) const = default;
    };

    MemoryState memoryState(const forge_rt_instance &instance) {
        const auto &space = instance.addressSpace;
        MemoryState state{{}, {}, {}, identities(space), {}, {}};

        for (const auto &run : space.pageRuns()) {
            state.runs.push_back({run.first, run.last, run.allocation.value,
                                  static_cast<uint64_t>(run.state.commitment),
                                  run.state.permissions});
        }

        for (const auto &range : space.realizedRanges()) {
            state.realized.push_back({range.backing.value, range.first, range.last});
        }

        for (const auto &pages : space.omittedRealizations()) {
            state.omitted.push_back({pages.allocation.value, pages.first, pages.last});
        }

        for (const auto &backing : space.backings()) {
            state.backings.push_back(backing.id.value);
        }

        for (const auto &view : space.views()) {
            state.views.push_back(view.start);
        }

        return state;
    }

    // Guest bytes read after the operation under test, with allocation permitted.
    template <size_t size>
    std::array<uint8_t, size> guestBytes(forge_rt_execution *execution, uint64_t address) {
        forge_rt_invocation_token token{};
        forge_rt_memory_fault fault{};
        std::array<uint8_t, size> bytes{};
        REQUIRE(forge_rt_current_invocation(execution->instance, execution->thread, &token) ==
                FORGE_RT_OK);
        REQUIRE(forge_rt_read_guest(execution->instance, execution->thread, token, address, size,
                                    bytes.data(), size, &fault) == FORGE_RT_OK);
        return bytes;
    }

    template <size_t size> bool pristine(const std::array<uint8_t, size> &bytes) {
        return std::ranges::all_of(bytes, [](auto byte) { return byte == 0xa5; });
    }

    bool sameFault(const forge_rt_memory_fault &left, const forge_rt_memory_fault &right) {
        return left.address == right.address && left.access == right.access &&
               left.reason == right.reason;
    }

    // An inaccessible later byte keeps its fault when staging the realization of an earlier
    // pristine byte could not allocate. A fully accessible write still reports exhaustion.
    void checkedWritePrecedence(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        forge_rt_invocation_token token{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        const std::array<uint8_t, 8> value{1, 2, 3, 4, 5, 6, 7, 8};
        constexpr auto crossing = readOnlyPage - 4;
        const auto write = [&](uint64_t address, uint64_t size, forge_rt_memory_fault &fault,
                               bool rejected) {
            rejectAllocations = rejected;
            const auto status = forge_rt_write_guest(instance, thread, token, address, size,
                                                     value.data(), value.size(), &fault);
            rejectAllocations = false;
            return status;
        };
        const auto before = memoryState(*instance);

        forge_rt_memory_fault ordinary{}, rejected{};
        REQUIRE(write(crossing, 8, ordinary, false) == FORGE_RT_GUEST_FAULT);
        REQUIRE(ordinary.address == readOnlyPage && ordinary.access == FORGE_RT_WRITE &&
                ordinary.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(write(crossing, 8, rejected, true) == FORGE_RT_GUEST_FAULT);
        REQUIRE(sameFault(rejected, ordinary));
        REQUIRE(memoryState(*instance) == before && pristine(guestBytes<8>(execution, crossing)));

        forge_rt_memory_fault exhausted{};
        REQUIRE(write(crossing - 4, 8, exhausted, true) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(memoryState(*instance) == before && pristine(guestBytes<8>(execution, crossing)));

        REQUIRE(write(crossing - 4, 8, exhausted, false) == FORGE_RT_OK);
        REQUIRE(guestBytes<8>(execution, crossing - 4) == value);
        auto expected = before;
        const auto &backing = instance->addressSpace.backings().front();
        expected.realized = {{backing.id.value, 0, page - 1}};
        REQUIRE(memoryState(*instance) == expected);
        returnToHost(execution);
    }

    // A multi-output service admits every output before staging any realization.
    void mainArgsPrecedence(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        constexpr auto count = FORGE_RT_STACK_BASE + 160;
        constexpr auto argv = imageBase + page;
        int32_t result = 71;
        const auto invoke = [&](forge_rt_memory_fault &fault, bool rejected) {
            rejectAllocations = rejected;
            const auto status = forge_rt_msvcrt_getmainargs(instance, thread, count, argv,
                                                            readOnlyPage, 0, 0, &result, &fault);
            rejectAllocations = false;
            return status;
        };
        const auto before = memoryState(*instance);
        const auto blocks = instance->heap.size();

        forge_rt_memory_fault ordinary{}, rejected{};
        REQUIRE(invoke(ordinary, false) == FORGE_RT_GUEST_FAULT);
        REQUIRE(ordinary.address == readOnlyPage && ordinary.access == FORGE_RT_WRITE &&
                ordinary.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(invoke(rejected, true) == FORGE_RT_GUEST_FAULT && sameFault(rejected, ordinary));
        REQUIRE(result == 71 && instance->heap.size() == blocks);
        REQUIRE(memoryState(*instance) == before && pristine(guestBytes<8>(execution, argv)));
        REQUIRE(execution->stackMarks[160] == FORGE_RT_MARK_UNINITIALIZED);
        returnToHost(execution);
    }

    constexpr forge_rt_data_import argvImport{2 * page + 16, FORGE_RT_CRT_ARGV};

    constexpr auto countOutput = FORGE_RT_STACK_BASE + 160, argvOutput = countOutput + 8,
                   envOutput = countOutput + 16, pristineOutput = imageBase + page;

    void checkArgvRejections(uint64_t cell, const auto &invoke, const auto &unchanged,
                             const int32_t &result, const forge_rt_memory_fault &fault) {
        // A conflict cannot spend even the first allocation on a pristine image output.
        const auto reject = [&](std::array<uint64_t, 3> outputs, forge_rt_status expected) {
            forge::test::resetAllocationCount();
            rejectAllocations = true;
            const auto status = invoke(outputs[0], outputs[1], outputs[2]);
            rejectAllocations = false;
            REQUIRE(status == expected && result == 71 && forge::test::allocationCount() == 0);
            unchanged();
        };
        constexpr auto alias = FORGE_RT_UNSUPPORTED_CRT_ARGV_ALIAS;
        reject({cell, argvOutput, envOutput}, alias);
        reject({countOutput, argvOutput, cell}, alias);
        reject({countOutput, cell, cell}, alias);
        reject({cell - 1, argvOutput, envOutput}, alias);
        reject({pristineOutput, cell + 1, envOutput}, alias);
        reject({countOutput, cell - 7, envOutput}, alias);
        reject({countOutput, argvOutput, cell + 7}, alias);
        reject({cell, argvOutput, readOnlyPage}, FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == readOnlyPage && fault.reason == FORGE_RT_FAULT_PERMISSION);
        reject({countOutput, UINT64_MAX, cell}, FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == UINT64_MAX && fault.reason == FORGE_RT_FAULT_OVERFLOW);
        reject({countOutput, argvOutput, readOnlyPage}, FORGE_RT_GUEST_FAULT);
        REQUIRE(fault.address == readOnlyPage && fault.reason == FORGE_RT_FAULT_PERMISSION);
    }

    void argvPublication(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto pointer = [&](uint64_t address) {
            const auto bytes = guestBytes<8>(execution, address);
            uint64_t value;
            std::memcpy(&value, bytes.data(), sizeof(value));
            return value;
        };
        const auto cell = pointer(imageBase + argvImport.slotRva);
        forge_rt_memory_fault fault{};
        int32_t result = 71;
        const auto invoke = [&](uint64_t argcOut, uint64_t argvOut, uint64_t envOut) {
            return forge_rt_msvcrt_getmainargs(instance, thread, argcOut, argvOut, envOut, 0, 0,
                                               &result, &fault);
        };
        REQUIRE(cell && !pointer(cell));
        REQUIRE(invoke(countOutput, argvOutput, envOutput) == FORGE_RT_OK && result == 0);
        const auto first = pointer(argvOutput);
        REQUIRE(first && pointer(cell) == first && pointer(first) && !pointer(first + 8));

        // Use distinct sentinels so even a premature store of the same argc or envp is visible.
        forge_rt_invocation_token token{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        std::array<uint8_t, 24> sentinels;
        sentinels.fill(0x5a);
        REQUIRE(forge_rt_write_guest(instance, thread, token, countOutput, sentinels.size(),
                                     sentinels.data(), sentinels.size(), &fault) == FORGE_RT_OK);
        const auto cells = guestBytes<24>(execution, cell - 8);
        const auto before = memoryState(*instance);
        const auto usage = instance->windows->heapUsage;
        const auto blocks = instance->heap.size();
        const auto hint = instance->nextHeapAddress;
        const auto unchanged = [&] {
            REQUIRE(guestBytes<24>(execution, countOutput) == sentinels);
            REQUIRE(guestBytes<24>(execution, cell - 8) == cells);
            REQUIRE(pristine(guestBytes<8>(execution, pristineOutput)));
            REQUIRE(memoryState(*instance) == before && instance->windows->heapUsage == usage);
            REQUIRE(instance->heap.size() == blocks && instance->nextHeapAddress == hint);
        };

        result = 71;
        checkArgvRejections(cell, invoke, unchanged, result, fault);

        // Refuse output preparation, then the vector allocation itself.
        rejectAllocations = true;
        const auto preparation = invoke(countOutput, pristineOutput, envOutput);
        rejectAllocations = false;
        REQUIRE(preparation == FORGE_RT_RESOURCE_EXHAUSTED && result == 71);
        unchanged();

        rejectAllocations = true;
        const auto exhausted = invoke(countOutput, argvOutput, envOutput);
        rejectAllocations = false;
        REQUIRE(exhausted == FORGE_RT_OK && result == -1 && instance->windows->crtErrno == 12);
        unchanged();

        // An exact alias publishes the new vector once and leaves the old vector live.
        REQUIRE(invoke(countOutput, cell, envOutput) == FORGE_RT_OK && result == 0);
        const auto second = pointer(cell);
        REQUIRE(second && second != first && pointer(second) && !pointer(second + 8));
        REQUIRE(pointer(first) != pointer(second) && pointer(envOutput));
        REQUIRE(instance->heap.size() == blocks + 1);
        returnToHost(execution);
    }

    // Output probes that discard their prefix keep their result when staging that prefix
    // could not allocate.
    void probePrecedence(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        // A pristine prefix, then a page start in the sealed row. A probe that starts in the
        // partial row and reaches the omitted page inside the 48 result bytes.
        constexpr std::array<std::pair<uint64_t, uint64_t>, 2> outputs{
            {{sealedPage - 48, 49}, {omittedPage - 40, 48}}};

        for (const auto &[output, length] : outputs) {
            for (const bool rejected : {false, true}) {
                uint64_t result = UINT64_MAX;
                forge_rt_memory_fault fault{};
                rejectAllocations = rejected;
                const auto status = forge_rt_virtual_query(instance, thread, imageBase, output,
                                                           length, &result, &fault);
                rejectAllocations = false;
                REQUIRE(status == FORGE_RT_UNSUPPORTED_MEMORY_QUERY && result == UINT64_MAX);
                uint32_t error{};
                REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK &&
                        error == 73);
                REQUIRE(memoryState(*instance) == before);
            }
        }

        returnToHost(execution);
    }

    // Page 1 of this image is RW, but its row stops 32 bytes before the page end. A query
    // whose 48 result bytes end on page 1 probes only its first byte, which passes, and its
    // result bytes then reach the unlent tail inside the same page.
    constexpr uint64_t trimmedTail = imageBase + 2 * page - 32;

    void runTrimmedImage(void (*entry)(forge_rt_execution *)) {
        constexpr auto rw = FORGE_RT_READ | FORGE_RT_WRITE;
        std::array<uint8_t, page> initial;
        initial.fill(0xa5);
        const forge_rt_fragment fragment{0, page, initial.data()};
        const forge_rt_backing backing{page, nullptr, &fragment, 1};
        constexpr forge_rt_import imports[]{{"kernel32.dll", "VirtualQuery"}};
        const forge_rt_region_template row{imageBase + page, page - 32, 0, 0, rw};
        const forge_rt_section_protection section{page, page, rw};
        const forge_rt_artifact descriptor{FORGE_RT_PROTECTION_ARTIFACT_VERSION,
                                           imageBase,
                                           2 * page,
                                           0,
                                           0,
                                           &backing,
                                           1,
                                           &row,
                                           1,
                                           imports,
                                           std::size(imports),
                                           entry};
        const forge_rt_protection_artifact artifact{
            {{{{descriptor, "trimmed.exe"}, nullptr, 0}, nullptr, 0}, 3}, &section, 1};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &artifact.pe.functions.crt.named.artifact) ==
                FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    // An unsupported output byte inside the result keeps its result when staging the probed
    // first page could not allocate. The header page target is described the same with or
    // without staged realization. The page 1 target shares the probed page, and its
    // description is supported either way.
    void resultBytesPrecedence(forge_rt_execution *execution) {
        using forge::runtime::PageAccess;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &space = instance->addressSpace;
        constexpr auto output = trimmedTail - 16;
        constexpr forge_rt_memory_fault untouched{0xfeedface, 0x5a5a, 0xa5a5};
        const auto header = forge::runtime::queryImageRegion(space, imageBase);
        REQUIRE(header && header->access == PageAccess::ReadOnly);
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        uint64_t result = UINT64_MAX;
        forge_rt_memory_fault fault = untouched;
        const auto query = [&](uint64_t target, uint64_t destination, bool rejected) {
            result = UINT64_MAX;
            fault = untouched;
            rejectAllocations = rejected;
            const auto status =
                forge_rt_virtual_query(instance, thread, target, destination, 48, &result, &fault);
            rejectAllocations = false;
            return status;
        };
        const auto lastError = [&] {
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK);
            return error;
        };

        for (const auto target : {imageBase, imageBase + page}) {
            for (const bool rejected : {false, true}) {
                REQUIRE(query(target, output, rejected) == FORGE_RT_UNSUPPORTED_MEMORY_QUERY);
                REQUIRE(result == UINT64_MAX && sameFault(fault, untouched) && lastError() == 73);
                REQUIRE(memoryState(*instance) == before &&
                        pristine(guestBytes<16>(execution, output)));
            }
        }

        // Inside the row, the same page probe stages a realization. Rejecting its allocation
        // is ordinary exhaustion and changes nothing. The uninjected query succeeds.
        constexpr auto lent = imageBase + page;
        REQUIRE(query(imageBase, lent, true) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(result == UINT64_MAX && sameFault(fault, untouched) && lastError() == 73);
        REQUIRE(memoryState(*instance) == before && pristine(guestBytes<48>(execution, lent)));

        REQUIRE(query(imageBase, lent, false) == FORGE_RT_OK && result == 48);
        REQUIRE(sameFault(fault, untouched) && lastError() == 73);
        const auto bytes = guestBytes<48>(execution, lent);
        uint64_t base{}, size{};
        uint32_t protection{};
        std::memcpy(&base, bytes.data(), 8);
        std::memcpy(&size, bytes.data() + 24, 8);
        std::memcpy(&protection, bytes.data() + 36, 4);
        REQUIRE(base == imageBase && size == page && protection == 2);
        auto expected = before;
        // Only the row's bytes are lent, so only they are realized.
        expected.realized = {{space.backings().front().id.value, 0, page - 32 - 1}};
        REQUIRE(memoryState(*instance) == expected);
        returnToHost(execution);
    }

    // The image starts one page above the heap hint, with a writable first page. A heap block
    // that stops 32 bytes before its page end ends 48 result bytes in vacant memory. A longer
    // query length carries the probe on to the image's first page, which it stages.
    constexpr uint64_t adjacentImage = 0x11000;

    void nonImageOutputPrecedence(forge_rt_execution *execution) {
        using forge::runtime::PageAccess;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &space = instance->addressSpace;
        uint64_t heap{};
        REQUIRE(forge_rt_msvcrt_calloc(instance, thread, 1, page - 32, &heap) == FORGE_RT_OK);
        REQUIRE(heap + page == adjacentImage);
        const auto first = forge::runtime::queryImageRegion(space, adjacentImage);
        REQUIRE(first && first->access == PageAccess::ImageCopy);

        const auto output = heap + page - 48;
        constexpr forge_rt_memory_fault untouched{0xfeedface, 0x5a5a, 0xa5a5};
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        uint64_t result = UINT64_MAX;
        forge_rt_memory_fault fault = untouched;
        const auto query = [&](uint64_t target, bool rejected) {
            result = UINT64_MAX;
            fault = untouched;
            rejectAllocations = rejected;
            const auto status =
                forge_rt_virtual_query(instance, thread, target, output, 64, &result, &fault);
            rejectAllocations = false;
            return status;
        };
        const auto unchanged = [&] {
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK);
            const auto lent = guestBytes<16>(execution, output);
            return result == UINT64_MAX && error == 73 && memoryState(*instance) == before &&
                   std::ranges::all_of(lent, [](auto byte) { return byte == 0; }) &&
                   pristine(guestBytes<48>(execution, adjacentImage));
        };

        // A heap target has no image description that any realization could supply. Its
        // unsupported result precedes the distinct output fault, and staging the probe.
        for (const bool rejected : {false, true}) {
            REQUIRE(query(heap, rejected) == FORGE_RT_UNSUPPORTED_MEMORY_QUERY);
            REQUIRE(sameFault(fault, untouched) && unchanged());
        }

        // An image target is supported, so the output fault is reported. Whether an image
        // description is supported can depend on the probe, which the description reads while
        // it is still pending. The fault discards the probe, so it is decided before staging
        // and allocation failure leaves it unchanged. Neither outcome publishes anything.
        constexpr auto target = adjacentImage + 2 * page;
        const forge_rt_memory_fault ordinary{heap + page - 32, FORGE_RT_WRITE,
                                             FORGE_RT_FAULT_UNMAPPED};

        for (const bool rejected : {false, true}) {
            REQUIRE(query(target, rejected) == FORGE_RT_GUEST_FAULT);
            REQUIRE(sameFault(fault, ordinary) && unchanged());
        }

        returnToHost(execution);
    }

    // One page each: a loader page and an ordinary read-only page, a loader page that no probe
    // reaches, a fixed read-only page, then two ordinary writable pages. The heap block of
    // nonImageOutputPrecedence ends 32 bytes before the image, so a 64-byte query probe from
    // its last 48 bytes reaches only the first loader page.
    constexpr uint64_t probedLoaderPage = adjacentImage, readOnlySection = adjacentImage + page,
                       unreachedLoaderPage = adjacentImage + 2 * page,
                       fixedPage = adjacentImage + 3 * page,
                       protectOutput = adjacentImage + 4 * page,
                       executeTarget = adjacentImage + 5 * page;

    void runLoaderPrecedenceImage(void (*entry)(forge_rt_execution *)) {
        constexpr uint64_t size = 6 * page;
        constexpr uint32_t r = FORGE_RT_READ, rw = r | FORGE_RT_WRITE;
        constexpr uint32_t loader = rw | FORGE_RT_LOADER_MAY_WRITE;
        const std::vector<uint8_t> initial(size, 0xa5);
        const forge_rt_fragment fragment{0, size, initial.data()};
        const forge_rt_backing backing{size, nullptr, &fragment, 1};
        const forge_rt_region_template rows[]{{probedLoaderPage, page, 0, 0, rw},
                                              {readOnlySection, page, 0, page, r},
                                              {unreachedLoaderPage, page, 0, 2 * page, rw},
                                              {fixedPage, page, 0, 3 * page, r},
                                              {protectOutput, 2 * page, 0, 4 * page, rw}};
        const forge_rt_section_protection sections[]{
            {0, page, loader},
            {page, page, r},
            {2 * page, page, loader},
            {3 * page, page, r | FORGE_RT_FIXED_PROTECTION},
            {4 * page, 2 * page, rw}};
        const forge_rt_loader_pages loaderPages[]{{0, 0}, {2 * page, 2 * page}};
        constexpr forge_rt_import imports[]{{"msvcrt.dll", "__getmainargs"},
                                            {"kernel32.dll", "GetStartupInfoA"},
                                            {"kernel32.dll", "GetStartupInfoW"}};
        const forge_rt_artifact descriptor{FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION,
                                           adjacentImage,
                                           size,
                                           0,
                                           0,
                                           &backing,
                                           1,
                                           rows,
                                           std::size(rows),
                                           imports,
                                           std::size(imports),
                                           entry};
        const forge_rt_loader_pages_artifact artifact{
            {{{{{{descriptor, "loader.exe"}, nullptr, 0}, nullptr, 0}, 3},
              sections,
              std::size(sections)},
             0},
            loaderPages,
            std::size(loaderPages)};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(
                    process, &artifact.header.protection.pe.functions.crt.named.artifact) ==
                FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK &&
                result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    // Results that discard pending realization are decided before it is staged, so allocation
    // failure cannot replace them with exhaustion. Each call publishes nothing.
    void loaderTargetPrecedence(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &space = instance->addressSpace;
        uint64_t heap{};
        REQUIRE(forge_rt_msvcrt_calloc(instance, thread, 1, page - 32, &heap) == FORGE_RT_OK);
        REQUIRE(heap + page == adjacentImage);

        const auto output = heap + page - 48;
        constexpr forge_rt_memory_fault untouched{0xfeedface, 0x5a5a, 0xa5a5};
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        uint64_t result = UINT64_MAX;
        int32_t changed = -1;
        forge_rt_memory_fault fault = untouched;
        const auto unchanged = [&] {
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK);
            return result == UINT64_MAX && changed == -1 && error == 73 &&
                   memoryState(*instance) == before &&
                   pristine(guestBytes<48>(execution, probedLoaderPage)) &&
                   pristine(guestBytes<48>(execution, protectOutput));
        };
        const auto query = [&](uint64_t target, bool rejected) {
            fault = untouched;
            rejectAllocations = rejected;
            const auto status =
                forge_rt_virtual_query(instance, thread, target, output, 64, &result, &fault);
            rejectAllocations = false;
            return status;
        };

        // Neither description depends on the probe, which reaches only the first page.
        for (const auto target : {fixedPage, unreachedLoaderPage}) {
            for (const bool rejected : {false, true}) {
                REQUIRE(query(target, rejected) == FORGE_RT_UNSUPPORTED_MEMORY_QUERY);
                REQUIRE(sameFault(fault, untouched) && unchanged());
            }
        }

        // The pristine loader page has no supported description. The pending probe realizes
        // it, which makes it describable, so the output fault is reported.
        REQUIRE(!forge::runtime::queryImageRegion(space, probedLoaderPage));
        const forge_rt_memory_fault ordinary{heap + page - 32, FORGE_RT_WRITE,
                                             FORGE_RT_FAULT_UNMAPPED};

        for (const bool rejected : {false, true}) {
            REQUIRE(query(probedLoaderPage, rejected) == FORGE_RT_GUEST_FAULT);
            REQUIRE(sameFault(fault, ordinary) && unchanged());
        }

        // The old protection would realize the pristine output page, which allocates. An
        // execute request, a target without facts, an ineligible read-only section and a
        // pristine loader page are unsupported whatever the output realizes.
        const auto protect = [&](uint64_t target, uint32_t protection, bool rejected) {
            fault = untouched;
            rejectAllocations = rejected;
            const auto status = forge_rt_virtual_protect(instance, thread, target, 1, protection,
                                                         protectOutput, &changed, &fault);
            rejectAllocations = false;
            return status;
        };
        constexpr uint32_t execute = 0x10, readWrite = 4, readOnly = 2;
        const std::pair<uint64_t, uint32_t> discarded[]{{executeTarget, execute},
                                                        {heap, readWrite},
                                                        {readOnlySection, readWrite},
                                                        {unreachedLoaderPage, readWrite}};

        for (const auto &[target, protection] : discarded) {
            for (const bool rejected : {false, true}) {
                REQUIRE(protect(target, protection, rejected) ==
                        FORGE_RT_UNSUPPORTED_PAGE_PROTECTION);
                REQUIRE(sameFault(fault, untouched) && unchanged());
            }
        }

        // A supported change publishes the output, so its staging can still exhaust resources.
        REQUIRE(protect(executeTarget, readOnly, true) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(unchanged());
        REQUIRE(protect(executeTarget, readOnly, false) == FORGE_RT_OK && changed == 1);
        returnToHost(execution);
    }

    // One attempt of the mixed materialized and omitted query, in a fresh occurrence.
    struct MixedQuery {
        unsigned ordinal = 0; // The allocation to fail, or zero.
        uint64_t target = partialPage;
        bool failed = false;
        unsigned allocations = 0; // Allocations the call made, when nothing was failed.
    };

    thread_local MixedQuery *mixedQuery = nullptr;
    thread_local bool countAllocations = false;
    thread_local unsigned countedAllocations = 0;

    // The result bytes lie in the materialized second half of page 3. The 49-byte span probes
    // the start of page 4, which has no row.
    void mixedOmittedQuery(forge_rt_execution *execution) {
        using forge::runtime::PageAccess;
        auto &attempt = *mixedQuery;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &space = instance->addressSpace;
        constexpr auto output = omittedPage - 48;
        REQUIRE(space.realizedRanges().empty() && space.omittedRealizations().empty());
        REQUIRE(forge_rt_set_last_error(instance, thread, 73) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        const auto lastError = [&] {
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK);
            return error;
        };

        uint64_t result = UINT64_MAX;
        forge_rt_memory_fault fault{};
        countedAllocations = 0;
        countAllocations = true;
        failingAllocation = attempt.ordinal;
        const auto status =
            forge_rt_virtual_query(instance, thread, attempt.target, output, 49, &result, &fault);
        const auto pending = failingAllocation;
        failingAllocation = 0;
        countAllocations = false;

        if (attempt.ordinal != 0 && pending == 0) {
            // The injected failure was reached. The call published nothing.
            attempt.failed = true;
            REQUIRE(status == FORGE_RT_RESOURCE_EXHAUSTED && result == UINT64_MAX);
            REQUIRE(lastError() == 73 && memoryState(*instance) == before);
            REQUIRE(pristine(guestBytes<48>(execution, output)));
            returnToHost(execution);
            return;
        }

        attempt.allocations = countedAllocations;
        REQUIRE(status == FORGE_RT_OK);

        // The probe realized the bytes the partial row places on page 3, and page 4 as an
        // omitted page. Page 5 and every record stay as they were.
        const auto &views = space.views();
        const auto partial =
            std::ranges::find(views, partialPage + page / 2, &forge::runtime::View::start);
        REQUIRE(partial != views.end());
        auto expected = before;
        expected.realized = {
            {partial->backing.value, partial->offset, partial->offset + page / 2 - 1}};
        expected.omitted = {
            {space.allocationAt(omittedPage)->id.value, omittedPage, omittedPage + page - 1}};
        REQUIRE(memoryState(*instance) == expected);

        if (attempt.target == partialPage) {
            // The staged probe made pages 3 and 4 one private region for this same call.
            REQUIRE(result == 48 && lastError() == 73);
            std::array<uint8_t, 48> information{};
            const auto store = [&](size_t offset, auto value) {
                std::memcpy(information.data() + offset, &value, sizeof(value));
            };
            store(0, partialPage);
            store(8, imageBase);
            store(16, uint32_t{0x80});
            store(24, 2 * page);
            store(32, uint32_t{0x1000});
            store(36, uint32_t{4});
            store(40, uint32_t{0x1000000});
            REQUIRE(guestBytes<48>(execution, output) == information);
            const auto region = forge::runtime::queryImageRegion(space, partialPage);
            REQUIRE(region && region->access == PageAccess::ReadWrite && region->size == 2 * page);
        } else {
            // The invalid target fails after the probes, and still publishes their prefix.
            REQUIRE(result == 0 && lastError() == 87);
            REQUIRE(pristine(guestBytes<48>(execution, output)));
        }

        // Omitted native bytes stay inaccessible, and the pristine page stays pristine.
        forge_rt_invocation_token token{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &token) == FORGE_RT_OK);
        uint32_t word = 7;
        REQUIRE(forge_rt_read_guest(instance, thread, token, omittedPage, 4, &word, 4, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.address == omittedPage && fault.reason == FORGE_RT_FAULT_UNMAPPED);
        REQUIRE(forge_rt_write_guest(instance, thread, token, omittedPage, 4, &word, 4, &fault) ==
                    FORGE_RT_GUEST_FAULT &&
                fault.address == omittedPage && fault.reason == FORGE_RT_FAULT_UNMAPPED);
        const auto clean = forge::runtime::queryImageRegion(space, imageBase + 5 * page);
        REQUIRE(clean && clean->access == PageAccess::ImageCopy);
        returnToHost(execution);
    }

    MixedQuery runMixedQuery(MixedQuery attempt) {
        mixedQuery = &attempt;
        runPrecedenceImage(mixedOmittedQuery);
        mixedQuery = nullptr;
        return attempt;
    }

    // Fail each allocation of the successful call in turn, each in a fresh occurrence, so that
    // capacity retained by an earlier attempt cannot skip an injection point.
    void checkMixedOmittedQuery() {
        const auto reference = runMixedQuery({});
        REQUIRE(reference.allocations > 0);
        unsigned ordinal = 1;

        for (;; ++ordinal) {
            const auto attempt = runMixedQuery({ordinal});

            if (!attempt.failed) {
                break;
            }
        }

        REQUIRE(ordinal == reference.allocations + 1);
        runMixedQuery({0, UINT64_MAX});
    }

    constexpr uint64_t assignmentPages = 64;

    // A protection change whose output is a stack DWORD stages no realization, so its only
    // allocation is page-run capacity growth. The runs are driven to the capacity edge, where
    // the next split must grow, and exactly that growth is failed.
    void failAssignmentPreparation(forge_rt_execution *execution) {
        using forge::runtime::AddressSpaceTestAccess;
        using forge::runtime::PageAccess;
        constexpr auto output = FORGE_RT_STACK_BASE + 128;
        constexpr auto written = imageBase + (assignmentPages - 1) * page;
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &space = instance->addressSpace;
        forge_rt_invocation_token invocation{};
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_current_invocation(instance, thread, &invocation) == FORGE_RT_OK);

        // Realize the last page, so that unchanged realization is a meaningful observation.
        const uint32_t value = 73;
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, written, 4, &value, 4, &fault) ==
                FORGE_RT_OK);
        REQUIRE(space.realizedRanges().size() == 1);

        int32_t result = -1;
        const auto protect = [&](uint64_t address) {
            result = -1;
            return forge_rt_virtual_protect(instance, thread, address, 1, 2, output, &result,
                                            &fault);
        };
        const auto readOutput = [&] {
            uint32_t stored{};
            REQUIRE(forge_rt_read_guest(instance, thread, invocation, output, 4, &stored, 4,
                                        &fault) == FORGE_RT_OK);
            return stored;
        };
        const auto access = [&](uint64_t va) {
            const auto region = forge::runtime::queryImageRegion(space, va);
            REQUIRE(region.has_value());
            return region->access;
        };
        const auto capacity = [&] { return AddressSpaceTestAccess::runCapacity(space); };

        // Each read-only page between writable neighbours adds two runs within capacity. No
        // growth factor is assumed: the loop stops where two more runs no longer fit.
        auto target = imageBase + page;

        while (space.pageRuns().size() + 2 <= capacity()) {
            REQUIRE(target + 2 * page < written);
            REQUIRE(protect(target) == FORGE_RT_OK && result == 1);
            target += 2 * page;
        }

        REQUIRE(target + page < written && space.pageRuns().size() + 2 > capacity());

        // The edge loop left an old protection in the output. A sentinel distinguishes a
        // premature store of the same value.
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, output, 4, &value, 4, &fault) ==
                FORGE_RT_OK);
        const forge::runtime::PageInterval targetPage{target, target + page - 1};

        // Every observation is taken before injection is armed.
        REQUIRE(forge_rt_set_last_error(instance, thread, 71) == FORGE_RT_OK);
        const auto before = memoryState(*instance);
        const auto runCapacity = capacity();
        const auto dword = readOutput();
        const auto *marks = execution->stackMarks + (output - FORGE_RT_STACK_BASE);
        const std::array<uint8_t, 4> outputMarks{marks[0], marks[1], marks[2], marks[3]};
        const auto lastError = [&] {
            uint32_t error{};
            REQUIRE(forge_rt_get_last_error(instance, thread, &error) == FORGE_RT_OK);
            return error;
        };
        const auto sameMarks = [&] {
            return std::equal(outputMarks.begin(), outputMarks.end(), marks);
        };

        REQUIRE(dword == value);
        REQUIRE(access(target) == PageAccess::ImageCopy);
        REQUIRE(!space.deniedAccess(targetPage, FORGE_RT_WRITE));

        failingAllocation = 1;
        const auto failed = protect(target);
        const auto pending = failingAllocation;
        failingAllocation = 0;

        // Capacity is not part of the rollback contract, so it is not compared.
        REQUIRE(failed == FORGE_RT_RESOURCE_EXHAUSTED && pending == 0 && result == -1);
        REQUIRE(readOutput() == dword && sameMarks() && lastError() == 71);
        REQUIRE(memoryState(*instance) == before);
        REQUIRE(access(target) == PageAccess::ImageCopy);
        REQUIRE(!space.deniedAccess(targetPage, FORGE_RT_WRITE));

        // The uninjected retry makes exactly one allocation, and it grows the runs. So the
        // failure above was injected into assignment preparation.
        countedAllocations = 0;
        countAllocations = true;
        const auto retried = protect(target);
        countAllocations = false;

        REQUIRE(retried == FORGE_RT_OK && result == 1 && readOutput() == 8);
        REQUIRE(sameMarks() && lastError() == 71);
        REQUIRE(countedAllocations == 1 && capacity() > runCapacity);

        // The writable run around the target splits into three. Every other run and record,
        // including the realized last page, is as it was.
        auto expected = before;
        const auto containing = std::ranges::find_if(
            expected.runs, [&](const auto &run) { return run[0] <= target && target <= run[1]; });
        REQUIRE(containing != expected.runs.end());
        const auto split = *containing;
        REQUIRE(split[0] < target && target + page - 1 < split[1]);
        REQUIRE(split[4] == (FORGE_RT_READ | FORGE_RT_WRITE));
        const auto at = expected.runs.erase(containing);
        expected.runs.insert(at, {{split[0], target - 1, split[2], split[3], split[4]},
                                  {target, target + page - 1, split[2], split[3], FORGE_RT_READ},
                                  {target + page, split[1], split[2], split[3], split[4]}});
        REQUIRE(memoryState(*instance) == expected);

        REQUIRE(access(target - page) == PageAccess::ImageCopy);
        REQUIRE(access(target) == PageAccess::ReadOnly);
        REQUIRE(access(target + page) == PageAccess::ImageCopy);
        REQUIRE(space.deniedAccess(targetPage, FORGE_RT_WRITE) == target);
        returnToHost(execution);
    }

    // The shared replacement allocation functions consult this before every allocation.
    bool admissionRejects(std::size_t) {
        const bool published = publishedCount && *publishedCount == 1;
        const bool grown = grownHeap && grownHeap->size() != heapBlockCount;
        bool counted = false;

        if (failingAllocation != 0) {
            --failingAllocation;
            counted = failingAllocation == 0;
        }

        if (countAllocations) {
            ++countedAllocations;
        }

        return rejectAllocations || published || grown || counted;
    }
} // namespace

int main() {
    forge::test::setRejectionHook(admissionRejects);

    testRuntimeRetirement();
    checkStreamAllocation();
    checkAdmission(false);
    checkAdmission(true);
    checkProtectionAllocation(failProtectionAllocation);
    checkProtectionAllocation(failAssignmentPreparation, imageBase, assignmentPages);
    checkProtectionAllocation(failCriticalSectionAllocation);
    checkProtectionAllocation(failTlsExpansion<true>);
    checkProtectionAllocation(failTlsExpansion<false>);
    checkProtectionAllocation(failQueryAllocation);
    checkProtectionAllocation(queryOutsideWindowsAllocation, 0x1000);
    checkProtectionAllocation(queryOutsideWindowsAllocation, UINT64_C(0x7ffffffee000));
    checkProtectionAllocation(integerOutput);
    checkProtectionAllocation(mainArgsOutputs);
    constexpr auto aboveStack = FORGE_RT_STACK_BASE + FORGE_RT_STACK_SIZE;
    checkProtectionAllocation(startupOutputs<true>, aboveStack);
    checkProtectionAllocation(startupOutputs<false>, aboveStack);

    // Validation precedes every allocation of a checked transfer, a multi-output service and
    // a discarded output probe.
    runPrecedenceImage(checkedWritePrecedence);
    runPrecedenceImage(mainArgsPrecedence);
    runPrecedenceImage(argvPublication, std::span(&argvImport, 1));
    runPrecedenceImage(probePrecedence);
    runTrimmedImage(resultBytesPrecedence);
    checkProtectionAllocation(nonImageOutputPrecedence, adjacentImage);
    runLoaderPrecedenceImage(loaderTargetPrecedence);
    checkMixedOmittedQuery();

    // Failed publications consume no identity and move no heap placement.
    REQUIRE(admitHostImage(true) == admitHostImage(false));
    const auto admitted = admitAfterFailure(0);
    REQUIRE(admitted.backings.size() == 3 && admitted.views.size() == 3);

    // The index, backing, view and page-run reservations each fail once.
    for (unsigned ordinal = 1; ordinal <= 4; ++ordinal) {
        REQUIRE(admitAfterFailure(ordinal) == admitted);
    }

    HeapScenario control{false, {}}, injected{true, {}};

    for (auto *scenario : {&control, &injected}) {
        heapScenario = scenario;
        checkProtectionAllocation(heapPublication);
    }

    heapScenario = nullptr;
    REQUIRE(control.blocks.size() == 8 && control.blocks == injected.blocks);
}
