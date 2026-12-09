#include "memory_model.h"

#include <forge/process.h>
#include <forge/runtime.h>

#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <utility>

namespace forge::test {
    namespace {
        constexpr uint32_t readable = FORGE_RT_READ, writable = FORGE_RT_WRITE;
        constexpr uint32_t readWrite = readable | writable;
        constexpr uint32_t unrestricted = readable | writable | FORGE_RT_EXECUTE;
        constexpr uint64_t lowestUser = 0x10000, highestUser = 0x7ffffffeffff;
        constexpr uint64_t allocationGranularity = 0x10000;
        constexpr uint64_t heapBudget = uint64_t{64} * 1024 * 1024, heapCharge = 256;
        constexpr uint64_t placementMaximum = 0x00007fffffffffff;

        // Windows protection constants and error codes, as the Win32 contract defines them.
        constexpr uint32_t noAccess = 1, readOnly = 2, pageReadWrite = 4, writeCopy = 8;
        constexpr uint32_t enclaveUnvalidated = 0x20000000;
        constexpr uint32_t badLength = 24, invalidParameter = 87, invalidAddress = 487,
                           inaccessible = 998;

        uint64_t pageOf(uint64_t address) { return address & ~modelPageMask; }

        uint64_t pageEnd(uint64_t address) { return address | modelPageMask; }

        // The modeled Win32 rule for a protection value: one base flag, and at most one cache
        // modifier, which PAGE_NOACCESS cannot take.
        bool invalidProtection(uint32_t flags) {
            const auto base = flags & 0xffU;
            const auto modifiers = flags & (0x100U | 0x200U | 0x400U);
            const bool single = base != 0 && (base & (base - 1)) == 0;
            const bool oneModifier = (modifiers & (modifiers - 1)) == 0;
            return !single || (modifiers && base == noAccess) || !oneModifier;
        }

        ModelAccess denied(uint64_t address, uint32_t reason, uint32_t access) {
            return {false, address, reason, access};
        }

        void store(std::vector<uint8_t> &bytes, size_t offset, uint64_t value, size_t size) {
            for (size_t i = 0; i < size; ++i) {
                bytes[offset + i] = static_cast<uint8_t>(value >> (8 * i));
            }
        }
    } // namespace

    const ModelAllocation *MemoryModel::allocationAt(uint64_t address) const {
        for (const auto &allocation : allocations) {
            if (allocation.contains(address)) {
                return &allocation;
            }
        }

        return nullptr;
    }

    ModelAllocation *MemoryModel::allocationAt(uint64_t address) {
        return const_cast<ModelAllocation *>(std::as_const(*this).allocationAt(address));
    }

    const ModelView *MemoryModel::viewAt(uint64_t address) const {
        for (const auto &view : views) {
            if (address >= view.start && address - view.start < view.size) {
                return &view;
            }
        }

        return nullptr;
    }

    ModelBacking *MemoryModel::backing(uint64_t id) {
        for (auto &record : backings) {
            if (record.id == id) {
                return &record;
            }
        }

        return nullptr;
    }

    const ModelBacking *MemoryModel::backing(uint64_t id) const {
        return const_cast<MemoryModel *>(this)->backing(id);
    }

    bool MemoryModel::committedWith(uint64_t address, uint32_t access) const {
        const auto *allocation = allocationAt(address);

        if (!allocation) {
            return false;
        }

        const auto offset = address - allocation->base;
        return allocation->commitment[offset] == ModelCommitment::Committed &&
               (allocation->permissions[offset] & access) == access;
    }

    bool MemoryModel::issueIdentity(uint64_t &id) {
        if (lastIdentity == UINT64_MAX) {
            return false;
        }

        id = ++lastIdentity;
        return true;
    }

    bool MemoryModel::issueBacking(uint64_t &id) {
        if (lastBacking == UINT64_MAX) {
            return false;
        }

        id = ++lastBacking;
        return true;
    }

    uint64_t MemoryModel::committed() const {
        uint64_t total = 0;

        for (const auto &allocation : allocations) {
            const auto *state = allocation.commitment.data();

            for (uint64_t offset = 0; offset < allocation.size; ++offset) {
                total += state[offset] == ModelCommitment::Committed ? 1 : 0;
            }
        }

        return total;
    }

