#pragma once

#include "../support/allocation_injection.h"
#include "../support/memory_trace.h"

#include <cstdint>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace forge::runtime {
    class AddressSpace;
}

// Replays a guest-memory trace on the reference model and on a managed occurrence, and
// compares outcomes and every authoritative record after each operation.
namespace forge::test {
    // The authoritative records of an address space in the model's semantic form: identities,
    // placement, views, page-state runs, realization and the commitment account. Native
    // pointers are left out, so equivalent occurrences compare equal.
    ModelRecords observeRecords(const forge::runtime::AddressSpace &space);

    // The recorded ordinals whose blocks hold the canonical bytes of a runtime-owned backing
    // that is not among the identities before: the native acquisitions of a transaction. Every
    // other recorded allocation is bookkeeping.
    std::vector<uint64_t> nativeAcquisitions(const forge::runtime::AddressSpace &space,
                                             const std::set<uint64_t> &before,
                                             const std::vector<AllocationRecord> &records);

    // The guest bases every trace replays at: the lowest Windows user address, a typical
    // executable base, a high base that is not 64 KiB aligned and the window ending at the
    // highest user address, each aligned as the trace declares.
    std::vector<uint64_t> replayBases(const Trace &trace);

    struct ReplayOptions {
        // Record the allocations of this operation, for a counted sweep.
        std::optional<size_t> recordedOp;
        // Ordinals that the reference run of the recorded operation classified as native.
        std::vector<uint64_t> nativeOrdinals;
    };

    struct ReplayedOp {
        TraceOutcome outcome;
        uint64_t attempts = 0;
        uint64_t nativeAttempts = 0; // Host mapping acquisitions, including refused ones.
        bool injected = false, consumed = false;
        std::vector<AllocationRecord> records;
        // Ordinals whose blocks hold the canonical start of a runtime-owned backing that the
        // operation published.
        std::vector<uint64_t> native;
    };

    struct ReplayResult {
        bool passed = false;
        bool invalid = false; // The trace names a heap block it never allocated.
        std::string failure;
        std::vector<ReplayedOp> ops;
    };

    ReplayResult replay(const Trace &trace, uint64_t base, const ReplayOptions &options = {});

    // One trace file, at every base. Aborts with the first failure.
    unsigned replayFile(const std::string &file);
    // Every trace in the directory and its regressions directory, at every base.
    unsigned replayCorpus(const std::string &directory);
    // Seeded property sequences, shrunk on failure. Aborts with the minimized trace.
    unsigned runProperties();
    // Counted sweeps of the model-domain transactions.
    void sweepModeledTransactions();
} // namespace forge::test
