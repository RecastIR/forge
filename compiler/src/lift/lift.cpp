#include "lift/lift.h"

#include "analysis/analysis.h"
#include "compilation_profile.h"
#include "lift/executable.h"
#include "lift/execution_context.h"
#include "lift/group_analysis.h"
#include "lift/operands.h"
#include "lift/recovery.h"
#include "lift/service_location.h"
#include "target/native_abi.h"

#include "llvm/IR/CFG.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/Support/SaveAndRestore.h"

#include <set>

namespace forge {
    namespace {
        using namespace llvm;
        using x86::framePointer;
        using x86::nonvolatile;
        using x86::RegisterView;
        using x86::StackOp;
        using x86::stackPointer;
        using x86::Step;
        using x86::StoredValue;

        // The signatureless ABI accepts a four-byte-aligned register array.
        constexpr auto registerStateAlignment = Align::Constant<4>();

        struct BlockState {
            BasicBlock *irBlock = nullptr;
            BasicBlock *exitBlock = nullptr;
            std::array<PHINode *, x86::FlagCount> phis{};
            x86::Flags outgoing{};
        };

        using BlockStates = std::map<uint32_t, BlockState>;
        using GuestBodies = std::map<uint32_t, Function *>;

        struct TerminationDispatch {
            Function *lookup = nullptr;
            Function *invoke = nullptr;
        };

        TerminationDispatch emitTerminationDispatch(llvm::Module &module,
                                                    const x86::RecoveredFunctionGroup &group,
                                                    const GuestBodies &thunks,
                                                    const x86::ContextLayout &layout,
                                                    uint64_t base) {
            IRBuilder<> ir(module.getContext());
            auto *lookupType =
                FunctionType::get(ir.getPtrTy(), {ir.getInt64Ty(), ir.getInt64Ty()}, false);
            auto *lookup = Function::Create(lookupType, Function::InternalLinkage,
                                            "forge_termination_lookup", module);
            auto *entry = BasicBlock::Create(module.getContext(), "entry", lookup);
            auto *absent = BasicBlock::Create(module.getContext(), "unknown.site", lookup);
            ir.SetInsertPoint(entry);
            auto *sites = ir.CreateSwitch(lookup->getArg(0), absent);
            auto *null = ConstantPointerNull::get(ir.getPtrTy());
            ir.SetInsertPoint(absent);
            ir.CreateRet(null);

            for (const auto &[rva, function] : group.functions()) {
                for (const auto &[instruction, call] : function.calls) {
                    const auto *service = call.external();
                    if (!service || !service->registration) {
                        continue;
                    }

                    for (const auto &[origin, target] : service->registration->targets) {
                        if (!target) {
                            continue;
                        }

                        auto *block =
                            BasicBlock::Create(module.getContext(), "registration", lookup);
                        sites->addCase(ir.getInt64((uint64_t{origin} << 32) | instruction), block);
                        ir.SetInsertPoint(block);
                        auto *match =
                            ir.CreateICmpEQ(lookup->getArg(1), ir.getInt64(base + target));
                        ir.CreateRet(ir.CreateSelect(match, thunks.at(target), null));
                    }
                }
            }

            auto *type = FunctionType::get(
                ir.getVoidTy(), {ir.getPtrTy(), ir.getInt64Ty(), ir.getInt64Ty()}, false);
            auto *invoke = Function::Create(type, Function::InternalLinkage,
                                            "forge_termination_dispatch", module);
            ir.SetInsertPoint(BasicBlock::Create(module.getContext(), "entry", invoke));
            auto *thunk = ir.CreateCall(lookup, {invoke->getArg(1), invoke->getArg(2)});
            const x86::ContextView view(ir, layout, invoke->getArg(0));
            x86::ExecutionChecks checks(ir);
            checks.bind(view.result);
            checks.requireSupported(ir.CreateIsNotNull(thunk),
                                    FORGE_RT_UNSUPPORTED_TERMINATION_TARGET);
            // The lookup returns exclusively translated thunks from this module.
            ir.CreateCall(FunctionType::get(ir.getVoidTy(), ir.getPtrTy(), false), thunk,
                          invoke->getArg(0));
            ir.CreateRetVoid();
            return {lookup, invoke};
        }

        class Translator {
          public:
            Translator(uint32_t rva, const x86::RecoveredFunction &function,
                       const x86::GroupAnalysis &analysis, const GuestBodies &bodies,
                       const GuestBodies &initializers, const x86::InstructionOperands &operands,
                       const x86::ContextLayout &layout, TerminationDispatch termination)
                : impl(bodies.at(rva)), ir(impl->getContext()), semantics(ir), memory(ir),
                  function(function), analysis(analysis), bodies(bodies),
                  initializers(initializers), plan(analysis.functions.at(rva)), operands(operands),
                  flow(analysis.flows.at(rva)), layout(layout), termination(termination) {}

            void translate(Function *resolver, bool typedRoot);

          private:
            Function *impl;
            IRBuilder<> ir;
            x86::IntegerSemantics semantics;
            x86::GuestMemory memory;
            const x86::RecoveredFunction &function;
            const x86::GroupAnalysis &analysis;
            const GuestBodies &bodies;
            const GuestBodies &initializers;
            const x86::FunctionPlan &plan;
            const x86::InstructionOperands &operands;
            const x86::FunctionFlow &flow;
            const x86::ContextLayout &layout;
            TerminationDispatch termination;
            bool tracksOrigins = false;
            bool requiresFullReturn = false;
            x86::ContextView context;
            Value *entryRsp = nullptr;
            x86::Defined defined{};
            x86::FlagSet provedFlags;

            Value *slot(unsigned index) {
                return ir.CreateInBoundsGEP(ir.getInt64Ty(), context.registers, ir.getInt32(index));
            }

            Value *flagSlot(unsigned index) {
                return ir.CreateInBoundsGEP(ir.getInt1Ty(), context.flags, ir.getInt32(index));
            }

            void storeFlags();
            Value *callbackDispatcher(const Step &step, Function *dispatch, Value *serviceRsp);
            Function *initializerDispatcher(const Step &s, const x86::InitializerTable &table);
            void lowerService(const Step &s, const x86::ExternalCallTarget &external,
                              Value *calleeRsp);
            Value *dispatchTarget(const Step &step, const x86::ResolvedCallSite &call);
            void checkCoverage(Value *sample, const x86::ResolvedCallSite &call);
            void guardTableSlot(Value *address, RvaRange slots, bool cursorRead = false);
            void guardRegisterCall(const Step &step, const x86::ResolvedCallSite &call);
            void callBoundedBodies(const Step &step, Value *target,
                                   std::span<const uint32_t> targets, Value *calleeRsp);
            void lowerCall(const Step &s, const x86::ResolvedCallSite &call);
            void lowerTailJump(const Step &step, const x86::ResolvedCallSite &site);
            void emitTerminalReturn();
            void emitReturn(const Step &s);
            void emitDispatch(const x86::GuestBlock &block, const BlockStates &states);
            void lowerStack(const Step &s, StackOp op);
            void lowerRepeatedStore(const Step &s);
            void lowerAtomicExchange(const Step &s);
            Value *markSlot(unsigned index);
            Value *loadView(Value *ptr, RegisterView view);
            void storeView(Value *ptr, RegisterView view, Value *value, uint64_t upper);
            StoredValue loadRegister(RegisterView view);
            StoredValue readSaved(const Step &s, RegisterView view, bool allowIncoming);
            void writeSaved(RegisterView view, StoredValue value);
            Value *read(const Step &s, RegisterView view);
            Value *value(const Step &s, const MCOperand &operand, unsigned width);
            void write(RegisterView view, Value *v);
            Value *require(const Step &s, x86::Flag flag) const;
            Value *condition(const Step &s);
            void move(const Step &s, const x86::IntegerInstruction &instruction);
            void memoryArithmetic(const Step &s, const x86::IntegerInstruction &instruction);
            void integer(const Step &s, const x86::IntegerInstruction &instruction);
            void lower(const Step &s);
            Value *effectiveAddress(const Step &s, unsigned first, bool access);
            void emitBlock(const x86::GuestBlock &block, const BlockStates &states);
        };

