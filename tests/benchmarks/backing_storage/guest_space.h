#ifndef FORGE_TESTS_BACKING_STORAGE_GUEST_SPACE_H
#define FORGE_TESTS_BACKING_STORAGE_GUEST_SPACE_H

#include "backing_store.h"
#include "page_runs.h"

#include <cstdint>
#include <vector>

namespace forge::research {
    // Deliberate faults in the logical layer. Each exists only so a negative control can show
    // that the conformance suite detects it.
    enum class Defect : uint8_t {
        None,
        AccessFollowsStorage, // Decommit leaves a page accessible while its storage is retained.
        PartialPublication,   // Commit publishes guest state before backing is acquired.
        RecycledIdentity,     // A view validates by guest address alone.
        SpanIgnoresPlacement, // A resolved extent ignores backing contiguity.
    };

    // A resolved access: canonical native bytes for [guest, guest + extent), and the identities
    // that say which allocation, backing object and state revision produced it.
    struct View {
        uint64_t allocation = 0;
        uint64_t backing = 0;
        uint64_t revision = 0;
        uint64_t guest = 0;
        uint8_t *native = nullptr; // Borrowed from the backing store.
        uint64_t extent = 0;
    };

    struct Resolution {
        Outcome outcome;
        View view;
    };

    struct LogicalAccounting {
        uint64_t reservedBytes = 0;
        uint64_t committedBytes = 0;
        uint64_t allocations = 0;
        uint64_t stateRuns = 0;
        uint64_t metadataBytes = 0;

        bool operator==(const LogicalAccounting &) const = default;
    };

    // The research guest address space. It is the only authority on guest state: allocation
    // identity and extent, sparse commitment and permission runs, and accessibility. It is the
    // same code for every candidate, so candidates differ only in how storage is obtained.
    //
    // It models single managed execution. Operation inputs are validated but simplified: no
    // Win32 rounding, error precedence, guard pages or copy-on-write.
    //
    // Four things stay separate:
    // - access authority is the page state here, removed the moment decommit or release returns;
    // - backing lifetime is extended by a borrow, which pins the backing object's storage;
    // - reuse eligibility starts when the last borrow ends and the store retires the storage;
    // - a mutation is complete when it returns, whether or not storage was retired yet.
    class GuestSpace {
      public:
        explicit GuestSpace(BackingStore &store, Defect defect = Defect::None);
        GuestSpace(const GuestSpace &) = delete;
        GuestSpace &operator=(const GuestSpace &) = delete;
        ~GuestSpace();

        // Each mutation either completes or leaves guest state unchanged.
        Status reserve(uint64_t base, uint64_t size);
        // Newly committed pages read as zero. Already committed pages keep their contents and
        // take the new permission.
        Status commit(uint64_t address, uint64_t size, uint32_t permissions);
        Status protect(uint64_t address, uint64_t size, uint32_t permissions);
        Status decommit(uint64_t address, uint64_t size);
        Status release(uint64_t base);

        // The accessible native range starting at address. The extent ends at the first byte
        // that is not accessible for `access`, at a backing contiguity boundary or at the end
        // of the allocation, whichever comes first.
        Resolution resolve(uint64_t address, uint32_t access) const;
        // Scalars of 1 to 8 bytes. Every byte must be accessible, and a store that faults
        // writes nothing.
        Outcome load(uint64_t address, uint32_t width) const;
        Outcome store(uint64_t address, uint32_t width, uint64_t value);
        // Whether the page has been written since it was committed.
        bool written(uint64_t address) const;

        // A view is valid while its allocation and backing object are the ones it named and no
        // decommit, protection change or release has touched that allocation since.
        bool validate(const View &view) const;
        // Pin the view's backing object. Its storage is then neither reused nor returned to the
        // host until the matching endBorrow, even if the pages are decommitted or released.
        bool borrow(const View &view);
        void endBorrow(uint64_t backing);

        LogicalAccounting accounting() const;

      private:
        struct Allocation {
            uint64_t id;
            uint64_t backing;
            uint64_t firstPage;
            uint64_t pages;
            uint64_t revision;
            PageRuns state;  // Committed pages and their permission. Absent means reserved.
            PageRuns writes; // Committed pages written since commit.
        };

        // Storage a borrower still holds. Retirement the guest already observed waits here.
        struct Pin {
            uint64_t backing;
            uint64_t borrows;
            bool released;
            std::vector<PageRun> decommits;
        };

        Allocation *find(uint64_t page);
        const Allocation *find(uint64_t page) const;
        Allocation *containing(uint64_t address, uint64_t size);
        Pin *pinOf(uint64_t backing);
        void retire(Allocation &allocation, const std::vector<PageRun> &runs);
        void recordWrite(uint64_t address, uint32_t width);

        BackingStore &backingStore;
        Defect defect;
        std::vector<Allocation> allocations; // Sorted by firstPage and disjoint.
        std::vector<Pin> pins;
        uint64_t nextAllocation = 1;
        uint64_t nextBacking = UINT64_C(1) << 32U;
        uint64_t reservedPages = 0;
        uint64_t committedPages = 0;
    };
} // namespace forge::research

#endif
