#include "arena_store.h"

#include <algorithm>
#include <bit>

namespace forge::research {
    namespace {
        bool test(const std::vector<uint64_t> &bits, uint64_t index) {
            return ((bits[index / 64] >> (index % 64)) & 1U) != 0;
        }

        void set(std::vector<uint64_t> &bits, uint64_t index) {
            bits[index / 64] |= UINT64_C(1) << (index % 64);
        }

        void reset(std::vector<uint64_t> &bits, uint64_t index) {
            bits[index / 64] &= ~(UINT64_C(1) << (index % 64));
        }

        uint64_t population(const std::vector<uint64_t> &bits) {
            uint64_t total = 0;

            for (const uint64_t word : bits) {
                total += static_cast<uint64_t>(std::popcount(word));
            }

            return total;
        }
    } // namespace

    ArenaStore::ArenaStore(Host &host, uint64_t arenaBytes, std::string name)
        : host(host), arenaBytes(arenaBytes), slots(arenaBytes / guestPage),
          label(std::move(name)) {
        if (!std::has_single_bit(arenaBytes) || slots < 64 || slots > UINT32_MAX) {
            throw std::invalid_argument("arena size must be a power of two of at least 64 pages");
        }
    }

    ArenaStore::~ArenaStore() {
        for (uint32_t index = 0; index < arenas.size(); ++index) {
            if (arenas[index].base != nullptr) {
                closeArena(index);
            }
        }
    }

    uint8_t *ArenaStore::slotBytes(uint32_t arena, uint64_t slot) const noexcept {
        return arenas[arena].base + slot * guestPage;
    }

    // First fit over arenas in index order.
    std::optional<ArenaStore::SlotRun> ArenaStore::findFree(uint64_t count) const noexcept {
        for (uint32_t index = 0; index < arenas.size(); ++index) {
            const Arena &arena = arenas[index];

            if (arena.base == nullptr || slots - arena.live < count) {
                continue;
            }

            uint64_t length = 0;

            for (uint64_t slot = 0; slot < slots; ++slot) {
                length = test(arena.used, slot) ? 0 : length + 1;

                if (length == count) {
                    return SlotRun{index, static_cast<uint32_t>(slot + 1 - count)};
                }
            }
        }

        return std::nullopt;
    }

    std::optional<uint32_t> ArenaStore::openArena() {
        auto vacant = std::find_if(arenas.begin(), arenas.end(),
                                   [](const Arena &arena) { return arena.base == nullptr; });

        if (vacant == arenas.end()) {
            arenas.emplace_back();
            vacant = arenas.end() - 1;
        }

        // Size the bitmaps before the acquisition, so a failed one needs no cleanup.
        vacant->used.assign(slots / 64, 0);
        vacant->held.assign(slots / 64, 0);
        vacant->live = 0;
        uint8_t *base = host.allocateAligned(guestPage, arenaBytes);

        if (base == nullptr) {
            return std::nullopt;
        }

        vacant->base = base;
        host.retire(base, arenaBytes);
        ++arenaCount;
        ++emptyArenas;
        return static_cast<uint32_t>(vacant - arenas.begin());
    }

    void ArenaStore::closeArena(uint32_t index) noexcept {
        Arena &arena = arenas[index];
        host.revive(arena.base, arenaBytes);
        host.release(arena.base);
        retainedPages -= population(arena.held) - arena.live;
        backedPages -= arena.live;
        emptyArenas -= arena.live == 0 ? 1 : 0;
        arena.base = nullptr;
        arena.live = 0;
        --arenaCount;
    }

    void ArenaStore::take(const Extent &extent) noexcept {
        Arena &arena = arenas[extent.arena];
        emptyArenas -= arena.live == 0 ? 1 : 0;

        for (uint64_t slot = extent.slot; slot < extent.slot + extent.count; ++slot) {
            set(arena.used, slot);
        }

        arena.live += extent.count;
    }