        Value *Translator::markSlot(unsigned index) {
            return ir.CreateInBoundsGEP(ir.getInt64Ty(), context.marks, ir.getInt32(index));
        }

        Value *Translator::loadView(Value *ptr, RegisterView view) {
            auto *parent = ir.CreateAlignedLoad(ir.getInt64Ty(), ptr, registerStateAlignment);
            Value *bits = view.offset ? ir.CreateLShr(parent, view.offset) : parent;
            return ir.CreateTruncOrBitCast(bits, ir.getIntNTy(view.width));
        }

        StoredValue Translator::loadRegister(RegisterView view) {
            return {loadView(slot(view.index), view),
                    tracksOrigins ? loadView(markSlot(view.index), view) : nullptr};
        }

        StoredValue Translator::readSaved(const Step &s, RegisterView view, bool allowIncoming) {
            if (!(allowIncoming && nonvolatile(view.index)) &&
                (defined[view.index] & view.mask()) != view.mask()) {
                s.reject(FailureCode::UndefinedRegister,
                         "read of undefined incoming " + x86::registerName(view.index));
            }

            return loadRegister(view);
        }

        Value *Translator::read(const Step &s, RegisterView view) {
            auto saved = readSaved(s, view, false);

            if (saved.marks) {
                memory.checks.guard(ir.CreateICmpEQ(
                    saved.marks, ConstantInt::getAllOnesValue(saved.marks->getType())));
            }

            return saved.bits;
        }

        Value *Translator::value(const Step &s, const MCOperand &op, unsigned width) {
            if (op.isImm()) {
                return ConstantInt::getSigned(ir.getIntNTy(width), op.getImm());
            }

            return read(s, operands.reg(s, op, width));
        }

        void Translator::storeView(Value *ptr, RegisterView view, Value *v, uint64_t upper) {
            auto *result = ir.CreateZExtOrBitCast(v, ir.getInt64Ty());

            if (view.width < 32) {
                auto *parent = ir.CreateAlignedLoad(ir.getInt64Ty(), ptr, registerStateAlignment);
                result = ir.CreateOr(ir.CreateAnd(parent, ~view.mask()),
                                     ir.CreateShl(result, view.offset));
            } else if (view.width == 32 && upper) {
                result = ir.CreateOr(result, upper);
            }

            ir.CreateAlignedStore(result, ptr, registerStateAlignment);
        }

        void Translator::writeSaved(RegisterView view, StoredValue value) {
            storeView(slot(view.index), view, value.bits, 0);

            if (tracksOrigins) {
                auto *marks =
                    value.marks ? value.marks : ConstantInt::getAllOnesValue(value.bits->getType());
                // A doubleword write supplies four concrete zero bytes above its result.
                storeView(markSlot(view.index), view, marks, 0xffffffff00000000ULL);
            }

            defined[view.index] |= view.writeMask();
        }

        void Translator::write(RegisterView view, Value *v) { writeSaved(view, {v}); }

        Value *Translator::require(const Step &s, x86::Flag flag) const {
            if (!provedFlags[flag] || !semantics.flags[flag]) {
                s.reject(FailureCode::UndefinedFlag,
                         "unsupported use of undefined condition flags: " + x86::flagNames[flag]);
            }

            return semantics.flags[flag];
        }

        Value *Translator::condition(const Step &s) {
            auto code = s.inst.getOperand(s.inst.getNumOperands() - 1).getImm();

            if (code < 0 || code > 15) {
                s.reject(FailureCode::UnsupportedInstruction, "unsupported condition code");
            }

            return semantics.condition(static_cast<unsigned>(code),
                                       [&](x86::Flag f) { return require(s, f); });
        }

        Value *Translator::effectiveAddress(const Step &s, unsigned first, bool access) {
            const auto operand = operands.decodeAddress(s, first, access);
            Value *address = ir.getInt64(operand.displacement);
            if (operand.gsRelative) {
                if (!memory.checks.managed()) {
                    s.reject(FailureCode::UnsupportedInstruction,
                             "GS-relative NT_TIB access requires a managed guest process");
                }

                auto teb = impl->getParent()->getOrInsertFunction("forge_rt_primary_teb",
                                                                  ir.getInt64Ty(), ir.getPtrTy());
                auto *base = ir.CreateCall(teb, {impl->getArg(0)});
                memory.checks.propagate(ir.CreateIsNotNull(base));
                return ir.CreateAdd(base, address);
            }

            if (operand.base) {
                address = ir.CreateAdd(address, read(s, *operand.base));
            }

            if (operand.index) {
                auto *term = ir.CreateMul(read(s, *operand.index), ir.getInt64(operand.scale));
                address = ir.CreateAdd(address, term);
            }

            if (const auto guard = plan.tableInstructions.find(s.rva);
                access && guard != plan.tableInstructions.end()) {
                const auto &table = *guard->second->table();
                if (const auto *reverse = table.reverse(); !reverse || reverse->scanRead == s.rva) {
                    const bool cursorRead = table.cursor() != nullptr;
                    guardTableSlot(address, {table.first, table.extent().end}, cursorRead);
                }
            }
            return address;
        }

        void Translator::move(const Step &s, const x86::IntegerInstruction &instruction) {
            using x86::Form;
            auto [op, form, width, sourceWidth] = instruction;
            const auto &last = s.inst.getOperand(s.inst.getNumOperands() - 1);

            if (form == Form::Store) {
                auto *address = effectiveAddress(s, 0, true);
                auto source = last.isReg() ? readSaved(s, operands.reg(s, last, width), true)
                                           : StoredValue{value(s, last, width)};
                memory.store(address, source, plan.stackAccesses.contains(s.rva));
                return;
            }

            auto dest = operands.destination(s, instruction);

            if (op == x86::Op::Mov && tracksOrigins && (form == Form::Load || form == Form::Pair)) {
                // Copies can carry an opaque save. Address and arithmetic consumers
                // use read(), which requires concrete bytes.
                auto source = form == Form::Load
                                  ? memory.loadSaved(effectiveAddress(s, 1, true), width,
                                                     plan.stackAccesses.contains(s.rva))
                                  : readSaved(s, operands.reg(s, last, width), true);
                writeSaved(dest, source);
                return;
            }

            auto *source = form == Form::Load
                               ? memory.load(effectiveAddress(s, 1, true), sourceWidth,
                                             plan.stackAccesses.contains(s.rva))
                               : value(s, last, sourceWidth);
            write(dest, ir.CreateIntCast(source, ir.getIntNTy(width), op == x86::Op::Movsx));
        }

