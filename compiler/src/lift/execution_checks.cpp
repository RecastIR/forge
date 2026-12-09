#include "lift/execution_checks.h"
#include "target/native_abi.h"

#include "llvm/IR/Intrinsics.h"
#include "llvm/IR/Module.h"

namespace forge::x86 {
    using namespace llvm;

    StructType *memoryFaultType(LLVMContext &context) {
        auto *word = Type::getInt32Ty(context);
        return nativeStruct(context, "forge_rt_memory_fault",
                            {Type::getInt64Ty(context), word, word});
    }

    StructType *processResultType(LLVMContext &context) {
        auto *word = Type::getInt32Ty(context);
        return nativeStruct(
            context, "forge_rt_process_result",
            {word, word, Type::getInt64Ty(context), memoryFaultType(context), word});
    }

    Value *ExecutionChecks::field(unsigned index) {
        return ir.CreateStructGEP(processResultType(ir.getContext()), result, index);
    }

    void ExecutionChecks::returnFailure() {
        if (ir.GetInsertBlock()->getParent()->getReturnType()->isVoidTy()) {
            ir.CreateRetVoid();
        } else {
            ir.CreateRet(ir.getFalse());
        }
    }

    void ExecutionChecks::recordFault(uint32_t fault) {
        ir.CreateStore(ir.getInt32(FORGE_RT_EXECUTION_FAULT), field(0));
        ir.CreateStore(ir.getInt32(FORGE_RT_GUEST_FAULT), field(1));
        ir.CreateStore(ir.getInt32(fault), field(4));
        if (tableOrigin) {
            ir.CreateStore(ir.getInt64(tableOrigin), field(2));
        }
    }

    void ExecutionChecks::fail(uint32_t fault) {
        if (managed()) {
            recordFault(fault);
            returnFailure();
        } else {
            ir.CreateIntrinsic(Intrinsic::trap, {});
            ir.CreateUnreachable();
        }
    }

    void ExecutionChecks::onFailure(Value *condition, function_ref<void()> record) {
        auto *function = ir.GetInsertBlock()->getParent();
        auto *failure = trap;

        if (!failure) {
            IRBuilderBase::InsertPointGuard restore(ir);
            failure = BasicBlock::Create(ir.getContext(), "stack.fault", function);
            ir.SetInsertPoint(failure);

            if (managed()) {
                record();
                returnFailure();
            } else {
                trap = failure;
                fail(FORGE_RT_FAULT_ABI);
            }
        }

        auto *next = BasicBlock::Create(ir.getContext(), "stack.ok", function);
        ir.CreateCondBr(condition, next, failure);
        ir.SetInsertPoint(next);
    }

    void ExecutionChecks::guard(Value *condition, uint32_t fault) {
        onFailure(condition, [&] { recordFault(fault); });
    }

    void ExecutionChecks::guardCursorRead(Value *address, Value *aligned, Value *inRange) {
        onFailure(ir.CreateAnd(aligned, inRange), [&] {
            recordFault(FORGE_RT_FAULT_MEMORY);

            // Report the effective address of the rejected read. Alignment takes precedence.
            auto *detail = field(3);
            auto *type = memoryFaultType(ir.getContext());
            ir.CreateStore(address, ir.CreateStructGEP(type, detail, 0));
            ir.CreateStore(ir.getInt32(FORGE_RT_READ), ir.CreateStructGEP(type, detail, 1));
            auto *reason = ir.CreateSelect(aligned, ir.getInt32(FORGE_RT_FAULT_TABLE_RANGE),
                                           ir.getInt32(FORGE_RT_FAULT_TABLE_ALIGNMENT));
            ir.CreateStore(reason, ir.CreateStructGEP(type, detail, 2));
        });
    }

    void ExecutionChecks::recordUnsupported(forge_rt_status status) {
        ir.CreateStore(ir.getInt32(FORGE_RT_UNSUPPORTED), field(0));
        ir.CreateStore(ir.getInt32(status), field(1));
    }

    void ExecutionChecks::requireSupported(Value *condition, forge_rt_status status) {
        onFailure(condition, [&] { recordUnsupported(status); });
    }

    void ExecutionChecks::unsupported(forge_rt_status status) {
        recordUnsupported(status);
        returnFailure();
    }

    void ExecutionChecks::annotateScalarFault() {
        if (tableOrigin) {
            auto *kind = ir.CreateLoad(ir.getInt32Ty(), field(0));
            auto *slot = field(2);
            auto *origin = ir.CreateLoad(ir.getInt64Ty(), slot);
            auto *fault = ir.CreateICmpEQ(kind, ir.getInt32(FORGE_RT_EXECUTION_FAULT));
            auto *unlocated = ir.CreateAnd(fault, ir.CreateIsNull(origin));
            ir.CreateStore(ir.CreateSelect(unlocated, ir.getInt64(tableOrigin), origin), slot);
        }
    }

