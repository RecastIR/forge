#pragma once

#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

// Deterministic, test-only failure injection at the host memory backend. A test executable that
// links native_injection.cpp also compiles its own copy of the backend source with mmap, munmap
// and sysconf renamed to the substitutes defined here, so the archive's copy is never linked.
// The production archive has no seam: a refused mapping fails exactly as the host refuses it.
//
// The substitutes pass through to the host unless a control says otherwise. They record every
// mapping without allocating, so they never consume an allocation-injection ordinal. Ordinals
// count native acquisition attempts from one, from the last resetNativeCount. The controls are
// process-wide: only one test thread may use the backend at a time.
namespace forge::test {
    // One mapping that the backend acquired.
    struct NativeMappingRecord {
        uint64_t ordinal = 0;
        const void *start = nullptr;
        std::size_t extent = 0;
        bool released = false;
        // The backend asked to release it and an injected refusal kept it mapped.
        bool abandoned = false;
    };

    // Fail exactly the acquisition with this ordinal, counted from the next one, with this
    // errno. Zero disarms.
    void failNativeAcquisition(uint64_t ordinal, int error = ENOMEM) noexcept;
    // Whether an armed acquisition failure has not been reached yet.
    bool nativeInjectionPending() noexcept;

    // Refuse exactly the release with this ordinal, counted from the next one, with EINVAL and
    // without unmapping. Zero disarms. releaseAbandonedMappings returns such ranges afterwards.
    void failNativeRelease(uint64_t ordinal) noexcept;
    bool nativeReleaseFailurePending() noexcept;

    // Report this value from sysconf(_SC_PAGESIZE) instead of the host's, or the host's again.
    // A test may only report a power of two that does not exceed the real host page, or an
    // invalid value.
    void overrideHostPageSize(std::optional<long> reported) noexcept;
    // The real host page size, read without the override.
    uint64_t realHostPageSize() noexcept;

    void resetNativeCount() noexcept;
    // Acquisition attempts since the last reset, including failed ones.
    uint64_t nativeAcquisitionCount() noexcept;
    // Release attempts since the last reset, including refused ones.
    uint64_t nativeReleaseCount() noexcept;

    // Mappings acquired through the backend and neither released nor abandoned, by every test.
    uint64_t liveNativeMappings() noexcept;
    // Abandoned mappings that releaseAbandonedMappings has not yet returned.
    uint64_t abandonedNativeMappings() noexcept;
    // Return every abandoned range to the host, so that a test ends with an exact balance.
    void releaseAbandonedMappings() noexcept;

    // Every mapping acquired since the process started, in acquisition order.
    std::vector<NativeMappingRecord> nativeMappings();
} // namespace forge::test