        void Translator::memoryArithmetic(const Step &s,
                                          const x86::IntegerInstruction &instruction) {
            auto *address = effectiveAddress(s, 0, true);
            const bool stackOnly = plan.stackAccesses.contains(s.rva);
            Value *rhs = nullptr;
            if (instruction.form != x86::Form::MemoryUnary) {
                rhs = value(s, s.inst.getOperand(s.inst.getNumOperands() - 1), instruction.width);
            }

            if (instruction.op == x86::Op::Cmp) {
                auto *lhs = memory.load(address, instruction.width, stackOnly);
                semantics.arithmetic(instruction.op, lhs, rhs);
                return;
            }

            memory.modify(address, instruction.width, stackOnly, [&](Value *lhs) {
                return semantics.arithmetic(instruction.op, lhs, rhs);
            });
        }

        void Translator::integer(const Step &s, const x86::IntegerInstruction &instruction) {
            using x86::Form;
            using x86::Op;
            operands.validateIntegerOperands(s, instruction);
            const auto op = instruction.op;
            const auto form = instruction.form;
            const auto width = instruction.width;

            if (op == Op::Mov || op == Op::Movsx || op == Op::Movzx) {
                move(s, instruction);
                return;
            }

            if (memoryDestination(form)) {
                memoryArithmetic(s, instruction);
                return;
            }

            const auto &i = s.inst;
            auto dest = operands.destination(s, instruction);
            const auto &last = i.getOperand(i.getNumOperands() - 1);

            if (form == Form::ShiftCL || form == Form::ShiftOne || form == Form::ShiftImmediate) {
                auto fixed = shiftCount(s, form);
                auto *count = fixed ? ir.getInt8(*fixed) : read(s, {1, 8});
                write(dest, semantics.shift(op, read(s, dest), count));

                return;
            }

            // Equal operands cancel even if the guest register has no incoming value.
            // SBB still subtracts CF, and CMP only updates flags.
            const bool cancel = operandsCancel(s, instruction);
            const auto source =
                form == Form::RegisterImmediate ? operands.reg(s, i.getOperand(1), width) : dest;
            Value *lhs = cancel ? ir.getIntN(width, 0) : read(s, source);
            Value *rhs = nullptr;

            if (form == Form::Load) {
                rhs = memory.load(effectiveAddress(s, memoryOperand(s, instruction), true), width,
                                  plan.stackAccesses.contains(s.rva));
            } else if (form != Form::Reg) {
                rhs = cancel ? lhs : value(s, last, width);
            }

            if (op == Op::Adc || op == Op::Sbb) {
                require(s, x86::CF);
            }

            auto *result = semantics.arithmetic(op, lhs, rhs);
            if (op != Op::Cmp && op != Op::Test) {
                write(dest, result);
            }
        }

        void Translator::lowerStack(const Step &s, StackOp op) {
            if (op == StackOp::PushRegister || op == StackOp::PushImmediate) {
                const auto &operand = s.inst.getOperand(0);
                auto source = op == StackOp::PushRegister
                                  ? readSaved(s, operands.reg(s, operand, 64), true)
                                  : StoredValue{value(s, operand, 64)};
                auto *next = ir.CreateSub(read(s, stackPointer), ir.getInt64(8));
                write(stackPointer, next);
                memory.store(next, source, true);
                return;
            }

            if (op == StackOp::Leave) {
                write(stackPointer, read(s, framePointer));
            }

            auto *address = read(s, stackPointer);
            auto saved = memory.loadSaved(address, 64, true);
            write(stackPointer, ir.CreateAdd(address, ir.getInt64(8)));
            auto destination =
                op == StackOp::Leave ? framePointer : operands.reg(s, s.inst.getOperand(0), 64);
            writeSaved(destination, saved);
        }

        void Translator::lowerRepeatedStore(const Step &s) {
            const auto destination = x86::stringDestination;
            const auto counter = x86::repeatCount;
            auto *count = read(s, counter);
            auto *begin = BasicBlock::Create(ir.getContext(), "stos.begin", impl);
            auto *done = BasicBlock::Create(ir.getContext(), "stos.done", impl);
            ir.CreateCondBr(ir.CreateIsNull(count), done, begin);
            ir.SetInsertPoint(begin);

            // A predecessor with zero count need not define either operand. On the
            // executing path RDI must be concrete, while RAX may carry an opaque save.
            assert(tracksOrigins);
            const auto stored = loadRegister({0, 64});

            if (defined[0] != UINT64_MAX) {
                auto *bytes =
                    ir.CreateBitCast(stored.marks, FixedVectorType::get(ir.getInt8Ty(), 8));
                memory.checks.guard(ir.CreateAndReduce(ir.CreateIsNotNull(bytes)));
            }

            const auto start = loadRegister(destination);
            memory.checks.guard(ir.CreateICmpEQ(start.marks, ir.getInt64(UINT64_MAX)));
            auto *backward = ir.CreateLoad(ir.getInt1Ty(), context.directionFlag);
            auto *stride = ir.CreateSelect(backward, ir.getInt64(uint64_t{0} - 8), ir.getInt64(8));
            auto *loop = BasicBlock::Create(ir.getContext(), "stos.qword", impl);
            auto *first = ir.GetInsertBlock();
            ir.CreateBr(loop);
            ir.SetInsertPoint(loop);
            auto *address = ir.CreatePHI(ir.getInt64Ty(), 2);
            auto *remaining = ir.CreatePHI(ir.getInt64Ty(), 2);
            address->addIncoming(start.bits, first);
            remaining->addIncoming(count, first);

            // Commit progress after the whole qword passes its memory checks. A
            // subsequent fault leaves earlier stores and the restart registers intact.
            memory.store(address, stored, plan.stackAccesses.contains(s.rva));
            auto *next = ir.CreateAdd(address, stride);
            auto *left = ir.CreateSub(remaining, ir.getInt64(1));

            // RDI was concrete on this path. Preserve its marks and the static
            // definition mask, which also describes the zero-count path at done.
            storeView(slot(destination.index), destination, next, 0);
            write(counter, left);
            address->addIncoming(next, ir.GetInsertBlock());
            remaining->addIncoming(left, ir.GetInsertBlock());
            ir.CreateCondBr(ir.CreateIsNull(left), done, loop);
            ir.SetInsertPoint(done);
        }

        void Translator::lowerAtomicExchange(const Step &s) {
            const bool compare = s.isLockedCompareExchange();
            auto *address = effectiveAddress(s, compare ? 0 : 2, true);
            const auto source = operands.reg(s, s.inst.getOperand(compare ? 5 : 0), 64);
            auto *replacement = read(s, source);
            auto *expected = compare ? read(s, {0, 64}) : nullptr;
            auto *old = memory.atomicExchange(address, replacement, expected,
                                              plan.stackAccesses.contains(s.rva));

            if (compare) {
                semantics.arithmetic(x86::Op::Cmp, expected, old);
                provedFlags.set();
                write({0, 64}, old);
            } else {
                write(source, old);
            }
        }

        void Translator::lower(const Step &s) {
            const auto guard = plan.tableInstructions.find(s.rva);
            SaveAndRestore origin(memory.checks.tableOrigin);
            if (guard != plan.tableInstructions.end()) {
                const auto &site = *guard->second;
                const auto &table = *site.table();
                memory.checks.tableOrigin = (uint64_t(site.instruction) << 32) | table.originRva();
                if (const auto *reverse = table.reverse(); reverse && reverse->zeroGuard == s.rva) {
                    memory.checks.guard(
                        ir.CreateICmpULE(value(s, s.inst.getOperand(0), 32),
                                         ir.getInt32((table.last - table.first) / 8)),
                        FORGE_RT_FAULT_CONTROL);
                }
            }
            if (s.isAtomicExchange()) {
                lowerAtomicExchange(s);
                return;
            }

            if (s.isRepeatedQwordStore()) {
                lowerRepeatedStore(s);
                return;
            }

            if (s.opcode == "STD" || s.opcode == "CLD") {
                ir.CreateStore(ir.getInt1(s.opcode == "STD"), context.directionFlag);
                return;
            }

            if (auto op = x86::stackInstruction(s.opcode)) {
                lowerStack(s, *op);
                return;
            }

            if (x86::isNoop(s)) {
                return;
            }

            if (auto instruction = x86::integerInstruction(s.opcode)) {
                integer(s, *instruction);
                return;
            }

            auto result = operands.resultRegister(s);
            if (!result) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "unsupported instruction or operand form");
            }

