#pragma once

#include "../support/memory_model.h"

#include <forge/process.h>

#include <array>
#include <cstdint>
#include <map>
#include <optional>
#include <span>
#include <string>
#include <vector>

// The complete observable state of a managed occurrence that a service transaction can read or
// change, for the counted service sweeps. Capture only observes. A sweep derives the expected
// state from an earlier capture and the effects a transaction declares, and compares.
namespace forge::test {
    struct ServiceState {
        // Identities, placement, views, page state, realization and the commitment account.
        ModelRecords records;
        // The canonical bytes of every backing, by identity. Guest outputs and sources, CRT
        // FILE records and buffers, the errno cell, process parameters and the stack are all
        // backing bytes.
        std::map<uint64_t, std::vector<uint8_t>> contents;
        std::vector<uint8_t> stackMarks;
        uint64_t heapUsage = 0, heapHint = 0;
        std::vector<std::array<uint64_t, 2>> heapBlocks;       // Base and size.
        std::vector<std::array<uint64_t, 3>> criticalSections; // Address, owner and depth.
        int32_t crtErrno = 0;
        uint32_t lastError = 0;
        // State that no swept service changes: the thread's invocation chain, the exception
        // filter, the math error handler, dynamic TLS, termination handlers, the application
        // type and the stream abort mode.
        std::vector<uint64_t> unchanged;
        // Bytes that the captured standard handles wrote to the descriptor sink since entry.
        uint64_t descriptorBytes = 0;

        bool operator==(const ServiceState &) const = default;
    };

    ServiceState captureState(forge_rt_execution *execution, uint64_t descriptorBytes);

    // The form compared across occurrences. The process token selects the lane of the CRT
    // stream records, so its allocation, views, runs and the FILE pointers into it are made
    // relative to its base. Nothing else differs between equivalent occurrences.
    ServiceState normalized(ServiceState state);

    // Guest bytes as the state's views place them, or nothing if a byte has no view.
    std::optional<std::vector<uint8_t>> load(const ServiceState &state, uint64_t address,
                                             uint64_t size);

    // Apply a published guest write to an expected state: the bytes through its views, and the
    // realization of every page the write touches in an image view. Fails on a byte without a
    // view.
    bool store(ServiceState &state, uint64_t address, std::span<const uint8_t> bytes);

    // The lowest vacant base at or above the hint with this alignment, by the allocations.
    uint64_t firstFit(const ModelRecords &records, uint64_t size, uint64_t alignment,
                      uint64_t hint);

    struct AllocationShape {
        ModelKind kind = ModelKind::Heap;
        uint64_t base = 0, size = 0;
        uint32_t viewPermissions = 0, runPermissions = 0;
        bool claimed = false;
    };

    // Adds to expected the one allocation that actual holds beyond it, after requiring this
    // shape: newer identities, one zero-offset backing and one view covering it, one committed
    // run and a charge of its size. Its expected contents start zeroed. Returns the failure, or
    // an empty string.
    std::string adoptAllocation(ServiceState &expected, const ServiceState &actual,
                                const AllocationShape &shape);

    // The first field, record or byte in which two states differ.
    std::string describeDifference(const ServiceState &expected, const ServiceState &actual);
} // namespace forge::test