    bool MemoryModel::publishImage(uint64_t base, const ModelImage &image) {
        assert(image.size != 0 && image.size <= maximumModelAllocation);
        ModelAllocation allocation;
        allocation.base = base;
        allocation.size = image.size;
        allocation.kind = ModelKind::Image;
        allocation.facts = image.version >= FORGE_RT_PROTECTION_ARTIFACT_VERSION;
        allocation.commitment.assign(image.size, ModelCommitment::Unknown);
        allocation.permissions.assign(image.size, 0);
        allocation.omitted.assign((image.size + modelPageMask) / modelPage, false);

        const auto set = [&](uint64_t first, uint64_t end, ModelCommitment commitment,
                             uint32_t permissions) {
            for (auto offset = first; offset < end && offset < image.size; ++offset) {
                allocation.commitment[offset] = commitment;
                allocation.permissions[offset] = static_cast<uint8_t>(permissions);
            }
        };

        if (allocation.facts) {
            allocation.sections = image.sections;
            const auto &sections = image.sections;
            const uint64_t first =
                sections.empty() ? image.size : std::min<uint64_t>(sections[0].rva, image.size);

            // Headers: known only when the first section starts at or beyond the first page. A
            // measured extent commits through its page end and reserves the remaining padding.
            if (!sections.empty() && first >= modelPage) {
                if (image.sizeOfHeaders) {
                    const auto headers = std::min<uint64_t>(
                        (uint64_t{image.sizeOfHeaders} + modelPageMask) & ~modelPageMask, first);
                    set(0, headers, ModelCommitment::Committed, readable);
                    set(headers, first, ModelCommitment::Reserved, 0);
                } else {
                    set(0, modelPage, ModelCommitment::Committed, readable);
                }
            }

            // Sections commit through their page-rounded end, bounded by the next section.
            for (size_t i = 0; i < sections.size(); ++i) {
                const auto &section = sections[i];
                const uint64_t next = i + 1 < sections.size() ? sections[i + 1].rva : image.size;
                const uint64_t end = section.rva + uint64_t{section.size};
                const auto tail = (end + modelPageMask) & ~modelPageMask;
                set(section.rva, std::min(tail, next), ModelCommitment::Committed,
                    section.attributes & unrestricted);
            }
        }

        // Lent bytes that no source describes are committed and unrestricted.
        for (const auto &row : image.rows) {
            for (auto offset = row.rva; offset < row.rva + row.size; ++offset) {
                assert(allocation.commitment[offset] != ModelCommitment::Reserved);

                if (allocation.commitment[offset] == ModelCommitment::Unknown) {
                    allocation.commitment[offset] = ModelCommitment::Committed;
                    allocation.permissions[offset] = unrestricted;
                }
            }
        }

        // The ceiling refuses the whole publication before any identity is issued.
        const auto charge = static_cast<uint64_t>(
            std::ranges::count(allocation.commitment, ModelCommitment::Committed));
        const auto account = committed();

        if (account > commitLimit || charge > commitLimit - account) {
            return false;
        }

        if (!issueIdentity(allocation.id)) {
            return false;
        }

        std::vector<uint64_t> identities;

        for (const auto &source : image.templates) {
            ModelBacking record;
            [[maybe_unused]] const bool issued = issueBacking(record.id);
            assert(issued);
            record.allocation = allocation.id;
            record.size = source.size;
            record.claimed = !source.immutable;
            record.tracksContents = true;
            record.contents = source.initial;
            record.contents.resize(source.size);
            record.realized.assign(source.size, false);
            identities.push_back(record.id);
            backings.push_back(std::move(record));
        }

        for (const auto &row : image.rows) {
            views.push_back(
                {base + row.rva, row.size, identities[row.backing], row.offset, row.permissions});
        }

        allocations.push_back(std::move(allocation));
        return true;
    }

    void MemoryModel::observe(const ModelAllocation &observed,
                              const std::vector<ModelBacking> &lent,
                              const std::vector<ModelView> &placed) {
        assert(observed.size <= maximumModelAllocation);
        auto allocation = observed;
        allocation.facts = false;
        allocation.commitment.assign(allocation.size, ModelCommitment::Unknown);
        allocation.permissions.assign(allocation.size, 0);
        allocation.omitted.assign((allocation.size + modelPageMask) / modelPage, false);

        for (const auto &view : placed) {
            for (uint64_t i = 0; i < view.size; ++i) {
                allocation.commitment[view.start + i - allocation.base] =
                    ModelCommitment::Committed;
                allocation.permissions[view.start + i - allocation.base] = unrestricted;
            }

            views.push_back(view);
        }

        for (auto record : lent) {
            record.allocation = allocation.id;
            record.realized.assign(record.size, false);
            backings.push_back(std::move(record));
        }

        allocations.push_back(std::move(allocation));
    }

