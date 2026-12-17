#include "lift/guarded_call.h"
#include "forge/guest_range.h"
#include "lift/import_preservation.h"
#include "lift/recovery.h"
#include "lift/service_location.h"

#include "llvm/ADT/DenseSet.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"

#include <algorithm>
#include <bit>
#include <utility>

namespace forge::x86 {
    using namespace llvm;

    bool visitPredecessors(const std::map<uint32_t, Step> &decoded,
                           const std::multimap<uint32_t, uint32_t> &branches, uint32_t rva,
                           bool admitsEntry, llvm::function_ref<bool(const Step &)> matches) {
        // The function entry always includes the caller's unknown register value,
        // even when it also has a predecessor within the function.
        const bool entry = rva == decoded.begin()->first;
        if (entry && !admitsEntry) {
            return false;
        }

        const Step *previous = entry ? nullptr : &std::prev(decoded.find(rva))->second;
        const auto [first, last] = branches.equal_range(rva);
        const bool sequential =
            previous && previous->next == rva &&
            (previous->flow == Flow::Fallthrough ||
             (previous->flow == Flow::Conditional && previous->admitsFallthrough()));
        if (!entry && !sequential && first == last) {
            return false;
        }

        if (sequential && !matches(*previous)) {
            return false;
        }

        return std::all_of(first, last,
                           [&](const auto &edge) { return matches(decoded.at(edge.second)); });
    }

    namespace {
        bool mergeImportLoad(const Step &load, const InstructionOperands &operands,
                             std::optional<uint32_t> &slot) {
            const auto rva = operands.ripRva(load, 1);
            if (!rva || !std::in_range<uint32_t>(*rva) || (slot && *slot != *rva)) {
                return false;
            }

            operands.decodeAddress(load, 1, true);
            slot = static_cast<uint32_t>(*rva);
            return true;
        }

        // The supported argument setup forms write one GPR (and optionally flags).
        // A narrow write to an alias of the target still invalidates the proof.
        bool argumentSetup(const Step &step, unsigned target, const InstructionOperands &op) {
            if (step.opcode != "MOV32ri" && step.opcode != "MOV32rr" && step.opcode != "XOR32rr") {
                return false;
            }
            const auto dest = op.reg(step, step.inst.getOperand(0), 32).index;
            return dest != target && dest >= ServiceLocation{0}.registerIndex() &&
                   dest <= ServiceLocation{3}.registerIndex();
        }

    } // namespace

    bool clobbersRegister(const Step &s, MCRegister reg, RegisterView view, const MCInstrInfo &info,
                          const MCRegisterInfo &registers) {
        const auto &desc = info.get(s.inst.getOpcode());
        if ((desc.isCall() && !nonvolatile(view.index)) ||
            (s.isRepeatedQwordStore() && view.index == repeatCount.index)) {
            return true;
        }

        const auto overlaps = [&](MCRegister dest) {
            return dest && registers.regsOverlap(dest, reg);
        };
        if (llvm::any_of(desc.implicit_defs(), overlaps) || desc.variadicOpsAreDefs() ||
            desc.getNumDefs() > s.inst.getNumOperands()) {
            return true;
        }

        for (unsigned i = 0; i < desc.getNumDefs(); ++i) {
            const auto &dest = s.inst.getOperand(i);
            if (dest.isReg() && overlaps(dest.getReg())) {
                return true;
            }
        }

        return false;
    }

