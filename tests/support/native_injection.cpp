#include "native_injection.h"

#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <sys/mman.h>
#include <sys/types.h>
#include <unistd.h>

namespace forge::test {
    namespace {
        // Recording must not allocate, so that an allocation-injection sweep counts the same
        // ordinals with and without the seam. A test that maps more than this aborts.
        constexpr std::size_t recordCapacity = 4096;

        struct State {
            std::mutex mutex;
            std::array<NativeMappingRecord, recordCapacity> records{};
            std::size_t count = 0;
            uint64_t failing = 0; // Remaining acquisition attempts until the failure, or zero.
            int failure = ENOMEM;
            uint64_t refusing = 0; // Remaining release attempts until the refusal, or zero.
            uint64_t acquisitions = 0;
            uint64_t releases = 0;
            std::optional<long> pageSize;
        };

        State &state() {
            static State instance;
            return instance;
        }

        [[noreturn]] void defect(const char *message, const void *start, std::size_t extent) {
            std::fprintf(stderr, "native_injection: %s: %p, %zu bytes\n", message, start, extent);
            std::abort();
        }

        // Count down an armed control. The attempt that brings it to zero is the one it fails.
        bool reached(uint64_t &remaining) {
            if (remaining == 0) {
                return false;
            }

            --remaining;
            return remaining == 0;
        }
    } // namespace

    void failNativeAcquisition(uint64_t ordinal, int error) noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        current.failing = ordinal;
        current.failure = error;
    }

    bool nativeInjectionPending() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        return current.failing != 0;
    }

    void failNativeRelease(uint64_t ordinal) noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        current.refusing = ordinal;
    }

    bool nativeReleaseFailurePending() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        return current.refusing != 0;
    }

    void overrideHostPageSize(std::optional<long> reported) noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        current.pageSize = reported;
    }

    uint64_t realHostPageSize() noexcept { return static_cast<uint64_t>(::sysconf(_SC_PAGESIZE)); }

    void resetNativeCount() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        current.acquisitions = 0;
        current.releases = 0;
    }

    uint64_t nativeAcquisitionCount() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        return current.acquisitions;
    }

    uint64_t nativeReleaseCount() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        return current.releases;
    }

    uint64_t liveNativeMappings() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        uint64_t live = 0;

        for (std::size_t i = 0; i < current.count; ++i) {
            const auto &record = current.records[i];
            live += !record.released && !record.abandoned ? 1 : 0;
        }

        return live;
    }

    uint64_t abandonedNativeMappings() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        uint64_t abandoned = 0;

        for (std::size_t i = 0; i < current.count; ++i) {
            const auto &record = current.records[i];
            abandoned += record.abandoned && !record.released ? 1 : 0;
        }

        return abandoned;
    }

    void releaseAbandonedMappings() noexcept {
        auto &current = state();
        const std::lock_guard lock(current.mutex);

        for (std::size_t i = 0; i < current.count; ++i) {
            auto &record = current.records[i];

            if (!record.abandoned || record.released) {
                continue;
            }

            if (::munmap(const_cast<void *>(record.start), record.extent) != 0) {
                defect("an abandoned range could not be returned", record.start, record.extent);
            }

            record.released = true;
        }
    }

    std::vector<NativeMappingRecord> nativeMappings() {
        auto &current = state();
        const std::lock_guard lock(current.mutex);
        return {current.records.begin(),
                current.records.begin() + static_cast<std::ptrdiff_t>(current.count)};
    }
} // namespace forge::test

using forge::test::NativeMappingRecord;

extern "C" void *forgeTestMap(void *address, size_t length, int protection, int flags, int fd,
                              off_t offset) {
    auto &current = forge::test::state();
    const std::lock_guard lock(current.mutex);
    ++current.acquisitions;

    if (forge::test::reached(current.failing)) {
        errno = current.failure;
        return MAP_FAILED;
    }

    void *start = ::mmap(address, length, protection, flags, fd, offset);

    if (start == MAP_FAILED) {
        return MAP_FAILED;
    }

    if (current.count == forge::test::recordCapacity) {
        forge::test::defect("too many mappings to record", start, length);
    }

    current.records[current.count] = {current.acquisitions, start, length, false, false};
    ++current.count;
    return start;
}

extern "C" int forgeTestUnmap(void *address, size_t length) {
    auto &current = forge::test::state();
    const std::lock_guard lock(current.mutex);
    ++current.releases;
    NativeMappingRecord *found = nullptr;

    for (std::size_t i = current.count; i-- > 0;) {
        auto &record = current.records[i];

        if (record.start == address && !record.released && !record.abandoned) {
            found = &record;
            break;
        }
    }

    // The backend may only return an exact range that it still owns. Anything else is a
    // duplicate or partial retirement.
    if (!found) {
        forge::test::defect("released a range the backend does not own", address, length);
    }

    if (found->extent != length) {
        forge::test::defect("released a range of another extent", address, length);
    }

    if (forge::test::reached(current.refusing)) {
        found->abandoned = true;
        errno = EINVAL;
        return -1;
    }

    if (::munmap(address, length) != 0) {
        forge::test::defect("the host refused an owned range", address, length);
    }

    found->released = true;
    return 0;
}

extern "C" long forgeTestSysconf(int name) {
    auto &current = forge::test::state();
    const std::lock_guard lock(current.mutex);

    if (name == _SC_PAGESIZE && current.pageSize) {
        return *current.pageSize;
    }

    return ::sysconf(name);
}
