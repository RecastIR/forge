#ifndef FORGE_TESTS_REGION_CACHE_TRACES_H
#define FORGE_TESTS_REGION_CACHE_TRACES_H

#include "access.h"

#include <cstdint>
#include <string>
#include <vector>

namespace forge::research {
    // A small deterministic generator (splitmix64). Seeds are recorded with every result.
    class SplitMix {
      public:
        explicit SplitMix(uint64_t seed) : state(seed) {}

        uint64_t next();

        uint64_t below(uint64_t bound) { return next() % bound; }

      private:
        uint64_t state;
    };

    enum class OpKind : uint8_t { Map, Protect, Unmap, Load, Store };

    // One trace step. Map uses size, permissions and value (the fill tag). Protect uses
    // permissions. Load and Store use width, and Store writes value. Absolute operations,
    // such as the overflow probes near UINT64_MAX, keep their address when a trace is rebased.
    struct Op {
        OpKind kind;
        uint64_t address;
        uint64_t size = 0;
        uint32_t permissions = 0;
        uint32_t width = 0;
        uint64_t value = 0;
        bool absolute = false;
    };

    constexpr Op mapOp(uint64_t guest, uint64_t size, uint32_t permissions, uint64_t tag) {
        return {OpKind::Map, guest, size, permissions, 0, tag};
    }

    constexpr Op protectOp(uint64_t guest, uint32_t permissions) {
        return {OpKind::Protect, guest, 0, permissions};
    }

    constexpr Op unmapOp(uint64_t guest) { return {OpKind::Unmap, guest}; }

    constexpr Op loadOp(uint64_t address, uint32_t width) {
        return {OpKind::Load, address, 0, 0, width};
    }

    constexpr Op storeOp(uint64_t address, uint32_t width, uint64_t value) {
        return {OpKind::Store, address, 0, 0, width, value};
    }

    constexpr Op absoluteOp(Op op) {
        op.absolute = true;
        return op;
    }

    struct Trace {
        std::string name;
        uint64_t seed = 0;
        std::vector<Op> ops;
    };

    // Distinguishable initial contents. They depend only on the tag, never on the address,
    // so a rebased trace loads the same values.
    std::vector<uint8_t> fillBytes(uint64_t tag, uint64_t size);

    // Accesses at a region's first byte, its final valid offset, one past it and one byte
    // before the region, for every supported width.
    void appendEdgeProbes(std::vector<Op> &ops, uint64_t guest, uint64_t size);
    // Probes at the top of the guest address space. They are absolute.
    void appendOverflowProbes(std::vector<Op> &ops);

    // Scripted region boundaries: final valid and first invalid bytes for every width,
    // abutting and separated regions, read-only neighbors and overflow probes.
    Trace boundaryTrace(uint64_t base);
    // Scripted mapping changes between accesses: narrowing after a writable hit, no-access,
    // removal, replacement at the same VA and shrinking replacement.
    Trace invalidationTrace(uint64_t base);
    // A seeded layout and access stream biased toward region boundaries, with a mapping
    // change every few hundred operations.
    Trace randomTrace(uint64_t seed, uint64_t base, size_t accesses);
    // Every relocatable address moves by delta. Fault addresses move with it.
    Trace rebase(const Trace &trace, uint64_t delta, const std::string &suffix);

    // Generate boundary-biased accesses over the supplied live ranges [guest, guest + size).
    struct LiveRange {
        uint64_t guest;
        uint64_t size;
    };

    Op randomAccess(SplitMix &random, const std::vector<LiveRange> &ranges);
} // namespace forge::research

#endif
