#include "address_space.h"

#include "instance.h"

#include "forge/guest_range.h"

#include <algorithm>
#include <cassert>
#include <limits>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <type_traits>

namespace forge::runtime {
    namespace {
        // Claims belong to the backing owner and survive instance destruction. This lock
        // orders transactions involving multiple claim words across independent processes.
        std::mutex claimMutex;

        auto guestRange(const auto &mapping) {
            return GuestRange::fromOffset({mapping.base}, 0, mapping.size);
        }

        bool validImage(const forge_rt_image &image) {
            const auto extent = guestRange(image);

            if (!extent || (image.count != 0 && !image.regions) ||
                image.count > PTRDIFF_MAX / sizeof(forge_rt_image_region)) {
                return false;
            }

            std::optional<uint64_t> previousLast;

            for (const auto &row : std::span(image.regions, static_cast<size_t>(image.count))) {
                const auto range = GuestRange::fromOffset({row.start}, 0, row.size);
                constexpr uint32_t permissions = FORGE_RT_READ | FORGE_RT_WRITE | FORGE_RT_EXECUTE;

                if (!range || !row.bytes || row.size > SIZE_MAX || row.permissions == 0 ||
                    (row.permissions & ~permissions) != 0 ||
                    ((row.permissions & FORGE_RT_WRITE) != 0 && row.claim == nullptr)) {
                    return false;
                }

                const auto last = row.start + (row.size - 1);

                if (!extent->contains({row.start}) || !extent->contains({last}) ||
                    (previousLast && *previousLast >= row.start)) {
                    return false;
                }

                previousLast = last;
            }

            return true;
        }

        auto position(auto &allocations, uint64_t base) {
            return std::ranges::lower_bound(allocations, base, {}, &Allocation::base);
        }

        bool overlaps(const auto &first, const auto &second) {
            // Publication checks descriptor extents before comparing them with live allocations.
            const auto left = guestRange(first);
            const auto right = guestRange(second);
            assert(left && right);
            return left.value().overlaps(right.value());
        }

        bool occupied(const std::vector<Allocation> &allocations, const auto &mapping) {
            const auto next = position(allocations, mapping.base);

            if (next != allocations.end() && overlaps(mapping, *next)) {
                return true;
            }

            if (next == allocations.begin()) {
                return false;
            }

            return overlaps(mapping, *std::prev(next));
        }

        forge_rt_status claimBacking(const forge_rt_image &image) {
            const std::span rows(image.regions, static_cast<size_t>(image.count));
            const auto hasClaim = [](const auto &row) { return row.claim != nullptr; };

            if (std::ranges::none_of(rows, hasClaim)) {
                return FORGE_RT_OK;
            }

            const std::lock_guard lock(claimMutex);

            for (const auto &row : rows) {
                if (row.claim && *row.claim != 0) {
                    return FORGE_RT_MAPPING_CONFLICT;
                }
            }

            const auto occurrence = issueToken();

            if (!occurrence) {
                return FORGE_RT_RESOURCE_EXHAUSTED;
            }

            for (const auto &row : rows) {
                if (row.claim) {
                    *row.claim = occurrence;
                }
            }

            return FORGE_RT_OK;
        }

        // The index and a placement plan share one search over ordered, disjoint ranges.
        template <typename Range>
        uint64_t vacantRange(std::span<const Range> ranges, uint64_t size, uint64_t alignment,
                             uint64_t hint) noexcept {
            constexpr uint64_t maximum = UINT64_C(0x00007fffffffffff);
            uint64_t base = hint;

            auto next = std::ranges::lower_bound(ranges, base, {}, &Range::base);

            if (next != ranges.begin()) {
                --next;
            }

            for (; next != ranges.end(); ++next) {
                const auto &range = *next;

                if (base > maximum || !size || size - 1 > maximum - base) {
                    return 0;
                }

                const auto last = range.base + (range.size - 1);

                if (last < base) {
                    continue;
                }

                if (base + size - 1 < range.base) {
                    return base;
                }

                if (last > maximum - alignment) {
                    return 0;
                }

                base = (last + alignment) & ~(alignment - 1);
            }

            return base <= maximum && size && size - 1 <= maximum - base ? base : 0;
        }
    } // namespace

    uint64_t findGuestAllocation(std::span<const PlannedRange> occupied, uint64_t size,
                                 uint64_t alignment, uint64_t hint) noexcept {
        return vacantRange(occupied, size, alignment, hint);
    }

