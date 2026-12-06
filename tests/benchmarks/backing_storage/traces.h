#ifndef FORGE_TESTS_BACKING_STORAGE_TRACES_H
#define FORGE_TESTS_BACKING_STORAGE_TRACES_H

#include "model.h"

#include <cstdint>
#include <string>
#include <vector>

namespace forge::research {
    enum class OpKind : uint8_t {
        Reserve,
        Commit,
        Protect,
        Decommit,
        Release,
        Load,
        Store,
        Span, // permissions is the access, size the byte limit.
        Written,
        Capture,    // Resolve a view at address into slot.
        Validate,   // Whether slot's view is still valid.
        Borrow,     // Pin the backing of slot's view.
        ReadBorrow, // Read 8 bytes through slot's borrowed native pointer.
        EndBorrow,
    };

    struct Op {
        OpKind kind;
        uint64_t address = 0;
        uint64_t size = 0;
        uint32_t permissions = 0;
        uint32_t width = 0;
        uint64_t value = 0;
        uint32_t slot = 0;
    };

    struct Trace {
        std::string name;
        uint64_t seed = 0;
        std::vector<Op> ops;
    };

    std::string_view opName(OpKind kind);

    // The scripted conformance scenarios, each built at the given guest base. `largeBytes` is
    // the size of the untouched reservation.
    std::vector<Trace> scriptedTraces(uint64_t base, uint64_t largeBytes);
    // Sixteen adjacent guest pages with different commitment and permission states, with
    // interior pages decommitted and recommitted. Sixteen pages span one 64 KiB chunk and
    // several host pages of any supported size.
    Trace mixedPageGroup(uint64_t base);
    // A seeded stream of mutations and boundary-biased accesses over a small set of
    // allocations.
    Trace randomTrace(uint64_t seed, uint64_t base, size_t steps);
    // Every guest address moves by delta.
    Trace rebase(const Trace &trace, uint64_t delta, const std::string &suffix);
} // namespace forge::research

#endif