    void MemoryModel::observeIdentities(uint64_t lastAllocation, uint64_t lastBackingId) {
        assert(lastAllocation >= lastIdentity && lastBackingId >= lastBacking);
        lastIdentity = lastAllocation;
        lastBacking = lastBackingId;
    }

    ModelAccess MemoryModel::access(uint64_t address, uint64_t size, uint32_t access) const {
        for (uint64_t i = 0; i < size; ++i) {
            const auto byte = address + i;
            const auto *view = viewAt(byte);

            if (!view) {
                return denied(byte, FORGE_RT_FAULT_UNMAPPED, access);
            }

            if ((view->permissions & access) != access || !committedWith(byte, access)) {
                return denied(byte, FORGE_RT_FAULT_PERMISSION, access);
            }
        }

        return {};
    }

    void MemoryModel::realizeView(const ModelView &view, uint64_t first, uint64_t last) {
        // The view places these bytes on the guest pages they touch.
        const auto viewLast = view.start + (view.size - 1);
        const auto from = std::max(pageOf(first), view.start);
        const auto to = std::min(pageEnd(last), viewLast);
        auto &record = *backing(view.backing);

        for (auto va = from; va <= to; ++va) {
            record.realized[view.offset + (va - view.start)] = true;
        }
    }

    void MemoryModel::realizeWrite(uint64_t first, uint64_t last) {
        for (const auto &view : views) {
            const auto viewLast = view.start + (view.size - 1);

            if (view.start > last || viewLast < first) {
                continue;
            }

            if (allocationAt(view.start)->facts) {
                realizeView(view, std::max(first, view.start), std::min(last, viewLast));
            }
        }
    }

    ModelAccess MemoryModel::write(uint64_t address, const std::vector<uint8_t> &bytes) {
        const auto checked = access(address, bytes.size(), writable);

        if (!checked.admitted || bytes.empty()) {
            return checked;
        }

        realizeWrite(address, address + (bytes.size() - 1));

        for (size_t i = 0; i < bytes.size(); ++i) {
            const auto *view = viewAt(address + i);
            auto &record = *backing(view->backing);

            if (record.tracksContents) {
                record.contents[view->offset + (address + i - view->start)] = bytes[i];
            }
        }

        return checked;
    }

    std::optional<std::vector<uint8_t>> MemoryModel::read(uint64_t address, uint64_t size) const {
        std::vector<uint8_t> bytes(size);

        for (uint64_t i = 0; i < size; ++i) {
            const auto *view = viewAt(address + i);
            const auto *record = view ? backing(view->backing) : nullptr;

            if (!record || !record->tracksContents) {
                return {};
            }

            bytes[i] = record->contents[view->offset + (address + i - view->start)];
        }

        return bytes;
    }

    bool MemoryModel::resolve(uint64_t address, uint64_t size, uint32_t requested) {
        const auto *view = viewAt(address);

        if (!view || size == 0 || size - 1 > view->start + (view->size - 1) - address) {
            return false;
        }

        if (allocationAt(address)->kind == ModelKind::Stack ||
            (view->permissions & requested) != requested) {
            return false;
        }

        for (uint64_t i = 0; i < size; ++i) {
            if (!committedWith(address + i, requested)) {
                return false;
            }
        }

        if ((requested & writable) && allocationAt(address)->facts) {
            const auto copy = *view;
            realizeView(copy, address, address + (size - 1));
        }

        return true;
    }

    uint64_t MemoryModel::vacant(uint64_t size, uint64_t alignment, uint64_t hint) const {
        // First fit: the lowest aligned base at or above the hint whose bytes no allocation
        // holds. Each failed candidate moves past the allocation it overlaps.
        auto base = hint;

        for (;;) {
            if (base > placementMaximum || size - 1 > placementMaximum - base) {
                return 0;
            }

            const ModelAllocation *overlap = nullptr;

            for (const auto &allocation : allocations) {
                if (allocation.base <= base + (size - 1) && base <= allocation.last()) {
                    if (!overlap || allocation.base < overlap->base) {
                        overlap = &allocation;
                    }
                }
            }

            if (!overlap) {
                return base;
            }

            if (overlap->last() > placementMaximum - alignment) {
                return 0;
            }

            base = (overlap->last() + alignment) & ~(alignment - 1);
        }
    }