    void ExecutionChecks::scalarBoundary(Value *condition, Value *address, unsigned size,
                                         uint32_t access, bool stack) {
        onFailure(condition, [&] {
            // A managed entry and each guest body borrow the same execution record in argument 0.
            auto *function = ir.GetInsertBlock()->getParent();
            auto *word = ir.getInt32Ty();
            auto report = function->getParent()->getOrInsertFunction(
                "forge_rt_report_scalar_boundary", ir.getVoidTy(), ir.getPtrTy(), ir.getInt64Ty(),
                word, word, word);
            ir.CreateCall(report, {function->getArg(0), address, ir.getInt32(size),
                                   ir.getInt32(access), ir.getInt32(stack)});
            annotateScalarFault();
        });
    }

    void ExecutionChecks::stackMarks(Value *allowed, Value *offset, uint32_t access) {
        onFailure(ir.CreateAndReduce(allowed), [&] {
            recordFault(FORGE_RT_FAULT_MEMORY);
            auto *type = memoryFaultType(ir.getContext());
            auto *detail = field(3);

            // The failure edge has at least one invalid byte. The guest and target
            // are little endian, so its first byte is the mask's lowest set bit.
            const auto width = cast<FixedVectorType>(allowed->getType())->getNumElements();
            auto *bits = ir.CreateBitCast(ir.CreateNot(allowed), ir.getIntNTy(width));
            auto *first =
                ir.CreateIntrinsic(Intrinsic::cttz, {bits->getType()}, {bits, ir.getTrue()});
            auto *start = ir.CreateAdd(offset, ir.getInt64(FORGE_RT_STACK_BASE));
            ir.CreateStore(ir.CreateAdd(start, ir.CreateZExt(first, ir.getInt64Ty())),
                           ir.CreateStructGEP(type, detail, 0));
            ir.CreateStore(ir.getInt32(access), ir.CreateStructGEP(type, detail, 1));
            ir.CreateStore(ir.getInt32(FORGE_RT_FAULT_STACK), ir.CreateStructGEP(type, detail, 2));
        });
    }

    Value *ExecutionChecks::processScalar(Value *imageBytes, Value *address, unsigned size,
                                          uint32_t access) {
        auto *image = ir.GetInsertBlock();
        auto *function = image->getParent();
        auto *mapped = BasicBlock::Create(ir.getContext(), "process.mapping", function);
        auto *join = BasicBlock::Create(ir.getContext(), "process.scalar", function);
        ir.CreateCondBr(ir.CreateIsNull(imageBytes), mapped, join);
        ir.SetInsertPoint(mapped);
        auto resolve = function->getParent()->getOrInsertFunction(
            "forge_rt_resolve_process_scalar", ir.getPtrTy(), ir.getPtrTy(), ir.getInt64Ty(),
            ir.getInt32Ty(), ir.getInt32Ty());
        auto *bytes = ir.CreateCall(
            resolve, {function->getArg(0), address, ir.getInt32(size), ir.getInt32(access)});
        onFailure(ir.CreateIsNotNull(bytes), [&] { annotateScalarFault(); });
        auto *resolved = ir.GetInsertBlock();
        ir.CreateBr(join);
        ir.SetInsertPoint(join);
        auto *pointer = ir.CreatePHI(ir.getPtrTy(), 2);
        pointer->addIncoming(imageBytes, image);
        pointer->addIncoming(bytes, resolved);
        return pointer;
    }

    void ExecutionChecks::service(Value *status, Value *detail) {
        onFailure(ir.CreateIsNull(status), [&] {
            if (detail) {
                auto *function = ir.GetInsertBlock()->getParent();
                auto *guest = BasicBlock::Create(ir.getContext(), "service.guest.fault", function);
                auto *native = BasicBlock::Create(ir.getContext(), "service.failure", function);
                ir.CreateCondBr(ir.CreateICmpEQ(status, ir.getInt32(FORGE_RT_GUEST_FAULT)), guest,
                                native);
                ir.SetInsertPoint(guest);
                recordFault(FORGE_RT_FAULT_MEMORY);
                ir.CreateStore(ir.CreateLoad(memoryFaultType(ir.getContext()), detail), field(3));
                returnFailure();
                ir.SetInsertPoint(native);
            }

            auto *unsupported = ir.CreateIsNotNull(
                ir.CreateAnd(status, ir.getInt32(FORGE_RT_UNSUPPORTED_SERVICE_FLAG)));
            ir.CreateStore(ir.CreateSelect(unsupported, ir.getInt32(FORGE_RT_UNSUPPORTED),
                                           ir.getInt32(FORGE_RT_RUNTIME_FAILURE)),
                           field(0));
            ir.CreateStore(status, field(1));
        });
    }

    void ExecutionChecks::propagate(Value *returned) {
        if (managed()) {
            onFailure(returned, [] {});
        }
    }

    void ExecutionChecks::propagatePending() {
        propagate(ir.CreateIsNull(ir.CreateLoad(ir.getInt32Ty(), field(0))));
    }

    void ExecutionChecks::complete(Value *rax) {
        ir.CreateStore(ir.getInt32(FORGE_RT_RETURNED), field(0));
        ir.CreateStore(ir.getInt32(FORGE_RT_OK), field(1));
        ir.CreateStore(rax, field(2));
        ir.CreateRetVoid();
    }
} // namespace forge::x86
