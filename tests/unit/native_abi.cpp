#include "target/native_abi.h"
#include "diagnostic.h"
#include "lift/execution_context.h"
#include "target/configuration.h"

#include "llvm/AsmParser/Parser.h"
#include "llvm/IR/Constants.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"
#include "llvm/Support/raw_ostream.h"

#include <cstring>
#include <iostream>
#include <stdexcept>

#ifdef FORGE_TEST_NATIVE_ABI
extern "C" {
extern const uint64_t forge_test_native_contract[];
extern const uint64_t forge_test_native_contract_size;
}
#endif

namespace {
    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    template <class Operation> void rejected(Operation operation, const char *message) {
        try {
            operation();
        } catch (const forge::InspectionError &error) {
            check(error.kind == forge::FailureCode::VerificationFailed,
                  "ABI disagreement had the wrong failure classification");
            return;
        }

        throw std::runtime_error(message);
    }

    std::unique_ptr<llvm::Module> executionModule(llvm::LLVMContext &context) {
        auto module = std::make_unique<llvm::Module>("native-abi-test", context);
        forge::resolveNativeTarget().configureModule(*module);
        const forge::x86::ContextLayout execution(context, true, true, true, true, true, true);
        auto *storage = llvm::cast<llvm::GlobalVariable>(
            module->getOrInsertGlobal("execution", execution.type));
        storage->setInitializer(llvm::ConstantAggregateZero::get(execution.type));
        return module;
    }

    template <class Edit> std::string editedObservation(Edit edit) {
        llvm::LLVMContext context;
        llvm::SMDiagnostic diagnostic;
        const auto observation =
            llvm::parseAssemblyString(forge::nativeABIObservation(), diagnostic, context);
        check(observation != nullptr, "could not parse independent observation");
        edit(*observation);
        std::string text;
        llvm::raw_string_ostream output(text);
        observation->print(output, nullptr);
        return text;
    }

    std::string changedObservation(unsigned index) {
        return editedObservation([&](llvm::Module &observation) {
            auto *global = observation.getNamedGlobal("forge_native_layout_forge_rt_execution");
            auto *type = llvm::cast<llvm::ArrayType>(global->getValueType());
            llvm::SmallVector<llvm::Constant *> values;

            for (unsigned i = 0; i < type->getNumElements(); ++i) {
                auto *value =
                    llvm::cast<llvm::ConstantInt>(global->getInitializer()->getAggregateElement(i));
                values.push_back(llvm::ConstantInt::get(
                    value->getType(), value->getZExtValue() + (i == index ? 1 : 0)));
            }

            global->setInitializer(llvm::ConstantArray::get(type, values));
        });
    }

    void checkObservations() {
        llvm::LLVMContext context;
        auto module = executionModule(context);
        forge::validateNativeABI(*module);

        // C-produced size, alignment and the first field's offset, size and
        // alignment must each independently constrain the generated structure.
        for (unsigned index : {0U, 1U, 2U, 3U, 4U}) {
            const auto changed = changedObservation(index);
            rejected([&] { forge::validateNativeABI(*module, changed); },
                     "modified target-C layout observation was accepted");
        }

        rejected([&] { forge::validateNativeABI(*module, "not LLVM IR"); },
                 "invalid independent observation was accepted");
        module->setDataLayout("e-p:32:32-i64:64-n32-S64");
        rejected([&] { forge::validateNativeABI(*module); },
                 "incompatible native pointer representation was accepted");
    }