    ModelHeapResult MemoryModel::allocateHeap(uint64_t size, uint64_t &address) {
        size = std::max<uint64_t>(size, 1);

        if (size > heapBudget - heapCharge || size + heapCharge > heapBudget - heapUsage) {
            return ModelHeapResult::Exhausted;
        }

        auto base = vacant(size, 16, heapHint);

        if (!base) {
            base = vacant(size, 16, 65536);
        }

        const auto account = committed();

        if (!base || account > commitLimit || size > commitLimit - account) {
            return ModelHeapResult::Exhausted;
        }

        if (lastIdentity == UINT64_MAX || lastBacking == UINT64_MAX) {
            return ModelHeapResult::IdentitiesExhausted;
        }

        assert(size <= maximumModelAllocation);
        ModelAllocation block;
        issueIdentity(block.id);
        block.base = base;
        block.size = size;
        block.kind = ModelKind::Heap;
        block.commitment.assign(size, ModelCommitment::Committed);
        block.permissions.assign(size, unrestricted);
        block.omitted.assign((size + modelPageMask) / modelPage, false);

        ModelBacking record;
        issueBacking(record.id);
        record.allocation = block.id;
        record.size = size;
        record.claimed = true;
        record.tracksContents = true;
        record.contents.assign(size, 0);
        record.realized.assign(size, false);
        views.push_back({base, size, record.id, 0, readWrite});
        backings.push_back(std::move(record));
        allocations.push_back(std::move(block));

        heapHint = (base + size + 15) & ~uint64_t{15};
        heapUsage += size + heapCharge;
        address = base;
        return ModelHeapResult::Allocated;
    }

    bool MemoryModel::freeHeap(uint64_t address) {
        const auto found = std::ranges::find_if(allocations, [&](const ModelAllocation &record) {
            return record.kind == ModelKind::Heap && record.base == address;
        });

        if (found == allocations.end()) {
            return false;
        }

        const auto id = found->id;
        std::erase_if(views, [&](const ModelView &view) { return found->contains(view.start); });
        std::erase_if(backings,
                      [&](const ModelBacking &record) { return record.allocation == id; });
        heapHint = std::min(heapHint, address);
        heapUsage -= found->size + heapCharge;
        allocations.erase(found);
        return true;
    }

    ModelReservation MemoryModel::reserve(std::optional<uint64_t> requested, uint64_t size,
                                          uint64_t &address) {
        if (size == 0 || (size & modelPageMask)) {
            return ModelReservation::Invalid;
        }

        uint64_t base = 0;

        if (requested) {
            base = *requested;

            if (base % allocationGranularity || base < lowestUser || base > highestUser ||
                size - 1 > highestUser - base) {
                return ModelReservation::Invalid;
            }

            const bool overlaps = std::ranges::any_of(allocations, [&](const auto &allocation) {
                return allocation.base <= base + (size - 1) && base <= allocation.last();
            });

            if (overlaps) {
                return ModelReservation::Conflict;
            }
        } else {
            base = vacant(size, allocationGranularity, lowestUser);

            if (!base || size - 1 > highestUser - base) {
                return ModelReservation::Exhausted;
            }
        }

        if (lastIdentity == UINT64_MAX || lastBacking == UINT64_MAX) {
            return ModelReservation::IdentitiesExhausted;
        }

        // Every byte is reserved without access; the view's ceiling restricts nothing.
        assert(size <= maximumModelAllocation);
        ModelAllocation reservation;
        issueIdentity(reservation.id);
        reservation.base = base;
        reservation.size = size;
        reservation.kind = ModelKind::Reservation;
        reservation.commitment.assign(size, ModelCommitment::Reserved);
        reservation.permissions.assign(size, 0);
        reservation.omitted.assign(size / modelPage, false);

        ModelBacking record;
        issueBacking(record.id);
        record.allocation = reservation.id;
        record.size = size;
        record.realized.assign(size, false);
        views.push_back({base, size, record.id, 0, unrestricted});
        backings.push_back(std::move(record));
        allocations.push_back(std::move(reservation));

        address = base;
        return ModelReservation::Reserved;
    }

