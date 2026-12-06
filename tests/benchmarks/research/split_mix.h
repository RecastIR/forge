#ifndef FORGE_TESTS_RESEARCH_SPLIT_MIX_H
#define FORGE_TESTS_RESEARCH_SPLIT_MIX_H

#include <cstdint>

namespace forge::research {
    // A small deterministic generator (splitmix64). Seeds are recorded with every result.
    class SplitMix {
      public:
        explicit SplitMix(uint64_t seed) : state(seed) {}

        uint64_t next() {
            state += 0x9e3779b97f4a7c15ULL;
            uint64_t mixed = state;
            mixed = (mixed ^ (mixed >> 30U)) * 0xbf58476d1ce4e5b9ULL;
            mixed = (mixed ^ (mixed >> 27U)) * 0x94d049bb133111ebULL;
            return mixed ^ (mixed >> 31U);
        }

        uint64_t below(uint64_t bound) { return next() % bound; }

      private:
        uint64_t state;
    };
} // namespace forge::research

#endif