    bool validStack(const forge_rt_stack &stack) noexcept {
        const auto range = guestRange(stack);
        return range && stack.bytes && stack.marks && stack.size <= SIZE_MAX && stack.size >= 8 &&
               stack.outerReturn >= stack.base && stack.outerReturn - stack.base <= stack.size - 8;
    }

    const Allocation *AddressSpace::find(const forge_rt_image &image) const noexcept {
        const auto found = position(index, image.base);
        return found != index.end() && found->image == &image ? &*found : nullptr;
    }

    uint64_t AddressSpace::findVacant(uint64_t size, uint64_t alignment,
                                      uint64_t hint) const noexcept {
        return vacantRange(allocations(), size, alignment, hint);
    }

    void AddressSpace::prepareCapacity(size_t additional) {
        if (additional > index.max_size() - index.size()) {
            throw std::length_error("allocation index capacity");
        }

        index.reserve(index.size() + additional);
    }

    forge_rt_status AddressSpace::prepare(size_t additional) {
        if (additional > std::numeric_limits<uint64_t>::max() - lastIdentity) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        const auto limit = index.max_size();

        if (additional > limit - index.size()) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        const auto required = index.size() + additional;
        const auto capacity = index.capacity();

        if (required > capacity) {
            const auto growth = std::min(capacity, limit - capacity);
            index.reserve(std::max(required, capacity + growth));
        }

        return FORGE_RT_OK;
    }

    // Insertion within prepared capacity relocates records without allocating or throwing.
    static_assert(std::is_trivially_copyable_v<Allocation>);

    void AddressSpace::insert(Allocation allocation) noexcept {
        // Preparation established both the capacity and the identity.
        assert(index.size() < index.capacity());
        allocation.id = {++lastIdentity};
        index.insert(position(index, allocation.base), allocation);
    }

    forge_rt_status AddressSpace::publish(const ImagePublication &image) {
        return admit(image, nullptr);
    }

    forge_rt_status AddressSpace::publish(const ImagePublication &image,
                                          const StackPublication &stack) {
        assert(validStack(stack.stack));
        return admit(image, &stack);
    }

    forge_rt_status AddressSpace::admit(const ImagePublication &request,
                                        const StackPublication *stack) {
        const auto &image = request.image;
        const auto found = position(index, image.base);
        const bool attached = found != index.end() && found->image == &image;

        if (!attached && !validImage(image)) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        if (!attached && occupied(index, image)) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        if (stack && (occupied(index, stack->stack) || overlaps(stack->stack, image))) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        // No allocation or potentially throwing operation may follow the exclusive claim.
        const size_t additional =
            static_cast<size_t>(!attached) + static_cast<size_t>(stack != nullptr);
        const auto prepared = prepare(additional);

        if (prepared != FORGE_RT_OK) {
            return prepared;
        }

        if (!attached) {
            const auto status = claimBacking(image);

            if (status != FORGE_RT_OK) {
                return status;
            }

            insert({.base = image.base,
                    .size = image.size,
                    .image = &image,
                    .stackOwner = nullptr,
                    .protections = request.protections,
                    .kind = request.kind,
                    .owner = request.owner,
                    .release = request.release});
        }

        if (stack) {
            insert({.base = stack->stack.base,
                    .size = stack->stack.size,
                    .image = nullptr,
                    .stackOwner = &stack->thread,
                    .kind = AllocationKind::ActiveStack,
                    .owner = stack->owner,
                    .release = ReleaseRule::Leave});
        }

        return FORGE_RT_OK;
    }

    bool AddressSpace::release(const forge_rt_image &image, ReleaseRule rule) noexcept {
        // A stack leaves with its activation and an occurrence's allocations with retirement.
        if (rule != ReleaseRule::Detach && rule != ReleaseRule::HeapFree) {
            return false;
        }

        const auto found = position(index, image.base);

        if (found == index.end() || found->image != &image || found->release != rule) {
            return false;
        }

        index.erase(found);
        return true;
    }

    bool AddressSpace::releaseStack(const Thread &thread) noexcept {
        const auto found = position(index, thread.stack.base);

        if (found == index.end() || found->stackOwner != &thread ||
            found->release != ReleaseRule::Leave) {
            return false;
        }

        index.erase(found);
        return true;
    }

    void AddressSpace::retire() noexcept { index.clear(); }
} // namespace forge::runtime
