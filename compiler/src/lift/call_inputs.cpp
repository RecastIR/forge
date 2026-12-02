#include "lift/call_inputs.h"
#include "lift/recovery.h"

namespace forge::x86 {
    namespace {
        void transfer(const Step &s, const InstructionOperands &operands,
                      RegisterConstants &values) {
            if (isNoop(s)) {
                return;
            }

            const auto op = integerInstruction(s.opcode);
            if (!op) {
                if (const auto dest = operands.resultRegister(s)) {
                    values.at(dest->index).reset();
                } else {
                    values = {};
                }

                return;
            }

            if (!writesRegister(*op)) {
                return;
            }

            const auto dest = operands.destination(s, *op);
            const auto &rhs = s.inst.getOperand(s.inst.getNumOperands() - 1);
            std::optional<IntegerConstant> value;
            if (dest.width >= 32 && dest.index != rspIndex) {
                if (op->op == Op::Mov && op->form == Form::Immediate) {
                    value = IntegerConstant{static_cast<uint64_t>(rhs.getImm()), {}};
                } else if (op->op == Op::Mov && op->form == Form::Pair) {
                    value = values.at(operands.reg(s, rhs, op->width).index);
                } else if (op->op == Op::Xor && operandsCancel(s, *op)) {
                    value = IntegerConstant{0, {}};
                }
            }

            if (value) {
                value->value &= dest.mask();
                value->definitions.push_back(s.rva);
            }

            values.at(dest.index) = std::move(value);
        }
    } // namespace

    RegisterConstants callConstants(llvm::ArrayRef<const Step *> window,
                                    const InstructionOperands &operands,
                                    BranchEvaluator &branches) try {
        RegisterConstants values{};
        if (window.empty() || !branches.stable(window.front()->rva, window.back()->next)) {
            return values;
        }

        for (const auto *step : window) {
            transfer(*step, operands, values);
        }

        return values;
    } catch (const InspectionError &) {
        return {};
    }

    void CallInputAnalysis::admit(uint32_t callee, uint32_t caller, uint32_t instruction) {
        callers[callee].emplace(instruction, caller);
    }

    void CallInputAnalysis::independent(uint32_t callee, CallLocation source) {
        callbacks.try_emplace(callee, source);
    }

    void CallInputAnalysis::update(uint32_t site, RegisterConstants values) {
        constants.insert_or_assign(site, std::move(values));
    }

    std::string CallInputAnalysis::checkAncestry(uint32_t function,
                                                 std::optional<CallLocation> &cause) const {
        std::set<uint32_t> visited;
        std::vector<uint32_t> pending{function};
        size_t edges = 0;
        while (!pending.empty()) {
            const auto current = pending.back();
            pending.pop_back();
            const auto it = callers.find(current);
            if (!visited.insert(current).second || it == callers.end()) {
                continue;
            }

            for (const auto &[site, caller] : it->second) {
                if (caller == function) {
                    cause = CallLocation{caller, site};
                    return "recursive call group";
                }

                if (++edges > maxEvidenceEdges) {
                    cause = CallLocation{caller, site};
                    return "incoming call evidence budget exhausted";
                }

                pending.push_back(caller);
            }
        }

        return {};
    }

    std::string CallInputAnalysis::collect(uint32_t function, RegisterView reg,
                                           std::optional<uint64_t> &value, CallInputProof &proof,
                                           std::optional<CallLocation> &cause) const {
        if (function == root) {
            return "selected entry has unknown inputs";
        }

        if (auto it = callbacks.find(function); it != callbacks.end()) {
            cause = it->second;
            return "independently admitted callback has unknown inputs";
        }

        auto incoming = callers.find(function);
        if (incoming == callers.end()) {
            return "no admitted guest caller";
        }

        if (auto why = checkAncestry(function, cause); !why.empty()) {
            return why;
        }

        for (const auto &[site, caller] : incoming->second) {
            const auto it = constants.find(site);
            if (it == constants.end() || !it->second.at(reg.index)) {
                cause = CallLocation{caller, site};
                return "unknown incoming register value";
            }

            const auto &fact = *it->second.at(reg.index);
            const auto bits = fact.value & reg.mask();
            if (value && bits != *value) {
                cause = CallLocation{caller, site};
                return "conflicting incoming register value";
            }

            value = bits;
            proof.origins.push_back({caller, site, fact.definitions});
        }

        return {};
    }

    std::optional<BranchProof> CallInputAnalysis::evaluate(uint32_t function, const Step &branch,
                                                           const Step &compare, RegisterView reg) {
        std::optional<uint64_t> lhs;
        CallInputProof input{reg.index, {}};
        std::optional<CallLocation> cause;
        if (!collect(function, reg, lhs, input, cause).empty()) {
            return {};
        }

        const auto rhs = static_cast<uint64_t>(
                             compare.inst.getOperand(compare.inst.getNumOperands() - 1).getImm()) &
                         reg.mask();
        const auto condition = branch.inst.getOperand(1).getImm();
        auto predicate = BranchPredicate::SignedLE;
        if (condition == 4) {
            predicate = BranchPredicate::Equal;
        } else if (condition == 5) {
            predicate = BranchPredicate::NotEqual;
        }

        auto proof = BranchProof::comparison(compare.rva, reg.width, *lhs, rhs, predicate);
        proof.input = std::move(input);
        const auto target = static_cast<uint32_t>(branch.relativeTarget());
        decisions.emplace(branch.rva,
                          Decision{function, branch.rva, proof.taken ? target : branch.next,
                                   proof.taken ? branch.next : target, proof});
        return proof;
    }

    void CallInputAnalysis::revoke(const Decision &d, std::string reason,
                                   std::optional<CallLocation> cause) {
        revoked.try_emplace(d.branch,
                            RevokedBranch{d.function, d.branch, d.proof.compare, d.selected,
                                          d.restored, d.proof.width, d.proof.lhs, *d.proof.input,
                                          std::move(reason), cause});
        invalidated = true;
    }

    void CallInputAnalysis::exhausted() {
        for (const auto &[site, decision] : decisions) {
            revoke(decision, "recovery replay budget exhausted", {});
        }
    }

    void CallInputAnalysis::localBypass(uint32_t site) {
        revoke(decisions.at(site), "new predecessor bypasses the entry register or comparison", {});
    }

    bool CallInputAnalysis::validate(std::map<uint32_t, RecoveredFunction> &functions) {
        for (auto &[site, d] : decisions) {
            std::optional<uint64_t> value = d.proof.lhs;
            CallInputProof input{d.proof.input->reg, {}};
            std::optional<CallLocation> cause;
            auto reason = collect(d.function, {input.reg, d.proof.width}, value, input, cause);
            if (!reason.empty()) {
                revoke(d, std::move(reason), cause);
                continue;
            }

            // A later agreeing caller strengthens the provenance of the same single body.
            auto found = functions.find(d.function);
            if (found == functions.end() || found->second.graph.empty()) {
                continue;
            }

            auto &graph = found->second.graph;
            auto block = std::prev(graph.upper_bound(site));
            auto &last = block->second.steps.back();
            if (last.rva == site && last.branchProof) {
                last.branchProof->input = std::move(input);
            }
        }

        return !invalidated;
    }
} // namespace forge::x86
