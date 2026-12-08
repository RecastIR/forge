#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

// Deterministic, test-only failure injection for the global allocation functions. Linking
// allocation_injection.cpp replaces every form of operator new and operator delete, including
// the array, nothrow and aligned forms, in that test executable only. The production archive
// has no seam: a runtime allocation fails exactly as it would when the host refuses it, by
// throwing std::bad_alloc or returning null from a nothrow form.
//
// Controls are thread-local, so a test thread fails only its own allocations. Ordinals count
// allocation attempts of the calling thread from one, from the last resetAllocationCount.
namespace forge::test {
    // One allocation that a recording thread attempted. A failed attempt has no block.
    struct AllocationRecord {
        uint64_t ordinal = 0;
        const void *block = nullptr;
        std::size_t size = 0;
        bool released = false;
    };

    // Called before every allocation attempt of this thread. Returning true fails it.
    using RejectionHook = bool (*)(std::size_t size);

    void setRejectionHook(RejectionHook hook) noexcept;

    // Fail every allocation of this thread while set.
    void rejectAllocations(bool rejected) noexcept;

    // Fail exactly the allocation with this ordinal, counted from the next one. Zero disarms.
    void failAllocation(uint64_t ordinal) noexcept;
    // Whether an armed failure has not been reached yet.
    bool injectionPending() noexcept;

    void resetAllocationCount() noexcept;
    uint64_t allocationCount() noexcept;

    // Record the attempts of this thread, and which recorded blocks have been released since.
    // A paused recording adds no attempt but still notes each release of a recorded block.
    void startRecording() noexcept;
    void pauseRecording() noexcept;
    // A copy of the attempts recorded so far. Call it while paused or disarmed.
    std::vector<AllocationRecord> recordedAllocations();
    std::vector<AllocationRecord> stopRecording();

    // Blocks allocated through the replaced functions and not yet released, by every thread.
    uint64_t liveAllocations() noexcept;
} // namespace forge::test
