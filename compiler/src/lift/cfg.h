#pragma once

#include "diagnostic.h"
#include "lift/branch_proof.h"

#include "llvm/ADT/STLFunctionalExtras.h"
#include "llvm/ADT/SmallVector.h"
#include "llvm/MC/MCInst.h"

#include <map>
#include <memory>
#include <vector>

namespace llvm {
    class MCDisassembler;
    class MCInstrInfo;
} // namespace llvm

namespace forge::x86 {
    class JumpTableReader;
    class CallInputAnalysis;

    enum class Flow : uint8_t {
        Fallthrough,
        Jump,
        TailJump,
        Conditional,
        Indirect,
        Return,
        TerminalCall,
        FallOff
    };

    struct GuardedPointerCall {
        uint32_t producer, slot;
    };

    struct RegisterLoad {
        uint32_t slot;
        // Only recovery can establish that no part belongs to an IAT.
        enum class Source : uint8_t { Direct, LocalCandidate, SavedImport };
        Source source = Source::Direct;
    };

    struct Step {
        uint32_t rva, next;
        llvm::MCInst inst;
        llvm::StringRef opcode; // Borrows the decoder's instruction-name table.
        llvm::StringRef bytes;  // Borrows the analyzed image.
        Flow flow = Flow::Fallthrough;
        std::optional<GuardedPointerCall> guardedPointerCall = {};
        // A full-width RIP-relative load reaches this register, directly or through
        // a proven stack save. Only an adjacent direct load can name a local pointer.
        std::optional<RegisterLoad> registerLoad = {};

        // Provisional until the complete loop and every incoming edge validate.
        enum class TableCandidate { None, Forward, Cursor };
        TableCandidate tableCandidate = TableCandidate::None;
        std::optional<BranchProof> branchProof = {};

        bool admitsTaken() const { return !branchProof || branchProof->taken; }

        bool admitsFallthrough() const { return !branchProof || !branchProof->taken; }

        bool isDirectCall() const { return opcode == "CALL64pcrel32"; }

        std::optional<int64_t> directCallTarget() const {
            if (!isDirectCall()) {
                return {};
            }
            return relativeTarget();
        }

        int64_t relativeTarget() const { return int64_t(next) + inst.getOperand(0).getImm(); }

        bool isMemoryCall() const { return opcode == "CALL64m"; }

        bool isDirectImportJump() const {
            return opcode == "JMP64m" &&
                   (bytes.starts_with("\xff\x25") || bytes.starts_with("\x48\xff\x25"));
        }

        bool isRegisterCall() const { return opcode == "CALL64r"; }

        const RegisterLoad &requireRegisterLoad() const &;
        const RegisterLoad &requireRegisterLoad() const && = delete;

        bool isRepeatedQwordStore() const { return opcode == "STOSQ" && bytes == "\xf3\x48\xab"; }

        bool isLockedCompareExchange() const {
            return opcode == "CMPXCHG64rm" && bytes.starts_with("\xf0");
        }

        bool isAtomicExchange() const { return isLockedCompareExchange() || opcode == "XCHG64rm"; }

        InspectionError errorAtInstruction(FailureCode kind, const llvm::Twine &reason,
                                           FailureContext context = {}) const;
        [[noreturn]] void reject(FailureCode kind, const llvm::Twine &reason,
                                 std::optional<int64_t> target = {},
                                 std::optional<uint32_t> importSlot = {},
                                 const std::optional<ImportOwnershipFailure> &ownership = {}) const;
    };

    struct RelativeTable {
        uint32_t compareRva, guardRva, loadRva, tableRva;
        // Entries correspond one-for-one to the owning block's ordered successors.
        unsigned count;

        std::string describe() const;
        [[noreturn]] void rejectEntry(const Step &jump, unsigned index, FailureCode kind,
                                      const llvm::Twine &reason,
                                      std::optional<int64_t> target = {}) const;
    };

    struct GuestBlock {
        std::vector<Step> steps;
        Flow exit;
        // Jcc: taken then fallthrough. Indirect: one edge per index, including duplicates.
        llvm::SmallVector<uint32_t, 2> successors;
        std::optional<RelativeTable> table;
    };

    using ControlFlowGraph = std::map<uint32_t, GuestBlock>;

    inline constexpr unsigned maxFunctionBytes = 64 * 1024;

    using LeafStepCheck = llvm::function_ref<void(const Step &, Flow)>;
    // A recorded call may initially have no proven return. Recovery resumes its next PC
    // when the target acquires a reachable RET. The callback may classify a reaching load
    // as a local candidate and lives only during advance().
    using CallFlow = llvm::function_ref<Flow(Step &, std::optional<int64_t> guestTarget)>;
    // A failed predecessor can leave only a diagnostic continuation, with no slot.
    using SavedLoad = llvm::function_ref<std::optional<RegisterLoad>(const Step &)>;
    using BlockEdgeVisitor = llvm::function_ref<void(const Step &, uint32_t destination)>;

    ControlFlowGraph discoverCFG(llvm::StringRef bytes, uint32_t begin,
                                 const llvm::MCDisassembler &dis, const llvm::MCInstrInfo &info,
                                 LeafStepCheck validateLeaf);

    class RecordedCFG {
      public:
        RecordedCFG(llvm::StringRef bytes, uint32_t begin, const llvm::MCDisassembler &dis,
                    const llvm::MCInstrInfo &info, JumpTableReader &tables, bool allowRegisterLoads,
                    BranchEvaluator &branches, CallInputAnalysis &inputs);
        ~RecordedCFG();
        bool advance(CallFlow classify, SavedLoad savedLoad);
        void resume(uint32_t instruction);
        void refreshCallInputs(uint32_t site);
        void validateInputPaths();
        bool predecessors(uint32_t rva, llvm::function_ref<bool(const Step &)> visit) const;
        const std::map<uint32_t, Step> &steps() const &;
        const std::map<uint32_t, Step> &steps() const && = delete;
        // Visit the current block exits after advance() drains the pending paths.
        void visitBlockEdges(BlockEdgeVisitor visit) const;
        bool hasBypassedProof() const;
        ControlFlowGraph finish();

      private:
        struct State;
        std::unique_ptr<State> state;
    };
} // namespace forge::x86
