#include "address_space.h"

#include <algorithm>
#include <atomic>

namespace forge::research {
    namespace {
        // Zero never identifies a space, so an empty cache entry never matches.
        std::atomic<uint64_t> nextSpaceId{1};

        bool sizeFits(uint64_t guest, uint64_t size) {
            return size != 0 && size - 1 <= UINT64_MAX - guest;
        }

        uint64_t lastByte(const Region &region) { return region.guest + (region.size - 1); }
    } // namespace

    AddressSpace::AddressSpace() : spaceId(nextSpaceId.fetch_add(1)) {}

    bool AddressSpace::map(uint64_t guest, uint64_t size, uint32_t permissions, uint8_t *native) {
        if (!sizeFits(guest, size) || !native || (permissions & ~readWrite) != 0) {
            return false;
        }

        const auto after = std::ranges::upper_bound(table, guest, {}, &Region::guest);

        if (after != table.begin() && lastByte(*std::prev(after)) >= guest) {
            return false;
        }

        if (after != table.end() && after->guest - guest < size) {
            return false;
        }

        table.insert(after, {guest, size, permissions, native});
        ++mappingRevision;
        return true;
    }

    bool AddressSpace::protect(uint64_t guest, uint32_t permissions) {
        auto *region = findStart(guest);

        if (!region || (permissions & ~readWrite) != 0) {
            return false;
        }

        region->permissions = permissions;
        ++mappingRevision;
        return true;
    }

    bool AddressSpace::unmap(uint64_t guest) {
        auto *region = findStart(guest);

        if (!region) {
            return false;
        }

        table.erase(table.begin() + (region - table.data()));
        ++mappingRevision;
        return true;
    }

    const Region *AddressSpace::find(uint64_t address) const {
        const auto after = std::ranges::upper_bound(table, address, {}, &Region::guest);

        if (after == table.begin()) {
            return nullptr;
        }

        const auto &region = *std::prev(after);
        return address - region.guest < region.size ? &region : nullptr;
    }

    Resolution AddressSpace::resolve(uint64_t address, uint32_t width, uint32_t access) const {
        if (overflows(address, width)) {
            return {fault(address, FORGE_RT_FAULT_OVERFLOW)};
        }

        const auto *region = find(address);

        if (!region) {
            return {fault(address, FORGE_RT_FAULT_UNMAPPED)};
        }

        if ((region->permissions & access) != access) {
            return {fault(address, FORGE_RT_FAULT_PERMISSION)};
        }

        if (width - 1 <= lastByte(*region) - address) {
            return {{}, region};
        }

        return {classifyCrossing(*region, address, width, access)};
    }

    // The first region permits the access. Walk the abutting regions in address order and
    // report the first failing byte. Full accessible coverage is the unsupported crossing.
    Failure AddressSpace::classifyCrossing(const Region &first, uint64_t address, uint32_t width,
                                           uint32_t access) const {
        const uint64_t last = address + (width - 1);
        const auto *region = &first;

        while (lastByte(*region) < last) {
            const uint64_t next = lastByte(*region) + 1;
            const auto *following = find(next);

            if (!following) {
                return fault(next, FORGE_RT_FAULT_UNMAPPED);
            }

            if ((following->permissions & access) != access) {
                return fault(next, FORGE_RT_FAULT_PERMISSION);
            }

            region = following;
        }

        return unsupported();
    }

    Region *AddressSpace::findStart(uint64_t guest) {
        const auto found = std::ranges::lower_bound(table, guest, {}, &Region::guest);
        return found != table.end() && found->guest == guest ? &*found : nullptr;
    }
} // namespace forge::research
