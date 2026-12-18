#include "lift/frame_store.h"

#include "forge/process.h"

#include "llvm/ADT/STLExtras.h"
#include "llvm/MC/MCInstrInfo.h"

#include <algorithm>
#include <bit>
#include <utility>

namespace forge::x86 {
    namespace {
        constexpr int64_t word = 8;
        constexpr int64_t stackDepth = FORGE_RT_ENTRY_RSP - FORGE_RT_STACK_BASE;
        constexpr int64_t homeEnd = FORGE_RT_STACK_SIZE - stackDepth;
        constexpr int64_t shadowSpace = homeEnd - word;
        static_assert(shadowSpace == 32 && FORGE_RT_STACK_BASE >= FORGE_RT_STACK_SIZE);

        bool simpleAddress(const AddressOperand &address, RegisterView base) {
            return address.base && address.base->index == base.index && !address.index &&
                   address.scale == 1 && !address.gsRelative &&
                   std::in_range<int32_t>(std::bit_cast<int64_t>(address.displacement));
        }

        bool inFrame(int64_t offset) { return -stackDepth <= offset && offset <= 0; }
    } // namespace

    std::optional<uint32_t> FrameStores::directCallee(uint32_t function, const Step &step) const {
        const auto target = step.directCallTarget();
        if (!target || !std::in_range<uint32_t>(*target)) {
            return {};
        }

        // Only admitted direct edges to recorded bodies. A speculative local target,
        // an inferred leaf or a deferred error does not establish a checked return.
        const auto callee = static_cast<uint32_t>(*target);
        const auto *origins = inputs.origins(callee);
        if (!origins || !origins->contains(step.rva) || origins->at(step.rva) != function) {
            return {};
        }

        return callee;
    }

    // Discovery can resume a failed caller just to order diagnostics. Find an
    // independent decoded route to RET. A nested CALL waits for its own witness,
    // so a cycle cannot witness itself. Other arms can still fail independently.
    struct FrameStores::ReturnSearch {
        FrameStores &proof;
        std::map<uint32_t, std::vector<CallLocation>> waiting = {};
        std::set<std::pair<uint32_t, uint32_t>> seen = {};
        std::vector<CallLocation> work = {};

        bool follow(CallLocation point) {
            if (++proof.edges > maxEdges) {
                return false;
            }

            if (!seen.emplace(point.caller, point.instruction).second) {
                return true;
            }

            if (++proof.positions > maxPositions) {
                return false;
            }

            work.push_back(point);
            return true;
        }

        // False stops the entire search on exhaustion. An unsupported arm
        // contributes no successor, leaving other paths available.
        bool advance(uint32_t function, const Step &step) {
            if (step.flow == Flow::Return) {
                proof.returns.insert(function);
                return llvm::all_of(waiting[function],
                                    [&](CallLocation caller) { return follow(caller); });
            }

            if (step.flow == Flow::Conditional || step.flow == Flow::Jump) {
                if (step.flow == Flow::Conditional && step.admitsFallthrough() &&
                    !follow({function, step.next})) {
                    return false;
                }

                const auto target = step.relativeTarget();
                return !step.admitsTaken() || (std::in_range<uint32_t>(target) &&
                                               follow({function, static_cast<uint32_t>(target)}));
            }

            // Tail, indirect and terminal paths cannot supply this witness.
            if (step.flow != Flow::Fallthrough) {
                return true;
            }

            const CallLocation next{function, step.next};
            const auto &desc = proof.instructions.get(step.inst.getOpcode());
            if (!desc.isCall()) {
                return desc.isBarrier() || desc.isTrap() || desc.hasUnmodeledSideEffects() ||
                       follow(next);
            }

            // A saved call must not supply its own frame witness, even via
            // recursion through another recorded function.
            if (proof.use == Use::SavedImport && step.isRegisterCall()) {
                return true;
            }

            if (proof.inputs.hasImportReturn(step.rva)) {
                return follow(next);
            }

            const auto callee = proof.directCallee(function, step);
            if (!callee) {
                return true;
            }

            if (proof.returns.contains(*callee)) {
                return follow(next);
            }

            waiting[*callee].push_back(next);
            return follow({*callee, *callee});
        }
    };

    bool FrameStores::reachesReturn(uint32_t target) {
        if (returns.contains(target)) {
            return true;
        }

        ReturnSearch search{*this};
        if (!search.follow({target, target})) {
            return false;
        }

        while (!search.work.empty() && !returns.contains(target)) {
            const auto [function, pc] = search.work.back();
            search.work.pop_back();
            const auto *cfg = graph({function, pc});
            if (!cfg || returns.contains(function)) {
                continue;
            }

            const auto step = cfg->steps().find(pc);
            if (step != cfg->steps().end() && !search.advance(function, step->second)) {
                return false;
            }
        }

        return returns.contains(target);
    }

