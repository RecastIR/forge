#include "lift/cfg.h"
#include "lift/bounded_table.h"
#include "lift/call_inputs.h"
#include "lift/guarded_call.h"
#include "lift/integer.h"
#include "lift/jump_table.h"
#include "lift/memory.h"
#include "lift/operands.h"
#include "pe/image.h"

#include "llvm/ADT/SmallBitVector.h"
#include "llvm/MC/MCContext.h"
#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"
#include "llvm/Support/Endian.h"

#include <algorithm>
#include <set>

namespace forge::x86 {
    using namespace llvm;

    InspectionError Step::errorAtInstruction(FailureCode kind, const Twine &reason,
                                             FailureContext context) const {
        auto encoded = toHex(bytes, true);
        InspectionError failure(hex(rva) + ": " + (opcode + " [" + encoded + "]: " + reason).str(),
                                kind);
        context.instructionRva = rva;
        context.tailJump = flow == Flow::TailJump;
        context.opcode = opcode.str();
        context.bytes = std::move(encoded);
        failure.context = std::move(context);
        return failure;
    }

    void Step::reject(FailureCode kind, const Twine &reason, std::optional<int64_t> target,
                      std::optional<uint32_t> importSlot,
                      const std::optional<ImportOwnershipFailure> &ownership) const {
        auto failure = errorAtInstruction(kind, reason);
        failure.context.branchTarget = target;
        failure.context.importSlot = importSlot;
        failure.context.importOwnership = ownership;
        throw failure;
    }

    namespace {
        constexpr unsigned maxLeafInstructions = 4096;

        bool legacyPrefix(uint8_t b) {
            switch (b) {
            case 0xf0:
            case 0xf2:
            case 0xf3:
            case 0x2e:
            case 0x36:
            case 0x3e:
            case 0x26:
            case 0x64:
            case 0x65:
            case 0x66:
            case 0x67:
                return true;
            default:
                return false;
            }
        }

        // LLVM's ten-byte padding writes NOPW with one operand-size prefix and then one
        // CS override, in that order. In 64-bit mode the CS override has no effect, and NOP
        // performs no data access. Other orders, repeats, REX bytes and segments remain
        // unqualified. The decoded opcode excludes the register form. checkMultibyteNop()
        // applies the ModRM.reg requirement shared by every admitted spelling.
        bool segmentOverrideNop(const Step &s) {
            constexpr llvm::StringLiteral encoding("\x66\x2e\x0f\x1f");

            return s.opcode == "NOOPW" && s.bytes.size() > encoding.size() &&
                   s.bytes.starts_with(encoding);
        }

        void checkPrefix(const Step &s) {
            if (s.isRepeatedQwordStore() || segmentOverrideNop(s)) {
                return;
            }

            auto encoding = arrayRefFromStringRef(s.bytes);
            if (s.isLockedCompareExchange()) {
                encoding = encoding.drop_front();
            }

            // GS + REX.W MOV r64,[disp32] with no base/index and NT_TIB.Self at +0x30.
            if (s.opcode == "MOV64rm" && encoding.size() == 9 && encoding[0] == 0x65 &&
                (encoding[1] & 0xfbU) == 0x48 && encoding[2] == 0x8b &&
                (encoding[3] & 0xc7U) == 4 && encoding[4] == 0x25 &&
                llvm::support::endian::read32le(encoding.data() + 5) == 0x30) {
                encoding = encoding.drop_front();
            }
            if (encoding.front() == 0x66) {
                auto instruction = x86::integerInstruction(s.opcode);

                if ((!instruction || instruction->width != 16) && s.opcode != "CMOV16rr" &&
                    s.opcode != "NOOPW") {
                    s.reject(FailureCode::UnsupportedPrefix, "unsupported instruction prefix");
                }

                encoding = encoding.drop_front();
            }

            if (!encoding.empty() && (encoding.front() & 0xf0U) == 0x40) {
                encoding = encoding.drop_front();
            }

            if (encoding.empty() || legacyPrefix(encoding.front()) ||
                (encoding.front() & 0xf0U) == 0x40) {
                s.reject(FailureCode::UnsupportedPrefix, "unsupported instruction prefix");
            }
        }

        // LLVM decodes 0F 1F with any ModRM.reg as the memory-form NOOPW or NOOPL because
        // its NOP definitions ignore that field. The SDM specifies only 0F 1F /0 as NOP.
        // The other values lie in reserved hint-NOP space, parts of which later extensions
        // have reassigned. Reject them after prefix admission so each admitted spelling
        // reports the same diagnostic and isNoop() only classifies qualified encodings.
        void checkMultibyteNop(const Step &s) {
            if (s.opcode != "NOOPW" && s.opcode != "NOOPL") {
                return;
            }

            // No legacy or REX prefix byte is 0F, so the first 0F is the opcode escape.
            const auto escape = s.bytes.find('\x0f');
            if (escape == StringRef::npos || s.bytes.size() - escape < 3 ||
                uint8_t(s.bytes[escape + 1]) != 0x1f) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "unrecognized multibyte NOP encoding");
            }

