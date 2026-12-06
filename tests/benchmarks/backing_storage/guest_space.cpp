#include "guest_space.h"

#include <algorithm>
#include <array>
#include <cstring>
#include <new>
#include <stdexcept>
#include <utility>

namespace forge::research {
    namespace {
        bool validRange(uint64_t address, uint64_t size) {
            const bool aligned = address % guestPage == 0 && size % guestPage == 0;
            return aligned && size != 0 && address < guestLimit && size <= guestLimit - address;
        }

        uint64_t pagesIn(const std::vector<PageRun> &runs) {
            uint64_t total = 0;

            for (const PageRun &run : runs) {
                total += run.count;
            }

            return total;
        }

        bool permits(uint32_t permissions, uint32_t access) {
            return (permissions & access) == access;
        }
    } // namespace

    GuestSpace::GuestSpace(BackingStore &store, Defect defect)
        : backingStore(store), defect(defect) {}

    GuestSpace::~GuestSpace() {
        for (const Pin &pin : pins) {
            if (pin.released) {
                backingStore.release(pin.backing);
            }
        }

        for (const Allocation &allocation : allocations) {
            backingStore.release(allocation.backing);
        }
    }

    GuestSpace::Allocation *GuestSpace::find(uint64_t page) {
        return const_cast<Allocation *>(std::as_const(*this).find(page));
    }

    const GuestSpace::Allocation *GuestSpace::find(uint64_t page) const {
        const auto next = std::upper_bound(
            allocations.begin(), allocations.end(), page,
            [](uint64_t value, const Allocation &item) { return value < item.firstPage; });

        if (next == allocations.begin()) {
            return nullptr;
        }

        const Allocation &allocation = *(next - 1);
        return page - allocation.firstPage < allocation.pages ? &allocation : nullptr;
    }

    GuestSpace::Allocation *GuestSpace::containing(uint64_t address, uint64_t size) {
        if (!validRange(address, size)) {
            return nullptr;
        }

        Allocation *allocation = find(pageOf(address));

        if (allocation == nullptr) {
            return nullptr;
        }

        const uint64_t offset = pageOf(address) - allocation->firstPage;
        return size / guestPage <= allocation->pages - offset ? allocation : nullptr;
    }

    GuestSpace::Pin *GuestSpace::pinOf(uint64_t backing) {
        const auto pin = std::find_if(pins.begin(), pins.end(), [backing](const Pin &item) {
            return item.backing == backing;
        });
        return pin == pins.end() ? nullptr : &*pin;
    }

    Status GuestSpace::reserve(uint64_t base, uint64_t size) {
        if (!validRange(base, size)) {
            return Status::Rejected;
        }

        const uint64_t first = pageOf(base);
        const uint64_t pages = size / guestPage;
        const auto next = std::lower_bound(
            allocations.begin(), allocations.end(), first + pages,
            [](const Allocation &item, uint64_t page) { return item.firstPage < page; });
        const bool overlaps =
            next != allocations.begin() && (next - 1)->firstPage + (next - 1)->pages > first;

        if (overlaps) {
            return Status::Rejected;
        }

        const auto index = next - allocations.begin();

        try {
            reserveExtra(allocations, 1);

            if (!backingStore.reserve(nextBacking, first, pages)) {
                return Status::HostFailure;
            }
        } catch (const std::bad_alloc &) {
            return Status::HostFailure;
        }

        // Publish. The capacity is reserved, so the insertion cannot fail.
        allocations.insert(allocations.begin() + index,
                           Allocation{nextAllocation++, nextBacking++, first, pages, 1, {}, {}});
        reservedPages += pages;
        return Status::Ok;
    }

    Status GuestSpace::commit(uint64_t address, uint64_t size, uint32_t permissions) {
        const bool validPermission = permissions == readAccess || permissions == readWrite;
        Allocation *allocation = validPermission ? containing(address, size) : nullptr;

        if (allocation == nullptr) {
            return Status::Rejected;
        }

        const Pin *pin = pinOf(allocation->backing);

        // A borrower still holds storage for pages the guest already decommitted. Giving those
        // pages new contents would need other storage, which this model does not provide.
        if (pin != nullptr && !pin->decommits.empty()) {
            return Status::Busy;
        }

        const uint64_t first = pageOf(address);
        const uint64_t count = size / guestPage;

        try {
            const std::vector<PageRun> gaps = allocation->state.absent(first, count);
            allocation->state.reserveForUpdates(1);

            if (defect == Defect::PartialPublication) {
                allocation->state.assign(first, count, permissions);
                committedPages += pagesIn(gaps);
            }

            // Stage backing for the uncommitted pages. Nothing is published before it succeeds.
            if (!gaps.empty() && !backingStore.commit(allocation->backing, gaps)) {
                return Status::HostFailure;
            }

            if (defect == Defect::PartialPublication) {
                return Status::Ok;
            }

            // Publish. A permission change on a committed page invalidates earlier views.
            if (!allocation->state.uniform(first, count, permissions)) {
                ++allocation->revision;
            }

            allocation->state.assign(first, count, permissions);
            committedPages += pagesIn(gaps);
        } catch (const std::bad_alloc &) {
            return Status::HostFailure;
        }

        return Status::Ok;
    }