    bool MemoryModel::release(uint64_t base) {
        const auto found = std::ranges::find_if(allocations, [&](const ModelAllocation &record) {
            return record.kind == ModelKind::Reservation && record.base == base;
        });

        if (found == allocations.end()) {
            return false;
        }

        const auto id = found->id;
        std::erase_if(views, [&](const ModelView &view) { return found->contains(view.start); });
        std::erase_if(backings,
                      [&](const ModelBacking &record) { return record.allocation == id; });
        allocations.erase(found);
        return true;
    }

    bool MemoryModel::privatePage(const ModelAllocation &allocation, uint64_t page) const {
        if (allocation.omitted[(page - allocation.base) / modelPage]) {
            return true;
        }

        // A writable view makes its page private when it places a realized byte on it.
        for (const auto &view : views) {
            if (!allocation.contains(view.start) || !(view.permissions & writable)) {
                continue;
            }

            const auto viewLast = view.start + (view.size - 1);
            const auto from = std::max(page, view.start);
            const auto to = std::min(pageEnd(page), viewLast);
            const auto &record = *backing(view.backing);

            for (auto va = from; va <= to && from <= to; ++va) {
                if (record.realized[view.offset + (va - view.start)]) {
                    return true;
                }
            }
        }

        return false;
    }

    // A query output fault on a page that a Windows query could make writable, or whose state
    // is undescribed, is unsupported rather than a fault.
    bool MemoryModel::unavailableOutput(uint64_t address) const {
        const auto *allocation = allocationAt(address);

        if (!allocation || !allocation->facts) {
            return false;
        }

        const auto offset = address - allocation->base;
        const auto commitment = allocation->commitment[offset];
        return commitment == ModelCommitment::Unknown ||
               (commitment == ModelCommitment::Committed &&
                (allocation->permissions[offset] & writable));
    }

    // A probe point of a VirtualQuery output starting at output.
    bool MemoryModel::probePoint(uint64_t output, uint64_t point, bool &omitted,
                                 const ModelView *&view) const {
        view = viewAt(point);
        omitted = !view;

        if (view) {
            return (view->permissions & writable) && committedWith(point, writable);
        }

        // An unlent page of a describable image beyond the 48 result bytes is written by the
        // probe when Windows would describe it as writable. The result bytes themselves must be
        // lent, because the query stores them.
        const auto *allocation = allocationAt(point);

        if (!allocation || !allocation->facts || point - output < 48) {
            return false;
        }

        const auto offset = point - allocation->base;
        return allocation->commitment[offset] == ModelCommitment::Committed &&
               allocation->permissions[offset] == readWrite;
    }

    void MemoryModel::realizeProbe(uint64_t output, uint64_t last) {
        // The probe points are the first byte and each later page start.
        for (auto point = output;;) {
            bool omitted = false;
            const ModelView *view = nullptr;
            [[maybe_unused]] const bool admitted = probePoint(output, point, omitted, view);
            assert(admitted);
            auto *allocation = allocationAt(point);

            if (omitted) {
                allocation->omitted[(pageOf(point) - allocation->base) / modelPage] = true;
            } else if (allocation->facts) {
                const auto copy = *view;
                realizeView(copy, point, point);
            }

            if (pageEnd(point) >= last) {
                return;
            }

            point = pageEnd(point) + 1;
        }
    }

    bool MemoryModel::protectionEligible(const ModelAllocation &allocation, uint64_t first,
                                         uint64_t last) const {
        // Complete pages of private, non-executable writable section data, every byte lent by
        // a writable view of claimed storage.
        for (auto va = first; va <= last; ++va) {
            const auto offset = va - allocation.base;
            const bool inSection = std::ranges::any_of(allocation.sections, [&](const auto &s) {
                return offset >= s.rva && offset - s.rva < s.size &&
                       (s.attributes & ~FORGE_RT_LOADER_MAY_WRITE) == readWrite;
            });
            const auto *view = viewAt(va);

            if (!inSection || !view || view->permissions != readWrite ||
                !backing(view->backing)->claimed) {
                return false;
            }
        }

        return true;
    }

