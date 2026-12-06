#ifndef FORGE_TESTS_BACKING_STORAGE_HOST_MEMORY_H
#define FORGE_TESTS_BACKING_STORAGE_HOST_MEMORY_H

#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>

namespace forge::research {
    // What a native VM store asks the host to do with a host page that no longer serves any
    // committed guest page. None of them is a guest-visible event.
    enum class Reclaim : uint8_t { Retain, Free, FreeReusable, DontNeed };

    std::string_view reclaimName(Reclaim mode);
    std::optional<Reclaim> reclaimNamed(std::string_view name);

    // The one place the harness acquires and releases native memory. It counts every call and
    // can make a chosen acquisition fail, so transaction tests are deterministic. Stores borrow
    // a Host. It owns no memory: each store owns what it acquired and releases it through here.
    class Host {
      public:
        struct Counters {
            uint64_t acquisitions = 0; // Successful allocations and mappings.
            uint64_t releases = 0;     // Frees and unmappings.
            uint64_t protects = 0;     // Host protection changes in either direction.
            uint64_t advises = 0;
            uint64_t zeroedBytes = 0;
            // Successful steps that could have failed: acquisitions and enabling protects.
            uint64_t fallibleSteps = 0;
            // Bytes given host access by enable and taken back by disable.
            uint64_t enabledBytes = 0;
            uint64_t disabledBytes = 0;

            bool operator==(const Counters &) const = default;
        };

        Host();

        // The effective host page size, discovered at run time.
        uint64_t pageSize() const { return hostPage; }

        const Counters &counters() const { return counts; }

        // Acquired and not yet released allocations and mappings.
        uint64_t live() const { return counts.acquisitions - counts.releases; }

        // The next fallible step after `successes` further successful ones fails. Frees,
        // unmappings, disabling protects and advice are never made to fail.
        void failAfter(uint64_t successes);
        void neverFail();

        // Retired storage is poisoned under AddressSanitizer unless a negative control needs
        // to read it.
        void setPoisoning(bool enabled) { poisoning = enabled; }

        // Each acquisition returns null or false on failure and changes nothing.
        uint8_t *allocateAligned(size_t alignment, size_t bytes) noexcept;
        uint8_t *allocateZeroed(size_t bytes) noexcept;
        void release(uint8_t *bytes) noexcept;
        uint8_t *map(size_t bytes, bool accessible) noexcept;
        void unmap(uint8_t *bytes, size_t size) noexcept;
        bool enable(uint8_t *bytes, size_t size) noexcept;
        void disable(uint8_t *bytes, size_t size) noexcept;
        void advise(uint8_t *bytes, size_t size, Reclaim mode) noexcept;
        // Announces reuse of a range earlier advised FreeReusable.
        void reuse(uint8_t *bytes, size_t size) noexcept;
        // Decides and counts one acquisition made outside this class, such as a standard
        // container's. disown counts its release.
        bool admit() noexcept;

        void disown() noexcept { ++counts.releases; }

        void zero(uint8_t *bytes, size_t size) noexcept;
        // Mark storage that serves no committed guest page, and storage about to serve one.
        void retire(const uint8_t *bytes, size_t size) const noexcept;
        void revive(const uint8_t *bytes, size_t size) const noexcept;

      private:
        bool refuse() noexcept;

        uint64_t hostPage;
        Counters counts;
        uint64_t remainingSuccesses = UINT64_MAX;
        bool poisoning = true;
    };

    // Whole-process memory as the host reports it. A statistic the host does not provide is
    // recorded as unavailable and never estimated.
    struct TaskMemory {
        bool available = false;
        uint64_t virtualSize = 0;
        uint64_t residentSize = 0;
        uint64_t physicalFootprint = 0;
    };

    struct FaultCount {
        bool available = false;
        uint64_t faults = 0;
    };

    struct MallocUse {
        bool available = false;
        uint64_t inUse = 0;
        uint64_t allocated = 0;
    };

    struct Residency {
        bool available = false;
        uint64_t residentHostPages = 0;
    };

    TaskMemory taskMemory();
    FaultCount faultCount();
    MallocUse mallocUse();
    // How many host pages of a host-page-aligned range are resident, by mincore.
    Residency residency(const uint8_t *bytes, size_t size, uint64_t hostPage);
} // namespace forge::research

#endif
