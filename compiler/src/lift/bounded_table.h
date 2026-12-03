#pragma once

#include "lift/operands.h"
#include "pe/image.h"

namespace forge::x86 {
    struct BoundedTableCall;

    // CFG discovery defers a register CALL whose decoded prefix reads a slot through a
    // RIP-relative cursor cell and branches past the CALL on NULL. Recovery owns the proof.
    bool hasCursorTablePrefix(const std::map<uint32_t, Step> &steps, const Step &call,
                              const InstructionOperands &operands);

    BoundedTableCall recoverTableCall(const std::map<uint32_t, Step> &steps, const Step &call,
                                      const InstructionOperands &operands, const ParsedImage &image,
                                      const ImageInitialization &init,
                                      llvm::ArrayRef<RvaRange> functions,
                                      llvm::ArrayRef<RvaRange> loaderWrites,
                                      unsigned &remainingEntries);

    // Check the paths drained by advance(), including any newly returning continuation.
    // A returning cursor records its loop update for diagnostics and image planning.
    void validateTableLoop(uint32_t entry, const RecordedCFG &cfg, const Step &call,
                           BoundedTableCall &table, const InstructionOperands &operands);
} // namespace forge::x86