    ModelProtection MemoryModel::protect(uint64_t address, uint64_t size, uint32_t protection,
                                         uint64_t output) {
        using Result = ModelProtection::Result;

        if (invalidProtection(protection)) {
            return {Result::Failed, invalidParameter, {}};
        }

        if (output < lowestUser || output > highestUser - 3) {
            return {Result::Failed, inaccessible, {}};
        }

        // An output that a protection change could make writable is unsupported rather than a
        // fault: its page lies in a writable section and its state admits the store.
        if (const auto checked = access(output, 4, writable); !checked.admitted) {
            const auto *allocation = allocationAt(checked.address);
            bool unavailable = false;

            if (allocation && allocation->facts && committedWith(checked.address, writable)) {
                // The section that starts last at or before the faulting byte.
                const auto offset = checked.address - allocation->base;
                const ModelSection *section = nullptr;

                for (const auto &candidate : allocation->sections) {
                    if (candidate.rva <= offset) {
                        section = &candidate;
                    }
                }

                unavailable =
                    section && (section->attributes & writable) &&
                    offset / modelPage <= (uint64_t{section->rva} + section->size - 1) / modelPage;
            }

            return unavailable ? ModelProtection{Result::Unsupported, 0, {}}
                               : ModelProtection{Result::Failed, inaccessible, {}};
        }

        if (size == 0) {
            realizeWrite(output, output + 3);
            return {Result::Failed, invalidParameter, {}};
        }

        if (address > highestUser || size - 1 > highestUser - address) {
            return {Result::Failed, invalidParameter, {}};
        }

        const auto first = pageOf(address), last = pageEnd(address + (size - 1));
        const auto *allocation = address < lowestUser ? nullptr : allocationAt(address);
        bool unmapped = address < lowestUser;

        if (!unmapped && !allocation) {
            // Padding around an allocation without facts is of unknown extent.
            unmapped = std::ranges::none_of(allocations, [&](const ModelAllocation &record) {
                return !record.facts && record.base <= pageEnd(first) && record.last() >= first;
            });

            if (!unmapped) {
                return {Result::Unsupported, 0, {}};
            }
        }

        if (!unmapped && !allocation->facts) {
            return {Result::Unsupported, 0, {}};
        }

        // After the output probe, a range rejection still stores PAGE_NOACCESS.
        if (unmapped || first < allocation->base || last > allocation->last()) {
            write(output, {noAccess, 0, 0, 0});
            return {Result::Failed, invalidAddress, noAccess};
        }

        const bool requestsReadOnly =
            protection == readOnly || protection == (enclaveUnvalidated | readOnly);

        if (!protectionEligible(*allocation, first, last) ||
            (!requestsReadOnly && protection != pageReadWrite)) {
            return {Result::Unsupported, 0, {}};
        }

        // The previous protection counts the output's realization as published.
        uint32_t previous = readOnly;

        if (committedWith(first, writable)) {
            MemoryModel pending = *this;
            pending.realizeWrite(output, output + 3);
            previous = pending.privatePage(*pending.allocationAt(first), first) ? pageReadWrite
                                                                                : writeCopy;
        }

        realizeWrite(output, output + 3);
        const bool losesOutput = requestsReadOnly && output <= last && output + 3 >= first;
        std::optional<uint32_t> stored;

        if (!losesOutput) {
            write(output, {static_cast<uint8_t>(previous), 0, 0, 0});
            stored = previous;
        }

        auto &target = *allocationAt(first);
        const auto permissions = protection == pageReadWrite ? readWrite : readable;

        for (auto va = first; va <= last; ++va) {
            target.commitment[va - target.base] = ModelCommitment::Committed;
            target.permissions[va - target.base] = static_cast<uint8_t>(permissions);
        }

        return {Result::Changed, 0, stored};
    }