    uint32_t relocatedPointerRva(const Step &call, const Module &module,
                                 const ImageInitialization &init, uint32_t slot, uint64_t address,
                                 bool allowImageEnd) {
        const RvaRange field{slot, uint64_t(slot) + 8};
        const auto fixups = init.relocationsIn(field);
        if (fixups.size() != 1 || fixups.front()->rva != slot ||
            fixups.front()->type != COFF::IMAGE_REL_BASED_DIR64) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "indirect call pointer requires an exact DIR64 relocation at " + hex(slot));
        }
        const auto base = module.imageBase;
        if (address < base || address - base > module.sizeOfImage ||
            (!allowImageEnd && address - base == module.sizeOfImage)) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "indirect call pointer outside the image at " + hex(slot));
        }
        return static_cast<uint32_t>(address - base);
    }

    uint32_t readImmutableImagePointer(const Step &call, const ParsedImage &image,
                                       const ImageInitialization &init, uint32_t slot,
                                       bool allowImageEnd) {
        const auto *section = image.sectionAtRva(slot);
        const RvaRange field{slot, uint64_t(slot) + 8};
        try {
            init.validateRelocations(field);
        } catch (const InspectionError &error) {
            call.reject(error.kind, error.what());
        }
        if (!section || !section->immutable() || section->permissions[2] == 'x' ||
            field.end > uint64_t(section->rva) + section->virtualSize ||
            !init.exclusionsIn(field).empty()) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "indirect call requires a stable read-only pointer at " + hex(slot));
        }

        return relocatedPointerRva(call, image.module(), init, slot, image.initialQword(slot),
                                   allowImageEnd);
    }

    namespace {
        enum class Phase : uint8_t { Target, Saved, Source };

        // One demand at instruction entry. A register identifies the exact full-width
        // MC operand. A saved demand identifies eight bytes relative to entry RSP.
        struct Demand {
            uint32_t point;
            Phase phase;
            uint32_t reg;
            int32_t offset;
            auto operator<=>(const Demand &) const = default;
        };

        struct ProofNode {
            SmallVector<ProofNode *, 1> dependents;
            bool grounded = false;
        };

        class SavedImportWalk {
          public:
            SavedImportWalk(const Step &call, const MCInstrInfo &info,
                            const MCRegisterInfo &registers, const ImportContext &imports,
                            uint32_t order)
                : call(call), info(info), registers(registers), operands(registers, 0),
                  imports(imports), order(order) {}

            ImportProof run(const std::map<uint32_t, Step> &decoded,
                            const std::multimap<uint32_t, uint32_t> &branches);

          private:
            static constexpr size_t maxStates = 256;
            static constexpr size_t maxEdges = 256;
            const Step &call;
            const MCInstrInfo &info;
            const MCRegisterInfo &registers;
            const InstructionOperands operands;
            const ImportContext &imports;
            const uint32_t order;
            std::optional<uint32_t> slot;
            std::optional<int32_t> frameOffset;
            const char *failure = nullptr;
            size_t edges = 0;

            using Nodes = std::map<Demand, ProofNode>;
            Nodes states;
            SmallVector<Nodes::value_type *, 16> pending;

            bool refuse(const char *reason) {
                failure = reason;
                return false;
            }

            bool require(Demand demand, ProofNode *dependent);
            bool grounded();
            bool predecessor(const Step &s, Demand need, ProofNode &node);
            bool reload(const Step &s, ProofNode &node);
            bool saved(const Step &s, Demand need, ProofNode &node);
            bool store(const Step &s, Demand need, ProofNode &node);
        };

        bool SavedImportWalk::require(Demand demand, ProofNode *dependent) {
            auto it = states.lower_bound(demand);
            if (it == states.end() || it->first != demand) {
                if (states.size() == maxStates) {
                    return refuse("state budget exhausted");
                }

                it = states.try_emplace(it, demand);
                pending.push_back(&*it);
            }

            if (dependent) {
                it->second.dependents.push_back(dependent);
            }

            return true;
        }

        // Every edge has already passed its local agreement check. A backedge
        // is useful only if its component also reaches an establishing load.
        bool SavedImportWalk::grounded() {
            SmallVector<ProofNode *, 16> work;

            for (auto &[demand, node] : states) {
                if (node.grounded) {
                    work.push_back(&node);
                }
            }

            size_t count = 0;
            while (!work.empty()) {
                ++count;
                for (auto *user : work.pop_back_val()->dependents) {
                    if (!user->grounded) {
                        user->grounded = true;
                        work.push_back(user);
                    }
                }
            }

            return count == states.size();
        }

        bool SavedImportWalk::reload(const Step &s, ProofNode &node) {
            const auto address = operands.decodeAddress(s, 1, true);
            if (!address.base || address.base->index != rspIndex || address.index) {
                return refuse("unproved stack coordinate");
            }

            if (s.opcode != "MOV64rm") {
                return refuse("partial reload");
            }

            if (imports.inheritedFrame || !s.frameDepth || s.frameDepth != call.frameDepth) {
                return refuse("unproved stack coordinate");
            }

            const auto start = std::bit_cast<int64_t>(address.displacement);
            // Keep a potential push overlap until we can report the actual CALL.
            if (start <= -16 || start > int64_t{*s.frameDepth} - 8) {
                return refuse("outside current stack frame");
            }

            const auto offset = static_cast<int32_t>(start - *s.frameDepth);
            if (frameOffset && *frameOffset != offset) {
                return refuse("conflicting saved intervals");
            }

            frameOffset = offset;

            return require({s.rva, Phase::Saved, 0, offset}, &node);
        }

        bool SavedImportWalk::store(const Step &s, Demand need, ProofNode &node) {
            const auto op = integerInstruction(s.opcode);
            if (!op || !memoryDestination(op->form) || op->op != Op::Mov) {
                return refuse("unknown memory write");
            }

            const auto address = operands.decodeAddress(s, memoryOperand(s, *op), true);
            if (!address.base || address.base->index != rspIndex || address.index) {
                return refuse("unknown write alias");
            }

            const auto start = std::bit_cast<int64_t>(address.displacement);
            const int64_t wanted = need.offset + *s.frameDepth;
            // Use nonnegative offsets within the current allocation. No unchecked
            // signed address addition or aliasing across coordinate systems.
            if (start < 0 || wanted < 0 || start > int64_t{*s.frameDepth} - op->width / 8) {
                return refuse("outside current stack frame");
            }

            const auto write =
                GuestRange::fromOffset({0}, static_cast<uint64_t>(start), op->width / 8);
            const auto read = GuestRange::fromOffset({0}, static_cast<uint64_t>(wanted), 8);
            if (!write || !read) {
                return refuse("invalid saved stack interval");
            }

            if (!write->overlaps(*read)) {
                return require(need, &node);
            }

            if (start != wanted || s.opcode != "MOV64mr") {
                return refuse("partial or overlapping write");
            }

            const auto &source = s.inst.getOperand(s.inst.getNumOperands() - 1);
            if (operands.reg(s, source, 64).index == rspIndex) {
                return refuse("invalid save source");
            }

            return require({s.rva, Phase::Source, source.getReg().id(), 0}, &node);
        }

        bool SavedImportWalk::saved(const Step &s, Demand need, ProofNode &node) {
            if (s.frameDepth != call.frameDepth || !s.frameDepth) {
                return refuse(s.frameDepth == 0 ? "missing initialization"
                                                : "unproved stack coordinate");
            }

            const auto &desc = info.get(s.inst.getOpcode());
            if (desc.isCall()) {
                if (s.registerImport && s.registerImport->order >= order) {
                    return refuse("cyclic service dependency");
                }

                const auto *binding = imports.binding(s.rva);
                if (!binding || s.flow != Flow::Fallthrough) {
                    return refuse("unresolved or guest call");
                }

                const auto displacement = need.offset + *s.frameDepth;
                if (const auto *reason = importPreservationFailure(
                        *binding, displacement, !imports.inheritedFrame && displacement >= 0)) {
                    return refuse(reason);
                }
            } else if (desc.mayStore() || s.isAtomicExchange() || s.isRepeatedQwordStore()) {
                return store(s, need, node);
            } else if (desc.hasUnmodeledSideEffects() && !isNoop(s)) {
                return refuse("unmodeled side effects");
            }

            return require(need, &node);
        }

        bool SavedImportWalk::predecessor(const Step &s, Demand need, ProofNode &node) {
            if (edges == maxEdges) {
                return refuse("edge budget exhausted");
            }

            ++edges;
            need.point = s.rva;
            if (need.phase == Phase::Saved) {
                return saved(s, need, node);
            }

            const MCRegister reg(need.reg);
            const auto view = operands.reg(s, MCOperand::createReg(reg), 64);
            const bool target = need.phase == Phase::Target;

            if (s.opcode == "MOV64rm" && s.inst.getOperand(0).getReg() == reg) {
                if (target && !operands.ripRva(s, 1)) {
                    return reload(s, node);
                }

                if (target || !mergeImportLoad(s, operands, slot)) {
                    return refuse("conflicting IAT slots");
                }

                node.grounded = true;
                return true;
            }

            if (clobbersRegister(s, reg, view, info, registers)) {
                if (target && s.opcode == "MOV32rm" && !operands.ripRva(s, 1)) {
                    return reload(s, node);
                }

                return refuse("source register clobbered");
            }

            if (info.get(s.inst.getOpcode()).isCall()) {
                return refuse(target ? "call after reload" : "call before save");
            }

            return require(need, &node);
        }

        ImportProof SavedImportWalk::run(const std::map<uint32_t, Step> &decoded,
                                         const std::multimap<uint32_t, uint32_t> &branches) {
            const auto &operand = call.inst.getOperand(0);
            if (operands.reg(call, operand, 64).index == rspIndex) {
                return {};
            }

            require({call.rva, Phase::Target, operand.getReg().id(), 0}, nullptr);
            while (!pending.empty()) {
                auto &[need, node] = *pending.pop_back_val();
                const auto visit = [&](const Step &s) { return predecessor(s, need, node); };

                if (!visitPredecessors(decoded, branches, need.point, false, visit)) {
                    return {{}, failure ? failure : "missing initialization"};
                }
            }

            if (!grounded()) {
                return {{}, "cyclic definition"};
            }

            if (!slot || !frameOffset) {
                return {{}, "missing saved definition"};
            }

            return {RegisterImport{*slot, order, frameOffset}};
        }
    } // namespace

    ImportProof reachingImportSlot(const std::map<uint32_t, Step> &decoded,
                                   const std::multimap<uint32_t, uint32_t> &branchPredecessors,
                                   const Step &call, const MCInstrInfo &info,
                                   const MCRegisterInfo &registers, const ImportContext &imports,
                                   uint32_t order, function_ref<void(MCRegister)> activateFrame) {
        const InstructionOperands operands(registers, 0);
        const auto reg = call.inst.getOperand(0).getReg();
        const auto view = operands.reg(call, call.inst.getOperand(0), 64);
        if (view.index == rspIndex) {
            return {};
        }

        MCRegister reloadBase;
        SmallDenseSet<uint32_t, 32> visited;
        SmallVector<uint32_t, 16> pending{call.rva};
        std::optional<uint32_t> slot;
        const auto visitPredecessor = [&](const Step &s) {
            if ((s.opcode == "MOV64rm" || s.opcode == "MOV32rm") &&
                registers.regsOverlap(s.inst.getOperand(0).getReg(), reg)) {
                const auto base = s.inst.getOperand(1).getReg();

                if (base && registerName(rspIndex) == registers.getName(base)) {
                    reloadBase = base;
                    return false;
                }
            }

            if (s.opcode == "MOV64rm" && s.inst.getOperand(0).getReg() == reg) {
                return mergeImportLoad(s, operands, slot);
            }

            if (clobbersRegister(s, reg, view, info, registers)) {
                return false;
            }

            pending.push_back(s.rva);
            return true;
        };

        // Each path must reach a matching full-width load before entry or a clobber.
        // A backedge which carries the same register simply revisits a program point.
        constexpr size_t maxProofInstructions = 256;
        while (!pending.empty()) {
            const auto rva = pending.pop_back_val();
            if (!visited.insert(rva).second) {
                continue;
            }

            if (visited.size() > maxProofInstructions ||
                !visitPredecessors(decoded, branchPredecessors, rva, false, visitPredecessor)) {
                // The ordinary proof never accepts a stack source. Retry from
                // the CALL, charging all phases to the independent saved limits.
                if (reloadBase) {
                    if (activateFrame) {
                        activateFrame(reloadBase);
                    }

                    SavedImportWalk walk(call, info, registers, imports, order);
                    return walk.run(decoded, branchPredecessors);
                }

                return {};
            }
        }

        if (slot) {
            return {RegisterImport{*slot, order, {}}};
        }

        return {};
    }

    std::optional<GuardedPointerCall>
    recognizeGuardedPointerCall(const std::map<uint32_t, Step> &decoded, const Step &call,
                                const InstructionOperands &op) {
        auto cursor = decoded.find(call.rva);
        auto previous = [&]() -> const Step * {
            if (cursor == decoded.begin()) {
                return nullptr;
            }

            const auto next = cursor->first;
            const auto &step = (--cursor)->second;
            return step.next == next ? &step : nullptr;
        };

        const auto reg = call.inst.getOperand(0).getReg();
        const auto target = op.reg(call, call.inst.getOperand(0), 64);
        const Step *guard = previous();
        // Win64 has at most four integer register arguments. This bound keeps this
        // local proof independent of the size of a function or a preceding loop.
        for (unsigned i = 0; i < 4 && guard && argumentSetup(*guard, target.index, op); ++i) {
            guard = previous();
        }
        if (!guard || guard->flow != Flow::Conditional || guard->inst.getOperand(1).getImm() != 4 ||
            int64_t(guard->next) + guard->inst.getOperand(0).getImm() != call.next) {
            return {};
        }

        const auto *test = previous();
        if (!test || test->opcode != "TEST64rr" || test->inst.getOperand(0).getReg() != reg ||
            test->inst.getOperand(1).getReg() != reg) {
            return {};
        }

        const auto *load = previous();
        if (!load || load->opcode != "MOV64rm" || load->inst.getOperand(0).getReg() != reg) {
            return {};
        }
        const auto source = op.decodeAddress(*load, 1, true);
        if (!source.base || source.base->index != target.index || source.index ||
            source.displacement) {
            return {};
        }

        const auto *producer = previous();
        if (!producer || producer->opcode != "MOV64rm" ||
            producer->inst.getOperand(0).getReg() != reg) {
            return {};
        }
        const auto slot = op.ripRva(*producer, 1);
        if (!slot || *slot < 0 || *slot > UINT32_MAX) {
            return {};
        }
        op.decodeAddress(*producer, 1, true);
        return GuardedPointerCall{producer->rva, static_cast<uint32_t>(*slot)};
    }

    uint32_t guardedCallTarget(const Step &call, uint32_t slot, const ParsedImage &image,
                               const ImageInitialization &init) {
        const auto cell = readImmutableImagePointer(call, image, init, slot);
        return readImmutableImagePointer(call, image, init, cell);
    }
} // namespace forge::x86
