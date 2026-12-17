#include "lift/guarded_call.h"
#include "lift/service_location.h"

#include "llvm/ADT/DenseSet.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"

#include <algorithm>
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

    std::optional<uint32_t>
    reachingRegisterSlot(const std::map<uint32_t, Step> &decoded,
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
        std::optional<uint32_t> slot;
        const auto visitPredecessor = [&](const Step &s) {
            if (s.opcode == "MOV64rm" && s.inst.getOperand(0).getReg() == reg) {
                return mergeRegisterLoad(s, operands, slot);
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
                return {};
            }
        }

        return slot;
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