    ModelQuery MemoryModel::query(uint64_t target, uint64_t output, uint64_t length) {
        using Result = ModelQuery::Result;
        ModelQuery outcome;

        if (length < 48) {
            outcome.result = Result::Failed;
            outcome.error = badLength;
            return outcome;
        }

        if (output < lowestUser || output % 8 || output > highestUser ||
            length - 1 > highestUser - output) {
            outcome.result = Result::Failed;
            outcome.error = inaccessible;
            return outcome;
        }

        const auto last = output + (length - 1);

        for (auto point = output;;) {
            bool omitted = false;
            const ModelView *view = nullptr;

            if (!probePoint(output, point, omitted, view)) {
                if (unavailableOutput(point)) {
                    outcome.result = Result::Unsupported;
                    return outcome;
                }

                if (point > output) {
                    realizeProbe(output, point - 1);
                }

                outcome.result = Result::Failed;
                outcome.error = inaccessible;
                return outcome;
            }

            if (pageEnd(point) >= last) {
                break;
            }

            point = pageEnd(point) + 1;
        }

        if (target > highestUser) {
            realizeProbe(output, last);
            outcome.result = Result::Failed;
            outcome.error = invalidParameter;
            return outcome;
        }

        const auto ready = access(output, 48, writable);

        if (!ready.admitted && unavailableOutput(ready.address)) {
            outcome.result = Result::Unsupported;
            return outcome;
        }

        const auto *image = allocationAt(pageOf(target));

        if (!image || !image->facts || ((image->base | image->size) & modelPageMask) ||
            image->base < lowestUser || image->last() > highestUser) {
            outcome.result = Result::Unsupported;
            return outcome;
        }

        // The description counts the pending probe as published.
        MemoryModel pending = *this;
        pending.realizeProbe(output, last);
        const auto &described = *pending.allocationAt(pageOf(target));

        // One page's description: unknown pages are undescribed, reserved pages have no access,
        // and committed writable pages are private or pristine.
        struct Description {
            bool known = false;
            uint32_t state = 0, protection = 0;

            bool operator==(const Description &) const = default;
        };

        const auto description = [&](uint64_t page) {
            const auto offset = page - described.base;
            const auto commitment = described.commitment[offset];

            if (commitment == ModelCommitment::Unknown) {
                return Description{};
            }

            if (commitment == ModelCommitment::Reserved) {
                return Description{true, 0x2000, 0};
            }

            if (!(described.permissions[offset] & writable)) {
                return Description{true, 0x1000, readOnly};
            }

            const bool privatePage = pending.privatePage(described, page);
            return Description{true, 0x1000, privatePage ? pageReadWrite : writeCopy};
        };

        const auto page = pageOf(target);
        const auto first = description(page);

        if (!first.known) {
            outcome.result = Result::Unsupported;
            return outcome;
        }

        auto end = page + modelPage;

        while (end <= described.last()) {
            const auto next = description(end);

            if (!next.known) {
                outcome.result = Result::Unsupported;
                return outcome;
            }

            if (next != first) {
                break;
            }

            end += modelPage;
        }

        if (!ready.admitted) {
            outcome.result = Result::ResultFault;
            outcome.fault = ready;
            return outcome;
        }

        realizeProbe(output, last);
        realizeWrite(output, output + 47);
        outcome.result = Result::Described;
        outcome.regionBase = page;
        outcome.allocationBase = image->base;
        outcome.state = first.state;
        outcome.protection = first.protection;

        std::vector<uint8_t> bytes(48, 0);
        store(bytes, 0, page, 8);
        store(bytes, 8, image->base, 8);
        store(bytes, 16, 0x80, 4);
        store(bytes, 24, end - page, 8);
        store(bytes, 32, first.state, 4);
        store(bytes, 36, first.protection, 4);
        store(bytes, 40, 0x1000000, 4);
        storeQueryResult(output, bytes);
        outcome.bytes = std::move(bytes);
        return outcome;
    }

    void MemoryModel::storeQueryResult(uint64_t output, const std::vector<uint8_t> &bytes) {
        for (size_t i = 0; i < bytes.size(); ++i) {
            const auto *view = viewAt(output + i);
            auto &record = *backing(view->backing);

            if (record.tracksContents) {
                record.contents[view->offset + (output + i - view->start)] = bytes[i];
            }
        }
    }

    void MemoryModel::leaveIdentities(uint64_t remaining) { lastIdentity = UINT64_MAX - remaining; }

    void MemoryModel::leaveBackingIdentities(uint64_t remaining) {
        lastBacking = UINT64_MAX - remaining;
    }

    void MemoryModel::retire() {
        allocations.clear();
        backings.clear();
        views.clear();
    }

