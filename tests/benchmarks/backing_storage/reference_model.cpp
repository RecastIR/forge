#include "reference_model.h"

#include <cstring>

namespace forge::research {
    namespace {
        bool wellFormed(uint64_t address, uint64_t size) {
            if (size == 0 || address % guestPage != 0 || size % guestPage != 0) {
                return false;
            }

            return address < guestLimit && size <= guestLimit - address;
        }

        constexpr Outcome ok(uint64_t value = 0) {
            return {Status::Ok, FaultReason::None, 0, value};
        }
    } // namespace

    std::map<uint64_t, ReferenceModel::Region>::const_iterator
    ReferenceModel::regionOf(uint64_t address) const {
        for (auto region = regions.begin(); region != regions.end(); ++region) {
            if (address >= region->first && address - region->first < region->second.size) {
                return region;
            }
        }

        return regions.end();
    }

    std::map<uint64_t, ReferenceModel::Region>::iterator
    ReferenceModel::regionOf(uint64_t address) {
        for (auto region = regions.begin(); region != regions.end(); ++region) {
            if (address >= region->first && address - region->first < region->second.size) {
                return region;
            }
        }

        return regions.end();
    }

    // The region that holds every byte of a well-formed range, or end().
    std::map<uint64_t, ReferenceModel::Region>::iterator ReferenceModel::within(uint64_t address,
                                                                                uint64_t size) {
        if (!wellFormed(address, size)) {
            return regions.end();
        }

        const auto region = regionOf(address);

        if (region == regions.end()) {
            return region;
        }

        const uint64_t available = region->second.size - (address - region->first);
        return size <= available ? region : regions.end();
    }

    Outcome ReferenceModel::reserve(uint64_t base, uint64_t size) {
        if (!wellFormed(base, size)) {
            return statusOnly(Status::Rejected);
        }

        for (const auto &[start, region] : regions) {
            const bool disjoint = base + size <= start || start + region.size <= base;

            if (!disjoint) {
                return statusOnly(Status::Rejected);
            }
        }

        regions[base] = Region{size, nextIncarnation++, 0, 0, false};
        return ok();
    }

    Outcome ReferenceModel::commit(uint64_t address, uint64_t size, uint32_t permissions) {
        const auto region = within(address, size);

        if (region == regions.end() || (permissions != readAccess && permissions != readWrite)) {
            return statusOnly(Status::Rejected);
        }

        if (region->second.borrows != 0 && region->second.owed) {
            return statusOnly(Status::Busy);
        }

        bool changed = false;

        for (uint64_t page = address; page < address + size; page += guestPage) {
            const auto existing = committed.find(page);

            if (existing == committed.end()) {
                committed[page].permissions = permissions;
            } else if (existing->second.permissions != permissions) {
                existing->second.permissions = permissions;
                changed = true;
            }
        }

        region->second.generation += changed ? 1 : 0;
        return ok();
    }

    Outcome ReferenceModel::protect(uint64_t address, uint64_t size, uint32_t permissions) {
        const auto region = within(address, size);
        const bool known =
            permissions == 0 || permissions == readAccess || permissions == readWrite;

        if (region == regions.end() || !known) {
            return statusOnly(Status::Rejected);
        }

        for (uint64_t page = address; page < address + size; page += guestPage) {
            if (committed.find(page) == committed.end()) {
                return statusOnly(Status::Rejected);
            }
        }

        for (uint64_t page = address; page < address + size; page += guestPage) {
            committed[page].permissions = permissions;
        }

        ++region->second.generation;
        return ok();
    }

    // A borrower keeps seeing the bytes a page had when the guest gave it up.
    void ReferenceModel::freeze(uint64_t incarnation, uint64_t firstAddress, uint64_t endAddress) {
        for (auto &[index, slot] : slots) {
            const bool affected = slot.borrowed && !slot.frozen &&
                                  slot.incarnation == incarnation && slot.address >= firstAddress &&
                                  slot.address < endAddress;

            if (affected &&
                committed.find(slot.address - slot.address % guestPage) != committed.end()) {
                slot.frozenValue = rawQword(slot.address);
                slot.frozen = true;
            }
        }
    }

    Outcome ReferenceModel::decommit(uint64_t address, uint64_t size) {
        const auto region = within(address, size);

        if (region == regions.end()) {
            return statusOnly(Status::Rejected);
        }

        freeze(region->second.incarnation, address, address + size);
        bool removed = false;

        for (uint64_t page = address; page < address + size; page += guestPage) {
            removed = committed.erase(page) != 0 || removed;
        }

        if (removed) {
            ++region->second.generation;
            region->second.owed = region->second.owed || region->second.borrows != 0;
        }

        return ok();
    }

    Outcome ReferenceModel::release(uint64_t base) {
        const auto region = regions.find(base);

        if (region == regions.end()) {
            return statusOnly(Status::Rejected);
        }

        const uint64_t end = base + region->second.size;
        freeze(region->second.incarnation, base, end);
        committed.erase(committed.lower_bound(base), committed.lower_bound(end));
        regions.erase(region);
        return ok();
    }

