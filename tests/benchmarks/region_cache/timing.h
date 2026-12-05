#ifndef FORGE_TESTS_REGION_CACHE_TIMING_H
#define FORGE_TESTS_REGION_CACHE_TIMING_H

#include <cstdint>
#include <span>
#include <string_view>

namespace forge::research {
    enum class Family : uint8_t { Sequential, Chase, Alternating, Mutation, ImageWrite };
    enum class Mutation : uint8_t { None, Replace, Protect };

    // Candidate selection bits. Each case names the candidates whose semantics it can compare.
    constexpr uint32_t nativeBit = 0x001U;
    constexpr uint32_t productionBit = 0x002U;
    constexpr uint32_t lookupBit = 0x004U;
    constexpr uint32_t checkedBit = 0x008U;
    constexpr uint32_t scopedBit = 0x010U;
    constexpr uint32_t lockedBit = 0x020U;
    constexpr uint32_t lastRunBit = 0x040U;
    constexpr uint32_t assoc4Bit = 0x080U;
    constexpr uint32_t assoc8Bit = 0x100U;
    constexpr uint32_t assoc16Bit = 0x200U;

    struct CaseSpec {
        std::string_view id;
        Family family;
        bool write;
        uint32_t regions;    // Working regions accessed by the workload.
        uint64_t regionSize; // Bytes per working region.
        uint32_t live;       // Research-mapped regions, including 64-byte background blocks.
        Mutation mutation;
        uint32_t candidates;
        uint64_t accesses; // Target guest accesses per timed sample.
    };

    std::span<const CaseSpec> caseCatalog();
    const CaseSpec *findCase(std::string_view id);
    void listCases();

    // Run warm-up and samples for every candidate of the case in this process.
    bool timeCase(const CaseSpec &spec, uint32_t process, uint32_t samples);
    // Statistics builds only: one counted pass per candidate.
    bool collectStats(const CaseSpec &spec);
} // namespace forge::research

#endif