    Status GuestSpace::protect(uint64_t address, uint64_t size, uint32_t permissions) {
        const bool validPermission =
            permissions == 0 || permissions == readAccess || permissions == readWrite;
        Allocation *allocation = validPermission ? containing(address, size) : nullptr;

        if (allocation == nullptr) {
            return Status::Rejected;
        }

        const uint64_t first = pageOf(address);
        const uint64_t count = size / guestPage;

        try {
            if (!allocation->state.covers(first, count)) {
                return Status::Rejected;
            }

            allocation->state.reserveForUpdates(1);
        } catch (const std::bad_alloc &) {
            return Status::HostFailure;
        }

        allocation->state.assign(first, count, permissions);
        ++allocation->revision;
        return Status::Ok;
    }

    // Hand storage back to the store, or leave that to the last borrower.
    void GuestSpace::retire(Allocation &allocation, const std::vector<PageRun> &runs) {
        Pin *pin = pinOf(allocation.backing);

        if (pin != nullptr) {
            pin->decommits.insert(pin->decommits.end(), runs.begin(), runs.end());
        } else {
            backingStore.decommit(allocation.backing, runs);
        }
    }

    Status GuestSpace::decommit(uint64_t address, uint64_t size) {
        Allocation *allocation = containing(address, size);

        if (allocation == nullptr) {
            return Status::Rejected;
        }

        const uint64_t first = pageOf(address);
        const uint64_t count = size / guestPage;

        try {
            const std::vector<PageRun> present = allocation->state.present(first, count);

            if (present.empty()) {
                return Status::Ok;
            }

            const uint64_t removed = pagesIn(present);
            const bool pageWise = defect == Defect::AccessFollowsStorage;
            allocation->state.reserveForUpdates(pageWise ? removed : 1);
            allocation->writes.reserveForUpdates(1);
            retire(*allocation, present);

            if (pageWise) {
                for (const PageRun &run : present) {
                    for (uint64_t page = run.first; page < run.first + run.count; ++page) {
                        if (backingStore.locate(allocation->backing, page).native == nullptr) {
                            allocation->state.erase(page, 1);
                            --committedPages;
                        }
                    }
                }
            } else {
                allocation->state.erase(first, count);
                committedPages -= removed;
            }
        } catch (const std::bad_alloc &) {
            return Status::HostFailure;
        }

        allocation->writes.erase(first, count);
        ++allocation->revision;
        return Status::Ok;
    }

    Status GuestSpace::release(uint64_t base) {
        Allocation *allocation = base % guestPage == 0 ? find(pageOf(base)) : nullptr;

        if (allocation == nullptr || allocation->firstPage != pageOf(base)) {
            return Status::Rejected;
        }

        Pin *pin = pinOf(allocation->backing);

        // Guest access ends here. A borrower keeps the storage until its borrow ends.
        if (pin != nullptr) {
            pin->released = true;
            pin->decommits.clear();
        } else {
            backingStore.release(allocation->backing);
        }

        reservedPages -= allocation->pages;
        committedPages -= allocation->state.pages();
        allocations.erase(allocations.begin() + (allocation - allocations.data()));
        return Status::Ok;
    }

    Resolution GuestSpace::resolve(uint64_t address, uint32_t access) const {
        const uint64_t page = pageOf(address);
        const Allocation *allocation = address < guestLimit ? find(page) : nullptr;

        if (allocation == nullptr) {
            return {faultAt(address, FaultReason::Unmapped), {}};
        }

        const PageRuns::Run *run = allocation->state.find(page);

        if (run == nullptr) {
            return {faultAt(address, FaultReason::NotCommitted), {}};
        }

        if (!permits(run->value, access)) {
            return {faultAt(address, FaultReason::Protection), {}};
        }

        // The logical extent continues through adjacent runs that also permit the access.
        const std::span<const PageRuns::Run> runs = allocation->state.all();
        uint64_t endPage = run->end();

        for (auto index = static_cast<size_t>(run - runs.data()) + 1; index < runs.size();
             ++index) {
            if (runs[index].first != endPage || !permits(runs[index].value, access)) {
                break;
            }

            endPage = runs[index].end();
        }

        const Placement placement = backingStore.locate(allocation->backing, page);

        if (placement.native == nullptr) {
            throw std::logic_error("a committed guest page has no backing storage");
        }

        const uint64_t offset = address % guestPage;
        const uint64_t logical = addressOf(endPage) - address;
        const uint64_t native = placement.pages * guestPage - offset;
        const uint64_t extent =
            defect == Defect::SpanIgnoresPlacement ? logical : std::min(logical, native);
        return {{},
                {allocation->id, allocation->backing, allocation->revision, address,
                 placement.native + offset, extent}};
    }