    // Return slots that staging took but never published. They held no contents.
    void ArenaStore::give(uint32_t index, uint64_t slot, uint64_t count) noexcept {
        Arena &arena = arenas[index];

        for (uint64_t current = slot; current < slot + count; ++current) {
            reset(arena.used, current);
        }

        arena.live -= count;
        emptyArenas += arena.live == 0 ? 1 : 0;
    }

    bool ArenaStore::reserve(uint64_t backing, uint64_t, uint64_t) {
        units.add(Unit{backing, {}});
        return true;
    }

    bool ArenaStore::stage(std::span<const PageRun> runs, std::vector<Extent> &staged,
                           std::vector<uint32_t> &opened) {
        for (const PageRun &run : runs) {
            uint64_t page = run.first;

            while (page < run.first + run.count) {
                const uint64_t want = std::min(run.first + run.count - page, slots);
                std::optional<SlotRun> place = findFree(want);

                if (!place) {
                    const std::optional<uint32_t> index = openArena();

                    if (!index) {
                        return false;
                    }

                    opened.push_back(*index);
                    place = SlotRun{*index, 0};
                }

                staged.push_back(Extent{page, want, place->arena, place->slot});
                take(staged.back());
                page += want;
            }
        }

        return true;
    }

    // True when `right` follows `left` both in guest pages and in slots of the same arena.
    bool ArenaStore::continues(const Extent &left, const Extent &right) noexcept {
        return left.firstPage + left.count == right.firstPage && left.arena == right.arena &&
               left.slot + left.count == right.slot;
    }

    void ArenaStore::publish(Unit &unit, const std::vector<Extent> &staged) {
        for (const Extent &extent : staged) {
            Arena &arena = arenas[extent.arena];

            for (uint64_t slot = extent.slot; slot < extent.slot + extent.count; ++slot) {
                retainedPages -= test(arena.held, slot) ? 1 : 0;
                set(arena.held, slot);
            }

            uint8_t *bytes = slotBytes(extent.arena, extent.slot);
            host.revive(bytes, extent.count * guestPage);
            host.zero(bytes, extent.count * guestPage);
            backedPages += extent.count;
            const auto next = std::lower_bound(
                unit.extents.begin(), unit.extents.end(), extent.firstPage,
                [](const Extent &item, uint64_t page) { return item.firstPage < page; });
            auto placed = next;

            // Storage that continues a neighboring extent in both spaces is one native span.
            if (next != unit.extents.begin() && continues(*(next - 1), extent)) {
                placed = next - 1;
                placed->count += extent.count;
            } else {
                placed = unit.extents.insert(next, extent);
            }

            const auto following = placed + 1;

            if (following != unit.extents.end() && continues(*placed, *following)) {
                placed->count += following->count;
                unit.extents.erase(following);
            }
        }
    }

