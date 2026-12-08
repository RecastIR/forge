#pragma once

#include "../../runtime/src/core/address_space.h"

#include <cstddef>
#include <cstdint>
#include <limits>

// The address space befriends this type, and this header alone defines it. Tests use it for
// states no production operation reaches: identity exhaustion, a commit ceiling changed after
// publication, and the private run capacity that a failure-injection precondition depends on.
namespace forge::runtime {
    struct AddressSpaceTestAccess {
        static void leaveIdentities(AddressSpace &space, uint64_t remaining) {
            space.lastIdentity = std::numeric_limits<uint64_t>::max() - remaining;
        }

        static void leaveBackingIdentities(AddressSpace &space, uint64_t remaining) {
            space.lastBacking = std::numeric_limits<uint64_t>::max() - remaining;
        }

        // Unlike setCommitLimit, this may lower the ceiling below the current account.
        static void limitCommitment(AddressSpace &space, uint64_t limit) { space.ceiling = limit; }

        static size_t runCapacity(const AddressSpace &space) { return space.runRecords.capacity(); }
    };
} // namespace forge::runtime
