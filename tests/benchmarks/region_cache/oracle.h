#ifndef FORGE_TESTS_REGION_CACHE_ORACLE_H
#define FORGE_TESTS_REGION_CACHE_ORACLE_H

#include "access.h"

#include <cstdint>
#include <span>
#include <vector>

namespace forge::research {
    // A deliberately simple reference for the declared profile. It owns byte arrays and
    // examines every byte of an access with a linear scan. It shares no lookup, range or
    // cache code with the candidates.
    class Oracle {
      public:
        struct Mapping {
            uint64_t guest;
            std::vector<uint8_t> bytes;
            uint32_t permissions;
        };

        void map(uint64_t guest, std::span<const uint8_t> initial, uint32_t permissions);
        void protect(uint64_t guest, uint32_t permissions);
        void unmap(uint64_t guest);

        Outcome load(uint64_t address, uint32_t width) const;
        Outcome store(uint64_t address, uint32_t width, uint64_t value);

        const std::vector<Mapping> &mappings() const { return live; }

      private:
        // The mapping index of every byte, or the failure at the first byte that fails.
        Failure check(uint64_t address, uint32_t width, uint32_t access,
                      std::vector<size_t> &owners) const;
        Mapping &startingAt(uint64_t guest);

        std::vector<Mapping> live;
    };
} // namespace forge::research

#endif
