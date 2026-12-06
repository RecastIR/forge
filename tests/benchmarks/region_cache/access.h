#ifndef FORGE_TESTS_REGION_CACHE_ACCESS_H
#define FORGE_TESTS_REGION_CACHE_ACCESS_H

#include <forge/runtime.h>

#include <cstdint>

// Shared vocabulary for the MEM.1b.1 research harness. Permissions and fault reasons use the
// runtime's public constants so outcomes compare directly with the production resolver.
namespace forge::research {
    enum class Status : uint8_t { Ok, Fault, Unsupported, RuntimeFailure };

    // A failed scalar access. Fault carries the first failing guest VA and its reason.
    struct Failure {
        Status status = Status::Ok;
        uint64_t address = 0;
        uint32_t reason = 0;

        bool operator==(const Failure &) const = default;
    };

    // The observable result of one scalar access in the declared profile.
    struct Outcome {
        Failure failure;
        uint64_t value = 0; // The loaded value for a successful load.

        bool operator==(const Outcome &) const = default;
    };

    constexpr uint32_t readAccess = FORGE_RT_READ;
    constexpr uint32_t writeAccess = FORGE_RT_WRITE;
    constexpr uint32_t readWrite = FORGE_RT_READ | FORGE_RT_WRITE;
    constexpr uint32_t maxScalarWidth = 8;

    constexpr Failure fault(uint64_t address, uint32_t reason) {
        return {Status::Fault, address, reason};
    }

    constexpr Failure unsupported() { return {Status::Unsupported, 0, 0}; }

    // The last byte of a scalar may be UINT64_MAX. Only a wider access overflows.
    constexpr bool overflows(uint64_t address, uint32_t width) {
        return width - 1 > UINT64_MAX - address;
    }
} // namespace forge::research

#endif
