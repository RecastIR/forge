#ifndef FORGE_TESTS_BACKING_STORAGE_MODEL_H
#define FORGE_TESTS_BACKING_STORAGE_MODEL_H

#include <forge/process.h>
#include <forge/runtime.h>

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

// Shared vocabulary for the MEM.1b.2 research harness. Guest state is expressed in 4 KiB guest
// pages and never in host pages or backing chunks.
namespace forge::research {
    constexpr uint64_t guestPage = FORGE_RT_GUEST_PAGE_SIZE;
    constexpr uint64_t guestLimit = UINT64_C(1) << 47U; // One past the highest user VA.
    constexpr uint32_t readAccess = FORGE_RT_READ;
    constexpr uint32_t writeAccess = FORGE_RT_WRITE;
    constexpr uint32_t readWrite = FORGE_RT_READ | FORGE_RT_WRITE;
    constexpr uint32_t maxScalarWidth = 8;

    // Rejected is an invalid request. Busy is a commit that would need storage a borrower still
    // holds. HostFailure is a failed native acquisition. All three leave guest state unchanged.
    enum class Status : uint8_t { Ok, Rejected, Busy, HostFailure, Fault };

    // Why one guest byte is inaccessible, in the order the declared profile checks them.
    enum class FaultReason : uint8_t { None, Unmapped, NotCommitted, Protection };

    // The observable result of one operation. A fault names its first failing guest byte.
    struct Outcome {
        Status status = Status::Ok;
        FaultReason reason = FaultReason::None;
        uint64_t address = 0;
        uint64_t value = 0;

        bool operator==(const Outcome &) const = default;
    };

    constexpr Outcome faultAt(uint64_t address, FaultReason reason) {
        return {Status::Fault, reason, address, 0};
    }

    constexpr Outcome statusOnly(Status status) { return {status, FaultReason::None, 0, 0}; }

    // Guest pages [first, first + count), numbered by guest address / guestPage.
    // Make room for `extra` more elements without failing later, growing geometrically. Asking
    // for the exact size on every operation would reallocate on every operation.
    template <typename T> void reserveExtra(std::vector<T> &items, size_t extra) {
        const size_t needed = items.size() + extra;

        if (needed > items.capacity()) {
            items.reserve(std::max(needed, items.capacity() * 2));
        }
    }

    struct PageRun {
        uint64_t first;
        uint64_t count;

        bool operator==(const PageRun &) const = default;
    };

    constexpr uint64_t pageOf(uint64_t address) { return address / guestPage; }

    constexpr uint64_t addressOf(uint64_t page) { return page * guestPage; }
} // namespace forge::research

#endif
