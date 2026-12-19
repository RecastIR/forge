#pragma once

#include "lift/call_inputs.h"

namespace forge::x86 {
    // All callers in an attempt come from one growing discovery. The counts are
    // sufficient to detect a new origin after the ordinary CFGs have been partitioned.
    struct LocalCall {
        uint32_t caller, producer, target;
        std::map<uint32_t, size_t> origins = {};

        std::optional<uint32_t> changedOrigin(const CallInputAnalysis &inputs) const;
    };

    std::optional<uint32_t> adjacentPointerLoad(const RecordedCFG &cfg, const Step &call);

    uint32_t localPointerTarget(const Step &call, uint32_t cell, const ParsedImage &image,
                                const ImageInitialization &init,
                                llvm::ArrayRef<RvaRange> functions);

    // Only immutable staged bodies, excluding failed bodies and deferred errors
    // at the requested instruction. Other arms can still have deferred failures.
    using CallerCFG = llvm::function_ref<const RecordedCFG *(CallLocation)>;
    void proveLocalCall(LocalCall &candidate, const Step &call, const Module &module,
                        const CallInputAnalysis &inputs, CallerCFG graph,
                        const llvm::MCInstrInfo &instructions, const InstructionOperands &operands);
} // namespace forge::x86
