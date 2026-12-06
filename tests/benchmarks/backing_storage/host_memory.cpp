#include "host_memory.h"

#include <mach/mach.h>
#include <malloc/malloc.h>
#include <sys/mman.h>
#include <unistd.h>

#include <array>
#include <cstdlib>
#include <cstring>
#include <vector>

#if defined(__has_feature)
#if __has_feature(address_sanitizer)
#define FORGE_RESEARCH_ASAN 1
#endif
#endif

#ifdef FORGE_RESEARCH_ASAN
#include <sanitizer/asan_interface.h>
#endif

namespace forge::research {
    namespace {
        struct ReclaimEntry {
            Reclaim mode;
            std::string_view name;
            int advice;
        };

        constexpr std::array<ReclaimEntry, 4> reclaimModes{{
            {Reclaim::Retain, "retain", 0},
            {Reclaim::Free, "madv-free", MADV_FREE},
            {Reclaim::FreeReusable, "madv-free-reusable", MADV_FREE_REUSABLE},
            {Reclaim::DontNeed, "madv-dontneed", MADV_DONTNEED},
        }};

        // Every enumerator has an entry, so the search cannot fail for a valid mode.
        const ReclaimEntry &entry(Reclaim mode) noexcept {
            for (const ReclaimEntry &candidate : reclaimModes) {
                if (candidate.mode == mode) {
                    return candidate;
                }
            }

            std::abort();
        }
    } // namespace

    std::string_view reclaimName(Reclaim mode) { return entry(mode).name; }

    std::optional<Reclaim> reclaimNamed(std::string_view name) {
        for (const ReclaimEntry &candidate : reclaimModes) {
            if (candidate.name == name) {
                return candidate.mode;
            }
        }

        return std::nullopt;
    }

    Host::Host() : hostPage(static_cast<uint64_t>(sysconf(_SC_PAGESIZE))) {}

    void Host::failAfter(uint64_t successes) { remainingSuccesses = successes; }

    void Host::neverFail() { remainingSuccesses = UINT64_MAX; }

    bool Host::refuse() noexcept {
        if (remainingSuccesses == UINT64_MAX) {
            return false;
        }

        if (remainingSuccesses == 0) {
            return true;
        }

        --remainingSuccesses;
        return false;
    }

    bool Host::admit() noexcept {
        if (refuse()) {
            return false;
        }

        ++counts.acquisitions;
        ++counts.fallibleSteps;
        return true;
    }

    uint8_t *Host::allocateAligned(size_t alignment, size_t bytes) noexcept {
        if (refuse()) {
            return nullptr;
        }

        auto *result = static_cast<uint8_t *>(std::aligned_alloc(alignment, bytes));

        if (result != nullptr) {
            ++counts.acquisitions;
            ++counts.fallibleSteps;
        }

        return result;
    }

    uint8_t *Host::allocateZeroed(size_t bytes) noexcept {
        if (refuse()) {
            return nullptr;
        }

        auto *result = static_cast<uint8_t *>(std::calloc(1, bytes));

        if (result != nullptr) {
            ++counts.acquisitions;
            ++counts.fallibleSteps;
        }

        return result;
    }

    void Host::release(uint8_t *bytes) noexcept {
        std::free(bytes);
        ++counts.releases;
    }

    uint8_t *Host::map(size_t bytes, bool accessible) noexcept {
        if (refuse()) {
            return nullptr;
        }

        const int protection = accessible ? PROT_READ | PROT_WRITE : PROT_NONE;
        void *result = mmap(nullptr, bytes, protection, MAP_ANON | MAP_PRIVATE, -1, 0);

        if (result == MAP_FAILED) {
            return nullptr;
        }

        ++counts.acquisitions;
        ++counts.fallibleSteps;
        return static_cast<uint8_t *>(result);
    }

    void Host::unmap(uint8_t *bytes, size_t size) noexcept {
        // Unmapping a range this harness mapped cannot fail. A failure would mean the store's
        // bookkeeping is wrong, and continuing would hide it.
        if (munmap(bytes, size) != 0) {
            std::abort();
        }

        ++counts.releases;
    }

    bool Host::enable(uint8_t *bytes, size_t size) noexcept {
        if (refuse()) {
            return false;
        }

        if (mprotect(bytes, size, PROT_READ | PROT_WRITE) != 0) {
            return false;
        }

        ++counts.protects;
        ++counts.fallibleSteps;
        counts.enabledBytes += size;
        return true;
    }

    void Host::disable(uint8_t *bytes, size_t size) noexcept {
        // Removing access is part of rollback and retirement, so it must not fail silently.
        if (mprotect(bytes, size, PROT_NONE) != 0) {
            std::abort();
        }

        ++counts.protects;
        counts.disabledBytes += size;
    }

    void Host::advise(uint8_t *bytes, size_t size, Reclaim mode) noexcept {
        if (mode == Reclaim::Retain) {
            return;
        }

        // Advice is a hint. Its result changes no guest state, so a refusal is only counted.
        if (madvise(bytes, size, entry(mode).advice) == 0) {
            ++counts.advises;
        }
    }

    void Host::reuse(uint8_t *bytes, size_t size) noexcept {
        if (madvise(bytes, size, MADV_FREE_REUSE) == 0) {
            ++counts.advises;
        }
    }

    void Host::zero(uint8_t *bytes, size_t size) noexcept {
        std::memset(bytes, 0, size);
        counts.zeroedBytes += size;
    }

#ifdef FORGE_RESEARCH_ASAN
    void Host::retire(const uint8_t *bytes, size_t size) const noexcept {
        if (poisoning) {
            ASAN_POISON_MEMORY_REGION(bytes, size);
        }
    }

    void Host::revive(const uint8_t *bytes, size_t size) const noexcept {
        ASAN_UNPOISON_MEMORY_REGION(bytes, size);
    }
#else
    void Host::retire(const uint8_t *, size_t) const noexcept {}

    void Host::revive(const uint8_t *, size_t) const noexcept {}
#endif

    TaskMemory taskMemory() {
        task_vm_info_data_t info{};
        mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
        const kern_return_t status =
            task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&info), &count);

        if (status != KERN_SUCCESS) {
            return {};
        }

        return {true, info.virtual_size, info.resident_size, info.phys_footprint};
    }

    FaultCount faultCount() {
        task_events_info_data_t info{};
        mach_msg_type_number_t count = TASK_EVENTS_INFO_COUNT;
        const kern_return_t status = task_info(mach_task_self(), TASK_EVENTS_INFO,
                                               reinterpret_cast<task_info_t>(&info), &count);

        if (status != KERN_SUCCESS || info.faults < 0) {
            return {};
        }

        return {true, static_cast<uint64_t>(info.faults)};
    }

    MallocUse mallocUse() {
        malloc_statistics_t statistics{};
        malloc_zone_statistics(nullptr, &statistics);
        return {true, statistics.size_in_use, statistics.size_allocated};
    }

    Residency residency(const uint8_t *bytes, size_t size, uint64_t hostPage) {
        std::vector<char> states(size / hostPage);

        if (mincore(bytes, size, states.data()) != 0) {
            return {};
        }

        uint64_t resident = 0;

        for (const char state : states) {
            resident += (static_cast<unsigned char>(state) & MINCORE_INCORE) != 0 ? 1 : 0;
        }

        return {true, resident};
    }
} // namespace forge::research
