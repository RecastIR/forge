#pragma once

#include "lift/operands.h"
#include "pe/image.h"

namespace forge::win64 {
    struct ServiceBinding;
}

namespace forge::x86 {
    class FrameStores;

    bool visitPredecessors(const std::map<uint32_t, Step> &decoded,
                           const std::multimap<uint32_t, uint32_t> &branches, uint32_t rva,
                           bool admitsEntry, llvm::function_ref<bool(const Step &)> visit);

    bool clobbersRegister(const Step &step, llvm::MCRegister reg, RegisterView view,
                          const llvm::MCInstrInfo &info, const llvm::MCRegisterInfo &registers);
    uint32_t relocatedPointerRva(const Step &call, const Module &module,
                                 const ImageInitialization &init, uint32_t slot, uint64_t value,
                                 bool allowImageEnd = false);
    uint32_t readImmutableImagePointer(const Step &call, const ParsedImage &image,
                                       const ImageInitialization &init, uint32_t slot,
                                       bool allowImageEnd = false);

    // A stack reload is only a reason to request a separate proof.
    struct RegisterSource {
        std::optional<uint32_t> slot;
        bool stackReload = false;
    };

    // Explicit branch/table edges are indexed by destination. Sequential predecessors
    // are derived from the decoded extents and their current return behavior.
    RegisterSource reachingRegisterSlot(const std::map<uint32_t, Step> &decoded,
                                        const std::multimap<uint32_t, uint32_t> &branchPredecessors,
                                        const Step &call, const llvm::MCInstrInfo &info,
                                        const llvm::MCRegisterInfo &registers);

    struct SavedImport {
        uint32_t slot;
        int64_t offset; // First saved byte relative to this activation's entry RSP.

        bool operator==(const SavedImport &) const = default;
    };

    using ReturningService = llvm::function_ref<const win64::ServiceBinding *(const Step &)>;
    SavedImport proveSavedImport(const RecordedCFG &cfg, const Step &call, FrameStores &frames,
                                 ReturningService service, const llvm::MCInstrInfo &info,
                                 const llvm::MCRegisterInfo &regs);

    std::optional<GuardedPointerCall>
    recognizeGuardedPointerCall(const std::map<uint32_t, Step> &decoded, const Step &call,
                                const InstructionOperands &operands);
    uint32_t guardedCallTarget(const Step &call, uint32_t slot, const ParsedImage &image,
                               const ImageInitialization &init);
} // namespace forge::x86