    std::optional<FrameStores::Frame> FrameStores::entryFrame(uint32_t function) {
        const auto *origins = inputs.origins(function);
        if (!origins) {
            return {};
        }

        // The outer activation has a fixed RSP. Every ordinary CALL checks the
        // entire return slot and leaves 32 bytes above it. A tail transfer can
        // inherit a pivoted RSP and does not establish either fact.
        for (const auto &[site, caller] : *origins) {
            if (++edges > maxEdges) {
                return {};
            }

            const auto *cfg = graph({caller, site});
            if (!cfg || cfg->steps().at(site).directCallTarget() != function) {
                return {};
            }
        }

        return Frame{0, origins->empty() ? -stackDepth : 0, {}};
    }

    bool FrameStores::resume(uint32_t function, const Step &step, Frame &frame) {
        if (step.flow != Flow::Fallthrough || !graph({function, step.rva}) ||
            frame.rsp > -shadowSpace || (frame.rsp + word) % 16 != 0 ||
            !inFrame(frame.rsp - word)) {
            return false;
        }

        if (use == Use::SavedImport && step.isRegisterCall()) {
            // Include every possible loop resumption in the RSP join. On a
            // successful service return RSP is restored, but never borrow
            // storage credit from this or any other register CALL.
            return inputs.hasImportReturn(step.rva);
        }

        if (!inputs.hasImportReturn(step.rva)) {
            const auto callee = directCallee(function, step);
            if (!callee || !reachesReturn(*callee)) {
                return false;
            }
        }

        // reserveReturn checked the slot. popReturn and the nonvolatile checks
        // precede resumption. No conclusion about the callee's writes follows.
        frame.floor = std::min(frame.floor, frame.rsp - word);
        return true;
    }

    bool FrameStores::transfer(uint32_t function, const Step &step, Frame &frame) {
        if (step.flow == Flow::Jump || step.flow == Flow::Conditional ||
            step.flow == Flow::Indirect || isNoop(step)) {
            return true;
        }

        if (instructions.get(step.inst.getOpcode()).isCall()) {
            return resume(function, step, frame);
        }

        const auto stack = stackInstruction(step.opcode);
        if (!stack) {
            return registerWrite(step, frame);
        }

        if (*stack == StackOp::Leave) {
            return false;
        }

        if (*stack == StackOp::Pop) {
            const auto dest = operands.reg(step, step.inst.getOperand(0), 64);
            if (dest.index == framePointer.index) {
                frame.rbp.reset();
            }

            frame.floor = std::min(frame.floor, frame.rsp);
            frame.rsp += word;
            return dest.index != rspIndex && inFrame(frame.rsp);
        }

        frame.rsp -= word;
        frame.floor = std::min(frame.floor, frame.rsp);
        return inFrame(frame.rsp);
    }

    bool FrameStores::registerWrite(const Step &step, Frame &frame) const {
        const auto op = integerInstruction(step.opcode);
        if (op && !writesRegister(*op)) {
            return true;
        }

        const auto dest =
            op ? std::optional(operands.destination(step, *op)) : operands.resultRegister(step);
        if (!dest) {
            return false;
        }

        if (dest->index == rspIndex) {
            if (!op || op->width != 64 || op->form != Form::Immediate ||
                (op->op != Op::Add && op->op != Op::Sub)) {
                return false;
            }

            const auto &last = step.inst.getOperand(step.inst.getNumOperands() - 1);
            if (!last.isImm() || !std::in_range<int32_t>(last.getImm())) {
                return false;
            }

            frame.rsp += op->op == Op::Add ? last.getImm() : -last.getImm();
            return inFrame(frame.rsp);
        }

        if (dest->index != framePointer.index) {
            return true;
        }

        // destination() and resultRegister() use the same index for every alias.
        // Only a full-width LEA can establish a new definition after a clobber.
        frame.rbp.reset();
        if (step.opcode != "LEA64r") {
            return true;
        }

        const auto source = operands.decodeAddress(step, 1, false);
        if (simpleAddress(source, stackPointer)) {
            const auto offset = frame.rsp + std::bit_cast<int64_t>(source.displacement);
            if (inFrame(offset)) {
                frame.rbp = Base{step.rva, offset};
            }
        }

        return true;
    }

    struct FrameStores::Slice {
        FrameStores &proof;
        uint32_t function;
        const RecordedCFG &cfg;
        std::map<uint32_t, Frame> &settled;

        std::map<uint32_t, llvm::SmallVector<uint32_t, 2>> successors = {};
        std::map<uint32_t, Frame> facts = {};
        std::vector<uint32_t> pending = {}, work = {};

