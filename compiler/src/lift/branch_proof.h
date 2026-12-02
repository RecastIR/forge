#pragma once

#include "pe/image.h"

namespace forge::x86 {
    struct Step;
    class InstructionOperands;

    struct BranchDefinition {
        uint32_t instruction;
        std::optional<uint32_t> pointerSlot, imageRva;
    };

    struct CallInputOrigin {
        uint32_t caller, instruction;
        std::vector<uint32_t> definitions;
    };

    struct CallInputProof {
        unsigned reg;
        std::vector<CallInputOrigin> origins;
    };

    enum class BranchPredicate : uint8_t { SignedLE, Equal, NotEqual };

    struct RevokedBranch {
        uint32_t function, branch, compare, selected, restored;
        unsigned width;
        uint64_t value;
        CallInputProof input;
        std::string reason;
        std::optional<CallLocation> cause;
    };

    // Owned instruction locations are valid in diagnostics after the decoder is destroyed.
    struct BranchProof {
        uint32_t compare;
        unsigned width;
        uint64_t lhs, rhs;
        bool taken;
        std::vector<BranchDefinition> definitions;
        static BranchProof comparison(uint32_t compare, unsigned width, uint64_t lhs, uint64_t rhs,
                                      BranchPredicate predicate);
        BranchPredicate predicate = BranchPredicate::SignedLE;
        std::optional<CallInputProof> input = {};
    };

    class BranchEvaluator {
      public:
        BranchEvaluator(const ParsedImage &image,
                        std::optional<ImageInitialization> &initialization)
            : image(image), initialization(initialization) {}

        bool stable(uint32_t begin, uint32_t end);
        static constexpr unsigned maxInstructions = 32;
        std::optional<BranchProof> evaluate(llvm::ArrayRef<const Step *> window, const Step &branch,
                                            const InstructionOperands &operands);

      private:
        const ParsedImage &image;
        std::optional<ImageInitialization> &initialization;
        bool unavailable = false;
    };
} // namespace forge::x86