    void checkFieldShape() {
        llvm::LLVMContext context;
        llvm::Module module("wrong-native-pointer", context);
        forge::resolveNativeTarget().configureModule(module);
        auto *word = llvm::Type::getInt64Ty(context);
        auto *pointer = llvm::PointerType::getUnqual(context);
        auto *type =
            forge::nativeStruct(context, "forge_rt_image_region",
                                {word, word, word, llvm::Type::getInt32Ty(context), pointer});
        auto *storage = llvm::cast<llvm::GlobalVariable>(module.getOrInsertGlobal("region", type));
        storage->setConstant(true);
        storage->setInitializer(llvm::ConstantAggregateZero::get(type));
        rejected([&] { forge::validateNativeABI(module); },
                 "an integer substituted for a native pointer passed layout validation");
        rejected([&] { forge::nativeStruct(context, "forge_rt_image_region", {word}); },
                 "conflicting native structure construction was accepted");
    }

    void checkSignatures() {
        llvm::LLVMContext context;
        auto module = executionModule(context);
        auto *word = llvm::Type::getInt64Ty(context);
        auto *pointer = llvm::PointerType::getUnqual(context);
        auto *type =
            llvm::FunctionType::get(llvm::Type::getInt32Ty(context), {pointer, word, word}, false);
        auto *leave = llvm::Function::Create(type, llvm::GlobalValue::ExternalLinkage,
                                             "forge_rt_leave", *module);
        forge::validateNativeABI(*module);

        for (const auto attribute :
             {llvm::Attribute::getWithByRefType(context, word),
              llvm::Attribute::getWithPreallocatedType(context, word),
              llvm::Attribute::getWithStackAlignment(context, llvm::Align(16))}) {
            leave->addParamAttr(0, attribute);
            rejected([&] { forge::validateNativeABI(*module); },
                     "incompatible memory argument ABI attribute was accepted");
            leave->removeParamAttr(0, attribute.getKindAsEnum());
        }

        leave->setCallingConv(llvm::CallingConv::Fast);
        rejected([&] { forge::validateNativeABI(*module); },
                 "incompatible runtime helper calling convention was accepted");
        leave->eraseFromParent();

        auto *wrong =
            llvm::FunctionType::get(llvm::Type::getVoidTy(context), {pointer, word, word}, false);
        llvm::Function::Create(wrong, llvm::GlobalValue::ExternalLinkage, "forge_rt_leave",
                               *module);
        rejected([&] { forge::validateNativeABI(*module); },
                 "incompatible runtime helper return type was accepted");
    }

    void checkCallbacks() {
        llvm::LLVMContext context;
        auto module = executionModule(context);
        auto *pointer = llvm::PointerType::getUnqual(context);
        auto *type = llvm::FunctionType::get(llvm::Type::getVoidTy(context), {pointer}, false);
        auto *entry = llvm::Function::Create(type, llvm::GlobalValue::ExternalLinkage,
                                             "forge_process_entry", *module);
        forge::validateNativeABI(*module);

        for (const auto attribute : {llvm::Attribute::Nest, llvm::Attribute::SwiftSelf,
                                     llvm::Attribute::SwiftError, llvm::Attribute::SwiftAsync}) {
            entry->addParamAttr(0, attribute);
            rejected([&] { forge::validateNativeABI(*module); },
                     "incompatible callback argument register convention was accepted");
            entry->removeParamAttr(0, attribute);
        }

        entry->eraseFromParent();
        auto *wrong = llvm::FunctionType::get(llvm::Type::getInt64Ty(context), {pointer}, false);
        llvm::Function::Create(wrong, llvm::GlobalValue::ExternalLinkage, "forge_process_entry",
                               *module);
        rejected([&] { forge::validateNativeABI(*module); },
                 "incompatible entry callback return type was accepted");
    }

