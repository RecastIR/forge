#include "lift/guarded_call.h"
#include "lift/frame_store.h"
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
        bool mergeRegisterLoad(const Step &load, const InstructionOperands &operands,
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

    RegisterSource reachingRegisterSlot(const std::map<uint32_t, Step> &decoded,
                                        const std::multimap<uint32_t, uint32_t> &branchPredecessors,
                                        const Step &call, const MCInstrInfo &info,
                                        const MCRegisterInfo &registers) {
        const InstructionOperands operands(registers, 0);
        const auto reg = call.inst.getOperand(0).getReg();
        const auto view = operands.reg(call, call.inst.getOperand(0), 64);
        if (view.index == rspIndex) {
            return {};
        }

        SmallDenseSet<uint32_t, 32> visited;
        SmallVector<uint32_t, 16> pending{call.rva};
        RegisterSource source;
        const auto visitPredecessor = [&](const Step &s) {
            if (s.opcode == "MOV64rm" && s.inst.getOperand(0).getReg() == reg) {
                const auto base = s.inst.getOperand(1).getReg();
                source.stackReload = base && StringRef(registers.getName(base)) == "RSP";
                return !source.stackReload && mergeRegisterLoad(s, operands, source.slot);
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
                return {{}, source.stackReload};
            }
        }

        return source;
    }

    namespace {
        // One query follows a single live qword. All reloads must agree on
        // its displacement, all exact stores on its activation coordinate.
        enum class Need : uint8_t { Target, Bytes, Source };

        struct Demand {
            uint32_t before;
            Need need;
            unsigned reg;

            auto operator<=>(const Demand &) const = default;
        };

        struct Dependency {
            SmallVector<Demand, 2> users;
            bool grounded = false;
        };

        struct SavedWalk {
            static constexpr unsigned maxStates = 256;
            static constexpr unsigned maxEdges = 256;

            const RecordedCFG &cfg;
            const Step &call;
            FrameStores &frames;
            ReturningService service;
            const MCInstrInfo &info;
            const MCRegisterInfo &regs;
            InstructionOperands operands{regs, 0};
            std::optional<int64_t> displacement = {}, offset = {};
            std::optional<uint32_t> slot = {};
            std::map<Demand, Dependency> states = {};
            SmallVector<Demand, 16> pending = {}, grounded = {};
            unsigned edges = 0;

            [[noreturn]] void reject(StringRef reason, uint32_t pc) const {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "unsupported register call: " + reason + " at " + hex(pc), {}, slot);
            }

            void require(Demand demand, const Demand *user) {
                if (states.size() == maxStates && !states.contains(demand)) {
                    reject("saved import state budget exhausted", demand.before);
                }

                auto [it, inserted] = states.try_emplace(demand);
                if (inserted) {
                    pending.push_back(demand);
                }

                if (user) {
                    it->second.users.push_back(*user);
                }
            }

            int64_t stackAddress(const Step &step, unsigned first) const {
                const auto address = operands.decodeAddress(step, first, true);
                const auto disp = std::bit_cast<int64_t>(address.displacement);
                if (!address.base || address.base->index != rspIndex || address.index ||
                    address.scale != 1 || address.gsRelative || !std::in_range<int32_t>(disp)) {
                    reject("unknown stack address", step.rva);
                }

                return disp;
            }

            void load(const Demand &demand, const Step &step) {
                if (demand.need == Need::Source) {
                    if (!mergeRegisterLoad(step, operands, slot)) {
                        reject("missing or conflicting import load", step.rva);
                    }

                    grounded.push_back(demand);
                    return;
                }

                const auto disp = stackAddress(step, 1);
                if (disp < 0 || (displacement && *displacement != disp)) {
                    reject("inconsistent stack reload", step.rva);
                }

                displacement = disp;
                require({step.rva, Need::Bytes, step.inst.getOperand(1).getReg().id()}, &demand);
            }

            void store(const Demand &demand, const Step &step, unsigned bytes, int64_t reload) {
                const auto start = stackAddress(step, 0);
                // Both starts are signed disp32 values. A partial overlap
                // invalidates the value, even if this store writes equal bits.
                if (start + bytes <= reload || reload + 8 <= start) {
                    require({step.rva, Need::Bytes, demand.reg}, &demand);
                    return;
                }

                if (start != reload || step.opcode != "MOV64mr") {
                    reject("overlapping write to saved import", step.rva);
                }

                const auto saved =
                    frames.savedOffset(cfg.steps().begin()->first, call, step, start);
                if (offset && *offset != saved) {
                    reject("conflicting saved import depths", step.rva);
                }

                offset = saved;
                const auto &source = step.inst.getOperand(5);
                if (operands.reg(step, source, 64).index == rspIndex) {
                    reject("stack pointer is not an import", step.rva);
                }

                require({step.rva, Need::Source, source.getReg().id()}, &demand);
            }

            bool preserves(const Step &step, uint64_t start) const {
                const auto *binding = service(step);
                if (!binding || !binding->error().empty() ||
                    (binding->returningEffects != win64::ReturningEffects::ReadOnlyInputs &&
                     binding->returningEffects !=
                         win64::ReturningEffects::ReadOnlyInputsExceptErrno)) {
                    return false;
                }

                // The checked push lies below RSP. The home area and stack
                // arguments occupy consecutive slots above it. The only allowed
                // service write is to managed errno, outside the primary stack.
                return start >= ServiceLocation{4}.callerOffset() &&
                       binding->arguments.size() <= start / 8;
            }

            void traceBytes(const Demand &demand, const Step &step) {
                if (!displacement) {
                    reject("missing stack reload", step.rva);
                }

                const auto &desc = info.get(step.inst.getOpcode());
                if (desc.isCall()) {
                    if (!preserves(step, static_cast<uint64_t>(*displacement))) {
                        reject("unproved returning effects for saved import", step.rva);
                    }
                } else {
                    if (stackInstruction(step.opcode) ||
                        clobbersRegister(step, MCRegister(demand.reg), stackPointer, info, regs)) {
                        reject("stack movement across saved import", step.rva);
                    }

                    const auto op = integerInstruction(step.opcode);
                    if (op && op->op == Op::Mov && op->form == Form::Store) {
                        store(demand, step, op->width / 8, *displacement);
                        return;
                    }

                    if (desc.mayStore() || desc.hasUnmodeledSideEffects() ||
                        step.isAtomicExchange() || step.isRepeatedQwordStore()) {
                        reject("unknown write to saved import", step.rva);
                    }
                }

                require({step.rva, Need::Bytes, demand.reg}, &demand);
            }

            void predecessor(const Demand &demand, const Step &step) {
                if (edges == maxEdges) {
                    reject("saved import predecessor budget exhausted", step.rva);
                }

                ++edges;
                if (demand.need == Need::Bytes) {
                    traceBytes(demand, step);
                    return;
                }

                const MCRegister reg(demand.reg);
                if (step.opcode == "MOV64rm" && step.inst.getOperand(0).getReg() == reg) {
                    load(demand, step);
                    return;
                }

                const auto &desc = info.get(step.inst.getOpcode());
                const auto view = operands.reg(step, MCOperand::createReg(reg), 64);
                if (desc.isCall() || desc.hasUnmodeledSideEffects() ||
                    clobbersRegister(step, reg, view, info, regs)) {
                    reject("clobbered import register", step.rva);
                }

                // Keep this allocation live through CALL. Admit the same
                // independent register setup as the guarded-pointer path.
                if (demand.need == Need::Target && step.flow == Flow::Fallthrough &&
                    !isNoop(step) && !argumentSetup(step, view.index, operands)) {
                    reject("unsupported instruction after saved import reload", step.rva);
                }

                require({step.rva, demand.need, demand.reg}, &demand);
            }

            SavedImport prove() {
                require({call.rva, Need::Target, call.inst.getOperand(0).getReg().id()}, nullptr);
                while (!pending.empty()) {
                    const auto demand = pending.pop_back_val();
                    const auto visit = [&](const Step &step) {
                        predecessor(demand, step);
                        return true;
                    };

                    if (demand.before == cfg.steps().begin()->first ||
                        !cfg.predecessors(demand.before, visit)) {
                        reject("no reaching saved import", demand.before);
                    }
                }

                // A backedge can carry a value but cannot manufacture one. Every
                // demand must depend on an actual load, including cycles at joins.
                while (!grounded.empty()) {
                    auto &node = states.at(grounded.pop_back_val());
                    if (!node.grounded) {
                        node.grounded = true;
                        grounded.append(node.users);
                    }
                }

                if (!slot || !offset ||
                    !llvm::all_of(states, [](const auto &row) { return row.second.grounded; })) {
                    reject("ungrounded saved import", call.rva);
                }

                return {*slot, *offset};
            }
        };
    } // namespace

    SavedImport proveSavedImport(const RecordedCFG &cfg, const Step &call, FrameStores &frames,
                                 ReturningService service, const MCInstrInfo &info,
                                 const MCRegisterInfo &regs) {
        return SavedWalk{cfg, call, frames, service, info, regs}.prove();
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