            // REX.R does not extend ModRM.reg when that field is an opcode extension.
            const unsigned modrm = uint8_t(s.bytes[escape + 2]);
            const unsigned extension = (modrm >> 3U) & 7U;
            if (extension != 0) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "reserved multibyte NOP encoding 0F 1F /" + Twine(extension) +
                             ": only 0F 1F /0 is an architectural NOP");
            }
        }

        Step decodeStep(StringRef tail, uint32_t rva, const MCDisassembler &dis,
                        const MCInstrInfo &info) {
            MCInst inst;
            uint64_t size = 0;
            if (dis.getInstruction(inst, size, arrayRefFromStringRef(tail), rva, nulls()) !=
                    MCDisassembler::Success ||
                !size || size > tail.size()) {
                auto encoded = toHex(tail.take_front(15), true);
                InspectionError failure(hex(rva) + ": invalid or truncated x86 instruction [" +
                                            encoded + "]",
                                        FailureCode::InvalidInstruction);
                failure.context.instructionRva = rva;
                failure.context.bytes = std::move(encoded);
                throw failure;
            }

            auto opcode = info.getName(inst.getOpcode());
            // LLVM MC decodes LOCK as a separate pseudo-instruction. Keep the prefix
            // and its supported operation in one instruction extent and one CFG step.
            if (opcode == "LOCK_PREFIX" && size == 1 && tail.size() > 1) {
                MCInst following;
                uint64_t extra = 0;
                if (dis.getInstruction(following, extra, arrayRefFromStringRef(tail.drop_front()),
                                       uint64_t(rva) + 1, nulls()) == MCDisassembler::Success &&
                    extra && extra < 15 && info.getName(following.getOpcode()) == "CMPXCHG64rm") {
                    inst = std::move(following);
                    opcode = info.getName(inst.getOpcode());
                    size += extra;
                }
            }

            return {rva, static_cast<uint32_t>(rva + size), std::move(inst), opcode,
                    tail.take_front(size)};
        }

        Flow control(const Step &s, const MCInstrInfo &info, bool recordedExtent) {
            if (s.opcode == "RET64") {
                return Flow::Return;
            }

            if (s.opcode == "JMP_1" || s.opcode == "JMP_4") {
                return Flow::Jump;
            }

            if (s.opcode == "JCC_1" || s.opcode == "JCC_4") {
                return Flow::Conditional;
            }

            if (recordedExtent && s.opcode == "JMP64r") {
                return Flow::Indirect;
            }

            if (recordedExtent && s.isDirectImportJump()) {
                return Flow::TailJump;
            }

            if (recordedExtent && s.isMemoryCall()) {
                return Flow::Fallthrough;
            }

            const auto &desc = info.get(s.inst.getOpcode());
            if (!recordedExtent && desc.isIndirectBranch()) {
                s.reject(FailureCode::UnsupportedControlFlow,
                         "unsupported control transfer in inferred leaf: indirect jump recovery "
                         "requires a validated unwind-backed function extent");
            }

            if (desc.isCall() && !s.isDirectCall() && !(recordedExtent && s.isRegisterCall())) {
                s.reject(FailureCode::UnsupportedControlFlow, "unsupported indirect or far call");
            }

            if (desc.isBranch() || desc.isReturn()) {
                s.reject(FailureCode::UnsupportedControlFlow, "unsupported control transfer");
            }

            return Flow::Fallthrough;
        }

        class Discovery {
          public:
            Discovery(StringRef bytes, uint32_t begin, const MCDisassembler &dis,
                      const MCInstrInfo &info, LeafStepCheck validateLeaf, JumpTableReader *tables,
                      bool registerImports, BranchEvaluator *branches, CallInputAnalysis *inputs)
                : bytes(bytes), begin(begin), end(begin + static_cast<uint32_t>(bytes.size())),
                  dis(dis), info(info), validateLeaf(validateLeaf), tables(tables),
                  registerImports(registerImports), branches(branches), inputs(inputs) {
                leaders.emplace(begin, Leader{begin, true, {}});
                pending.push_back(begin);
            }

            const std::map<uint32_t, Step> &steps() const { return decoded; }

            bool advance(CallFlow classify, const ImportContext *imports);
            void resume(uint32_t instruction);
            void refreshCallInputs(uint32_t site);
            void validateInputPaths();
            bool hasBypassedProof(const ImportContext &imports) const;
            void visitBlockEdges(BlockEdgeVisitor visit) const;
            ControlFlowGraph finish(const ImportContext *imports);

          private:
            StringRef bytes;
            uint32_t begin, end;
            const MCDisassembler &dis;
            const MCInstrInfo &info;
            LeafStepCheck validateLeaf;
            JumpTableReader *tables;
            bool registerImports;
            BranchEvaluator *branches;
            CallInputAnalysis *inputs;
            std::set<uint32_t> inputBranches;
            using Window = SmallVector<const Step *, BranchEvaluator::maxInstructions>;
            Window preceding(uint32_t site) const;
            bool inputReaches(const Step &compare) const;
            void proveInputBranch(Step &step, const Window &window);
            // Straight-line proof windows cannot straddle another terminator.
            std::set<uint32_t> provedBranches;
            std::vector<std::pair<uint32_t, bool>> restoredEdges;
            void proveBranch(Step &step);
            void invalidateBranch(uint32_t entry);
            bool returned = false;
            std::map<uint32_t, Step> decoded;
            MCRegister rsp;
            std::optional<uint16_t> frameAfter(const Step &step) const;
            std::optional<uint16_t> incomingFrame(uint32_t rva) const;
            void activateFrame(MCRegister base, const Step &call);
            void mergeFrame(const Step &source, uint32_t target);
            void propagateFrame(Step &start, const Step *classifying);

            struct TableEdges {
                RelativeTable proof;
                SmallVector<uint32_t, 2> targets;
                std::optional<uint32_t> producer;
            };

            std::map<uint32_t, TableEdges> resolved;
            std::vector<std::pair<uint32_t, uint32_t>> registerProofs;
            std::multimap<uint32_t, uint32_t> branchPredecessors;
            std::vector<uint32_t> registerImportCalls;
            std::set<uint32_t> unresolved;
            unsigned tableEntries = 0;
            void resolve(uint32_t site);
            const Step *reachingLea(const Step &use, const MCOperand &operand) const;
            bool lostDefinition(const TableEdges &edges) const;
            std::optional<uint32_t> tableBypass(uint32_t site, const RelativeTable &proof) const;
            std::optional<uint32_t> registerBypass(uint32_t producer, uint32_t call) const;

            struct LostImport {
                uint32_t site;
                const char *reason;
            };

            std::optional<LostImport> unprovenRegisterImport(const ImportContext &imports) const;
            void validateGuards(const ImportContext *imports) const;

            using TableOrigin = std::pair<uint32_t, unsigned>; // Dispatch RVA, entry index.

            struct Leader {
                uint32_t firstSource;
                bool explicitEntry;
                std::optional<TableOrigin> table;
            };

            std::map<uint32_t, Leader> leaders;
            std::vector<uint32_t> pending;
            std::set<uint32_t> boundedCalls;
            void schedule(const Step &s, int64_t address, bool explicitEntry,
                          std::optional<unsigned> index = {});
            std::optional<int64_t> registerTarget(Step &call, const ImportContext *imports);
            void recordEdges(Step &s, CallFlow classify, const ImportContext *imports);
            void trace(uint32_t start, CallFlow classify, const ImportContext *imports);
            [[noreturn]] void rejectTableTarget(TableOrigin origin, const Twine &reason) const;
            std::optional<TableOrigin> overlapOrigin(std::optional<TableOrigin> origin,
                                                     uint32_t instruction) const;
            [[noreturn]] void overlap(uint32_t target, uint32_t instruction) const;
            ControlFlowGraph partition();
            void visitSuccessors(const Step &step, BlockEdgeVisitor visit) const;
            void annotate(InspectionError &error) const;
        };

        std::optional<uint16_t> Discovery::frameAfter(const Step &step) const {
            // On an actual returning edge the checked CALL/RET restores RSP. This says
            // nothing about writes to the caller's frame or the target's returnability.
            if (!step.frameDepth || info.get(step.inst.getOpcode()).isCall()) {
                return step.frameDepth;
            }

            int64_t allocation = 0;

            if (const auto stack = stackInstruction(step.opcode)) {
                if (*stack != StackOp::PushRegister && *stack != StackOp::PushImmediate) {
                    return {};
                }

                allocation = 8;
            } else {
                const auto &regs = *dis.getContext().getRegisterInfo();

                if (!clobbersRegister(step, rsp, stackPointer, info, regs)) {
                    return step.frameDepth;
                }

                const auto &inst = step.inst;

                if ((step.opcode != "SUB64ri8" && step.opcode != "SUB64ri32") ||
                    inst.getNumOperands() != 3 || !inst.getOperand(0).isReg() ||
                    inst.getOperand(0).getReg() != rsp || !inst.getOperand(1).isReg() ||
                    inst.getOperand(1).getReg() != rsp || !inst.getOperand(2).isImm()) {
                    return {};
                }

                allocation = inst.getOperand(2).getImm();
            }

            static_assert(GuestMemory::capacity <= UINT16_MAX);

            if (allocation < 0 || allocation > int64_t{GuestMemory::capacity} - *step.frameDepth) {
                return {};
            }

            return static_cast<uint16_t>(*step.frameDepth + allocation);
        }

        std::optional<uint16_t> Discovery::incomingFrame(uint32_t rva) const {
            std::optional<uint16_t> depth;

            if (rva == begin) {
                depth = 0;
            }

            const auto agrees = [&](const Step &predecessor) {
                const auto incoming = frameAfter(predecessor);

                if (!incoming || (depth && depth != incoming)) {
                    return false;
                }

                depth = incoming;
                return true;
            };

            if (!visitPredecessors(decoded, branchPredecessors, rva, true, agrees)) {
                return {};
            }

            return depth;
        }

        void Discovery::activateFrame(MCRegister base, const Step &call) {
            if (rsp) {
                return;
            }

            // The direct walk identified the decoder's actual RSP register.
            rsp = base;
            auto &entry = decoded.at(begin);
            entry.frameDepth = 0;
            propagateFrame(entry, &call);
        }

        void Discovery::mergeFrame(const Step &source, uint32_t target) {
            if (!rsp) {
                return;
            }

            const auto found = decoded.find(target);
            if (found == decoded.end() || !found->second.frameDepth ||
                found->second.frameDepth == frameAfter(source)) {
                return;
            }

            found->second.frameDepth.reset();
            propagateFrame(found->second, nullptr);
        }

        // On activation, distinguish unreached instructions from those already
        // reached with unknown depth. Thereafter an additional edge can only
        // invalidate a known depth. Undecoded steps meet their inputs in trace().
        void Discovery::propagateFrame(Step &start, const Step *classifying) {
            SmallBitVector reached;
            if (classifying) {
                reached.resize(static_cast<unsigned>(bytes.size()));
                reached.set(start.rva - begin);
            }

            SmallVector<Step *, 8> work{&start};
            const auto merge = [&](const Step &from, uint32_t to) {
                const auto found = decoded.find(to);
                if (found == decoded.end()) {
                    return;
                }

                auto &step = found->second;
                if (classifying && !reached.test(to - begin)) {
                    reached.set(to - begin);
                    step.frameDepth = frameAfter(from);
                } else if (step.frameDepth && step.frameDepth != frameAfter(from)) {
                    step.frameDepth.reset();
                } else {
                    return;
                }

                work.push_back(&step);
            };

            while (!work.empty()) {
                const auto &step = *work.pop_back_val();
                // The current CALL has no returning edge until classify completes.
                if (&step == classifying) {
                    continue;
                }

                if (step.flow == Flow::Fallthrough) {
                    merge(step, step.next);
                } else if (step.flow != Flow::Indirect || resolved.contains(step.rva)) {
                    visitSuccessors(step, merge);
                }
            }
        }

        void Discovery::schedule(const Step &s, int64_t address, bool explicitEntry,
                                 std::optional<unsigned> index) {
            if (address < begin || address >= end) {
                auto dest = address < 0 ? "-" + hex(static_cast<uint64_t>(-address))
                                        : hex(static_cast<uint64_t>(address));
                s.reject(
                    FailureCode::UnsupportedControlFlow,
                    (validateLeaf
                         ? "insufficient evidence: control flow outside inferred leaf bounds to "
                         : "control flow outside function to ") +
                        dest,
                    address);
            }

            auto target = static_cast<uint32_t>(address);
            auto [found, inserted] = leaders.try_emplace(target, Leader{s.rva, explicitEntry, {}});
            auto &leader = found->second;
            leader.explicitEntry |= explicitEntry;

            if ((registerImports || inputs || tables) && explicitEntry) {
                branchPredecessors.emplace(target, s.rva);
            }

            if (index) {
                TableOrigin origin{s.rva, *index};

                if (!leader.table || origin < *leader.table) {
                    leader.table = origin;
                }
            }

            invalidateBranch(target);
            mergeFrame(s, target);

            if (inserted) {
                pending.push_back(target);
            }
        }

        void Discovery::rejectTableTarget(TableOrigin origin, const Twine &reason) const {
            const auto [site, index] = origin;
            const auto &edges = resolved.at(site);
            edges.proof.rejectEntry(decoded.at(site), index, FailureCode::InvalidBranchTarget,
                                    reason, edges.targets[index]);
        }

        std::optional<Discovery::TableOrigin>
        Discovery::overlapOrigin(std::optional<TableOrigin> origin, uint32_t instruction) const {
            if (resolved.empty()) {
                return {};
            }

            // A case may fall through other leaders before its instruction crosses
            // the target. On failure, consider every such table edge on either side.
            auto before = decoded.lower_bound(instruction);

            for (;;) {
                const auto leader = leaders.find(instruction);

                if (leader != leaders.end() && leader->second.table &&
                    (!origin || leader->second.table < origin)) {
                    origin = leader->second.table;
                }

                if (before == decoded.begin()) {
                    return origin;
                }

                const auto &previous = (--before)->second;

                if (previous.next != instruction || previous.flow != Flow::Fallthrough) {
                    return origin;
                }

                instruction = previous.rva;
            }
        }

        void Discovery::overlap(uint32_t target, uint32_t instruction) const {
            const auto &leader = leaders.at(target);
            const auto reason = "branch enters an instruction at " + hex(target);

            if (const auto origin = overlapOrigin(leader.table, instruction)) {
                rejectTableTarget(*origin,
                                  reason + " (instruction begins at " + hex(instruction) + ")");
            }

            const auto &source = decoded.at(leader.firstSource);
            source.reject(validateLeaf ? FailureCode::InvalidCallTarget
                                       : FailureCode::UnsupportedControlFlow,
                          reason, target);
        }

        std::optional<int64_t> Discovery::registerTarget(Step &call, const ImportContext *imports) {
            const auto &regs = *dis.getContext().getRegisterInfo();
            const InstructionOperands operands(regs, 0);
            // Only the current block can supply a direct LEA. Later branch or table
            // edges may split this provisional block and must still validate at publication.
            const auto leader = std::prev(leaders.upper_bound(call.rva))->first;
            const auto first = std::make_reverse_iterator(decoded.find(call.rva));
            const auto stop = std::make_reverse_iterator(decoded.find(leader));
            const auto producer =
                std::find_if(first, stop, [](const auto &row) { return !isNoop(row.second); });
            const bool lea = producer != stop && producer->second.opcode == "LEA64r";
            if (!lea) {
                call.guardedPointerCall = recognizeGuardedPointerCall(decoded, call, operands);
                if (call.guardedPointerCall) {
                    registerProofs.emplace_back(call.guardedPointerCall->producer, call.rva);
                    return {};
                }
            }

            if (registerImports && (!lea || producer->second.inst.getOperand(0).getReg() !=
                                                call.inst.getOperand(0).getReg())) {
                const auto proof =
                    reachingImportSlot(decoded, branchPredecessors, call, info, regs, *imports,
                                       static_cast<uint32_t>(registerImportCalls.size()),
                                       [&](MCRegister base) { activateFrame(base, call); });

                if (proof.failure) {
                    call.reject(FailureCode::UnsupportedControlFlow,
                                Twine("saved import: ") + proof.failure);
                }

                if (proof.target) {
                    call.registerImport = proof.target;
                    registerImportCalls.push_back(call.rva);
                    return {};
                }
            }

            // A skip edge to the continuation permits deferred inspection of the full loop.
            // It supplies no target evidence by itself.
            const auto continuation = leaders.find(call.next);
            if (tables && !lea && continuation != leaders.end() &&
                continuation->second.explicitEntry) {
                call.tableCandidate = Step::TableCandidate::Forward;
                return {};
            }

            if (tables && !lea && hasCursorTablePrefix(decoded, call, operands)) {
                call.tableCandidate = Step::TableCandidate::Cursor;
                return {};
            }

            const auto proof =
                operands.leaCallTarget(call, producer == stop ? nullptr : &producer->second);
            registerProofs.emplace_back(proof.producer, call.rva);
            return proof.target;
        }

        Discovery::Window Discovery::preceding(uint32_t site) const {
            const auto start = std::prev(leaders.upper_bound(site))->first;
            auto current = decoded.find(site);
            Window window;
            while (current->first > start && window.size() < BranchEvaluator::maxInstructions) {
                const auto next = current->first;
                const auto &previous = (--current)->second;
                if (previous.next != next || previous.flow != Flow::Fallthrough ||
                    info.get(previous.inst.getOpcode()).isCall()) {
                    break;
                }

                window.push_back(&previous);
            }

            std::reverse(window.begin(), window.end());
            return window;
        }

        void Discovery::refreshCallInputs(uint32_t site) {
            const auto window = preceding(site);
            inputs->update(
                site,
                callConstants(window, InstructionOperands(*dis.getContext().getRegisterInfo(), 0),
                              *branches));
        }

        bool Discovery::inputReaches(const Step &compare) const {
            const auto &regs = *dis.getContext().getRegisterInfo();
            const auto reg = compare.inst.getOperand(0).getReg();
            const auto view = InstructionOperands(regs, 0).destination(
                compare, *integerInstruction(compare.opcode));
            std::set<uint32_t> visited;
            std::vector<uint32_t> work{compare.rva};
            bool reachedEntry = false;
            size_t edges = 0;
            const auto visit = [&](const Step &s) {
                if (++edges > CallInputAnalysis::maxEvidenceEdges ||
                    (info.get(s.inst.getOpcode()).isCall() && !inputs->hasImportReturn(s.rva)) ||
                    clobbersRegister(s, reg, view, info, regs) ||
                    !branches->stable(s.rva, s.next)) {
                    return false;
                }

                work.push_back(s.rva);
                return true;
            };

            while (!work.empty()) {
                const auto pc = work.back();
                work.pop_back();
                if (!visited.insert(pc).second) {
                    continue;
                }

                reachedEntry |= pc == begin;
                if (!visitPredecessors(decoded, branchPredecessors, pc, true, visit)) {
                    return false;
                }
            }

            return reachedEntry;
        }

        void Discovery::proveInputBranch(Step &step, const Window &window) {
            if (!inputs->available(step.rva) || window.empty()) {
                return;
            }

            const auto &compare = *window.back();
            const auto op = integerInstruction(compare.opcode);
            if (!op || op->op != Op::Cmp || op->form != Form::Immediate || op->width < 32 ||
                !branches->stable(compare.rva, step.next) || !inputReaches(compare)) {
                return;
            }

            const auto view = InstructionOperands(*dis.getContext().getRegisterInfo(), 0)
                                  .destination(compare, *op);
            step.branchProof = inputs->evaluate(begin, step, compare, view);
            if (step.branchProof) {
                inputBranches.insert(step.rva);
            }
        }

        void Discovery::validateInputPaths() {
            for (const auto site : inputBranches) {
                const auto &branch = decoded.at(site);
                const auto compare = branch.branchProof->compare;
                // A new transfer into the Jcc can bypass the flags as well as the register.
                if (leaders.contains(site) || !inputReaches(decoded.at(compare))) {
                    inputs->localBypass(site);
                }
            }
        }

        void Discovery::proveBranch(Step &step) {
            if (!branches || step.relativeTarget() < begin || step.relativeTarget() >= end ||
                step.next >= end) {
                return;
            }

            const auto condition = step.inst.getOperand(1).getImm();
            if (condition == 4 || condition == 5) {
                proveInputBranch(step, preceding(step.rva));
                return;
            }

            if (condition != 14) {
                return;
            }

            const auto window = preceding(step.rva);
            step.branchProof = branches->evaluate(
                window, step, InstructionOperands(*dis.getContext().getRegisterInfo(), 0));
            if (step.branchProof) {
                provedBranches.insert(step.rva);
            } else {
                proveInputBranch(step, window);
            }
        }

        void Discovery::invalidateBranch(uint32_t entry) {
            const auto site = provedBranches.lower_bound(entry);
            if (site == provedBranches.end()) {
                return;
            }

            auto &step = decoded.at(*site);
            const auto &proof = *step.branchProof;
            if (entry <= proof.definitions.front().instruction) {
                return;
            }

            // Only grow the graph. Revoke once, even for a new edge to an already decoded
            // instruction. Drain the restored successor before reporting returnability.
            restoredEdges.emplace_back(step.rva, !proof.taken);
            step.branchProof.reset();
            provedBranches.erase(site);
        }

        void Discovery::recordEdges(Step &s, CallFlow classify, const ImportContext *imports) {
            if (s.isRegisterCall()) {
                const auto target = registerTarget(s, imports);
                if (s.tableCandidate != Step::TableCandidate::None) {
                    boundedCalls.insert(s.rva);
                    s.flow = Flow::TerminalCall;
                } else {
                    s.flow = classify(s, target);
                }
            } else if (classify && s.isMemoryCall() &&
                       !InstructionOperands(*dis.getContext().getRegisterInfo(), 0).ripRva(s, 0)) {
                // Bounds can originate on another branch which has not yet been traced.
                boundedCalls.insert(s.rva);
                s.flow = Flow::TerminalCall;
            } else if (classify && (s.isDirectCall() || s.isMemoryCall())) {
                s.flow = classify(s, s.directCallTarget());
            } else if (s.flow == Flow::TailJump) {
                returned |= classify(s, {}) == Flow::Fallthrough;
            } else if (s.flow == Flow::Return) {
                returned = true;
            } else if (s.flow == Flow::Indirect) {
                unresolved.insert(s.rva);
            } else if (s.flow == Flow::Conditional || s.flow == Flow::Jump) {
                const auto target = s.relativeTarget();
                if (classify && s.flow == Flow::Jump && (target < begin || target >= end)) {
                    s.flow = Flow::TailJump;
                    returned |= classify(s, target) == Flow::Fallthrough;
                    return;
                }

                if (s.flow == Flow::Conditional) {
                    proveBranch(s);
                }

                // Scheduling the selected target can itself expose a bypassing backedge.
                const bool fallthrough = s.flow == Flow::Conditional && s.admitsFallthrough();
                if (s.admitsTaken()) {
                    schedule(s, target, true);
                }

                if (fallthrough) {
                    schedule(s, s.next, false);
                }
            }
        }

        void Discovery::trace(uint32_t start, CallFlow classify, const ImportContext *imports) try {
            for (auto rva = start; rva < end;) {
                auto after = decoded.lower_bound(rva);

                if (after != decoded.end() && after->first == rva) {
                    if (rva != start) {
                        mergeFrame(std::prev(after)->second, rva);
                    }

                    return;
                }

                if (after != decoded.begin() && std::prev(after)->second.next > rva) {
                    const auto instruction = std::prev(after)->first;
                    overlap(rva, instruction);
                }

                if (validateLeaf && decoded.size() >= maxLeafInstructions) {
                    throw InspectionError(
                        hex(rva) +
                            ": insufficient evidence within the inferred leaf instruction budget",
                        FailureCode::UnsupportedControlFlow);
                }

                auto s = decodeStep(bytes.drop_front(rva - begin), rva, dis, info);
                // A forward target may already be scheduled, even before its decode.
                auto leader = leaders.upper_bound(rva);
                if (leader != leaders.end() && leader->first < s.next) {
                    overlap(leader->first, rva);
                }

                checkPrefix(s);
                checkMultibyteNop(s);
                s.flow = control(s, info, tables != nullptr);

                if (validateLeaf) {
                    validateLeaf(s, s.flow);
                }

                const auto current = decoded.emplace_hint(after, rva, std::move(s));
                auto &step = current->second;

                if (rsp) {
                    step.frameDepth = rva == start || std::prev(leader)->first == rva
                                          ? incomingFrame(rva)
                                          : frameAfter(std::prev(current)->second);
                }

                recordEdges(step, classify, imports);

                if (step.flow != Flow::Fallthrough) {
                    return;
                }

                rva = step.next;
            }
        } catch (const InspectionError &error) {
            const auto location = error.context.instructionRva;

            if (error.kind != FailureCode::InvalidInstruction || !location) {
                throw;
            }

            const auto leader = leaders.find(*location);

            if (leader != leaders.end() && leader->second.table) {
                rejectTableTarget(leader->second.table.value(), error.what());
            }

            throw;
        }

        const Step *Discovery::reachingLea(const Step &use, const MCOperand &operand) const {
            const auto &regs = *dis.getContext().getRegisterInfo();
            const auto view = InstructionOperands(regs, 0).reg(use, operand, 64);
            const auto reg = operand.getReg();
            const Step *producer = nullptr;
            std::set<uint32_t> visited;
            std::vector<uint32_t> work{use.rva};
            const auto visit = [&](const Step &step) {
                if (step.opcode == "LEA64r" && step.inst.getOperand(0).getReg() == reg) {
                    const bool agrees = !producer || producer == &step;
                    producer = &step;
                    return agrees;
                }

                if (clobbersRegister(step, reg, view, info, regs)) {
                    return false;
                }

                work.push_back(step.rva);
                return true;
            };

            // A loop may carry a definition, but cannot supply one by itself. Every
            // incoming path must end at the same LEA before entry or any alias write.
            constexpr size_t maxProofInstructions = 1024;
            while (!work.empty()) {
                const auto pc = work.back();
                work.pop_back();
                if (!visited.insert(pc).second) {
                    continue;
                }

                if (visited.size() > maxProofInstructions ||
                    !visitPredecessors(decoded, branchPredecessors, pc, false, visit)) {
                    return nullptr;
                }
            }

            return producer;
        }

        bool Discovery::lostDefinition(const TableEdges &edges) const {
            if (!edges.producer) {
                return false;
            }

            const auto &lea = decoded.at(*edges.producer);
            return reachingLea(decoded.at(edges.proof.compareRva), lea.inst.getOperand(0)) != &lea;
        }

        void Discovery::resolve(uint32_t site) {
            const auto &jump = decoded.at(site);
            std::optional<uint32_t> producer;
            const auto definition = [&](const Step &compare, const MCOperand &operand) {
                const auto *lea = reachingLea(compare, operand);
                if (lea) {
                    producer = lea->rva;
                }

                return lea;
            };
            auto proof = tables->recognize(decoded, jump, definition);
            constexpr unsigned maxFunctionEntries = 4096;

            if (proof.count > maxFunctionEntries - tableEntries) {
                jump.reject(FailureCode::UnsupportedControlFlow,
                            proof.describe() + ": function jump-table recovery budget exceeded");
            }

            tableEntries += proof.count;
            auto targets = tables->targets(jump, proof, {begin, end});
            auto &edges = resolved.emplace(site, TableEdges{proof, std::move(targets), producer})
                              .first->second;

            for (unsigned i = 0; i < edges.targets.size(); ++i) {
                schedule(jump, edges.targets[i], true, i);
            }
        }

        std::optional<uint32_t> Discovery::tableBypass(uint32_t site,
                                                       const RelativeTable &proof) const {
            // Only sequential execution from CMP may reach its JA and the dispatch prefix.
            // Include edges discovered through other tables and case/loop backedges.
            const auto stop = leaders.upper_bound(site);
            const auto alternate =
                std::find_if(leaders.upper_bound(proof.compareRva), stop,
                             [](const auto &leader) { return leader.second.explicitEntry; });
            return alternate == stop ? std::nullopt : std::optional(alternate->first);
        }

        std::optional<uint32_t> Discovery::registerBypass(uint32_t producer, uint32_t call) const {
            const bool guarded = decoded.at(call).guardedPointerCall.has_value();
            // The null guard deliberately creates a fallthrough leader. Any explicit
            // edge into the middle, including one discovered after CALL, bypasses evidence.
            for (auto it = leaders.upper_bound(producer); it != leaders.end() && it->first <= call;
                 ++it) {
                if (!guarded || it->second.explicitEntry) {
                    return it->first;
                }
            }
            return {};
        }

        std::optional<Discovery::LostImport>
        Discovery::unprovenRegisterImport(const ImportContext &imports) const {
            // An edge discovered after the first visit can carry a different definition,
            // including through a resumed guest call or a newly resolved jump table.
            // A saved proof already activated frame tracking. A newly seen
            // reload cannot re-establish a previously direct import.
            for (auto site : registerImportCalls) {
                const auto &call = decoded.at(site);
                const auto proof = reachingImportSlot(decoded, branchPredecessors, call, info,
                                                      *dis.getContext().getRegisterInfo(), imports,
                                                      call.registerImport->order);

                if (proof.target != call.registerImport) {
                    return LostImport{site, proof.failure};
                }
            }

            return {};
        }

        bool Discovery::hasBypassedProof(const ImportContext &imports) const {
            if (unprovenRegisterImport(imports)) {
                return true;
            }

            for (const auto &[producer, call] : registerProofs) {
                if (registerBypass(producer, call)) {
                    return true;
                }
            }

            return llvm::any_of(resolved, [&](const auto &table) {
                return tableBypass(table.first, table.second.proof) || lostDefinition(table.second);
            });
        }

        void Discovery::validateGuards(const ImportContext *imports) const {
            if (auto lost = imports ? unprovenRegisterImport(*imports) : std::nullopt) {
                const auto &call = decoded.at(lost->site);

                if (call.registerImport->frameOffset) {
                    call.reject(FailureCode::UnsupportedControlFlow,
                                Twine("saved import lost on an incoming path: ") +
                                    (lost->reason ? lost->reason : "changed definition"),
                                {}, call.registerImport->slot);
                }

                call.reject(
                    FailureCode::UnsupportedControlFlow,
                    "register call does not retain the same IAT load on every incoming path", {},
                    call.registerImport->slot);
            }

            for (const auto &[producer, call] : registerProofs) {
                if (!decoded.at(call).guardedPointerCall) {
                    continue;
                }

                if (const auto bypass = registerBypass(producer, call)) {
                    decoded.at(call).reject(
                        FailureCode::UnsupportedControlFlow,
                        "edge bypasses indirect call pointer proof at " + hex(*bypass), *bypass);
                }
            }
            for (const auto &[site, edges] : resolved) {
                if (auto alternate = tableBypass(site, edges.proof)) {
                    decoded.at(site).reject(FailureCode::UnsupportedControlFlow,
                                            edges.proof.describe() +
                                                ": unproven bounds: edge bypasses proof at " +
                                                hex(*alternate),
                                            *alternate);
                }

                if (lostDefinition(edges)) {
                    decoded.at(site).reject(FailureCode::UnsupportedControlFlow,
                                            edges.proof.describe() +
                                                ": address definition lost on an incoming path");
                }
            }
        }

        void Discovery::visitSuccessors(const Step &step, BlockEdgeVisitor visit) const {
            if (step.flow == Flow::Jump || (step.flow == Flow::Conditional && step.admitsTaken())) {
                visit(step, static_cast<uint32_t>(step.relativeTarget()));
            }

            if (step.flow == Flow::Indirect) {
                for (auto target : resolved.at(step.rva).targets) {
                    visit(step, target);
                }
            }

            if ((step.flow == Flow::Conditional && step.admitsFallthrough()) ||
                (step.flow == Flow::Fallthrough && leaders.contains(step.next))) {
                visit(step, step.next);
            }
        }

        void Discovery::visitBlockEdges(BlockEdgeVisitor visit) const {
            // Once advance() has drained the paths, consecutive leaders delimit blocks
            // in the ordered instruction map, including across gaps in the function.
            for (auto next = leaders.begin(); next != leaders.end();) {
                ++next;
                const auto after =
                    next == leaders.end() ? decoded.end() : decoded.lower_bound(next->first);
                visitSuccessors(std::prev(after)->second, visit);
            }
        }

        ControlFlowGraph Discovery::partition() {
            ControlFlowGraph graph;
            for (const auto &[start, source] : leaders) {
                auto &block = graph[start];
                auto it = decoded.find(start);

                for (;;) {
                    auto &step = block.steps.emplace_back(std::move(it->second));
                    // The frame fixed point and dependency order belong to this attempt.
                    step.frameDepth.reset();
                    if (step.registerImport) {
                        step.registerImport->order = 0;
                    }
                    block.exit = step.flow;
                    if (block.exit != Flow::Fallthrough) {
                        break;
                    }

                    if (step.next == end) {
                        block.exit = Flow::FallOff;
                        break;
                    }

                    if (leaders.contains(step.next)) {
                        break;
                    }

                    ++it;
                }

                const auto &last = block.steps.back();
                if (block.exit == Flow::Indirect) {
                    auto &edges = resolved.at(last.rva);
                    block.table = edges.proof;
                    block.successors = std::move(edges.targets);
                } else {
                    visitSuccessors(last, [&](const Step &, uint32_t target) {
                        block.successors.push_back(target);
                    });
                }
            }

            return graph;
        }

        bool Discovery::advance(CallFlow classify, const ImportContext *imports) try {
            if (bytes.size() > maxFunctionBytes) {
                throw InspectionError(hex(begin) +
                                          ": experimental lift limit is 64 KiB per function",
                                      FailureCode::FunctionSize);
            }

            while (!pending.empty() || !unresolved.empty() || !boundedCalls.empty() ||
                   !restoredEdges.empty()) {
                if (!restoredEdges.empty()) {
                    const auto [site, taken] = restoredEdges.back();
                    restoredEdges.pop_back();
                    const auto &step = decoded.at(site);
                    schedule(step, taken ? step.relativeTarget() : step.next, taken);
                    continue;
                }

                if (pending.empty() && unresolved.empty()) {
                    const auto site = boundedCalls.extract(boundedCalls.begin()).value();
                    auto &step = decoded.at(site);
                    if (classify(step, {}) == Flow::Fallthrough) {
                        resume(site);
                    }
                    continue;
                }
                if (pending.empty()) {
                    resolve(unresolved.extract(unresolved.begin()).value());
                    continue;
                }

                const auto start = pending.back();
                pending.pop_back();
                trace(start, classify, imports);
            }

            return returned;
        } catch (InspectionError &error) {
            annotate(error);
            throw;
        }

        void Discovery::annotate(InspectionError &error) const {
            if (error.context.instructionRva) {
                const auto leader = std::prev(leaders.upper_bound(*error.context.instructionRva));
                error.context.blockRva = leader->first;
            }
        }

        void Discovery::resume(uint32_t instruction) {
            auto &call = decoded.at(instruction);
            if (call.flow == Flow::TailJump) {
                returned = true;
                return;
            }

            call.flow = Flow::Fallthrough;
            invalidateBranch(call.next);
            mergeFrame(call, call.next);

            if (call.next < end && !decoded.contains(call.next)) {
                pending.push_back(call.next);
            }
        }

        ControlFlowGraph Discovery::finish(const ImportContext *imports) try {
            validateGuards(imports);
            return partition();
        } catch (InspectionError &error) {
            annotate(error);
            throw;
        }

    } // namespace

    struct RecordedCFG::State : Discovery {
        using Discovery::Discovery;
    };

    RecordedCFG::RecordedCFG(StringRef bytes, uint32_t begin, const MCDisassembler &dis,
                             const MCInstrInfo &info, JumpTableReader &tables, bool registerImports,
                             BranchEvaluator &branches, CallInputAnalysis &inputs)
        : state(std::make_unique<State>(bytes, begin, dis, info, nullptr, &tables, registerImports,
                                        &branches, &inputs)) {}

    RecordedCFG::~RecordedCFG() = default;

    bool RecordedCFG::advance(CallFlow classify, const ImportContext &imports) {
        return state->advance(classify, &imports);
    }

    void RecordedCFG::validateInputPaths() { state->validateInputPaths(); }

    void RecordedCFG::refreshCallInputs(uint32_t site) { state->refreshCallInputs(site); }

    void RecordedCFG::resume(uint32_t instruction) { state->resume(instruction); }

    const std::map<uint32_t, Step> &RecordedCFG::steps() const & { return state->steps(); }

    void RecordedCFG::visitBlockEdges(BlockEdgeVisitor visit) const {
        state->visitBlockEdges(visit);
    }

    bool RecordedCFG::hasBypassedProof(const ImportContext &imports) const {
        return state->hasBypassedProof(imports);
    }

    ControlFlowGraph RecordedCFG::finish(const ImportContext &imports) {
        return state->finish(&imports);
    }

    ControlFlowGraph discoverCFG(StringRef bytes, uint32_t begin, const MCDisassembler &dis,
                                 const MCInstrInfo &info, LeafStepCheck validateLeaf) {
        Discovery discovery(bytes, begin, dis, info, validateLeaf, nullptr, false, nullptr,
                            nullptr);
        discovery.advance({}, nullptr);
        return discovery.finish(nullptr);
    }
} // namespace forge::x86
