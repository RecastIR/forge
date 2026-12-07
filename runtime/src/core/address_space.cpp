#include "address_space.h"

#include "instance.h"

#include "forge/guest_range.h"

#include <algorithm>
#include <bit>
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

        std::span<const forge_rt_image_region> rowsOf(const forge_rt_image &image) {
            return {image.regions, static_cast<size_t>(image.count)};
        }

        // A host's descriptor lends each row as its own borrowed external range.
        bool borrowsRows(const ImagePublication &request) {
            return request.layout.sources.empty() && request.layout.placements.empty();
        }

        // The owner's alignment is a guarantee that congruence relies on. A native start can
        // disprove it but never strengthens it: the record keeps the declared value.
        bool validSource(const BackingSource &source) {
            if (!source.bytes || source.size == 0 || source.size > SIZE_MAX ||
                !std::has_single_bit(source.alignment)) {
                return false;
            }

            const auto start = reinterpret_cast<uintptr_t>(source.bytes);
            return start % source.alignment == 0;
        }

        // The layout must name exactly the bytes and the claim word that each row lends.
        bool validLayout(const forge_rt_image &image, const BackingLayout &layout) {
            const auto rows = rowsOf(image);

            if (layout.placements.size() != rows.size() ||
                !std::ranges::all_of(layout.sources, validSource)) {
                return false;
            }

            for (size_t i = 0; i < rows.size(); ++i) {
                const auto &row = rows[i];
                const auto &placement = layout.placements[i];

                if (placement.source >= layout.sources.size()) {
                    return false;
                }

                const auto &source = layout.sources[placement.source];

                if (placement.offset > source.size || row.size > source.size - placement.offset) {
                    return false;
                }

                const auto offset = static_cast<size_t>(placement.offset);
                const auto *start = static_cast<const uint8_t *>(source.bytes) + offset;

                if (row.bytes != start || row.claim != source.claim) {
                    return false;
                }
            }

            return true;
        }

        // Only an internal owner may describe its storage, and it must describe every row.
        bool describesStorage(const ImagePublication &request) {
            if (borrowsRows(request)) {
                return request.owner == AllocationOwner::Host || request.image.count == 0;
            }

            return validLayout(request.image, request.layout);
        }

        PublicationSize imageSize(const ImagePublication &request) {
            const auto rows = static_cast<size_t>(request.image.count);
            const auto backings = borrowsRows(request) ? rows : request.layout.sources.size();
            return {1, backings, rows};
        }

        // Grow geometrically so that repeated publication stays amortized constant time.
        template <typename Record>
        bool reserveFor(std::vector<Record> &records, size_t additional) {
            const auto limit = records.max_size();

            if (additional > limit - records.size()) {
                return false;
            }

            const auto required = records.size() + additional;
            const auto capacity = records.capacity();

            if (required > capacity) {
                const auto growth = std::min(capacity, limit - capacity);
                records.reserve(std::max(required, capacity + growth));
            }

            return true;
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

    bool establishesCongruence(const Backing &backing, const View &view) noexcept {
        assert(view.backing == backing.id);
        // A canonical start aligned to the modulus gives the view's first byte the native phase
        // of its offset. Wrapping subtraction keeps the phase, because the modulus divides 2^64.
        return backing.alignment >= congruenceModulus &&
               (view.start - view.offset) % congruenceModulus == 0;
    }

    bool validStack(const forge_rt_stack &stack) noexcept {
        const auto range = guestRange(stack);
        return range && stack.bytes && stack.marks && stack.size <= SIZE_MAX && stack.size >= 8 &&
               stack.outerReturn >= stack.base && stack.outerReturn - stack.base <= stack.size - 8;
    }

    std::span<const View> AddressSpace::views(const Allocation &allocation) const noexcept {
        // Views are disjoint and lie inside allocations, so every view that starts in this
        // extent belongs to it.
        const auto last = allocation.base + (allocation.size - 1);
        const auto first = std::ranges::lower_bound(viewRecords, allocation.base, {}, &View::start);
        const auto end = std::ranges::upper_bound(viewRecords, last, {}, &View::start);
        return {first, end};
    }

    const Backing *AddressSpace::backing(BackingId id) const noexcept {
        const auto value = [](const Backing &record) { return record.id.value; };
        const auto found = std::ranges::lower_bound(backingRecords, id.value, {}, value);
        return found != backingRecords.end() && found->id == id ? &*found : nullptr;
    }

    const Allocation *AddressSpace::find(const forge_rt_image &image) const noexcept {
        const auto found = position(index, image.base);
        return found != index.end() && found->image == &image ? &*found : nullptr;
    }

    uint64_t AddressSpace::findVacant(uint64_t size, uint64_t alignment,
                                      uint64_t hint) const noexcept {
        return vacantRange(allocations(), size, alignment, hint);
    }

    void AddressSpace::prepareCapacity(PublicationSize additional) {
        if (!reserveFor(index, additional.allocations) ||
            !reserveFor(backingRecords, additional.backings) ||
            !reserveFor(viewRecords, additional.views)) {
            throw std::length_error("address space capacity");
        }
    }

    forge_rt_status AddressSpace::prepare(PublicationSize additional) {
        constexpr auto maximum = std::numeric_limits<uint64_t>::max();

        if (additional.allocations > maximum - lastIdentity ||
            additional.backings > maximum - lastBacking) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        // An exception here leaves only spare capacity behind, which no reader observes.
        if (!reserveFor(index, additional.allocations) ||
            !reserveFor(backingRecords, additional.backings) ||
            !reserveFor(viewRecords, additional.views)) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        return FORGE_RT_OK;
    }

    // Insertion within prepared capacity relocates records without allocating or throwing.
    static_assert(std::is_trivially_copyable_v<Allocation>);
    static_assert(std::is_trivially_copyable_v<Backing>);
    static_assert(std::is_trivially_copyable_v<View>);

    AllocationId AddressSpace::insert(Allocation allocation) noexcept {
        // Preparation established both the capacity and the identity.
        assert(index.size() < index.capacity());
        allocation.id = {++lastIdentity};
        index.insert(position(index, allocation.base), allocation);
        return allocation.id;
    }

    BackingId AddressSpace::insertBacking(const BackingSource &source,
                                          AllocationId allocation) noexcept {
        // Identities ascend, so appending keeps the records sorted.
        assert(backingRecords.size() < backingRecords.capacity());
        const BackingId id{++lastBacking};
        backingRecords.push_back({id, source.kind, source.owner,
                                  static_cast<const uint8_t *>(source.bytes), source.size,
                                  source.alignment, source.claim, allocation});
        return id;
    }

    void AddressSpace::publishImage(const ImagePublication &request) noexcept {
        const auto &image = request.image;
        const auto rows = rowsOf(image);
        const auto allocation = insert({.base = image.base,
                                        .size = image.size,
                                        .image = &image,
                                        .stackOwner = nullptr,
                                        .protections = request.protections,
                                        .kind = request.kind,
                                        .owner = request.owner,
                                        .release = request.release});

        // The new allocation is disjoint from every other, so its views form one block.
        const auto at = std::ranges::lower_bound(viewRecords, image.base, {}, &View::start) -
                        viewRecords.begin();
        const auto appended = static_cast<std::ptrdiff_t>(viewRecords.size());
        const auto firstBacking = backingRecords.size();
        const bool borrowed = borrowsRows(request);

        for (const auto &source : request.layout.sources) {
            insertBacking(source, allocation);
        }

        assert(viewRecords.size() + rows.size() <= viewRecords.capacity());

        for (size_t i = 0; i < rows.size(); ++i) {
            const auto &row = rows[i];
            const auto placement = borrowed ? RowPlacement{i, 0} : request.layout.placements[i];

            if (borrowed) {
                // The lent row is all that is known about this storage.
                insertBacking({row.bytes, row.size, BackingKind::BorrowedExternal,
                               StorageOwner::Host, alignof(uint8_t), row.claim},
                              allocation);
            }

            const auto &record = backingRecords[firstBacking + placement.source];
            const auto offset = static_cast<size_t>(placement.offset);
            viewRecords.push_back({row.start, row.size, record.id, placement.offset,
                                   row.permissions, record.bytes + offset});
        }

        std::rotate(viewRecords.begin() + at, viewRecords.begin() + appended, viewRecords.end());
    }

    void AddressSpace::publishStack(const StackPublication &request) noexcept {
        const auto &stack = request.stack;
        const auto allocation = insert({.base = stack.base,
                                        .size = stack.size,
                                        .image = nullptr,
                                        .stackOwner = &request.thread,
                                        .kind = AllocationKind::ActiveStack,
                                        .owner = request.owner,
                                        .release = ReleaseRule::Leave});

        // Stack bytes are untyped. Their marks stay execution-safety metadata of the thread.
        const bool hosted = request.owner == AllocationOwner::Host;
        const BackingSource source{
            stack.bytes, stack.size,
            hosted ? BackingKind::BorrowedExternal : BackingKind::AnonymousPrivate,
            hosted ? StorageOwner::Host : StorageOwner::Occurrence, alignof(uint8_t)};
        const auto id = insertBacking(source, allocation);

        assert(viewRecords.size() < viewRecords.capacity());
        const auto at = std::ranges::lower_bound(viewRecords, stack.base, {}, &View::start);
        viewRecords.insert(at, {stack.base, stack.size, id, 0, FORGE_RT_READ | FORGE_RT_WRITE,
                                static_cast<const uint8_t *>(stack.bytes)});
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

        // An internal owner's inconsistent layout is a runtime defect, not a host error.
        if (!attached && !describesStorage(request)) {
            return FORGE_RT_INTERNAL_ERROR;
        }

        if (!attached && occupied(index, image)) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        if (stack && (occupied(index, stack->stack) || overlaps(stack->stack, image))) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        // No allocation or potentially throwing operation may follow the exclusive claim.
        auto additional = attached ? PublicationSize{} : imageSize(request);

        if (stack) {
            ++additional.allocations;
            ++additional.backings;
            ++additional.views;
        }

        const auto prepared = prepare(additional);

        if (prepared != FORGE_RT_OK) {
            return prepared;
        }

        if (!attached) {
            const auto status = claimBacking(image);

            if (status != FORGE_RT_OK) {
                return status;
            }

            publishImage(request);
        }

        if (stack) {
            publishStack(*stack);
        }

        return FORGE_RT_OK;
    }

    void AddressSpace::remove(std::vector<Allocation>::const_iterator allocation) noexcept {
        // The views and backing records leave with the allocation, before its owner releases
        // the storage they describe. No other allocation's views refer to these backings.
        const auto lent = views(*allocation);
        const auto first = viewRecords.begin() + (lent.data() - viewRecords.data());
        viewRecords.erase(first, first + static_cast<std::ptrdiff_t>(lent.size()));
        std::erase_if(backingRecords,
                      [&](const Backing &record) { return record.allocation == allocation->id; });
        index.erase(allocation);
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

        remove(found);
        return true;
    }

    bool AddressSpace::releaseStack(const Thread &thread) noexcept {
        const auto found = position(index, thread.stack.base);

        if (found == index.end() || found->stackOwner != &thread ||
            found->release != ReleaseRule::Leave) {
            return false;
        }

        remove(found);
        return true;
    }

    void AddressSpace::retire() noexcept {
        viewRecords.clear();
        backingRecords.clear();
        index.clear();
    }
} // namespace forge::runtime
