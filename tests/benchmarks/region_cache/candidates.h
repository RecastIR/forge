#ifndef FORGE_TESTS_REGION_CACHE_CANDIDATES_H
#define FORGE_TESTS_REGION_CACHE_CANDIDATES_H

#include "address_space.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <unordered_map>

// Statistics builds count cache events. Timing builds compile the counters out entirely.
#ifdef FORGE_REGION_CACHE_STATS
#define FORGE_REGION_CACHE_COUNT(counter) ++(counter)
#else
#define FORGE_REGION_CACHE_COUNT(counter) static_cast<void>(0)
#endif

namespace forge::research {
#ifdef FORGE_REGION_CACHE_STATS
    constexpr bool statsBuild = true;
#else
    constexpr bool statsBuild = false;
#endif

    struct CacheCounters {
        uint64_t hits = 0;
        uint64_t misses = 0;
        uint64_t filled = 0;
        uint64_t faults = 0;
        uint64_t unsupported = 0;
        uint64_t flushes = 0;

        bool operator==(const CacheCounters &) const = default;
    };

    // Every candidate exposes the same operation: resolve a scalar to a native pointer, or
    // return null and describe the failure. Callers perform the load or store themselves.

    // The explicitly weaker lower bound. Its addresses are host addresses by construction, so
    // it performs no translation, range, permission or lifetime check.
    struct NativeAccess {
        static uint8_t *resolve(uint64_t address, uint32_t, uint32_t) {
            // NOLINTNEXTLINE(performance-no-int-to-ptr)
            return reinterpret_cast<uint8_t *>(address);
        }

        static Failure failure() { return {}; }
    };

    // Rungs of the decomposition ladder. Each adds one kind of work to the previous rung.
    enum class Ladder : uint8_t {
        Lookup,  // Binary search only. Not a semantic candidate: no width or permission check.
        Checked, // Lookup, width, range and permission: the research general path.
        Scoped,  // Plus validation shaped like production's thread and invocation checks.
        Locked,  // Plus an uncontended mutex and exception boundary like production's.
    };

    // Emulated execution-scope state. It has the shape of the production checks (a hash
    // lookup of the thread record and a thread-local invocation compare) without being them.
    struct ExecutionScope {
        struct ThreadRecord {
            uint64_t invocation = 0;
            std::array<uint64_t, 9> payload{}; // Approximates the production record size.
        };

        ExecutionScope();
        ~ExecutionScope();
        ExecutionScope(const ExecutionScope &) = delete;
        ExecutionScope &operator=(const ExecutionScope &) = delete;

        std::mutex mutex;
        std::unordered_map<uint64_t, ThreadRecord> threads;
        uint64_t thread = 0;
        const ExecutionScope *managed = nullptr;
    };

    template <Ladder Level> class SortedResolver;

    // Out of line in candidates.cpp, like the production resolver's C ABI call.
    template <Ladder Level>
    uint8_t *resolveSorted(SortedResolver<Level> &resolver, uint64_t address, uint32_t width,
                           uint32_t access);

    template <Ladder Level> class SortedResolver {
      public:
        SortedResolver(const AddressSpace &space, ExecutionScope &scope)
            : space(space), scope(scope) {}

        uint8_t *resolve(uint64_t address, uint32_t width, uint32_t access) {
            return resolveSorted(*this, address, width, access);
        }

        Failure failure() const { return lastFailure; }

        const AddressSpace &space;
        ExecutionScope &scope;
        Failure lastFailure{};
    };

    // Negative controls for the verification suite. Each removes one required hit check.
    enum class Defect : uint8_t { None, IgnoreRevision, IgnoreWidth, IgnorePermission };

    struct CacheEntry {
        uint64_t start = 0;
        uint64_t length = 0; // Zero marks an empty entry: no width can fit.
        uint32_t permissions = 0;
        uint8_t *native = nullptr;
    };

    // A fully associative region cache with FIFO replacement and a most-recently-used first
    // probe. Capacity 1 is the last-run cache. All entries share one (space, revision) tag: a stale
    // tag misses every entry and the miss path flushes the cache before filling, so no entry
    // outlives its revision.
    template <size_t Capacity, Defect Flaw = Defect::None> class RegionCache {
      public:
        explicit RegionCache(const AddressSpace &space) : space(space) {}

        // Generated code would inline the hit probe at each access. Force that here so every
        // capacity is measured with an inline probe and its code size is visible at the use.
        [[gnu::always_inline]] uint8_t *resolve(uint64_t address, uint32_t width, uint32_t access) {
            if (Flaw != Defect::IgnoreRevision && !current()) {
                return fill(address, width, access);
            }

            // Probe the most recently used entry first, then the rest in order.
            if (covers(entries[recent], address, width, access)) {
                FORGE_REGION_CACHE_COUNT(counters.hits);
                return entries[recent].native + (address - entries[recent].start);
            }

            for (size_t i = 0; i < Capacity && Capacity > 1; ++i) {
                if (covers(entries[i], address, width, access)) {
                    FORGE_REGION_CACHE_COUNT(counters.hits);
                    recent = i;
                    return entries[i].native + (address - entries[i].start);
                }
            }

            return fill(address, width, access);
        }

        Failure failure() const { return lastFailure; }

        CacheCounters counters{};

      private:
        bool current() const { return tagSpace == space.id() && tagRevision == space.revision(); }

        // The checks precede any pointer derivation. Unsigned subtraction rejects an address
        // below the entry, and comparing against length - width cannot overflow.
        [[gnu::always_inline]] static bool covers(const CacheEntry &entry, uint64_t address,
                                                  uint32_t width, uint32_t access) {
            const uint64_t offset = address - entry.start;
            const bool permitted =
                Flaw == Defect::IgnorePermission || (entry.permissions & access) == access;

            if constexpr (Flaw == Defect::IgnoreWidth) {
                return offset < entry.length && permitted;
            }

            return width <= entry.length && offset <= entry.length - width && permitted;
        }

        uint8_t *fill(uint64_t address, uint32_t width, uint32_t access);

        const AddressSpace &space;
        std::array<CacheEntry, Capacity> entries{};
        size_t next = 0;
        size_t recent = 0;
        uint64_t tagSpace = 0;
        uint64_t tagRevision = 0;
        Failure lastFailure{};
    };

    // A load or store of width bytes through a resolved pointer. The guest and host are both
    // little endian, so a narrower scalar occupies the low bytes of the value.
    template <typename Candidate>
    Outcome loadScalar(Candidate &candidate, uint64_t address, uint32_t width) {
        const auto *bytes = candidate.resolve(address, width, readAccess);

        if (!bytes) {
            return {candidate.failure()};
        }

        uint64_t value = 0;
        std::memcpy(&value, bytes, width);
        return {{}, value};
    }

    template <typename Candidate>
    Outcome storeScalar(Candidate &candidate, uint64_t address, uint32_t width, uint64_t value) {
        auto *bytes = candidate.resolve(address, width, writeAccess);

        if (!bytes) {
            return {candidate.failure()};
        }

        std::memcpy(bytes, &value, width);
        return {};
    }
} // namespace forge::research

#endif
