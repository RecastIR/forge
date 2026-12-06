#ifndef FORGE_TESTS_BACKING_STORAGE_RANGE_STORE_H
#define FORGE_TESTS_BACKING_STORAGE_RANGE_STORE_H

#include "backing_store.h"
#include "host_memory.h"
#include "page_runs.h"

#include <string>

namespace forge::research {
    // How a range store obtains the one native range that covers a whole guest allocation.
    enum class RangeKind : uint8_t {
        Mapped,  // Anonymous private mmap, readable and writable from the start.
        Managed, // The same mapping, inaccessible until a host page serves a committed page.
        Zeroed,  // calloc. Control: ordinary allocation of the whole extent.
        Vector,  // std::vector. Control: production's current eager zero-filled shape.
    };

    // Candidate C and the whole-allocation controls. Each backing object has one stable native
    // range acquired at reservation, so every guest page of the allocation has a fixed native
    // address and a guest-contiguous range is native-contiguous.
    //
    // The store keeps its own record of which pages it was asked to back. It needs that to
    // decide when a host page serves nothing and to zero a page on recommit. Host protection
    // and host advice are applied only to whole host pages that serve no committed guest page,
    // so a host page stays at least as permissive as any guest page inside it.
    class RangeStore final : public BackingStore {
      public:
        // Defects exist only for negative controls. One keeps stale bytes on recommit. The
        // other advises away host pages that still serve a committed neighbor.
        enum class Defect : uint8_t { None, SkipRecommitZero, AdviseSharedHostPage };

        RangeStore(Host &host, RangeKind kind, Reclaim reclaim, std::string name,
                   Defect defect = Defect::None);
        ~RangeStore() override;

        std::string_view name() const override { return label; }

        uint64_t congruence() const override;

        bool reserve(uint64_t backing, uint64_t firstPage, uint64_t pages) override;
        bool commit(uint64_t backing, std::span<const PageRun> runs) override;
        void decommit(uint64_t backing, std::span<const PageRun> runs) override;
        void release(uint64_t backing) noexcept override;
        Placement locate(uint64_t backing, uint64_t page) const noexcept override;
        Accounting accounting() const override;
        // Backed guest pages that lie on a host page recorded as advised away.
        uint64_t inconsistencies() const override;

        // The native bytes of one page, whatever its guest state. Reclamation observations
        // read retained storage through it. It grants no guest access.
        uint8_t *peek(uint64_t backing, uint64_t page) const noexcept;

      private:
        struct Unit {
            uint64_t backing;
            uint64_t originPage; // The guest page that base corresponds to.
            uint64_t bytes;      // Size of the native range.
            uint8_t *base;       // Owned, unless storage holds the bytes.
            std::vector<uint8_t> storage;
            PageRuns backed;  // Guest pages the store was asked to back.
            PageRuns stale;   // Decommitted guest pages that may hold old bytes.
            PageRuns advised; // Host pages given reclamation advice, by host page.
        };

        bool mapped() const { return kind == RangeKind::Mapped || kind == RangeKind::Managed; }

        bool acquire(Unit &unit);
        void dispose(Unit &unit) noexcept;
        uint8_t *bytesAt(const Unit &unit, uint64_t page) const noexcept;
        // Appends the whole host pages, as host page numbers, that overlap the runs and serve
        // no page of `backed`. Adjacent results are merged, so each run adds at most one entry.
        void appendIdleHostPages(const PageRuns &backed, std::span<const PageRun> runs,
                                 std::vector<PageRun> &idle) const;
        bool enable(const Unit &unit, const std::vector<PageRun> &hostRuns) noexcept;
        void refill(Unit &unit, const PageRun &run) noexcept;

        Host &host;
        RangeKind kind;
        Reclaim reclaim;
        std::string label;
        Defect defect;
        uint64_t pagesPerHostPage;
        UnitTable<Unit> units;
    };
} // namespace forge::research

#endif
