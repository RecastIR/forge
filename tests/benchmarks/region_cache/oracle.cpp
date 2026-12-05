#include "oracle.h"

#include <stdexcept>

namespace forge::research {
    void Oracle::map(uint64_t guest, std::span<const uint8_t> initial, uint32_t permissions) {
        live.push_back({guest, {initial.begin(), initial.end()}, permissions});
    }

    void Oracle::protect(uint64_t guest, uint32_t permissions) {
        startingAt(guest).permissions = permissions;
    }

    void Oracle::unmap(uint64_t guest) {
        auto &mapping = startingAt(guest);
        live.erase(live.begin() + (&mapping - live.data()));
    }

    Outcome Oracle::load(uint64_t address, uint32_t width) const {
        std::vector<size_t> owners;
        const auto failure = check(address, width, readAccess, owners);

        if (failure.status != Status::Ok) {
            return {failure};
        }

        uint64_t value = 0;

        for (uint32_t i = 0; i < width; ++i) {
            const auto &mapping = live[owners[i]];
            const uint64_t byte = mapping.bytes[address + i - mapping.guest];
            value |= byte << (8 * i);
        }

        return {{}, value};
    }

    Outcome Oracle::store(uint64_t address, uint32_t width, uint64_t value) {
        std::vector<size_t> owners;
        const auto failure = check(address, width, writeAccess, owners);

        if (failure.status != Status::Ok) {
            return {failure};
        }

        for (uint32_t i = 0; i < width; ++i) {
            auto &mapping = live[owners[i]];
            mapping.bytes[address + i - mapping.guest] = static_cast<uint8_t>(value >> (8 * i));
        }

        return {};
    }

    Failure Oracle::check(uint64_t address, uint32_t width, uint32_t access,
                          std::vector<size_t> &owners) const {
        if (overflows(address, width)) {
            return fault(address, FORGE_RT_FAULT_OVERFLOW);
        }

        for (uint32_t i = 0; i < width; ++i) {
            const uint64_t byte = address + i;
            size_t owner = live.size();

            for (size_t m = 0; m < live.size(); ++m) {
                if (byte - live[m].guest < live[m].bytes.size()) {
                    owner = m;
                }
            }

            if (owner == live.size()) {
                return fault(byte, FORGE_RT_FAULT_UNMAPPED);
            }

            if ((live[owner].permissions & access) != access) {
                return fault(byte, FORGE_RT_FAULT_PERMISSION);
            }

            owners.push_back(owner);
        }

        // Every byte is accessible. One scalar cannot span two separately backed mappings.
        for (const auto owner : owners) {
            if (owner != owners.front()) {
                return unsupported();
            }
        }

        return {};
    }

    Oracle::Mapping &Oracle::startingAt(uint64_t guest) {
        for (auto &mapping : live) {
            if (mapping.guest == guest) {
                return mapping;
            }
        }

        throw std::logic_error("oracle mapping not found");
    }
} // namespace forge::research
