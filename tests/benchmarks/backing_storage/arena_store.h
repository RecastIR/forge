#ifndef FORGE_TESTS_BACKING_STORAGE_ARENA_STORE_H
#define FORGE_TESTS_BACKING_STORAGE_ARENA_STORE_H

#include "backing_store.h"
#include "host_memory.h"

#include <optional>
#include <string>

namespace forge::research {
    // Candidate B: bounded backing arenas. An arena is one fixed-size ordinary allocation cut
    // into guest-page slots. A backing object takes slot runs from any arena, so an arena never
    // decides a guest address. Arenas are added and removed whole. An arena never grows or
    // moves, so a slot's native address is stable while it backs a page.
    //
    // Placement policy: a run takes the first free slot run that holds it whole, and opens a
    // new arena when none does. A run longer than an arena is cut at arena capacity. The store
    // keeps at most one empty arena, so alternating commit and decommit does not acquire and
    // free an arena each time.
    class ArenaStore final : public BackingStore {
      public:
        ArenaStore(Host &host, uint64_t arenaBytes, std::string name);
        ~ArenaStore() override;

        std::string_view name() const override { return label; }

        uint64_t congruence() const override { return guestPage; }

        bool reserve(uint64_t backing, uint64_t firstPage, uint64_t pages) override;
        bool commit(uint64_t backing, std::span<const PageRun> runs) override;
        void decommit(uint64_t backing, std::span<const PageRun> runs) override;
        void release(uint64_t backing) noexcept override;
        Placement locate(uint64_t backing, uint64_t page) const noexcept override;
        Accounting accounting() const override;

      private:
        struct Arena {
            uint8_t *base = nullptr;    // Owned. Null while this index is vacant.
            std::vector<uint64_t> used; // One bit per slot that backs a page.
            std::vector<uint64_t> held; // One bit per slot that held contents before.
            uint64_t live = 0;
        };

        // Guest pages [firstPage, firstPage + count) live in slots [slot, slot + count).
        struct Extent {
            uint64_t firstPage;
            uint64_t count;
            uint32_t arena;
            uint32_t slot;
        };

        struct Unit {
            uint64_t backing;
            std::vector<Extent> extents; // Sorted by firstPage.
        };

        struct SlotRun {
            uint32_t arena;
            uint32_t slot;
        };

        std::optional<SlotRun> findFree(uint64_t count) const noexcept;
        std::optional<uint32_t> openArena();
        void closeArena(uint32_t index) noexcept;
        void take(const Extent &extent) noexcept;
        void give(uint32_t arena, uint64_t slot, uint64_t count) noexcept;
        bool stage(std::span<const PageRun> runs, std::vector<Extent> &staged,
                   std::vector<uint32_t> &opened);
        static bool continues(const Extent &left, const Extent &right) noexcept;
        void publish(Unit &unit, const std::vector<Extent> &staged);
        uint8_t *slotBytes(uint32_t arena, uint64_t slot) const noexcept;

        Host &host;
        uint64_t arenaBytes;
        uint64_t slots;
        std::string label;
        UnitTable<Unit> units;
        std::vector<Arena> arenas;
        uint64_t arenaCount = 0;
        uint64_t emptyArenas = 0;
        uint64_t backedPages = 0;
        uint64_t retainedPages = 0;
    };
} // namespace forge::research

#endif
