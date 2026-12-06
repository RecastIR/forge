#ifndef FORGE_TESTS_BACKING_STORAGE_BACKING_STORE_H
#define FORGE_TESTS_BACKING_STORAGE_BACKING_STORE_H

#include "model.h"

#include <algorithm>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <string_view>
#include <utility>
#include <vector>

namespace forge::research {
    // Where the canonical bytes of one guest page live.
    struct Placement {
        uint8_t *native = nullptr; // Null when the store holds no storage for the page.
        uint64_t pages = 0;        // Guest pages of contiguous native storage starting here.
    };

    // A store's own resource view. None of it is guest state.
    struct Accounting {
        uint64_t units = 0;         // Live chunks, arenas or whole-allocation ranges.
        uint64_t capacityBytes = 0; // Storage that can hold guest contents right now.
        uint64_t virtualBytes = 0;  // Native address space the store holds.
        uint64_t backedBytes = 0;   // Storage serving pages the store was asked to back.
        uint64_t retainedBytes = 0; // Decommitted contents still held and not advised away.
        // Storage claimed for a page right now, staged or published. Outside a commit it equals
        // backedBytes, so a rollback that forgot a staged claim shows up here.
        uint64_t claimedBytes = 0;
        uint64_t metadataBytes = 0;

        bool operator==(const Accounting &) const = default;
    };

    // One backing candidate. A store owns native storage for backing objects, each named by a
    // backing identity that the guest space never recycles. It holds no guest state: the guest
    // space decides commitment, permission and accessibility, and asks the store only for
    // storage. Storage never moves while it backs a page.
    class BackingStore {
      public:
        BackingStore() = default;
        BackingStore(const BackingStore &) = delete;
        BackingStore &operator=(const BackingStore &) = delete;
        virtual ~BackingStore() = default;

        virtual std::string_view name() const = 0;
        // Native bytes are congruent to guest addresses modulo this power of two.
        virtual uint64_t congruence() const = 0;

        // Start a backing object for guest pages [firstPage, firstPage + pages). False means a
        // host acquisition failed and nothing was kept.
        virtual bool reserve(uint64_t backing, uint64_t firstPage, uint64_t pages) = 0;
        // Provide zero-filled storage for the given unbacked runs, sorted and disjoint. False
        // means a host acquisition failed. A false result or an exception leaves the store
        // exactly as it was.
        virtual bool commit(uint64_t backing, std::span<const PageRun> runs) = 0;
        // Stop backing the given backed runs, sorted and disjoint. An exception leaves the
        // store exactly as it was.
        virtual void decommit(uint64_t backing, std::span<const PageRun> runs) = 0;
        // Retire the backing object and everything it still holds.
        virtual void release(uint64_t backing) noexcept = 0;

        virtual Placement locate(uint64_t backing, uint64_t page) const noexcept = 0;
        virtual Accounting accounting() const = 0;

        // Guest pages for which the store can see its own bookkeeping contradict itself. Zero
        // for a sound store. Verification asks after every mutation.
        virtual uint64_t inconsistencies() const { return 0; }
    };

    // Per-backing records sorted by identity. Identities only grow, so a new record appends.
    template <typename Unit> class UnitTable {
      public:
        // The record is moved only once nothing can fail, so a caller that still owns native
        // storage through it can release that storage when add throws.
        Unit &add(Unit &&unit) {
            if (!units.empty() && units.back().backing >= unit.backing) {
                throw std::logic_error("backing identities must increase");
            }

            reserveExtra(units, 1);
            units.push_back(std::move(unit));
            return units.back();
        }

        Unit *find(uint64_t backing) noexcept {
            const auto unit = position(backing);
            return unit != units.end() && unit->backing == backing ? &*unit : nullptr;
        }

        const Unit *find(uint64_t backing) const noexcept {
            return const_cast<UnitTable *>(this)->find(backing);
        }

        Unit &require(uint64_t backing) {
            Unit *unit = find(backing);

            if (unit == nullptr) {
                throw std::logic_error("unknown backing identity");
            }

            return *unit;
        }

        void erase(uint64_t backing) noexcept {
            const auto unit = position(backing);

            if (unit != units.end() && unit->backing == backing) {
                units.erase(unit);
            }
        }

        std::vector<Unit> &all() { return units; }

        const std::vector<Unit> &all() const { return units; }

        uint64_t metadataBytes() const { return units.capacity() * sizeof(Unit); }

      private:
        typename std::vector<Unit>::iterator position(uint64_t backing) noexcept {
            return std::lower_bound(
                units.begin(), units.end(), backing,
                [](const Unit &unit, uint64_t value) { return unit.backing < value; });
        }

        std::vector<Unit> units;
    };
} // namespace forge::research

#endif
