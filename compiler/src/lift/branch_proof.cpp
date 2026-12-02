#include "lift/branch_proof.h"

#include "lift/guarded_call.h"

#include "llvm/ADT/APInt.h"

#include <bit>
#include <limits>
#include <utility>

namespace forge::x86 {
    namespace {
        // A symbolic address is guest_base + bits. Only full-width subtraction of two
        // such values cancels the unknown base. A 32-bit projection must lose the fact.
        struct Value {
            uint64_t bits;
            uint32_t definitions;
            bool imageAddress;
        };

        using Fact = std::optional<Value>;

        Fact project(Fact fact, unsigned width) {
            if (fact && width == 32) {
                if (fact->imageAddress) {
                    return {};
                }

                fact->bits = static_cast<uint32_t>(fact->bits);
            }

            return fact;
        }

        struct Evaluation {
            const ParsedImage &image;
            const ImageInitialization &init;
            const InstructionOperands &operands;
            std::array<Fact, registerCount> registers{};
            std::optional<BranchProof> proof;
            llvm::SmallVector<BranchDefinition, BranchEvaluator::maxInstructions> sources;

            Fact operand(const Step &step, const llvm::MCOperand &op, unsigned width) const {
                if (op.isImm()) {
                    return project(Value{static_cast<uint64_t>(op.getImm()), 0, false}, width);
                }

                return project(registers.at(operands.reg(step, op, width).index), width);
            }

            Fact address(const Step &step, bool load) {
                const auto slot = operands.ripRva(step, 1);
                if (!slot || !std::in_range<uint32_t>(*slot)) {
                    return {};
                }

                operands.decodeAddress(step, 1, load);
                auto rva = static_cast<uint32_t>(*slot);
                if (load) {
                    const auto *section = image.sectionAtRva(rva);
                    if (!section || section->shared) {
                        return {};
                    }

                    try {
                        rva = readImmutableImagePointer(step, image, init, rva, true);
                    } catch (const InspectionError &) {
                        return {};
                    }

                    sources.back().pointerSlot = static_cast<uint32_t>(*slot);
                }

                sources.back().imageRva = rva;
                return Value{rva, 0, true};
            }

            void compare(const Step &step, unsigned width, Fact lhs, Fact rhs) {
                proof.reset();
                if (!lhs || !rhs || lhs->imageAddress || rhs->imageAddress) {
                    return;
                }

                proof = BranchProof::comparison(step.rva, width, lhs->bits, rhs->bits,
                                                BranchPredicate::SignedLE);
                auto mask = lhs->definitions | rhs->definitions;
                while (mask) {
                    proof->definitions.push_back(
                        sources[static_cast<unsigned>(std::countr_zero(mask))]);
                    mask &= mask - 1;
                }
            }

            void write(RegisterView dest, Fact value) {
                if (value) {
                    value->definitions |= uint32_t{1} << (sources.size() - 1);
                }

                registers.at(dest.index) = value;
            }

            void integer(const Step &step, const IntegerInstruction &op) {
                const auto dest = operands.destination(step, op);
                Fact rhs;
                if (op.width >= 32) {
                    if (op.form != Form::Load) {
                        rhs = operand(step, step.inst.getOperand(step.inst.getNumOperands() - 1),
                                      op.width);
                    } else if (op.op == Op::Mov && op.width == 64) {
                        rhs = address(step, true);
                    }
                }

                if (op.op == Op::Mov) {
                    write(dest, rhs);
                    return;
                }

                const auto lhs = project(registers.at(dest.index), op.width);
                if (op.op == Op::Cmp) {
                    compare(step, op.width, lhs, rhs);
                    return;
                }

                // SUB replaces the flags. Only CMP provides branch flags in this slice.
                proof.reset();
                if (lhs && rhs && lhs->imageAddress == rhs->imageAddress) {
                    write(dest, project(Value{lhs->bits - rhs->bits,
                                              lhs->definitions | rhs->definitions, false},
                                        op.width));
                } else {
                    write(dest, {});
                }
            }

            void apply(const Step &step) {
                static_assert(BranchEvaluator::maxInstructions <=
                              std::numeric_limits<uint32_t>::digits);
                sources.push_back({step.rva, {}, {}});
                if (step.opcode == "LEA64r") {
                    write(operands.reg(step, step.inst.getOperand(0), 64), address(step, false));
                    return;
                }

                const auto op = integerInstruction(step.opcode);
                if (isNoop(step) || (op && op->op == Op::Mov && op->form == Form::Store)) {
                    // These instructions preserve registers, flags and immutable PE backing.
                    return;
                }

                if (op && (op->op == Op::Mov || op->op == Op::Sub || op->op == Op::Cmp) &&
                    (op->form == Form::Immediate || op->form == Form::Accumulator ||
                     op->form == Form::Pair || op->form == Form::Load)) {
                    integer(step, *op);
                    return;
                }

                registers = {};
                proof.reset();
            }
        };
    } // namespace

    BranchProof BranchProof::comparison(uint32_t compare, unsigned width, uint64_t lhs,
                                        uint64_t rhs, BranchPredicate predicate) {
        const llvm::APInt left(width, lhs), right(width, rhs);
        bool taken = left == right;
        if (predicate == BranchPredicate::NotEqual) {
            taken = !taken;
        } else if (predicate == BranchPredicate::SignedLE) {
            // Signed <= matches ZF || SF != OF, including subtraction overflow.
            taken = left.sle(right);
        }

        return {compare, width, left.getZExtValue(), right.getZExtValue(),
                taken,   {},    predicate,           {}};
    }

    bool BranchEvaluator::stable(uint32_t begin, uint32_t end) {
        if (unavailable) {
            return false;
        }

        const auto *section = image.sectionAtRva(begin);
        if (!section || !section->immutable()) {
            return false;
        }

        if (image.advertisesDynamicRelocations()) {
            unavailable = true;
            return false;
        }

        if (!initialization) {
            try {
                initialization = image.imageInitialization();
            } catch (const InspectionError &) {
                unavailable = true;
                return false;
            }
        }

        return initialization->exclusionsIn({begin, end}).empty();
    }

    std::optional<BranchProof> BranchEvaluator::evaluate(llvm::ArrayRef<const Step *> window,
                                                         const Step &branch,
                                                         const InstructionOperands &operands) try {
        if (window.empty() || window.size() > maxInstructions || unavailable) {
            return {};
        }

        if (!stable(window.front()->rva, branch.next)) {
            return {};
        }

        Evaluation evaluation{image, *initialization, operands, {}, {}, {}};
        for (const Step *step : window) {
            evaluation.apply(*step);
        }

        return evaluation.proof;
    } catch (const InspectionError &) {
        // Speculative operand validation cannot replace normal reachable-code diagnostics.
        return {};
    }
} // namespace forge::x86
