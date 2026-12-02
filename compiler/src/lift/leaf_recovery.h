#pragma once

#include "lift/recovery.h"

namespace forge::x86 {
    std::vector<RvaRange> recordedFunctionRanges(const AnalyzedImage &analysis);

    // A cursor CALL has no independent edge to its continuation. Establish a reachable
    // normal return before scheduling it. Final leaf publication checks all group fences.
    bool hasLeafReturn(const ValidatedEntry &entry, uint32_t target,
                       llvm::ArrayRef<RvaRange> recorded, llvm::ArrayRef<RvaRange> loaderWrites,
                       RvaRange table, const llvm::MCDisassembler &dis,
                       const llvm::MCInstrInfo &instructions, const llvm::MCRegisterInfo &regs);

    void recoverLeaves(const ValidatedEntry &entry,
                       std::map<uint32_t, RecoveredFunction> &functions,
                       const std::map<uint32_t, const ResolvedCallSite *> &deferred,
                       llvm::ArrayRef<RvaRange> recorded, llvm::ArrayRef<RvaRange> thunks,
                       llvm::ArrayRef<RvaRange> loaderWrites, llvm::ArrayRef<RvaRange> tableData,
                       const llvm::MCDisassembler &dis, const llvm::MCInstrInfo &instructions,
                       const llvm::MCRegisterInfo &regs);
} // namespace forge::x86
