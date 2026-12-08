#pragma once

#include "address_space.h"
#include "instance.h"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>

namespace forge::runtime {
    // One stretch of guest bytes that a single view lends, or an empty segment where no view
    // lends the next byte.
    struct Segment {
        const uint8_t *bytes;
        size_t size;
        uint32_t permissions;
        const Thread *stackOwner;
        uint8_t *marks;
        const Allocation *allocation = nullptr;
        const View *view = nullptr;
    };

    // Locate the first allocation and view with two binary searches. Copies of this cursor
    // walk the same approved views during preflight and transfer under the instance lock.
    class Cursor {
      public:
        Cursor(const AddressSpace &space, uint64_t address)
            : Cursor(space.allocations(), space.views(), address) {}

        Segment next(uint64_t address, uint64_t remaining) {
            if (allocation == allocationsEnd || address < allocation->base ||
                address - allocation->base >= allocation->size) {
                return {};
            }

            // A view lies inside one allocation. A gap between views is an unmapped hole.
            if (view == viewsEnd || address < view->start || address - view->start >= view->size) {
                return {};
            }

            const auto offset = address - view->start;
            Segment segment{view->bytes + offset,
                            static_cast<size_t>(std::min(remaining, view->size - offset)),
                            view->permissions,
                            allocation->stackOwner,
                            nullptr,
                            &*allocation,
                            &*view};

            // Stack marks are execution-safety metadata of the activation, not backing bytes.
            if (const auto *owner = allocation->stackOwner) {
                segment.marks = owner->stack.marks + (address - owner->stack.base);
            }

            if (segment.size == allocation->size - (address - allocation->base)) {
                ++allocation;
            }

            ++view;
            return segment;
        }

      private:
        Cursor(std::span<const Allocation> allocations, std::span<const View> views,
               uint64_t address)
            : allocation(std::ranges::upper_bound(allocations, address, {}, &Allocation::base)),
              allocationsEnd(allocations.end()),
              view(std::ranges::upper_bound(views, address, {}, &View::start)),
              viewsEnd(views.end()) {
            if (allocation != allocations.begin()) {
                --allocation;
            }

            if (view != views.begin()) {
                --view;
            }
        }

        std::span<const Allocation>::iterator allocation;
        std::span<const Allocation>::iterator allocationsEnd;
        std::span<const View>::iterator view;
        std::span<const View>::iterator viewsEnd;
    };

    // Writes through a managed image's views realize their backing. Other storage is private.
    // An empty segment lends nothing and realizes nothing.
    bool realizes(const Segment &segment) noexcept;

    // The bytes of a lent segment that one admitted probe point at address covers: through the
    // segment's end or the last byte before a byte that denies writes. A probe continues at the
    // page after the last byte. Stack marks are byte-specific, so a stack probe covers only its
    // own page and is checked again at the next page start.
    PageInterval probedBytes(const AddressSpace &space, const Segment &segment,
                             uint64_t address) noexcept;
} // namespace forge::runtime
