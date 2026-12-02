#pragma once

#include "lift/operands.h"
#include "pe/image.h"

namespace forge::x86 {
    struct BoundedTableCall;
    struct RecoveredFunction;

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

    // Checks the loop against the completed CFG. A returning cursor CALL also records its
    // loop update on the proof, so diagnostics and image planning can name the next load.
    void validateTableLoop(const RecoveredFunction &function, const Step &call,
                           BoundedTableCall &table, const InstructionOperands &operands);
} // namespace forge::x86