    bool ArenaStore::commit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);
        uint64_t pieces = 0;

        for (const PageRun &run : runs) {
            pieces += (run.count + slots - 1) / slots;
        }

        std::vector<Extent> staged;
        std::vector<uint32_t> opened;
        staged.reserve(pieces);
        opened.reserve(pieces);
        reserveExtra(unit.extents, pieces);
        reserveExtra(arenas, pieces);

        // Staging takes slots and may open arenas. A failure returns both, so the store is as
        // it was. openArena can also throw while sizing a bitmap, before it acquires anything.
        bool complete = false;

        try {
            complete = stage(runs, staged, opened);
        } catch (...) {
            complete = false;
        }

        if (!complete) {
            for (const Extent &extent : staged) {
                give(extent.arena, extent.slot, extent.count);
            }

            for (const uint32_t index : opened) {
                closeArena(index);
            }

            return false;
        }

        publish(unit, staged);
        return true;
    }

    void ArenaStore::decommit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);

        if (runs.empty()) {
            return;
        }

        // Sized before any change, so the changes below cannot fail part way. A run splits at
        // most one extent in two.
        reserveExtra(unit.extents, runs.size());

        // Only the extents that overlap the runs change, and they are consecutive.
        const uint64_t endPage = runs.back().first + runs.back().count;
        auto low = std::upper_bound(
            unit.extents.begin(), unit.extents.end(), runs.front().first,
            [](uint64_t page, const Extent &item) { return page < item.firstPage; });

        if (low != unit.extents.begin()) {
            --low;
        }

        const auto high = std::lower_bound(
            low, unit.extents.end(), endPage,
            [](const Extent &item, uint64_t page) { return item.firstPage < page; });
        std::vector<Extent> kept;
        kept.reserve(static_cast<size_t>(high - low) + runs.size());
        size_t firstRun = 0;

        for (auto current = low; current != high; ++current) {
            const Extent &extent = *current;
            const uint64_t end = extent.firstPage + extent.count;
            uint64_t cursor = extent.firstPage;
            const auto piece = [&extent](uint64_t from, uint64_t to) {
                const auto slot = static_cast<uint32_t>(extent.slot + (from - extent.firstPage));
                return Extent{from, to - from, extent.arena, slot};
            };

            while (firstRun < runs.size() &&
                   runs[firstRun].first + runs[firstRun].count <= cursor) {
                ++firstRun;
            }

            for (size_t index = firstRun; index < runs.size() && runs[index].first < end; ++index) {
                const uint64_t from = std::max(runs[index].first, cursor);
                const uint64_t to = std::min(runs[index].first + runs[index].count, end);

                if (from > cursor) {
                    kept.push_back(piece(cursor, from));
                }

                const Extent freed = piece(from, to);
                host.retire(slotBytes(freed.arena, freed.slot), freed.count * guestPage);
                give(freed.arena, freed.slot, freed.count);
                backedPages -= freed.count;
                retainedPages += freed.count;
                cursor = to;
            }

            if (cursor < end) {
                kept.push_back(piece(cursor, end));
            }
        }

        // Replace the affected extents. The capacity is reserved, so this cannot fail.
        const auto position = unit.extents.erase(low, high);
        unit.extents.insert(position, kept.begin(), kept.end());

        // Keep one empty arena and return the others.
        for (uint32_t index = 0; index < arenas.size() && emptyArenas > 1; ++index) {
            if (arenas[index].base != nullptr && arenas[index].live == 0) {
                closeArena(index);
            }
        }
    }

    void ArenaStore::release(uint64_t backing) noexcept {
        Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return;
        }

        for (const Extent &extent : unit->extents) {
            host.retire(slotBytes(extent.arena, extent.slot), extent.count * guestPage);
            give(extent.arena, extent.slot, extent.count);
            backedPages -= extent.count;
            retainedPages += extent.count;
        }

        units.erase(backing);

        for (uint32_t index = 0; index < arenas.size() && emptyArenas > 1; ++index) {
            if (arenas[index].base != nullptr && arenas[index].live == 0) {
                closeArena(index);
            }
        }
    }

    Placement ArenaStore::locate(uint64_t backing, uint64_t page) const noexcept {
        const Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return {};
        }

        const auto next = std::upper_bound(
            unit->extents.begin(), unit->extents.end(), page,
            [](uint64_t value, const Extent &item) { return value < item.firstPage; });

        if (next == unit->extents.begin()) {
            return {};
        }

        const Extent &extent = *(next - 1);
        const uint64_t offset = page - extent.firstPage;

        if (offset >= extent.count) {
            return {};
        }

        return {slotBytes(extent.arena, extent.slot + offset), extent.count - offset};
    }

    Accounting ArenaStore::accounting() const {
        Accounting result;
        result.units = arenaCount;
        result.capacityBytes = arenaCount * arenaBytes;
        result.virtualBytes = result.capacityBytes;
        result.backedBytes = backedPages * guestPage;
        result.retainedBytes = retainedPages * guestPage;
        result.metadataBytes = units.metadataBytes() + arenas.capacity() * sizeof(Arena);

        for (const Arena &arena : arenas) {
            result.claimedBytes += arena.base == nullptr ? 0 : arena.live * guestPage;
            result.metadataBytes += (arena.used.capacity() + arena.held.capacity()) * 8;
        }

        for (const Unit &unit : units.all()) {
            result.metadataBytes += unit.extents.capacity() * sizeof(Extent);
        }

        return result;
    }
} // namespace forge::research
