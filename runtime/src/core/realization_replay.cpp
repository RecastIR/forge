#include "guest_cursor.h"
#include "page_protection.h"

#include "forge/runtime.h"

#include <algorithm>
#include <cassert>
#include <optional>

namespace forge::runtime {
    bool realizes(const Segment &segment) noexcept {
        return segment.view && segment.allocation && segment.allocation->facts;
    }

    PageInterval probedBytes(const AddressSpace &space, const Segment &segment,
                             uint64_t address) noexcept {
        if (segment.stackOwner) {
            return {address, address | guestPageMask};
        }

        auto end = address + (segment.size - 1);

        if (const auto denied = space.deniedAccess({address, end}, FORGE_RT_WRITE)) {
            end = *denied - 1; // The probe point itself was admitted.
        }

        return {address, end};
    }

    namespace {
        // The omitted pages that one admitted, unlent probe point decides: through the last
        // probed byte, the page before the next view and the end of its image. Admission
        // checked each page's source state. Its stretches only split this one, so the replay
        // needs no description.
        PageInterval omittedPages(const AddressSpace &space, uint64_t address, uint64_t last) {
            const auto *image = space.allocationAt(address);
            assert(image && image->facts);
            auto end = std::min(last, image->base + (image->size - 1));
            const auto views = space.views(*image);
            const auto next = std::ranges::upper_bound(views, address, {}, &View::start);

            if (next != views.end()) {
                end = std::min(end, next->start - 1);
            }

            return {address & ~guestPageMask, end | guestPageMask};
        }

        // Every byte realizes the part of each touched page that its view places.
        template <typename Effects>
        void replayWrite(const AddressSpace &space, PageInterval bytes, Effects &effects) {
            Cursor cursor(space, bytes.first);
            auto address = bytes.first;

            for (;;) {
                const auto segment = cursor.next(address, bytes.last - address + 1);
                assert(segment.size);

                if (realizes(segment)) {
                    effects.view(*segment.view, {address, address + (segment.size - 1)});
                }

                if (segment.size > bytes.last - address) {
                    return;
                }

                address += segment.size;
            }
        }

        // The admitted probe points: the first byte, then each later page start. A lent point
        // realizes its view's bytes on the pages up to the end of what it covers. An unlent one
        // realizes its stretch of pages as omitted.
        template <typename Effects>
        void replayProbe(const AddressSpace &space, PageInterval bytes, Effects &effects) {
            auto address = bytes.first;

            for (;;) {
                Cursor cursor(space, address);
                const auto segment = cursor.next(address, bytes.last - address + 1);
                uint64_t end = 0;

                if (segment.size) {
                    const auto probed = probedBytes(space, segment, address);

                    if (realizes(segment)) {
                        effects.view(*segment.view, probed);
                    }

                    end = probed.last | guestPageMask;
                } else {
                    const auto pages = omittedPages(space, address, bytes.last);
                    effects.omitted(space.allocationAt(address)->id, pages);
                    end = pages.last;
                }

                if (end >= bytes.last) {
                    return;
                }

                address = end + 1;
            }
        }

        template <typename Effects>
        void replay(const AddressSpace &space, const PendingRealization &pending,
                    Effects &effects) {
            if (pending.mode == PendingRealization::Mode::Write) {
                replayWrite(space, pending.bytes, effects);
            } else {
                replayProbe(space, pending.bytes, effects);
            }
        }

        bool overlaps(PageInterval left, PageInterval right) {
            return left.first <= right.last && right.first <= left.last;
        }

        std::optional<uint64_t> earliest(std::optional<uint64_t> found, uint64_t candidate) {
            return found ? std::min(*found, candidate) : candidate;
        }

        std::optional<uint64_t> furthest(std::optional<uint64_t> found, uint64_t candidate) {
            return found ? std::max(*found, candidate) : candidate;
        }

        // The pending effects on one backing range or one allocation's page range, folded as
        // the readers of published realization fold records.
        struct Fold {
            BackingId backing{};
            AllocationId allocation{};
            PageInterval range;
            std::optional<uint64_t> first, reach;

            void view(const View &view, PageInterval bytes) {
                const auto placed = realizedPlacement(view, bytes);

                if (view.backing == backing && overlaps(placed, range)) {
                    add(placed);
                }
            }

            void omitted(AllocationId id, PageInterval pages) {
                if (id == allocation && overlaps(pages, range)) {
                    add(pages);
                }
            }

            void add(PageInterval covered) {
                first = earliest(first, std::max(covered.first, range.first));
                reach = furthest(reach, covered.last);
            }
        };

        Fold foldRealized(const AddressSpace &space, const PendingRealization &pending,
                          BackingId id, PageInterval range) {
            Fold fold{.backing = id, .range = range};
            replay(space, pending, fold);
            return fold;
        }

        Fold foldOmitted(const AddressSpace &space, const PendingRealization &pending,
                         AllocationId id, PageInterval pages) {
            Fold fold{.allocation = id, .range = pages};
            replay(space, pending, fold);
            return fold;
        }

        struct Staging {
            const AddressSpace &space;
            StagedRealization &stage;

            void view(const View &view, PageInterval bytes) {
                space.stageRealization(view, bytes, stage);
            }

            void omitted(AllocationId id, PageInterval pages) {
                space.stageOmitted(id, pages, stage);
            }
        };
    } // namespace

    std::optional<uint64_t> PendingRealization::firstRealized(const AddressSpace &space,
                                                              BackingId id,
                                                              PageInterval range) const noexcept {
        return foldRealized(space, *this, id, range).first;
    }

    std::optional<uint64_t> PendingRealization::firstOmitted(const AddressSpace &space,
                                                             AllocationId id,
                                                             PageInterval pages) const noexcept {
        return foldOmitted(space, *this, id, pages).first;
    }

    std::optional<uint64_t> PendingRealization::realizedReach(const AddressSpace &space,
                                                              BackingId id,
                                                              PageInterval range) const noexcept {
        return foldRealized(space, *this, id, range).reach;
    }

    std::optional<uint64_t> PendingRealization::omittedReach(const AddressSpace &space,
                                                             AllocationId id,
                                                             PageInterval pages) const noexcept {
        return foldOmitted(space, *this, id, pages).reach;
    }

    void PendingRealization::stage(const AddressSpace &space, StagedRealization &staged) const {
        Staging staging{space, staged};
        replay(space, *this, staging);
    }
} // namespace forge::runtime