    FaultReason ReferenceModel::classify(uint64_t address, uint32_t access) const {
        if (address >= guestLimit || regionOf(address) == regions.end()) {
            return FaultReason::Unmapped;
        }

        const auto page = committed.find(address - address % guestPage);

        if (page == committed.end()) {
            return FaultReason::NotCommitted;
        }

        return (page->second.permissions & access) == access ? FaultReason::None
                                                             : FaultReason::Protection;
    }

    uint8_t ReferenceModel::byteAt(uint64_t address) const {
        return committed.at(address - address % guestPage).bytes[address % guestPage];
    }

    uint64_t ReferenceModel::rawQword(uint64_t address) const {
        uint64_t value = 0;

        for (uint32_t index = 0; index < 8; ++index) {
            value |= static_cast<uint64_t>(byteAt(address + index)) << (8 * index);
        }

        return value;
    }

    Outcome ReferenceModel::load(uint64_t address, uint32_t width) const {
        uint64_t value = 0;

        for (uint32_t index = 0; index < width; ++index) {
            const FaultReason reason = classify(address + index, readAccess);

            if (reason != FaultReason::None) {
                return faultAt(address + index, reason);
            }

            value |= static_cast<uint64_t>(byteAt(address + index)) << (8 * index);
        }

        return ok(value);
    }

    Outcome ReferenceModel::store(uint64_t address, uint32_t width, uint64_t value) {
        for (uint32_t index = 0; index < width; ++index) {
            const FaultReason reason = classify(address + index, writeAccess);

            if (reason != FaultReason::None) {
                return faultAt(address + index, reason);
            }
        }

        for (uint32_t index = 0; index < width; ++index) {
            const uint64_t byte = address + index;
            Page &page = committed.at(byte - byte % guestPage);
            page.bytes[byte % guestPage] = static_cast<uint8_t>(value >> (8 * index));
            page.written = true;
        }

        return ok();
    }

    Outcome ReferenceModel::written(uint64_t address) const {
        const auto page = committed.find(address - address % guestPage);
        return ok(page != committed.end() && page->second.written ? 1 : 0);
    }

    Outcome ReferenceModel::span(uint64_t address, uint32_t access, uint64_t limit) const {
        const FaultReason first = classify(address, access);

        if (first != FaultReason::None) {
            return faultAt(address, first);
        }

        // Accessibility is uniform inside a guest page, so the scan steps by page.
        uint64_t bytes = guestPage - address % guestPage;

        while (bytes < limit && classify(address + bytes, access) == FaultReason::None) {
            bytes += guestPage;
        }

        return ok(bytes < limit ? bytes : limit);
    }

    Outcome ReferenceModel::capture(uint32_t slot, uint64_t address) {
        const FaultReason reason = classify(address, readAccess);
        Slot &entry = slots[slot];
        entry = Slot{};

        if (reason != FaultReason::None) {
            return faultAt(address, reason);
        }

        const auto region = regionOf(address);
        entry.captured = true;
        entry.address = address;
        entry.incarnation = region->second.incarnation;
        entry.generation = region->second.generation;
        return ok();
    }

    Outcome ReferenceModel::validate(uint32_t slot) const {
        const auto entry = slots.find(slot);

        if (entry == slots.end() || !entry->second.captured) {
            return ok(0);
        }

        const auto region = regionOf(entry->second.address);
        const bool valid = region != regions.end() &&
                           region->second.incarnation == entry->second.incarnation &&
                           region->second.generation == entry->second.generation;
        return ok(valid ? 1 : 0);
    }

    Outcome ReferenceModel::borrow(uint32_t slot) {
        if (validate(slot).value == 0 || slots[slot].borrowed) {
            return ok(0);
        }

        slots[slot].borrowed = true;
        ++regionOf(slots[slot].address)->second.borrows;
        return ok(1);
    }

    Outcome ReferenceModel::readBorrow(uint32_t slot) const {
        const auto entry = slots.find(slot);

        if (entry == slots.end() || !entry->second.borrowed) {
            return statusOnly(Status::Rejected);
        }

        return ok(entry->second.frozen ? entry->second.frozenValue
                                       : rawQword(entry->second.address));
    }

    Outcome ReferenceModel::endBorrow(uint32_t slot) {
        const auto entry = slots.find(slot);

        if (entry == slots.end() || !entry->second.borrowed) {
            return statusOnly(Status::Rejected);
        }

        entry->second.borrowed = false;

        // The region may already be gone. Its incarnation tells a new one at the same address
        // apart from the one that was borrowed.
        for (auto &[base, region] : regions) {
            if (region.incarnation == entry->second.incarnation) {
                --region.borrows;
                region.owed = region.owed && region.borrows != 0;
            }
        }

        return ok();
    }

    uint64_t ReferenceModel::reservedBytes() const {
        uint64_t total = 0;

        for (const auto &[base, region] : regions) {
            total += region.size;
        }

        return total;
    }

    uint64_t ReferenceModel::openBorrows() const {
        uint64_t total = 0;

        for (const auto &[index, slot] : slots) {
            total += slot.borrowed ? 1 : 0;
        }

        return total;
    }
} // namespace forge::research