    Outcome GuestSpace::load(uint64_t address, uint32_t width) const {
        uint64_t value = 0;
        uint64_t done = 0;

        while (done < width) {
            const Resolution piece = resolve(address + done, readAccess);

            if (piece.outcome.status != Status::Ok) {
                return piece.outcome;
            }

            const uint64_t size = std::min<uint64_t>(piece.view.extent, width - done);
            std::memcpy(reinterpret_cast<uint8_t *>(&value) + done, piece.view.native, size);
            done += size;
        }

        return {Status::Ok, FaultReason::None, 0, value};
    }

    void GuestSpace::recordWrite(uint64_t address, uint32_t width) {
        const uint64_t firstPage = pageOf(address);
        const uint64_t lastPage = pageOf(address + width - 1);
        find(firstPage)->writes.assign(firstPage, 1, 1);

        if (lastPage != firstPage) {
            find(lastPage)->writes.assign(lastPage, 1, 1);
        }
    }

    Outcome GuestSpace::store(uint64_t address, uint32_t width, uint64_t value) {
        const Resolution whole = resolve(address, writeAccess);

        if (whole.outcome.status != Status::Ok) {
            return whole.outcome;
        }

        if (whole.view.extent >= width) {
            std::memcpy(whole.view.native, &value, width);
            recordWrite(address, width);
            return {};
        }

        // The scalar crosses a boundary. Resolve every piece before writing any, so a
        // faulting store writes nothing.
        std::array<View, maxScalarWidth> pieces{};
        size_t count = 0;
        uint64_t covered = 0;

        while (covered < width) {
            const Resolution piece = resolve(address + covered, writeAccess);

            if (piece.outcome.status != Status::Ok) {
                return piece.outcome;
            }

            pieces[count] = piece.view;
            pieces[count].extent = std::min<uint64_t>(piece.view.extent, width - covered);
            covered += pieces[count].extent;
            ++count;
        }

        uint64_t done = 0;

        for (size_t index = 0; index < count; ++index) {
            const View &piece = pieces[index];
            std::memcpy(piece.native, reinterpret_cast<const uint8_t *>(&value) + done,
                        piece.extent);
            done += piece.extent;
        }

        recordWrite(address, width);
        return {};
    }

    bool GuestSpace::written(uint64_t address) const {
        const Allocation *allocation = address < guestLimit ? find(pageOf(address)) : nullptr;
        return allocation != nullptr && allocation->writes.find(pageOf(address)) != nullptr;
    }

    bool GuestSpace::validate(const View &view) const {
        const Allocation *allocation = find(pageOf(view.guest));

        if (defect == Defect::RecycledIdentity) {
            return allocation != nullptr;
        }

        return allocation != nullptr && allocation->id == view.allocation &&
               allocation->backing == view.backing && allocation->revision == view.revision;
    }

    bool GuestSpace::borrow(const View &view) {
        if (!validate(view)) {
            return false;
        }

        Pin *pin = pinOf(view.backing);

        if (pin == nullptr) {
            pins.push_back(Pin{view.backing, 0, false, {}});
            pin = &pins.back();
        }

        ++pin->borrows;
        return true;
    }

    void GuestSpace::endBorrow(uint64_t backing) {
        Pin *pin = pinOf(backing);

        if (pin == nullptr) {
            throw std::logic_error("no borrow is open on this backing");
        }

        if (pin->borrows > 1) {
            --pin->borrows;
            return;
        }

        // The last borrower finished. Retire what the guest already gave up. The pin stays
        // until that succeeded: if the store cannot retire now, the borrow is still open and
        // nothing is lost.
        if (pin->released) {
            backingStore.release(pin->backing);
        } else if (!pin->decommits.empty()) {
            std::sort(
                pin->decommits.begin(), pin->decommits.end(),
                [](const PageRun &left, const PageRun &right) { return left.first < right.first; });
            backingStore.decommit(pin->backing, pin->decommits);
        }

        pins.erase(pins.begin() + (pin - pins.data()));
    }

    LogicalAccounting GuestSpace::accounting() const {
        LogicalAccounting result;
        result.reservedBytes = reservedPages * guestPage;
        result.committedBytes = committedPages * guestPage;
        result.allocations = allocations.size();
        result.metadataBytes =
            allocations.capacity() * sizeof(Allocation) + pins.capacity() * sizeof(Pin);

        for (const Allocation &allocation : allocations) {
            result.stateRuns += allocation.state.all().size();
            result.metadataBytes +=
                allocation.state.metadataBytes() + allocation.writes.metadataBytes();
        }

        return result;
    }
} // namespace forge::research
