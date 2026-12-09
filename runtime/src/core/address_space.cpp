#include "address_space.h"

#include "instance.h"
#include "page_protection.h"

#include "forge/guest_range.h"

#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <limits>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <type_traits>
#include <utility>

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

                // Compiled guest code depends on executable bytes, so no row may also write them.
                if ((row.permissions & FORGE_RT_WRITE) != 0 &&
                    (row.permissions & FORGE_RT_EXECUTE) != 0) {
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

        // The inclusive native byte range that a row or view lends. Host pointers are not
        // validated against the native address space, so the end saturates instead of wrapping.
        struct LentBytes {
            uintptr_t first;
            uintptr_t last;
            uint32_t permissions;
        };

        template <typename Lent> LentBytes lentBytes(const Lent &lent) {
            const auto first = reinterpret_cast<uintptr_t>(lent.bytes);
            const auto span = static_cast<uintptr_t>(lent.size - 1);
            const auto last = span > UINTPTR_MAX - first ? UINTPTR_MAX : first + span;
            return {first, last, lent.permissions};
        }

        // Compiled guest code depends on the bytes behind every executable view. These native
        // ranges detect overlapping byte views, including borrowed ranges. Distinct native
        // mappings of the same underlying storage remain the trusted host's responsibility.
        bool executableAlias(const LentBytes &left, const LentBytes &right) {
            const auto writesCode = [](const LentBytes &code, const LentBytes &data) {
                return (code.permissions & FORGE_RT_EXECUTE) != 0 &&
                       (data.permissions & FORGE_RT_WRITE) != 0;
            };

            if (!writesCode(left, right) && !writesCode(right, left)) {
                return false;
            }

            return left.first <= right.last && right.first <= left.last;
        }

        template <typename Lent>
        bool aliasesAny(const LentBytes &added, std::span<const Lent> others) {
            return std::ranges::any_of(others, [&](const Lent &other) {
                return executableAlias(added, lentBytes(other));
            });
        }

        // Check the ranges a publication adds before anything is claimed or recorded. A conflict
        // within the request is a malformed descriptor. A conflict with a live view contradicts
        // an existing mapping. The check allocates nothing, so a refusal leaves no trace.
        forge_rt_status checkExecutableAliases(std::span<const View> live,
                                               std::span<const forge_rt_image_region> rows,
                                               const StackPublication *stack) {
            // A lent stack is guest-writable data.
            std::array<forge_rt_image_region, 1> stackRow{};
            std::span<const forge_rt_image_region> lentStack;

            if (stack) {
                stackRow[0].size = stack->stack.size;
                stackRow[0].bytes = stack->stack.bytes;
                stackRow[0].permissions = FORGE_RT_READ | FORGE_RT_WRITE;
                lentStack = stackRow;
            }

            for (size_t i = 0; i < rows.size(); ++i) {
                const auto row = lentBytes(rows[i]);

                if (aliasesAny(row, rows.subspan(i + 1)) || aliasesAny(row, lentStack)) {
                    return FORGE_RT_INVALID_ARGUMENT;
                }

                if (aliasesAny(row, live)) {
                    return FORGE_RT_MAPPING_CONFLICT;
                }
            }

            for (const auto &lent : lentStack) {
                if (aliasesAny(lentBytes(lent), live)) {
                    return FORGE_RT_MAPPING_CONFLICT;
                }
            }

            return FORGE_RT_OK;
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

                // Only the artifact's immutable template establishes stable internal code.
                // A read-only view or a missing claim never makes occurrence-owned storage
                // immutable, even when no writable view of that storage is currently published.
                if ((row.permissions & FORGE_RT_EXECUTE) != 0 &&
                    (source.kind != BackingKind::ImageTemplate ||
                     source.owner != StorageOwner::Artifact || source.claim != nullptr)) {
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

        // Whether every byte of [base, base + size) lies in the Windows user envelope.
        bool userRange(uint64_t base, uint64_t size) {
            return base >= guestUserFirst && base <= guestUserLast &&
                   size - 1 <= guestUserLast - base;
        }

        // The host bytes that cover size guest bytes: whole host pages, checked so that a
        // rounding that would wrap or exceed the host's object size is refused.
        std::optional<uint64_t> mappingExtent(uint64_t size, uint64_t hostPage) {
            const auto mask = hostPage - 1;

            if (size > std::numeric_limits<uint64_t>::max() - mask) {
                return std::nullopt;
            }

            const auto extent = (size + mask) & ~mask;

            if (extent > std::numeric_limits<size_t>::max()) {
                return std::nullopt;
            }

            return extent;
        }

        // The bytes of this run that the commitment account charges.
        uint64_t committedSize(const PageRun &run) {
            return run.state.commitment == Commitment::Committed ? run.last - run.first + 1 : 0;
        }

        // Same-state neighbours of one allocation share a run.
        bool extends(const PageRun &run, uint64_t first, AllocationId allocation, PageState state) {
            return run.allocation == allocation && run.state == state && run.last + 1 == first;
        }

        // Bytes of [first, last] that rows lend, where no source establishes their state, are
        // committed without a page-level restriction. The remaining bytes keep that state. Rows
        // are sorted and disjoint, and the first one ends at or after first.
        template <typename Add>
        void addUnknownStretch(const Add &add, std::span<const forge_rt_image_region> rows,
                               uint64_t first, uint64_t last, PageState unknown) {
            auto at = first;

            for (const auto &row : rows) {
                if (row.start > last) {
                    break;
                }

                const auto lentFirst = std::max(at, row.start);
                const auto lentLast = std::min(last, row.start + (row.size - 1));

                if (lentFirst > at) {
                    add(at, lentFirst - 1, unknown);
                }

                add(lentFirst, lentLast, {Commitment::Committed, unrestrictedPermissions});

                if (lentLast == last) {
                    return;
                }

                at = lentLast + 1;
            }

            add(at, last, unknown);
        }

        // Emit the initial runs of an image allocation in address order, coalesced. Source facts
        // establish the initial state of each byte. A row on reserved bytes contradicts its own
        // descriptor and is a runtime defect.
        template <typename Emit>
        forge_rt_status emitInitialRuns(const ImagePublication &request, Emit emit) {
            const auto &image = request.image;
            const auto rows = rowsOf(image);
            auto row = rows.begin();
            std::optional<PageRun> pending;

            const auto add = [&](uint64_t first, uint64_t last, PageState state) {
                if (pending && extends(*pending, first, {}, state)) {
                    pending->last = last;
                    return;
                }

                if (pending) {
                    emit(*pending);
                }

                pending = PageRun{first, last, {}, state};
            };

            uint64_t rva = 0;

            while (rva < image.size) {
                const auto source = request.facts
                                        ? request.facts->initialState(rva, image.size)
                                        : ImagePageFacts::InitialState{image.size - 1, PageState{}};
                const auto first = image.base + rva;
                const auto last = image.base + source.last;
                rva = source.last + 1;

                // Rows are sorted and disjoint. Visit those that overlap [first, last].
                while (row != rows.end() && row->start + (row->size - 1) < first) {
                    ++row;
                }

                const bool lends = row != rows.end() && row->start <= last;

                if (source.state.commitment == Commitment::Reserved && lends) {
                    return FORGE_RT_INTERNAL_ERROR;
                }

                if (source.state.commitment == Commitment::Unknown) {
                    addUnknownStretch(add, {row, rows.end()}, first, last, source.state);
                } else {
                    add(first, last, source.state);
                }
            }

            if (pending) {
                emit(*pending);
            }

            return FORGE_RT_OK;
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

    AddressSpace::~AddressSpace() {
        // An owner that can report a native failure has already retired the address space.
        [[maybe_unused]] const auto status = retire();
        assert(status == FORGE_RT_OK);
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

    bool AddressSpace::admitsCommitment(uint64_t bytes) const noexcept {
        // A ceiling lowered below the account admits nothing further. The maximum ceiling still
        // refuses a charge that the account could not represent.
        return committedBytes <= ceiling && bytes <= ceiling - committedBytes;
    }

    void AddressSpace::setCommitLimit(uint64_t limit) noexcept {
        assert(index.empty() && committedBytes == 0);
        ceiling = limit;
    }

    void AddressSpace::prepareCapacity(PublicationSize additional) {
        if (!reserveFor(index, additional.allocations) ||
            !reserveFor(backingRecords, additional.backings) ||
            !reserveFor(viewRecords, additional.views) ||
            !reserveFor(runRecords, additional.runs)) {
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
            !reserveFor(viewRecords, additional.views) ||
            !reserveFor(runRecords, additional.runs)) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        return FORGE_RT_OK;
    }

    // Insertion within prepared capacity relocates records without allocating or throwing.
    static_assert(std::is_trivially_copyable_v<Allocation>);
    static_assert(std::is_trivially_copyable_v<Backing>);
    static_assert(std::is_trivially_copyable_v<View>);
    static_assert(std::is_trivially_copyable_v<PageRun>);
    static_assert(std::is_trivially_copyable_v<RealizedRange>);
    static_assert(std::is_trivially_copyable_v<OmittedRealization>);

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
                                        .facts = request.facts,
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

        // Admission counted these runs and rejected every contradiction. The runs of disjoint
        // allocations form disjoint blocks.
        const auto runsAt = std::ranges::lower_bound(runRecords, image.base, {}, &PageRun::first) -
                            runRecords.begin();
        const auto runsAppended = static_cast<std::ptrdiff_t>(runRecords.size());
        [[maybe_unused]] const auto emitted = emitInitialRuns(request, [&](PageRun run) {
            assert(runRecords.size() < runRecords.capacity());
            run.allocation = allocation;
            runRecords.push_back(run);
        });
        assert(emitted == FORGE_RT_OK);
        std::rotate(runRecords.begin() + runsAt, runRecords.begin() + runsAppended,
                    runRecords.end());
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

        // The view lends the whole stack. Its ceiling alone governs access.
        assert(runRecords.size() < runRecords.capacity());
        const auto run = std::ranges::lower_bound(runRecords, stack.base, {}, &PageRun::first);
        runRecords.insert(run, {stack.base,
                                stack.base + (stack.size - 1),
                                allocation,
                                {Commitment::Committed, unrestrictedPermissions}});
    }

    void AddressSpace::publishReservation(uint64_t base, uint64_t size, uint64_t alignment,
                                          host::AnonymousMapping &&mapping) noexcept {
        const auto allocation = insert({.base = base,
                                        .size = size,
                                        .image = nullptr,
                                        .stackOwner = nullptr,
                                        .kind = AllocationKind::PrivateReservation,
                                        .owner = AllocationOwner::AddressSpace,
                                        .release = ReleaseRule::Release});

        // The backing covers the guest extent. The mapping's tail beyond it is host-page padding
        // that no view lends and no account charges.
        const BackingSource source{mapping.bytes(), size, BackingKind::AnonymousPrivate,
                                   StorageOwner::AddressSpace, alignment};
        const auto id = insertBacking(source, allocation);

        // The view's ceiling adds no restriction. The page state alone governs access.
        assert(viewRecords.size() < viewRecords.capacity());
        const auto at = std::ranges::lower_bound(viewRecords, base, {}, &View::start);
        viewRecords.insert(at, {base, size, id, 0, unrestrictedPermissions, mapping.bytes()});

        // One reserved run covers the reservation, whatever its extent.
        assert(runRecords.size() < runRecords.capacity());
        const auto run = std::ranges::lower_bound(runRecords, base, {}, &PageRun::first);
        runRecords.insert(run, {base, base + (size - 1), allocation, {Commitment::Reserved, 0}});

        // Backing identities ascend, so appending keeps the owners sorted.
        assert(mappings.size() < mappings.capacity());
        mappings.push_back({id, std::move(mapping)});
    }

    forge_rt_status AddressSpace::reserve(const ReservationRequest &request, uint64_t &outBase) {
        const auto size = request.size;

        if (size == 0 || (size & guestPageMask) != 0) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        uint64_t base = 0;

        if (request.base) {
            base = *request.base;

            if ((base & (guestAllocationGranularity - 1)) != 0 || !userRange(base, size)) {
                return FORGE_RT_INVALID_ARGUMENT;
            }

            if (occupied(index, PlannedRange{base, size})) {
                return FORGE_RT_MAPPING_CONFLICT;
            }
        } else {
            // First fit is the lowest vacant granule, so a fit outside the envelope means none.
            base = findVacant(size, guestAllocationGranularity, guestUserFirst);

            if (!base || !userRange(base, size)) {
                return FORGE_RT_RESOURCE_EXHAUSTED;
            }
        }

        // The host page is discovered, never assumed. The mapping's start is aligned to it.
        const auto hostPage = host::hostPageSize();

        if (!hostPage) {
            return FORGE_RT_HOST_CONFIGURATION;
        }

        const auto extent = mappingExtent(size, hostPage);

        if (!extent) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        // Nothing is committed, so the commitment ceiling admits every reservation. Bookkeeping
        // is prepared before the mapping exists, so its failure has nothing native to return.
        const auto prepared = prepare({1, 1, 1, 1});

        if (prepared != FORGE_RT_OK) {
            return prepared;
        }

        if (!reserveFor(mappings, 1)) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        std::optional<host::AnonymousMapping> mapping;
        const auto acquired = host::AnonymousMapping::acquire(*extent, mapping);

        if (acquired.status == host::MappingAcquisition::Status::Exhausted) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        if (acquired.status != host::MappingAcquisition::Status::Acquired) {
            return FORGE_RT_INTERNAL_ERROR;
        }

        // The record declares the host page as its alignment. A start that disproves it is a
        // host defect, and the unpublished mapping is returned before anything is recorded.
        if (reinterpret_cast<uintptr_t>(mapping->bytes()) % hostPage != 0) {
            [[maybe_unused]] const auto error = mapping->retire();
            return FORGE_RT_INTERNAL_ERROR;
        }

        publishReservation(base, size, hostPage, std::move(*mapping));
        outBase = base;
        return FORGE_RT_OK;
    }

    forge_rt_status AddressSpace::releaseReservation(uint64_t base) noexcept {
        const auto found = position(index, base);

        if (found == index.end() || found->base != base ||
            found->kind != AllocationKind::PrivateReservation ||
            found->release != ReleaseRule::Release) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        // A reservation has exactly one view, of the backing that its mapping holds. No access
        // to a reserved page is ever admitted, so no borrow of its bytes can be outstanding.
        const auto lent = views(*found);
        assert(lent.size() == 1);
        const auto id = lent.front().backing;
        const auto owner = std::ranges::lower_bound(
            mappings, id.value, {}, [](const OwnedMapping &entry) { return entry.backing.value; });
        assert(owner != mappings.end() && owner->backing == id);

        // Take the mapping out first, so that no record can lend it once it is returned and the
        // erased slot moves nothing that is still owned.
        auto mapping = std::move(owner->mapping);
        remove(found);
        mappings.erase(owner);

        return mapping.retire() ? FORGE_RT_INTERNAL_ERROR : FORGE_RT_OK;
    }

    uint64_t AddressSpace::mappedExtent() const noexcept {
        uint64_t total = 0;

        for (const auto &owned : mappings) {
            total += owned.mapping.extent();
        }

        return total;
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

        // In the borrowed ABI a null claim represents the host's immutable-backing guarantee.
        // Internal layouts additionally validate their authoritative storage owner below.
        if (!attached && request.owner == AllocationOwner::Host && borrowsRows(request) &&
            std::ranges::any_of(rowsOf(image), [](const auto &row) {
                return (row.permissions & FORGE_RT_EXECUTE) != 0 && row.claim != nullptr;
            })) {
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

        // An attached image's rows are live views already checked at their own admission.
        const auto added = attached ? std::span<const forge_rt_image_region>{} : rowsOf(image);
        const auto aliases = checkExecutableAliases(viewRecords, added, stack);

        if (aliases != FORGE_RT_OK) {
            return aliases;
        }

        // No allocation or potentially throwing operation may follow the exclusive claim.
        auto additional = attached ? PublicationSize{} : imageSize(request);
        uint64_t charge = 0;

        if (!attached) {
            const auto counted = emitInitialRuns(request, [&](const PageRun &run) {
                ++additional.runs;
                charge += committedSize(run);
            });

            if (counted != FORGE_RT_OK) {
                return counted;
            }
        }

        if (stack) {
            ++additional.allocations;
            ++additional.backings;
            ++additional.views;
            ++additional.runs;
        }

        // The whole stack is committed. Disjoint allocations total at most 2^64 bytes, so only
        // a charge that the account could not represent fails this addition.
        const auto stackCharge = stack ? stack->stack.size : 0;
        const bool representable = charge <= std::numeric_limits<uint64_t>::max() - stackCharge;

        // The budget is checked before any preparation, so a refusal leaves nothing behind.
        if (!representable || !admitsCommitment(charge + stackCharge)) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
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

        committedBytes += charge + stackCharge;
        return FORGE_RT_OK;
    }

    void AddressSpace::remove(std::vector<Allocation>::const_iterator allocation) noexcept {
        // The views and backing records leave with the allocation, before its owner releases
        // the storage they describe. No other allocation's views refer to these backings.
        const auto lent = views(*allocation);
        const auto first = viewRecords.begin() + (lent.data() - viewRecords.data());
        viewRecords.erase(first, first + static_cast<std::ptrdiff_t>(lent.size()));

        // Page state and realization leave with it, so a later allocation at the same VAs or
        // with the same storage starts from its own initial state.
        const auto id = allocation->id;
        const auto last = allocation->base + (allocation->size - 1);
        const auto runs =
            std::ranges::lower_bound(runRecords, allocation->base, {}, &PageRun::first);
        const auto runsEnd = std::ranges::upper_bound(runRecords, last, {}, &PageRun::first);

        for (const auto &run : std::span(runs, runsEnd)) {
            committedBytes -= committedSize(run);
        }

        runRecords.erase(runs, runsEnd);

        if (allocation->facts) {
            std::erase_if(realized, [&](const RealizedRange &range) {
                const auto *record = backing(range.backing);
                return !record || record->allocation == id;
            });
            std::erase_if(omitted,
                          [&](const OmittedRealization &pages) { return pages.allocation == id; });
        }

        std::erase_if(backingRecords,
                      [&](const Backing &record) { return record.allocation == id; });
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

    forge_rt_status AddressSpace::retire() noexcept {
        omitted.clear();
        realized.clear();
        runRecords.clear();
        viewRecords.clear();
        backingRecords.clear();
        index.clear();
        committedBytes = 0;

        // No record lends an owned mapping any longer. Every one is returned, even after a
        // failure, and a refused one is abandoned.
        forge_rt_status status = FORGE_RT_OK;

        for (auto &owned : mappings) {
            if (owned.mapping.retire()) {
                status = FORGE_RT_INTERNAL_ERROR;
            }
        }

        mappings.clear();
        return status;
    }

    const Allocation *AddressSpace::allocationAt(uint64_t address) const noexcept {
        const auto after = std::ranges::upper_bound(index, address, {}, &Allocation::base);

        if (after == index.begin() || address - std::prev(after)->base >= std::prev(after)->size) {
            return nullptr;
        }

        return &*std::prev(after);
    }

    const PageRun *AddressSpace::pageRun(uint64_t address) const noexcept {
        const auto after = std::ranges::upper_bound(runRecords, address, {}, &PageRun::first);

        if (after == runRecords.begin() || std::prev(after)->last < address) {
            return nullptr;
        }

        return &*std::prev(after);
    }

    std::optional<uint64_t> AddressSpace::deniedAccess(PageInterval bytes,
                                                       uint32_t access) const noexcept {
        auto run = std::ranges::upper_bound(runRecords, bytes.first, {}, &PageRun::first);

        if (run == runRecords.begin()) {
            return bytes.first;
        }

        auto address = bytes.first;

        for (--run; run != runRecords.end(); ++run) {
            if (run->first > address || run->last < address ||
                run->state.commitment != Commitment::Committed ||
                (run->state.permissions & access) != access) {
                return address;
            }

            if (run->last >= bytes.last) {
                return std::nullopt;
            }

            address = run->last + 1;
        }

        return address;
    }

    namespace {
        // Ranges sort by backing identity, then by first offset.
        auto firstAfter(auto &ranges, BackingId id, uint64_t offset) {
            return std::ranges::lower_bound(ranges, std::pair{id.value, offset}, {},
                                            [](const RealizedRange &range) {
                                                return std::pair{range.backing.value, range.last};
                                            });
        }
    } // namespace

    std::optional<uint64_t> AddressSpace::firstRealized(BackingId id,
                                                        PageInterval bytes) const noexcept {
        const auto found = firstAfter(realized, id, bytes.first);

        if (found == realized.end() || found->backing != id || found->first > bytes.last) {
            return std::nullopt;
        }

        return std::max(found->first, bytes.first);
    }

    std::optional<uint64_t> AddressSpace::firstOmitted(AllocationId id,
                                                       PageInterval pages) const noexcept {
        auto found = std::ranges::lower_bound(omitted, pages.first, {}, &OmittedRealization::last);

        // Entries of different allocations never overlap, so the first candidate decides.
        if (found == omitted.end() || found->allocation != id || found->first > pages.last) {
            return std::nullopt;
        }

        return std::max(found->first, pages.first);
    }

    std::optional<uint64_t> AddressSpace::realizedReach(BackingId id,
                                                        PageInterval bytes) const noexcept {
        // The range containing the last byte, else the last range ending before it.
        auto found = firstAfter(realized, id, bytes.last);

        if (found != realized.end() && found->backing == id && found->first <= bytes.last) {
            return found->last;
        }

        if (found == realized.begin()) {
            return std::nullopt;
        }

        --found;

        if (found->backing != id || found->last < bytes.first) {
            return std::nullopt;
        }

        return found->last;
    }

    std::optional<uint64_t> AddressSpace::omittedReach(AllocationId id,
                                                       PageInterval pages) const noexcept {
        auto found = std::ranges::lower_bound(omitted, pages.last, {}, &OmittedRealization::last);

        if (found != omitted.end() && found->allocation == id && found->first <= pages.last) {
            return found->last;
        }

        if (found == omitted.begin()) {
            return std::nullopt;
        }

        --found;

        if (found->allocation != id || found->last < pages.first) {
            return std::nullopt;
        }

        return found->last;
    }

    PageInterval realizedPlacement(const View &view, PageInterval bytes) noexcept {
        const auto viewLast = view.start + (view.size - 1);
        const auto first = std::max(bytes.first & ~guestPageMask, view.start);
        const auto last = std::min(bytes.last | guestPageMask, viewLast);
        const auto offset = view.offset + (first - view.start);
        return {offset, offset + (last - first)};
    }

    void AddressSpace::stageRealization(const View &view, PageInterval bytes,
                                        StagedRealization &stage) const {
        const auto placed = realizedPlacement(view, bytes);
        const auto found = firstAfter(realized, view.backing, placed.first);
        const bool published = found != realized.end() && found->backing == view.backing &&
                               found->first <= placed.first && found->last >= placed.last;

        if (!published && !stage.covers(view.backing, placed)) {
            stage.backing.push_back({view.backing, placed.first, placed.last});
        }
    }

    void AddressSpace::stageOmitted(AllocationId id, PageInterval pages,
                                    StagedRealization &stage) const {
        const auto found =
            std::ranges::lower_bound(omitted, pages.first, {}, &OmittedRealization::last);
        const bool published = found != omitted.end() && found->allocation == id &&
                               found->first <= pages.first && found->last >= pages.last;

        if (!published) {
            stage.omitted.push_back({id, pages.first, pages.last});
        }
    }

    void AddressSpace::prepareRealization(size_t ranges, size_t omittedPages) {
        if (!reserveFor(realized, ranges) || !reserveFor(omitted, omittedPages)) {
            throw std::length_error("realization capacity");
        }
    }

    void AddressSpace::insertRealized(RealizedRange range) noexcept {
        // Merge every range of this backing that overlaps or abuts the new one.
        const auto begin = firstAfter(realized, range.backing, range.first - (range.first != 0));
        auto end = begin;

        while (end != realized.end() && end->backing == range.backing &&
               end->first <= range.last + (range.last != UINT64_MAX)) {
            ++end;
        }

        if (begin == end) {
            assert(realized.size() < realized.capacity());
            realized.insert(begin, range);
            return;
        }

        begin->first = std::min(begin->first, range.first);
        begin->last = std::max(std::prev(end)->last, range.last);
        realized.erase(std::next(begin), end);
    }

    void AddressSpace::insertOmitted(OmittedRealization pages) noexcept {
        auto begin = std::ranges::lower_bound(omitted, pages.first - (pages.first != 0), {},
                                              &OmittedRealization::last);

        // The preceding allocation can end with an entry that abuts these pages.
        if (begin != omitted.end() && begin->allocation != pages.allocation &&
            begin->last < pages.first) {
            ++begin;
        }

        auto end = begin;

        while (end != omitted.end() && end->allocation == pages.allocation &&
               end->first <= pages.last + (pages.last != UINT64_MAX)) {
            ++end;
        }

        if (begin == end) {
            assert(omitted.size() < omitted.capacity());
            omitted.insert(begin, pages);
            return;
        }

        begin->first = std::min(begin->first, pages.first);
        begin->last = std::max(std::prev(end)->last, pages.last);
        omitted.erase(std::next(begin), end);
    }

    void AddressSpace::publishRealization(const StagedRealization &stage) noexcept {
        for (const auto &range : stage.backing) {
            if (backing(range.backing)) {
                insertRealized(range);
            }
        }

        for (const auto &pages : stage.omitted) {
            const auto after = std::ranges::upper_bound(index, pages.first, {}, &Allocation::base);

            if (after != index.begin() && std::prev(after)->id == pages.allocation) {
                insertOmitted(pages);
            }
        }
    }

    void AddressSpace::prepareAssignment() {
        // Splitting one run around the assigned pages adds at most two records.
        if (!reserveFor(runRecords, 2)) {
            throw std::length_error("page state capacity");
        }
    }

    void AddressSpace::assignPages(AllocationId id, PageInterval pages, PageState state) noexcept {
        assert(!(pages.first & guestPageMask) && (pages.last & guestPageMask) == guestPageMask);
        const auto *first = pageRun(pages.first);
        const auto *last = pageRun(pages.last);
        assert(first && last && first->allocation == id && last->allocation == id);

        // Assignment changes the permissions of committed pages, never their commitment, so the
        // account is unchanged.
        assert(state.commitment == Commitment::Committed && !deniedAccess(pages, 0));

        // Replace the covered runs, plus a same-state neighbour on either side, with at most
        // three coalesced runs: the kept prefix, the assigned pages and the kept suffix.
        auto from = static_cast<size_t>(first - runRecords.data());
        auto to = static_cast<size_t>(last - runRecords.data()) + 1;
        std::array<PageRun, 3> pieces{};
        size_t count = 0;

        const auto add = [&](PageRun run) {
            if (count && extends(pieces[count - 1], run.first, run.allocation, run.state)) {
                pieces[count - 1].last = run.last;
            } else {
                pieces[count++] = run;
            }
        };

        if (from > 0 && extends(runRecords[from - 1], pages.first, id, state)) {
            --from;
            add({runRecords[from].first, pages.first - 1, id, state});
        } else if (first->first < pages.first) {
            add({first->first, pages.first - 1, id, first->state});
        }

        add({pages.first, pages.last, id, state});

        if (last->last > pages.last) {
            add({pages.last + 1, last->last, id, last->state});
        }

        if (to < runRecords.size() && runRecords[to].allocation == id &&
            extends(pieces[count - 1], runRecords[to].first, id, runRecords[to].state)) {
            pieces[count - 1].last = runRecords[to].last;
            ++to;
        }

        const auto replaced = to - from;
        const auto begin = runRecords.begin() + static_cast<std::ptrdiff_t>(from);

        if (count > replaced) {
            assert(runRecords.size() + (count - replaced) <= runRecords.capacity());
            runRecords.insert(begin, count - replaced, PageRun{});
        } else {
            runRecords.erase(begin, begin + static_cast<std::ptrdiff_t>(replaced - count));
        }

        std::ranges::copy(std::span(pieces).first(count),
                          runRecords.begin() + static_cast<std::ptrdiff_t>(from));
    }

    void StagedRealization::clear() noexcept {
        backing.clear();
        omitted.clear();
    }

    void StagedRealization::append(const StagedRealization &other) {
        backing.insert(backing.end(), other.backing.begin(), other.backing.end());
        omitted.insert(omitted.end(), other.omitted.begin(), other.omitted.end());
    }

    bool StagedRealization::covers(BackingId id, PageInterval bytes) const noexcept {
        return std::ranges::any_of(backing, [&](const RealizedRange &range) {
            return range.backing == id && range.first <= bytes.first && range.last >= bytes.last;
        });
    }
} // namespace forge::runtime