    ModelRecords MemoryModel::records() const {
        ModelRecords records;
        std::vector<const ModelAllocation *> ordered;

        for (const auto &allocation : allocations) {
            ordered.push_back(&allocation);
        }

        std::ranges::sort(ordered, {}, [](const ModelAllocation *record) { return record->base; });

        for (const auto *record : ordered) {
            const auto &allocation = *record;
            records.allocations.push_back({allocation.id, allocation.base, allocation.size,
                                           static_cast<uint64_t>(allocation.kind)});
            const auto *commitment = allocation.commitment.data();
            const auto *permissions = allocation.permissions.data();

            // Maximal stretches of equal byte state.
            for (uint64_t offset = 0; offset < allocation.size;) {
                auto end = offset;

                while (end + 1 < allocation.size && commitment[end + 1] == commitment[offset] &&
                       permissions[end + 1] == permissions[offset]) {
                    ++end;
                }

                records.runs.push_back({allocation.base + offset, allocation.base + end,
                                        allocation.id, static_cast<uint8_t>(commitment[offset]),
                                        permissions[offset]});
                offset = end + 1;
            }

            for (size_t page = 0; page < allocation.omitted.size();) {
                if (!allocation.omitted[page]) {
                    ++page;
                    continue;
                }

                auto end = page;

                while (end + 1 < allocation.omitted.size() && allocation.omitted[end + 1]) {
                    ++end;
                }

                records.omitted.push_back({allocation.id, allocation.base + page * modelPage,
                                           allocation.base + end * modelPage + modelPageMask});
                page = end + 1;
            }
        }

        std::vector<const ModelBacking *> backingOrder;

        for (const auto &backing : backings) {
            backingOrder.push_back(&backing);
        }

        std::ranges::sort(backingOrder, {}, [](const ModelBacking *record) { return record->id; });

        for (const auto *entry : backingOrder) {
            const auto &record = *entry;
            records.backings.push_back(
                {record.id, record.allocation, record.size, record.claimed ? 1U : 0U});

            for (uint64_t offset = 0; offset < record.size;) {
                if (!record.realized[offset]) {
                    ++offset;
                    continue;
                }

                auto end = offset;

                while (end + 1 < record.size && record.realized[end + 1]) {
                    ++end;
                }

                records.realized.push_back({record.id, offset, end});
                offset = end + 1;
            }
        }

        records.views = views;
        std::ranges::sort(records.views, {}, &ModelView::start);
        records.committed = committed();
        return records;
    }

    std::string describe(const ModelRecords &records) {
        std::string text;
        char line[160];
        const auto append = [&](const char *format, auto... values) {
            std::snprintf(line, sizeof(line), format, values...);
            text += line;
        };

        for (const auto &allocation : records.allocations) {
            append("allocation %llu 0x%llx+0x%llx kind %llu\n",
                   static_cast<unsigned long long>(allocation[0]),
                   static_cast<unsigned long long>(allocation[1]),
                   static_cast<unsigned long long>(allocation[2]),
                   static_cast<unsigned long long>(allocation[3]));
        }

        for (const auto &run : records.runs) {
            append("run 0x%llx-0x%llx in %llu commitment %u permissions %u\n",
                   static_cast<unsigned long long>(run.first),
                   static_cast<unsigned long long>(run.last),
                   static_cast<unsigned long long>(run.allocation), run.commitment,
                   run.permissions);
        }

        for (const auto &backing : records.backings) {
            append("backing %llu of %llu size 0x%llx claimed %llu\n",
                   static_cast<unsigned long long>(backing[0]),
                   static_cast<unsigned long long>(backing[1]),
                   static_cast<unsigned long long>(backing[2]),
                   static_cast<unsigned long long>(backing[3]));
        }

        for (const auto &view : records.views) {
            append("view 0x%llx+0x%llx backing %llu offset 0x%llx permissions %u\n",
                   static_cast<unsigned long long>(view.start),
                   static_cast<unsigned long long>(view.size),
                   static_cast<unsigned long long>(view.backing),
                   static_cast<unsigned long long>(view.offset), view.permissions);
        }

        for (const auto &range : records.realized) {
            append("realized backing %llu 0x%llx-0x%llx\n",
                   static_cast<unsigned long long>(range.owner),
                   static_cast<unsigned long long>(range.first),
                   static_cast<unsigned long long>(range.last));
        }

        for (const auto &range : records.omitted) {
            append("omitted in %llu 0x%llx-0x%llx\n", static_cast<unsigned long long>(range.owner),
                   static_cast<unsigned long long>(range.first),
                   static_cast<unsigned long long>(range.last));
        }

        append("committed 0x%llx\n", static_cast<unsigned long long>(records.committed));
        return text;
    }
} // namespace forge::test