            const auto dest = *result;
            if (s.opcode == "CWDE" || s.opcode == "CDQE") {
                auto *source = read(s, {0, dest.width / 2});
                write(dest, ir.CreateSExt(source, ir.getIntNTy(dest.width)));
            } else if (s.opcode == "LEA64r" || s.opcode == "LEA64_32r") {
                write(dest, ir.CreateTruncOrBitCast(effectiveAddress(s, 1, false),
                                                    ir.getIntNTy(dest.width)));
            } else if (s.opcode == "SETCCr") {
                write(dest, ir.CreateZExt(condition(s), ir.getInt8Ty()));
            } else if (s.opcode == "CMOV16rr" || s.opcode == "CMOV32rr" || s.opcode == "CMOV64rr") {
                auto *old = read(s, dest);
                auto *src = value(s, s.inst.getOperand(2), dest.width);

                write(dest, ir.CreateSelect(condition(s), src, old));
            } else if (s.opcode == "LAHF") {
                Value *byte = ir.getInt8(2);

                for (auto [flag, bit] : {std::pair{x86::SF, 7U},
                                         {x86::ZF, 6U},
                                         {x86::AF, 4U},
                                         {x86::PF, 2U},
                                         {x86::CF, 0U}}) {
                    byte = ir.CreateOr(
                        byte, ir.CreateShl(ir.CreateZExt(require(s, flag), ir.getInt8Ty()), bit));
                }

                write(dest, byte);
            } else {
                llvm_unreachable("unhandled result-register instruction");
            }
        }

        void Translator::storeFlags() {
            for (unsigned f = 0; f < x86::FlagCount; ++f) {
                if (semantics.flags[f]) {
                    ir.CreateStore(semantics.flags[f], flagSlot(f));
                }
            }
        }

        Function *Translator::initializerDispatcher(const Step &s,
                                                    const x86::InitializerTable &table) {
            auto &module = *impl->getParent();
            IRBuilder<> builder(module.getContext());
            auto *type = FunctionType::get(builder.getVoidTy(),
                                           {builder.getPtrTy(), builder.getInt64Ty()}, false);
            auto *dispatch = Function::Create(type, Function::InternalLinkage,
                                              "forge_initterm_" + utohexstr(s.rva, true), module);
            auto *entry = BasicBlock::Create(builder.getContext(), "entry", dispatch);
            auto *unknown =
                BasicBlock::Create(builder.getContext(), "unsupported.target", dispatch);
            builder.SetInsertPoint(entry);
            auto *select = builder.CreateSwitch(dispatch->getArg(1), unknown,
                                                static_cast<unsigned>(table.targets.size()));
            for (auto rva : table.targets) {
                auto *target = BasicBlock::Create(builder.getContext(), "initializer", dispatch);
                select->addCase(builder.getInt64(analysis.image.guestBase() + rva), target);
                builder.SetInsertPoint(target);
                builder.CreateCall(initializers.at(rva), dispatch->getArg(0));
                builder.CreateRetVoid();
            }

            builder.SetInsertPoint(unknown);
            const x86::ContextView view(builder, layout, dispatch->getArg(0));
            x86::ExecutionChecks checks(builder);
            checks.bind(view.result);
            checks.unsupported(FORGE_RT_UNSUPPORTED_INITIALIZER_TARGET);
            return dispatch;
        }

        Value *Translator::callbackDispatcher(const Step &step, Function *dispatch,
                                              Value *serviceRsp) {
            if (step.flow != x86::Flow::TailJump || !analysis.hasGuestCallbacks) {
                return dispatch;
            }

            // A callback reserves guest home space below the live service RSP. A pivot
            // into an older activation cannot lend that space. Report the fault only if
            // the adapter actually invokes a callback (the table or registry can be empty).
            auto &module = *impl->getParent();
            const auto name = dispatch == termination.invoke ? "forge_termination_frame_fault"
                                                             : "forge_initializer_frame_fault";
            auto *fault = module.getFunction(name);
            if (!fault) {
                fault = Function::Create(dispatch->getFunctionType(), Function::InternalLinkage,
                                         name, module);
                IRBuilder<> builder(BasicBlock::Create(ir.getContext(), "entry", fault));
                const x86::ContextView view(builder, layout, fault->getArg(0));
                x86::ExecutionChecks checks(builder);
                checks.bind(view.result);
                checks.fail(FORGE_RT_FAULT_CONTROL);
            }

            return ir.CreateSelect(ir.CreateICmpULE(serviceRsp, entryRsp), dispatch, fault);
        }

        void Translator::lowerService(const Step &s, const x86::ExternalCallTarget &external,
                                      Value *calleeRsp) {
            const auto &binding = external.binding;
            if (analysis.setsDirection) {
                memory.checks.guard(
                    ir.CreateNot(ir.CreateLoad(ir.getInt1Ty(), context.directionFlag)));
            }

            auto *instance = ir.CreateLoad(ir.getPtrTy(), context.instance);
            auto *thread = ir.CreateLoad(ir.getInt64Ty(), context.thread);
            SmallVector<Value *, 5> arguments{instance, thread};
            for (size_t i = 0; i < binding.arguments.size(); ++i) {
                const x86::ServiceLocation location{i};
                const auto width = win64::width(binding.arguments[i].type);
                if (location.inRegister()) {
                    arguments.push_back(read(s, {location.registerIndex(), width}));
                } else {
                    auto *slot = ir.CreateAdd(calleeRsp, ir.getInt64(location.entryOffset()));
                    arguments.push_back(memory.load(slot, width, true));
                }
            }

            // Allocate once per activation, even when the guest CALL is inside a loop.
            IRBuilder<> entry(&impl->getEntryBlock(), impl->getEntryBlock().begin());
            const auto resultWidth = win64::width(binding.result);
            Value *output = nullptr;
            if (resultWidth) {
                output = entry.CreateAlloca(ir.getIntNTy(resultWidth), nullptr, "service.out");
                arguments.push_back(output);
            }

            Value *detail = nullptr;
            if (binding.checkedMemory()) {
                detail = entry.CreateAlloca(x86::memoryFaultType(ir.getContext()), nullptr,
                                            "service.fault");
                arguments.push_back(detail);
            }

            if (const auto &table = external.initializers) {
                const auto base = analysis.image.guestBase();
                auto *sameFirst = ir.CreateICmpEQ(arguments[2], ir.getInt64(base + table->first));
                auto *sameLast = ir.CreateICmpEQ(arguments[3], ir.getInt64(base + table->last));
                memory.checks.requireSupported(ir.CreateAnd(sameFirst, sameLast),
                                               FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE);
                arguments.push_back(
                    callbackDispatcher(s, initializerDispatcher(s, *table), calleeRsp));
            } else if (const auto &proof = external.registration) {
                Value *site = ir.getInt64(s.rva);
                if (proof->forwarded) {
                    site = ir.CreateOr(site, ir.CreateShl(std::prev(impl->arg_end()), 32));
                }
                auto *target = arguments[2];
                auto *thunk = ir.CreateCall(termination.lookup, {site, target});
                memory.checks.requireSupported(
                    ir.CreateOr(ir.CreateIsNull(target), ir.CreateIsNotNull(thunk)),
                    FORGE_RT_UNSUPPORTED_TERMINATION_TARGET);
                arguments.push_back(site);
            } else if (binding.callback == win64::Callback::Cleanup) {
                arguments.push_back(callbackDispatcher(s, termination.invoke, calleeRsp));
            }

            SmallVector<Type *, 5> types;
            for (auto *argument : arguments) {
                types.push_back(argument->getType());
            }

            auto *type = FunctionType::get(ir.getInt32Ty(), types, false);
            auto service = impl->getParent()->getOrInsertFunction(binding.nativeSymbol, type);
            auto *status = ir.CreateCall(service, arguments);
            if (external.initializers || binding.callback == win64::Callback::Cleanup) {
                // A successful native adapter can return because a nested guest call
                // has already published a fault or exit. Its result wins unchanged.
                memory.checks.propagatePending();
            }
            memory.checks.service(status, detail);

            if (tracksOrigins) {
                // Backing bits can survive an external call even though the Windows
                // ABI clobbers them. A conditional consumer must see those bytes as
                // unavailable until a guest write or the service result defines them.
                ir.CreateMemSet(context.marks, ir.getInt8(FORGE_RT_MARK_UNINITIALIZED),
                                x86::callerSlots * sizeof(uint64_t), registerStateAlignment);
            }

            if (output) {
                write({0, resultWidth}, ir.CreateLoad(ir.getIntNTy(resultWidth), output));
            }
        }

        void Translator::guardTableSlot(Value *address, RvaRange slots, bool cursorRead) {
            // Both endpoints are qword-aligned, so every aligned start in the range fits.
            auto *offset =
                ir.CreateSub(address, ir.getInt64(analysis.image.guestBase() + slots.begin));
            auto *inRange = ir.CreateICmpULT(offset, ir.getInt64(slots.end - slots.begin));
            auto *aligned = ir.CreateIsNull(ir.CreateAnd(offset, ir.getInt64(7)));

            // A cursor dereference reports its effective address as a memory fault. Other
            // table forms keep their established control fault.
            if (cursorRead) {
                memory.checks.guardCursorRead(address, aligned, inRange);
            } else {
                memory.checks.guard(ir.CreateAnd(inRange, aligned), FORGE_RT_FAULT_CONTROL);
            }
        }

        Value *Translator::dispatchTarget(const Step &s, const x86::ResolvedCallSite &call) {
            if (s.isRegisterCall()) {
                return read(s, operands.reg(s, s.inst.getOperand(0), 64));
            }

            auto *address = effectiveAddress(s, 0, true);
            if (const auto *table = call.table()) {
                guardTableSlot(address, {table->first, table->last});
            }

            return memory.load(address, 64, false);
        }

        void Translator::checkCoverage(Value *sample, const x86::ResolvedCallSite &call) {
            const auto targets = call.guestTargets();
            auto *miss = BasicBlock::Create(ir.getContext(), "table.invalid", impl);
            auto *valid = BasicBlock::Create(ir.getContext(), "table.call", impl);
            auto *select = ir.CreateSwitch(sample, miss, static_cast<unsigned>(targets.size()));
            for (const auto target : targets) {
                select->addCase(ir.getInt64(analysis.image.guestBase() + target), valid);
            }

            ir.SetInsertPoint(miss);
            if (const auto *checked = call.checkedCell()) {
                // An accessible split scalar can have the same public unsupported result.
                // Only a completed read outside the partial set emits this observer event.
                auto trace = impl->getParent()->getOrInsertFunction(
                    "forge_observe_uncovered_call", ir.getVoidTy(), ir.getInt32Ty(),
                    ir.getInt32Ty(), ir.getInt64Ty());
                ir.CreateCall(trace,
                              {ir.getInt32(call.instruction), ir.getInt32(checked->cell), sample});
                memory.checks.unsupported(FORGE_RT_OK);
            } else {
                memory.checks.fail(FORGE_RT_FAULT_CONTROL);
            }

            ir.SetInsertPoint(valid);
        }

        void Translator::guardRegisterCall(const Step &s, const x86::ResolvedCallSite &call) {
            const auto guestBase = analysis.image.guestBase();
            if (const auto *external = call.external()) {
                auto *target = value(s, s.inst.getOperand(0), 64);
                auto *slotAddress = ir.getInt64(guestBase + external->slot);
                auto *expected = memory.load(slotAddress, 64, false);
                memory.checks.guard(ir.CreateICmpEQ(target, expected), FORGE_RT_FAULT_CONTROL);
            } else if (call.guest().kind == x86::CallKind::RipRelativeRegister) {
                auto *target = value(s, s.inst.getOperand(0), 64);
                memory.checks.guard(
                    ir.CreateICmpEQ(target, ir.getInt64(guestBase + call.guest().rva)),
                    FORGE_RT_FAULT_CONTROL);
            }
        }

        void Translator::callBoundedBodies(const Step &s, Value *target,
                                           std::span<const uint32_t> targets, Value *calleeRsp) {
            auto *next = BasicBlock::Create(ir.getContext(), "table.return", impl);
            auto *invalid = BasicBlock::Create(ir.getContext(), "table.unreachable", impl);
            auto *dispatch =
                ir.CreateSwitch(target, invalid, static_cast<unsigned>(targets.size()));
            ir.SetInsertPoint(invalid);
            ir.CreateUnreachable();
            for (const auto rva : targets) {
                auto *body = BasicBlock::Create(ir.getContext(), "table.target", impl);
                dispatch->addCase(ir.getInt64(analysis.image.guestBase() + rva), body);
                ir.SetInsertPoint(body);
                auto *ceiling = layout.callbacks ? impl->getArg(1) : nullptr;
                auto *returned = layout.callBody(ir, *bodies.at(rva), impl->getArg(0), calleeRsp,
                                                 ceiling, s.rva);
                if (analysis.flows.at(rva).mayReturn) {
                    memory.checks.propagate(returned);
                    ir.CreateBr(next);
                } else if (memory.checks.managed()) {
                    ir.CreateRet(ir.getFalse());
                } else {
                    ir.CreateUnreachable();
                }
            }
            ir.SetInsertPoint(next);
        }

        void Translator::lowerCall(const Step &s, const x86::ResolvedCallSite &call) {
            SaveAndRestore origin(memory.checks.tableOrigin);
            Value *liveTarget = nullptr;
            if (const auto *table = call.table()) {
                memory.checks.tableOrigin = (uint64_t(call.instruction) << 32) | table->originRva();
            }

            if (call.table() || call.checkedCell()) {
                liveTarget = dispatchTarget(s, call);
                checkCoverage(liveTarget, call);
                if (call.guestTargets().empty()) {
                    memory.checks.fail(FORGE_RT_FAULT_CONTROL);
                    return;
                }
            } else if (s.isRegisterCall()) {
                guardRegisterCall(s, call);
            }

            if (!call.continuation) {
                s.reject(FailureCode::LiftingInternal, "CALL lacks a return address");
            }

            const uint64_t nextVA = analysis.image.guestBase() + *call.continuation;
            auto *calleeRsp = memory.pushReturn(read(s, stackPointer), entryRsp, nextVA);
            write(stackPointer, calleeRsp);
            x86::SavedRegisters saved{};
            if (const auto *external = call.external()) {
                lowerService(s, *external, calleeRsp);
            } else if (liveTarget) {
                x86::RegisterSet modified;
                for (const auto rva : call.guestTargets()) {
                    if (analysis.flows.at(rva).mayReturn) {
                        modified |= analysis.functions.at(rva).modified;
                    }
                }
                saved = x86::captureNonvolatiles(ir, context, modified);
                storeFlags();
                callBoundedBodies(s, liveTarget, call.guestTargets(), calleeRsp);
            } else {
                const auto target = call.guest().rva;
                if (s.flow != x86::Flow::TerminalCall) {
                    saved = x86::captureNonvolatiles(ir, context,
                                                     analysis.functions.at(target).modified);
                }

                storeFlags();
                auto *ceiling = layout.callbacks ? impl->getArg(1) : nullptr;
                auto *returned = layout.callBody(ir, *bodies.at(target), impl->getArg(0), calleeRsp,
                                                 ceiling, s.rva);
                if (s.flow != x86::Flow::TerminalCall) {
                    memory.checks.propagate(returned);
                }
            }

            if (s.flow == x86::Flow::TerminalCall) {
                // A managed callee can physically return to propagate a fault or ExitProcess.
                // Neither outcome executes the architectural RET half of this call.
                emitTerminalReturn();
                return;
            }

            // This continuation is the other half of the guest RET. No caller
            // instruction executes until its own activation validates the frame.
            write(stackPointer, memory.popReturn(read(s, stackPointer), calleeRsp, nextVA));
            x86::checkNonvolatiles(ir, memory, context, saved);
            const auto effect = x86::callEffect(call, analysis.flows);
            const auto out = effect.apply({defined, provedFlags});
            defined = out.registers;
            provedFlags = out.flags;

            for (unsigned f = 0; f < x86::FlagCount; ++f) {
                const bool available =
                    effect.flags.generated[f] || (effect.flags.carried[f] && semantics.flags[f]);
                semantics.flags[f] =
                    available ? ir.CreateLoad(ir.getInt1Ty(), flagSlot(f)) : nullptr;
            }
        }

        void Translator::lowerTailJump(const Step &step, const x86::ResolvedCallSite &site) {
            const auto effect = x86::callEffect(site, analysis.flows);
            if (const auto *external = site.external()) {
                // JMP enters the adapter on the existing frame. The original CALL (or
                // outer entry) validates that frame only after a normal service return.
                lowerService(step, *external, read(step, stackPointer));
                if (external->binding.control == win64::Control::Terminates) {
                    emitTerminalReturn();
                    return;
                }

                defined = effect.apply({defined, provedFlags}).registers;
                semantics.flags = {};
                emitReturn(step);
                return;
            }

            if (requiresFullReturn &&
                effect.apply({defined, provedFlags}).registers[0] != UINT64_MAX) {
                step.reject(FailureCode::UndefinedRegister, "tail return with undefined RAX",
                            site.guest().rva);
            }

            storeFlags();
            auto *ceiling = layout.callbacks ? impl->getArg(1) : nullptr;
            auto *transfer = layout.callBody(ir, *bodies.at(site.guest().rva), impl->getArg(0),
                                             entryRsp, ceiling, step.rva);
            transfer->setTailCallKind(CallInst::TCK_MustTail);
            if (memory.checks.managed()) {
                ir.CreateRet(transfer);
            } else {
                ir.CreateRetVoid();
            }
        }

        void Translator::emitTerminalReturn() {
            if (memory.checks.managed()) {
                ir.CreateRet(ir.getFalse());
            } else {
                ir.CreateUnreachable();
            }
        }

        void Translator::emitReturn(const Step &s) {
            if (analysis.setsDirection) {
                memory.checks.guard(
                    ir.CreateNot(ir.CreateLoad(ir.getInt1Ty(), context.directionFlag)));
            }

            if (requiresFullReturn && defined[0] != UINT64_MAX) {
                s.reject(FailureCode::UndefinedRegister, "return with undefined RAX");
            }

            if (!function.incoming.empty()) {
                storeFlags();
            }

            if (memory.checks.managed()) {
                ir.CreateRet(ir.getTrue());
            } else {
                ir.CreateRetVoid();
            }
        }

        void Translator::emitDispatch(const x86::GuestBlock &block, const BlockStates &states) {
            const auto &jump = block.steps.back();
            auto *target = value(jump, jump.inst.getOperand(0), 64);
            auto *fault = BasicBlock::Create(ir.getContext(), "dispatch.fault", impl);

            {
                IRBuilderBase::InsertPointGuard restore(ir);
                ir.SetInsertPoint(fault);
                memory.checks.fail(FORGE_RT_FAULT_CONTROL);
            }

            auto *dispatch = ir.CreateSwitch(target, fault);
            std::set<uint32_t> seen;

            for (auto dest : block.successors) {
                if (seen.insert(dest).second) {
                    dispatch->addCase(ir.getInt64(analysis.image.guestBase() + dest),
                                      states.at(dest).irBlock);
                }
            }
        }

        void Translator::emitBlock(const x86::GuestBlock &block, const BlockStates &states) {
            const auto &last = block.steps.back();
            auto instructions = ArrayRef(block.steps);
            if (block.exit != x86::Flow::Fallthrough && block.exit != x86::Flow::FallOff) {
                instructions = instructions.drop_back();
            }

            for (const auto &s : instructions) {
                if (const auto *call = function.callAt(s.rva)) {
                    lowerCall(s, *call);
                } else {
                    lower(s);

                    if (auto op = x86::integerInstruction(s.opcode)) {
                        provedFlags = x86::flagEffect(op->op, op->width, shiftCount(s, op->form))
                                          .apply(provedFlags);
                    }
                }
            }

            switch (block.exit) {
            case x86::Flow::TailJump:
                lowerTailJump(last, *function.callAt(last.rva));
                break;
            case x86::Flow::TerminalCall:
                lowerCall(last, *function.callAt(last.rva));
                break;
            case x86::Flow::Return:
                emitReturn(last);
                break;
            case x86::Flow::Conditional:
                if (last.branchProof) {
                    ir.CreateBr(states.at(block.successors.front()).irBlock);
                    break;
                }

                ir.CreateCondBr(condition(last), states.at(block.successors[0]).irBlock,
                                states.at(block.successors[1]).irBlock);
                break;
            case x86::Flow::Indirect:
                emitDispatch(block, states);
                break;
            case x86::Flow::Fallthrough:
            case x86::Flow::Jump:
                ir.CreateBr(states.at(block.successors.front()).irBlock);
                break;
            case x86::Flow::FallOff:
                last.reject(FailureCode::UnsupportedControlFlow,
                            "fallthrough outside function to " + hex(last.next), last.next);
            }
        }

        void connectEdgeFlags(const BlockState &source, const BlockState &dest) {
            for (unsigned f = 0; f < x86::FlagCount; ++f) {
                if (auto *phi = dest.phis[f]) {
                    assert(source.outgoing[f] && "availability disagrees with flag lowering");
                    phi->addIncoming(source.outgoing[f], source.exitBlock);
                }
            }
        }

        void connectFlags(const BlockStates &states) {
            std::map<const BasicBlock *, const BlockState *> headers;

            for (const auto &[addr, state] : states) {
                headers.emplace(state.irBlock, &state);
            }

            // Conditional branches may have parallel edges. A switch on the computed VA
            // has one edge per distinct VA, plus a trap block with no guest state.
            for (const auto &[addr, source] : states) {
                for (const auto *dest : llvm::successors(source.exitBlock)) {
                    const auto header = headers.find(dest);

                    if (header == headers.end()) {
                        continue;
                    }

                    connectEdgeFlags(source, *header->second);
                }
            }
        }

        void Translator::translate(Function *resolver, bool typedRoot) {
            const auto &graph = function.graph;
            requiresFullReturn = typedRoot;
            tracksOrigins = layout.origins;
            BlockStates states;
            auto *entry = BasicBlock::Create(ir.getContext(), "entry", impl);
            ir.SetInsertPoint(entry);
            context = x86::ContextView(ir, layout, impl->getArg(0));
            memory.bind(context.bytes, context.validity, resolver, context.regions,
                        analysis.hasGuestCallbacks ? impl->getArg(1) : nullptr);
            memory.checks.bind(context.result);
            entryRsp = layout.tailJumps ? impl->getArg(layout.callbacks ? 2 : 1)
                                        : loadView(slot(x86::rspIndex), stackPointer);

            // A shared helper can preserve an incoming flag for one caller while
            // another enters with it undefined. Track the physical bit separately
            // from the all-callers proof used by require().
            x86::FlagSet physicalEntry;
            x86::Flags incomingFlags{};

            if (!function.incoming.empty()) {
                physicalEntry.set();

                for (unsigned f = 0; f < x86::FlagCount; ++f) {
                    incomingFlags[f] = ir.CreateLoad(ir.getInt1Ty(), flagSlot(f));
                }
            }

            for (const auto &[address, block] : graph) {
                states[address].irBlock =
                    BasicBlock::Create(ir.getContext(), "rva_" + utohexstr(address, true), impl);
            }

            ir.CreateBr(states.at(function.entry).irBlock);

            for (const auto &[address, block] : graph) {
                auto &state = states.at(address);
                const auto &prefix = flow.blocks.at(address).incoming;
                const auto available = prefix.apply(flow.entry);
                defined = available.registers;
                provedFlags = available.flags;
                const auto physical = prefix.flags.apply(physicalEntry);
                ir.SetInsertPoint(state.irBlock);
                semantics.flags = {};

                for (unsigned f = 0; f < x86::FlagCount; ++f) {
                    if (physical[f]) {
                        auto *phi = ir.CreatePHI(ir.getInt1Ty(), 0, x86::flagNames[f]);
                        state.phis[f] = phi;
                        semantics.flags[f] = phi;

                        if (address == function.entry) {
                            phi->addIncoming(incomingFlags[f], entry);
                        }
                    }
                }

                try {
                    emitBlock(block, states);
                } catch (InspectionError &failure) {
                    failure.context.blockRva = address;
                    throw;
                }

                state.exitBlock = ir.GetInsertBlock();
                state.outgoing = semantics.flags;
            }

            connectFlags(states);
        }

        const Step *firstImport(const x86::RecoveredFunctionGroup &group,
                                function_ref<bool(const win64::ServiceBinding &)> matches) {
            for (const auto &[address, function] : group.functions()) {
                for (const auto &[rva, call] : function.calls) {
                    const auto *external = call.external();

                    if (external && matches(external->binding)) {
                        return function.instructionContaining(rva);
                    }
                }
            }

            return nullptr;
        }

        std::unique_ptr<llvm::Module> emitGroup(const x86::RecoveredFunctionGroup &group,
                                                const x86::GroupAnalysis &analysis,
                                                const LiftRequest &request, LLVMContext &context,
                                                const ResolvedTarget &target) {
            const auto root = group.root();
            auto module = std::make_unique<llvm::Module>("forge_" + utohexstr(root, true), context);
            target.configureModule(*module);

            GuestBodies bodies;
            const bool process = request.output == LiftOutput::ProcessArtifact;
            auto role = NativeArtifactRole::StandaloneFunction;

            if (process) {
                role = NativeArtifactRole::Process;
            } else if (request.checkedMemory) {
                role = NativeArtifactRole::CheckedFunction;
            }

            setNativeArtifactRole(*module, role);
            auto *returns = process ? Type::getInt1Ty(context) : Type::getVoidTy(context);
            SmallVector<Type *, 2> parameters{PointerType::getUnqual(context)};
            if (analysis.hasGuestCallbacks) {
                parameters.push_back(Type::getInt64Ty(context));
            }
            if (analysis.hasTailJumps) {
                parameters.push_back(Type::getInt64Ty(context));
            }
            const bool commonOrigin =
                analysis.hasTailJumps && llvm::any_of(group.functions(), [](const auto &row) {
                    return row.second.receivesRegistrationOrigin;
                });

            for (const auto &[rva, function] : group.functions()) {
                auto bodyParameters = parameters;
                if (function.receivesRegistrationOrigin || commonOrigin) {
                    bodyParameters.push_back(Type::getInt64Ty(context));
                }
                auto *type = FunctionType::get(returns, bodyParameters, false);
                auto *body = Function::Create(type, Function::InternalLinkage,
                                              "forge_guest_" + utohexstr(rva, true), *module);
                body->getArg(0)->setName("context");
                if (analysis.hasGuestCallbacks) {
                    body->getArg(1)->setName("stack.ceiling");
                }
                bodies.emplace(rva, body);
            }

            const x86::ContextLayout layout(context, analysis.origins, analysis.stack || process,
                                            request.runtime, process, analysis.hasGuestCallbacks,
                                            analysis.hasTailJumps);
            auto &body = *bodies.at(root);
            const auto modified = analysis.functions.at(root).modified;
            auto *resolver =
                process ? x86::emitProcessEntry(body, group, layout, analysis.image, modified,
                                                request.mode)
                        : x86::emitEntryAdapter(body, root, request.mode, layout, analysis.image,
                                                modified, request.checkedMemory);
            GuestBodies initializers;
            for (const auto &[rva, function] : group.functions()) {
                if (function.callbackSource) {
                    initializers.emplace(
                        rva, x86::emitInitializerThunk(*bodies.at(rva), layout,
                                                       analysis.functions.at(rva).modified));
                }
            }

            TerminationDispatch termination;
            if (analysis.usesTermination) {
                termination = emitTerminationDispatch(*module, group, initializers, layout,
                                                      analysis.image.guestBase());
            }
            const x86::InstructionOperands operands{group.registers(), analysis.image.guestBase()};

            for (const auto &[rva, function] : group.functions()) {
                Translator translator(rva, function, analysis, bodies, initializers, operands,
                                      layout, termination);
                translator.translate(resolver,
                                     rva == root && request.mode != EntryMode::RegisterState);
            }

            return module;
        }
    } // namespace

    void verifyLiftedIR(const llvm::Module &module, const fs::path &input, uint32_t entryRva) {
        std::string message;
        llvm::raw_string_ostream reason(message);

        if (llvm::verifyModule(module, &reason)) {
            InspectionError failure(hex(entryRva) + ": LLVM verifier: " + message,
                                    FailureCode::VerificationFailed);
            failure.context.input = input;
            failure.context.entryRva = entryRva;
            throw failure;
        }
    }

    namespace {
        x86::ValidatedEntry executableEntry(const AnalyzedImage &analysis,
                                            ExecutableReadiness &readiness) {
            const auto rva = analysis.module().entryPoint;
            x86::recordExecutableRequirements(analysis, readiness);
            if (!rva) {
                throw InspectionError("PE header has no executable entry point",
                                      FailureCode::InvalidEntry);
            }

            const auto &unwind = analysis.module().exceptions;

            if (unwind && unwind->trailingBytes()) {
                throw InspectionError(
                    "partial PE runtime function record in the exception directory",
                    FailureCode::ExecutableStartup);
            }

            return x86::validateEntry(analysis, rva);
        }

        std::unique_ptr<llvm::Module> generateGroupIR(const x86::RecoveredFunctionGroup &group,
                                                      uint64_t guestBase, LiftRequest request,
                                                      llvm::LLVMContext &context,
                                                      CompilationProfile *profile,
                                                      const ResolvedTarget &target) {
            auto stage = FailureCode::LiftingInternal;

            try {
                const bool process = request.output == LiftOutput::ProcessArtifact;
                const bool checked = process || request.checkedMemory;
                request.runtime = request.runtime || checked;

                if (process && request.mode == EntryMode::RegisterState) {
                    throw InspectionError(
                        "process artifact requires the Windows x64 integer-pair entry contract",
                        FailureCode::UnsupportedControlFlow);
                }

                if (!process) {
                    const auto *site = firstImport(group, [](const auto &binding) {
                        return binding.requirement == win64::Requirement::Process;
                    });

                    if (site) {
                        site->reject(
                            FailureCode::UnsupportedControlFlow,
                            "imported service requires a managed process artifact or --executable");
                    }
                }

                if (!checked) {
                    if (const auto *site = firstImport(
                            group, [](const auto &binding) { return binding.checkedMemory(); })) {
                        site->reject(FailureCode::UnsupportedControlFlow,
                                     "imported service requires --checked-memory --signature "
                                     "'i64(i64,i64)'");
                    }
                }

                if (!request.runtime) {
                    if (const auto *site = firstImport(group, [](const auto &) { return true; })) {
                        site->reject(
                            FailureCode::UnsupportedControlFlow,
                            "imported service requires --runtime --signature 'i64(i64,i64)'");
                    }
                } else if (request.mode == EntryMode::RegisterState) {
                    const std::string option =
                        request.checkedMemory ? "--checked-memory" : "--runtime";
                    throw InspectionError(option + " requires --signature 'i64(i64,i64)'",
                                          FailureCode::UnsupportedControlFlow);
                }

                CompilationPhase analysisPhase(profile, CompilationStage::GroupAnalysis);
                const auto prepared = x86::analyzeGroup(group, guestBase, request.mode,
                                                        request.checkedMemory, request.output);
                analysisPhase.finish();
                CompilationPhase emissionPhase(profile, CompilationStage::IRConstruction);
                auto module = emitGroup(group, prepared, request, context, target);
                target.validateModule(*module);
                auto role = NativeArtifactRole::StandaloneFunction;

                if (process) {
                    role = NativeArtifactRole::Process;
                } else if (request.checkedMemory) {
                    role = NativeArtifactRole::CheckedFunction;
                }

                validateNativeABI(*module, role);
                emissionPhase.finish();

                if (profile) {
                    profile->recordIR(*module);
                }

                CompilationPhase verificationPhase(profile, CompilationStage::IRVerification);
                stage = FailureCode::VerificationInternal;
                verifyLiftedIR(*module, group.image().module().path, group.root());
                return module;
            } catch (InspectionError &failure) {
                group.annotateFailure(failure);
                throw;
            } catch (const std::exception &error) {
                InspectionError failure(error.what(), stage);
                group.annotateFailure(failure);
                throw failure;
            }
        }
    } // namespace

    std::unique_ptr<llvm::Module> generateIR(const AnalyzedImage &analysis, LiftRequest request,
                                             llvm::LLVMContext &context,
                                             CompilationProfile *profile) {
        return generateIR(analysis, request, context, win64::services, profile);
    }

    std::unique_ptr<llvm::Module> generateIR(const AnalyzedImage &analysis, LiftRequest request,
                                             llvm::LLVMContext &context,
                                             std::span<const win64::ServiceBinding> services,
                                             CompilationProfile *profile) {
        const auto target = resolveTarget(analysis.image(), request.target);
        CompilationPhase recoveryPhase(profile, CompilationStage::Recovery);

        if (request.mode == EntryMode::PeEntry) {
            throw InspectionError("PE entry compilation requires generateExecutableIR",
                                  FailureCode::ExecutableStartup);
        }

        const auto entry = x86::validateEntry(analysis, request.startRva);
        const auto guestBase = x86::validateGuestBase(entry, request.guestLoadBase);
        const auto recovery = request.output == LiftOutput::Function
                                  ? x86::RecoveryMode::FunctionLift
                                  : x86::RecoveryMode::CompleteGroup;
        const x86::RecoveredFunctionGroup group(entry, services, nullptr, recovery);
        recoveryPhase.finish();

        if (profile) {
            profile->recordRecovery(group);
        }

        return generateGroupIR(group, guestBase, request, context, profile, target);
    }

    void x86::observeCheckedCallIR(
        const AnalyzedImage &analysis, uint64_t base, CheckedCallExperiment experiment,
        llvm::function_ref<void(const RecoveredFunctionGroup &, const llvm::Module &)> inspect) {
        const auto target = resolveTarget(analysis.image(), {});
        ExecutableReadiness requirements;
        const auto entry = executableEntry(analysis, requirements);
        const auto guestBase = validateGuestBase(entry, base);
        const RecoveredFunctionGroup group(entry, win64::services, nullptr, RecoveryMode::PeEntry,
                                           nullptr, experiment);
        validateExecutableStartup(entry, group, guestBase, requirements);

        llvm::LLVMContext context;
        const LiftRequest request{entry.rva, EntryMode::PeEntry,         guestBase, true,
                                  true,      LiftOutput::ProcessArtifact};
        auto module = generateGroupIR(group, guestBase, request, context, nullptr, target);
        // Verify the normal ABI first. Remove the public artifact accessor from the
        // observation so a saved copy cannot pass the native packaging contract.
        auto *accessor = module->getFunction("forge_lifted_artifact");
        accessor->setName("forge_observed_artifact");
        accessor->setLinkage(llvm::Function::InternalLinkage);
        verifyLiftedIR(*module, analysis.module().path, entry.rva);
        inspect(group, *module);
    }

    std::unique_ptr<llvm::Module>
    generateExecutableIR(const AnalyzedImage &analysis, std::optional<uint64_t> guestLoadBase,
                         llvm::LLVMContext &context, ExecutableReadiness &readiness,
                         CompilationProfile *profile, const TargetRequest &targetRequest) {
        CompilationPhase recoveryPhase(profile, CompilationStage::Recovery);
        const auto rva = analysis.module().entryPoint;
        readiness = {};
        readiness.architecture = analysis.module().architecture();
        readiness.entryRva = rva;

        try {
            const auto target = resolveTarget(analysis.image(), targetRequest);
            const auto entry = executableEntry(analysis, readiness);
            readiness.entryRecovered = true;
            const auto guestBase = x86::validateGuestBase(entry, guestLoadBase);
            const x86::RecoveredFunctionGroup group(
                entry, win64::services,
                [&](const auto &partial, const auto &error) {
                    x86::recordExecutableRecovery(readiness, partial, &error);
                },
                x86::RecoveryMode::PeEntry);
            recoveryPhase.finish();

            if (profile) {
                profile->recordRecovery(group);
            }

            x86::recordExecutableRecovery(readiness, group);
            x86::validateExecutableStartup(entry, group, guestBase, readiness);
            return generateGroupIR(
                group, guestBase,
                {rva, EntryMode::PeEntry, guestLoadBase, true, true, LiftOutput::ProcessArtifact},
                context, profile, target);
        } catch (InspectionError &failure) {
            failure.context.input = analysis.module().path;
            failure.context.entryRva = rva;
            failure.context.architecture = readiness.architecture;
            throw;
        }
    }
} // namespace forge