        // An earlier solved point already includes all its predecessors on this
        // same graph, including backedges. Stop there and reuse its settled input.
        bool predecessor(const Step &before, uint32_t pc) {
            if (++proof.edges > maxEdges) {
                return false;
            }

            auto [source, added] = successors.try_emplace(before.rva);
            source->second.push_back(pc);
            if (!added) {
                return true;
            }

            const auto known = settled.find(before.rva);
            if (known == settled.end()) {
                pending.push_back(before.rva);
            } else {
                facts.insert(*known);
                work.push_back(before.rva);
            }

            return true;
        }

        bool collect(uint32_t site) {
            pending.push_back(site);
            successors.try_emplace(site);

            while (!pending.empty()) {
                const auto pc = pending.back();
                pending.pop_back();
                if (++proof.positions > maxPositions) {
                    return false;
                }

                const auto include = [&](const Step &before) { return predecessor(before, pc); };
                if (!cfg.predecessors(pc, include)) {
                    return false;
                }
            }

            if (successors.contains(function) && !facts.contains(function)) {
                const auto initial = proof.entryFrame(function);
                if (!initial) {
                    return false;
                }

                facts.emplace(function, *initial);
                work.push_back(function);
            }

            return true;
        }

        // RSP must agree exactly. Weaker storage bounds and a lost RBP
        // propagate again, even around a backedge to the function entry.
        bool merge(uint32_t to, const Frame &out) {
            if (++proof.edges > maxEdges) {
                return false;
            }

            auto [at, added] = facts.try_emplace(to, out);
            auto &in = at->second;
            if (in.rsp != out.rsp) {
                return false;
            }

            const bool lost = in.rbp && in.rbp != out.rbp;
            if (lost) {
                in.rbp.reset();
            }

            if (added || lost || in.floor < out.floor) {
                in.floor = std::max(in.floor, out.floor);
                work.push_back(to);
            }

            return true;
        }

        bool propagate() {
            while (!work.empty()) {
                const auto pc = work.back();
                work.pop_back();
                const auto &next = successors.at(pc);
                if (next.empty()) {
                    continue;
                }

                auto out = facts.at(pc);
                if (!proof.transfer(function, cfg.steps().at(pc), out)) {
                    return false;
                }

                if (!llvm::all_of(next, [&](uint32_t to) { return merge(to, out); })) {
                    return false;
                }
            }

            if (facts.size() != successors.size()) {
                return false;
            }

            settled.merge(facts);
            return true;
        }
    };

    bool FrameStores::solve(uint32_t function, const Step &store) {
        const auto *cfg = graph({function, store.rva});
        if (!cfg) {
            return false;
        }

        auto &settled = frames[function];
        if (settled.contains(store.rva)) {
            return true;
        }

        Slice slice{*this, function, *cfg, settled};
        return slice.collect(store.rva) && slice.propagate();
    }

    int64_t FrameStores::savedOffset(uint32_t function, const Step &call, const Step &store,
                                     int64_t displacement) {
        if (!solve(function, store)) {
            const auto reason = positions > maxPositions ? "frame position budget exhausted"
                                : edges > maxEdges       ? "frame edge budget exhausted"
                                                         : "unproved stack frame";
            call.reject(FailureCode::UnsupportedControlFlow,
                        llvm::Twine("unsupported register call: ") + reason + " at " +
                            hex(store.rva));
        }

        const auto &frame = frames.at(function).at(store.rva);
        // The requested displacement is a signed disp32. Both endpoints fit.
        const auto start = frame.rsp + displacement;
        if (displacement < 0 || start < frame.floor || start + word > 0) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "unsupported register call: save outside active frame at " +
                            hex(store.rva));
        }

        return start;
    }

    std::optional<llvm::StringRef> FrameStores::check(uint32_t function, const Step &store,
                                                      unsigned bytes) {
        const auto address = operands.decodeAddress(store, 0, true);
        const bool throughFrame = simpleAddress(address, framePointer);
        if (!throughFrame && !simpleAddress(address, stackPointer)) {
            return "unknown store destination";
        }

        if (!solve(function, store)) {
            if (positions > maxPositions) {
                return "frame analysis position budget exhausted";
            }

            if (edges > maxEdges) {
                return "frame analysis edge budget exhausted";
            }

            return "unproved stack frame";
        }

        const auto &frame = frames.at(function).at(store.rva);
        if (throughFrame && !frame.rbp) {
            return "unproved frame pointer";
        }

        // The base offset is bounded by the stack size. The signed disp32 and
        // scalar width fit without wrapping. Exclude the active return slot.
        const auto base = throughFrame ? frame.rbp->offset : frame.rsp;
        const auto start = base + std::bit_cast<int64_t>(address.displacement);
        const auto end = start + bytes;
        if ((frame.floor <= start && end <= 0) || (word <= start && end <= homeEnd)) {
            return {};
        }

        return "store outside proven stack interval";
    }
} // namespace forge::x86
