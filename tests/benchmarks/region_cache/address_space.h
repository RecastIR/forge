#ifndef FORGE_TESTS_REGION_CACHE_ADDRESS_SPACE_H
#define FORGE_TESTS_REGION_CACHE_ADDRESS_SPACE_H

#include "access.h"

#include <cstdint>
#include <span>
#include <vector>

namespace forge::research {
    // One mapped guest range with a uniform permission class and contiguous native bytes.
    // In this profile a region is also one effective access run.
    struct Region {
        uint64_t guest;
        uint64_t size;
        uint32_t permissions;
        uint8_t *native; // Borrowed. The owner keeps the bytes live while they are mapped.
    };

    // The general path's answer: either the single region that covers the whole scalar,
    // or the failure that the declared profile requires.
    struct Resolution {
        Failure failure;
        const Region *region = nullptr;
    };

    // The research mapping table: a sorted, disjoint vector searched with one binary search.
    // Every mapping change, including widening, publishes a new revision. Space identities
    // and revisions are never recycled within a harness process.
    class AddressSpace {
      public:
        AddressSpace();

        uint64_t id() const { return spaceId; }

        uint64_t revision() const { return mappingRevision; }

        std::span<const Region> regions() const { return table; }

        // Each operation returns false and leaves the table unchanged for a rejected request.
        bool map(uint64_t guest, uint64_t size, uint32_t permissions, uint8_t *native);
        bool protect(uint64_t guest, uint32_t permissions);
        bool unmap(uint64_t guest);

        // The region whose bytes include address, or null.
        const Region *find(uint64_t address) const;
        // Classify a scalar access exactly as the declared profile requires.
        Resolution resolve(uint64_t address, uint32_t width, uint32_t access) const;

      private:
        Failure classifyCrossing(const Region &first, uint64_t address, uint32_t width,
                                 uint32_t access) const;
        Region *findStart(uint64_t guest);

        uint64_t spaceId;
        uint64_t mappingRevision = 1;
        std::vector<Region> table;
    };
} // namespace forge::research

#endif
