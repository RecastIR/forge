#pragma once

#include "pe/image.h"

namespace forge::x86 {
    struct Step;
    class InstructionOperands;

    struct BranchDefinition {
        uint32_t instruction;
        std::optional<uint32_t> pointerSlot, imageRva;
    };

    // Owned instruction locations are valid in diagnostics after the decoder is destroyed.
    struct BranchProof {
        uint32_t compare;
        unsigned width;
        uint64_t lhs, rhs;
        bool taken;
        std::vector<BranchDefinition> definitions;
    };

    class BranchEvaluator {
      public:
        BranchEvaluator(const ParsedImage &image,
                        std::optional<ImageInitialization> &initialization)
            : image(image), initialization(initialization) {}

        static constexpr unsigned maxInstructions = 32;
        std::optional<BranchProof> evaluate(llvm::ArrayRef<const Step *> window, const Step &branch,
                                            const InstructionOperands &operands);

      private:
        const ParsedImage &image;
        std::optional<ImageInitialization> &initialization;
        bool unavailable = false;
    };
} // namespace forge::x86
