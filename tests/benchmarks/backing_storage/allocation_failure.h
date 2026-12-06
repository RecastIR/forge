#ifndef FORGE_TESTS_BACKING_STORAGE_ALLOCATION_FAILURE_H
#define FORGE_TESTS_BACKING_STORAGE_ALLOCATION_FAILURE_H

#include <cstdint>

// Deterministic failure of ordinary allocations, so transaction tests can fail bookkeeping the
// way Host::failAfter fails native acquisitions. The harness replaces the global allocation
// functions to do it. While no failure is set, an allocation costs one extra comparison.
//
// The state is process-wide and unsynchronized. The harness runs on one thread.
namespace forge::research {
    // Every throwing allocation after `successes` further successful ones throws
    // std::bad_alloc, until neverFailAllocation. Nothrow forms then return null.
    void failAllocationAfter(uint64_t successes) noexcept;
    void neverFailAllocation() noexcept;
    // Successful allocations since the last failAllocationAfter.
    uint64_t allocationsSinceArmed() noexcept;
} // namespace forge::research

#endif
