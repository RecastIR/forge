#pragma once

#include "forge/service_signature.h"
#include "lift/guarded_call.h"

namespace forge::x86 {
    struct RecoveredFunction;

    struct IntegerConstant {
        uint64_t value;
        std::vector<uint32_t> definitions;
    };

    using RegisterConstants = std::array<std::optional<IntegerConstant>, registerCount>;

    RegisterConstants callConstants(llvm::ArrayRef<const Step *> window,
                                    const InstructionOperands &operands, BranchEvaluator &branches);

    // One attempt owns its admitted origins. A revoked edge starts a fresh discovery from the
    // selected root, so already-partitioned bodies and return continuations are rebuilt together.
    class CallInputAnalysis {
      public:
        static constexpr unsigned maxRetries = 8;
        static constexpr unsigned maxEvidenceEdges = 256;

        explicit CallInputAnalysis(uint32_t root, std::map<uint32_t, RevokedBranch> &revoked,
                                   bool enabled)
            : root(root), revoked(revoked), enabled(enabled) {}

        void admit(uint32_t callee, uint32_t caller, uint32_t instruction);

        void returningImport(uint32_t site, win64::ReturningEffects effects) {
            returningImports.emplace(site, effects);
        }

        bool preservesImage(uint32_t site) const {
            const auto it = returningImports.find(site);
            // Managed errno lives in separate process storage, never in a private PE section.
            return it != returningImports.end() &&
                   (it->second == win64::ReturningEffects::ReadOnlyInputs ||
                    it->second == win64::ReturningEffects::ReadOnlyInputsExceptErrno);
        }

        // A callback is an independent entry with no known prefix of guest writes.
        using Origins = std::map<uint32_t, uint32_t>;

        const Origins *origins(uint32_t callee) const & {
            if (callbacks.contains(callee)) {
                return nullptr;
            }

            const auto it = callers.find(callee);
            if (it != callers.end()) {
                return &it->second;
            }

            return callee == root ? &noCallers : nullptr;
        }

        const Origins *origins(uint32_t) const && = delete;

        bool hasImportReturn(uint32_t site) const { return returningImports.contains(site); }

        void independent(uint32_t callee, CallLocation source);
        void update(uint32_t site, RegisterConstants values);
        std::optional<BranchProof> evaluate(uint32_t function, const Step &branch,
                                            const Step &compare, RegisterView reg);
        void exhausted();
        void localBypass(uint32_t site);
        bool validate(std::map<uint32_t, RecoveredFunction> &functions);

        bool available(uint32_t site) const { return enabled && !revoked.contains(site); }

      private:
        struct Decision {
            uint32_t function, branch, selected, restored;
            BranchProof proof;
        };

        uint32_t root;
        std::map<uint32_t, RevokedBranch> &revoked;
        bool enabled;
        const Origins noCallers;
        std::map<uint32_t, Origins> callers;
        std::map<uint32_t, CallLocation> callbacks;
        std::map<uint32_t, win64::ReturningEffects> returningImports;
        std::map<uint32_t, RegisterConstants> constants;
        std::map<uint32_t, Decision> decisions;
        bool invalidated = false;
        std::string checkAncestry(uint32_t function, std::optional<CallLocation> &cause) const;
        std::string collect(uint32_t function, RegisterView reg, std::optional<uint64_t> &value,
                            CallInputProof &proof, std::optional<CallLocation> &cause) const;
        void revoke(const Decision &decision, std::string reason,
                    std::optional<CallLocation> cause);
    };
} // namespace forge::x86