    void checkCallSites() {
        llvm::LLVMContext context;
        auto module = executionModule(context);
        llvm::IRBuilder<> ir(context);
        auto *type = llvm::FunctionType::get(
            ir.getInt32Ty(), {ir.getPtrTy(), ir.getInt64Ty(), ir.getInt64Ty()}, false);
        auto *leave = llvm::Function::Create(type, llvm::GlobalValue::ExternalLinkage,
                                             "forge_rt_leave", *module);
        auto *caller =
            llvm::Function::Create(llvm::FunctionType::get(ir.getVoidTy(), false),
                                   llvm::GlobalValue::ExternalLinkage, "caller", *module);
        ir.SetInsertPoint(llvm::BasicBlock::Create(context, "entry", caller));
        auto *call = ir.CreateCall(
            leave, {llvm::ConstantPointerNull::get(ir.getPtrTy()), ir.getInt64(1), ir.getInt64(2)});
        ir.CreateRetVoid();
        forge::validateNativeABI(*module);
        call->setCallingConv(llvm::CallingConv::Fast);
        rejected([&] { forge::validateNativeABI(*module); },
                 "runtime call convention disagreement passed through a correct declaration");
        call->setCallingConv(llvm::CallingConv::C);

        for (const auto attribute : {llvm::Attribute::SExt, llvm::Attribute::NoExt}) {
            call->addRetAttr(attribute);
            rejected(
                [&] { forge::validateNativeABI(*module); },
                "runtime call ABI attribute disagreement passed through a correct declaration");
            call->removeRetAttr(attribute);
        }

        call->addParamAttr(0, llvm::Attribute::Nest);
        rejected([&] { forge::validateNativeABI(*module); },
                 "runtime call register convention passed through a correct declaration");
    }

    void checkAttributePayloads() {
        llvm::LLVMContext context;
        auto module = executionModule(context);
        auto *word = llvm::Type::getInt64Ty(context);
        auto *type =
            llvm::FunctionType::get(llvm::Type::getInt32Ty(context),
                                    {llvm::PointerType::getUnqual(context), word, word}, false);
        auto *leave = llvm::Function::Create(type, llvm::GlobalValue::ExternalLinkage,
                                             "forge_rt_leave", *module);
        const auto observed = editedObservation([](llvm::Module &observation) {
            auto &context = observation.getContext();
            auto *reference = observation.getFunction("forge_rt_leave");
            reference->addParamAttr(
                0, llvm::Attribute::getWithByRefType(context, llvm::Type::getInt64Ty(context)));
            reference->addParamAttr(
                0, llvm::Attribute::getWithStackAlignment(context, llvm::Align(16)));
        });
        leave->addParamAttr(0, llvm::Attribute::getWithByRefType(context, word));
        leave->addParamAttr(0, llvm::Attribute::getWithStackAlignment(context, llvm::Align(16)));
        forge::validateNativeABI(*module, observed);
        leave->addParamAttr(
            0, llvm::Attribute::getWithByRefType(context, llvm::Type::getInt32Ty(context)));
        rejected([&] { forge::validateNativeABI(*module, observed); },
                 "different ABI type attribute payloads were accepted");
        leave->addParamAttr(0, llvm::Attribute::getWithByRefType(context, word));
        leave->addParamAttr(0, llvm::Attribute::getWithStackAlignment(context, llvm::Align(32)));
        rejected([&] { forge::validateNativeABI(*module, observed); },
                 "different ABI alignment attribute payloads were accepted");
    }

    void checkNativeContract() {
        const auto contract = forge::expectedNativeABIContract();
        check(!contract.empty() && contract.size() % sizeof(uint64_t) == 0,
              "native archive compatibility observation is absent");

#ifdef FORGE_TEST_NATIVE_ABI
        // This object uses the actual native runtime compiler and flags. The
        // expected bytes came from a separately target-compiled freestanding C probe.
        check(contract.size() == forge_test_native_contract_size,
              "native runtime compiler produced a different ABI contract size");
        check(std::memcmp(contract.data(), forge_test_native_contract, contract.size()) == 0,
              "native runtime definitions disagree with the independent target probe");
#endif
    }
} // namespace

int main() {
    try {
        checkObservations();
        checkFieldShape();
        checkSignatures();
        checkCallbacks();
        checkCallSites();
        checkAttributePayloads();
        checkNativeContract();
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
