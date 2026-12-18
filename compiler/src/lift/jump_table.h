#pragma once

#include "lift/operands.h"
#include "pe/image.h"

namespace forge::x86 {
    // Recovery uses RVAs throughout. Relative entries require no load-base-dependent fixups.
    class JumpTableReader {
      public:
        // Discovery owns the incoming edges and rechecks the definition before publication.
        using ReachingLea = llvm::function_ref<const Step *(const Step &, const llvm::MCOperand &)>;

        JumpTableReader(const ParsedImage &image, const llvm::MCRegisterInfo &regs,
                        bool managedEntry = false)
            : image(image), operands(regs, 0), managedEntry(managedEntry) {}

        RelativeTable recognize(const std::map<uint32_t, Step> &decoded, const Step &jump,
                                ReachingLea reachingLea);
        llvm::SmallVector<uint32_t, 2> targets(const Step &jump, RelativeTable table,
                                               RvaRange function);

      private:
        const ParsedImage &image;
        InstructionOperands operands;
        bool managedEntry;
        std::optional<ImageInitialization> initialization;

        const ImageInitialization &layout(const Step &jump, llvm::StringRef description);
        void checkLiveIndex(const Step &jump, uint32_t rva);
    };
} // namespace forge::x86
