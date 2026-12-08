#include "target/native_abi.h"
#include "analysis/analysis.h"
#include "diagnostic.h"
#include "lift/execution_context.h"
#include "lift/lift.h"
#include "target/configuration.h"

#include "forge/process.h"

#include "llvm/AsmParser/Parser.h"
#include "llvm/IR/Constants.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"
#include "llvm/Support/raw_ostream.h"

#include <cstring>
#include <filesystem>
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

    llvm::FunctionType *callbackType(const llvm::Module &observation, llvm::StringRef wrapper) {
        const auto *function = observation.getFunction(wrapper);
        check(function != nullptr, "callback witness is missing");

        for (const auto &block : *function) {
            for (const auto &instruction : block) {
                const auto *call = llvm::dyn_cast<llvm::CallBase>(&instruction);

                if (call && !call->getCalledFunction()) {
                    return call->getFunctionType();
                }
            }
        }

        throw std::runtime_error("callback witness has no indirect call");
    }

    llvm::Function *defineFunction(llvm::Module &module, llvm::FunctionType *type,
                                   llvm::StringRef name) {
        auto *function =
            llvm::Function::Create(type, llvm::GlobalValue::InternalLinkage, name, module);
        llvm::IRBuilder<> ir(llvm::BasicBlock::Create(module.getContext(), "entry", function));

        if (type->getReturnType()->isVoidTy()) {
            ir.CreateRetVoid();
        } else {
            ir.CreateRet(llvm::Constant::getNullValue(type->getReturnType()));
        }

        return function;
    }

    llvm::Constant *replacePrefixField(llvm::Constant *record, llvm::StructType *prefix,
                                       unsigned index, llvm::Constant *replacement) {
        auto *type = llvm::cast<llvm::StructType>(record->getType());
        llvm::SmallVector<llvm::Constant *> fields;

        for (unsigned i = 0; i < type->getNumElements(); ++i) {
            fields.push_back(record->getAggregateElement(i));
        }

        if (type == prefix) {
            fields[index] = replacement;
        } else {
            fields[0] = replacePrefixField(fields[0], prefix, index, replacement);
        }

        return llvm::ConstantStruct::get(type, fields);
    }

    struct ProcessModule {
        llvm::LLVMContext context;
        std::unique_ptr<llvm::Module> observation;
        std::unique_ptr<llvm::Module> module;
        llvm::StructType *prefix;
        llvm::Function *entry;
        llvm::GlobalVariable *descriptor;
        llvm::Function *accessor;

        ProcessModule(llvm::StringRef shape = "forge_rt_pe_artifact",
                      uint32_t version = FORGE_RT_PE_ARTIFACT_VERSION) {
            llvm::SMDiagnostic diagnostic;
            observation =
                llvm::parseAssemblyString(forge::nativeABIObservation(), diagnostic, context);
            check(observation != nullptr, "could not parse native process ABI observation");
            module = executionModule(context);
            forge::setNativeArtifactRole(*module, forge::NativeArtifactRole::Process);
            prefix = llvm::cast<llvm::StructType>(
                observation->getNamedGlobal("forge_native_shape_forge_rt_artifact")
                    ->getValueType());
            entry = defineFunction(*module, callbackType(*observation, "forge_probe_call_entry"),
                                   "renamable.process.entry");
            auto *type =
                observation->getNamedGlobal(("forge_native_shape_" + shape).str())->getValueType();
            auto *value = replacePrefixField(
                llvm::Constant::getNullValue(type), prefix, 0,
                llvm::ConstantInt::get(llvm::Type::getInt32Ty(context), version));
            value = replacePrefixField(value, prefix, prefix->getNumElements() - 1, entry);
            descriptor =
                llvm::cast<llvm::GlobalVariable>(module->getOrInsertGlobal("descriptor", type));
            descriptor->setLinkage(llvm::GlobalValue::PrivateLinkage);
            descriptor->setConstant(true);
            descriptor->setInitializer(value);
            accessor = llvm::Function::Create(
                observation->getFunction("forge_lifted_artifact")->getFunctionType(),
                llvm::GlobalValue::ExternalLinkage, "forge_lifted_artifact", *module);
            accessor->setDSOLocal(true);
            llvm::IRBuilder<> ir(llvm::BasicBlock::Create(context, "entry", accessor));
            ir.CreateRet(descriptor);
        }

        void replaceEntry(llvm::Constant *callback) {
            descriptor->setInitializer(replacePrefixField(descriptor->getInitializer(), prefix,
                                                          prefix->getNumElements() - 1, callback));
        }

        void replaceVersion(uint32_t version) {
            descriptor->setInitializer(replacePrefixField(
                descriptor->getInitializer(), prefix, 0,
                llvm::ConstantInt::get(llvm::Type::getInt32Ty(context), version)));
        }

        void replaceAccessor(llvm::FunctionType *type) {
            accessor->eraseFromParent();
            accessor = llvm::Function::Create(type, llvm::GlobalValue::ExternalLinkage,
                                              "forge_lifted_artifact", *module);
            llvm::IRBuilder<> ir(llvm::BasicBlock::Create(context, "entry", accessor));

            if (type->getReturnType()->isPointerTy()) {
                ir.CreateRet(descriptor);
            } else {
                ir.CreateRet(llvm::Constant::getNullValue(type->getReturnType()));
            }
        }

        llvm::CallInst *callHelper(llvm::StringRef name, llvm::Value *callback = nullptr,
                                   llvm::BasicBlock *block = nullptr) {
            const auto *reference = observation->getFunction(name);
            check(reference != nullptr, "runtime helper observation is missing");
            llvm::IRBuilder<> ir((block ? block : &entry->getEntryBlock())->getTerminator());
            llvm::SmallVector<llvm::Value *> arguments;

            for (auto *parameter : reference->getFunctionType()->params()) {
                arguments.push_back(llvm::Constant::getNullValue(parameter));
            }

            if (callback) {
                arguments.back() = callback;
            }

            return ir.CreateCall(module->getOrInsertFunction(name, reference->getFunctionType()),
                                 arguments);
        }
    };

    void optimize(llvm::Module &module) {
        llvm::LoopAnalysisManager loops;
        llvm::FunctionAnalysisManager functions;
        llvm::CGSCCAnalysisManager calls;
        llvm::ModuleAnalysisManager modules;
        llvm::PassBuilder builder;
        builder.registerModuleAnalyses(modules);
        builder.registerCGSCCAnalyses(calls);
        builder.registerFunctionAnalyses(functions);
        builder.registerLoopAnalyses(loops);
        builder.crossRegisterProxies(loops, functions, calls, modules);
        auto pipeline = builder.buildPerModuleDefaultPipeline(llvm::OptimizationLevel::O2);
        pipeline.run(module, modules);
        check(!llvm::verifyModule(module, &llvm::errs()),
              "optimized ABI fixture is not valid LLVM");
    }

    void rejectBeforeAndAfterOptimization(ProcessModule &fixture, const char *message) {
        check(!llvm::verifyModule(*fixture.module, &llvm::errs()),
              "negative ABI fixture is not valid LLVM");
        rejected(
            [&] { forge::validateNativeABI(*fixture.module, forge::NativeArtifactRole::Process); },
            message);
        optimize(*fixture.module);
        rejected(
            [&] { forge::validateNativeABI(*fixture.module, forge::NativeArtifactRole::Process); },
            message);
    }

    void checkArtifactForms() {
        const std::pair<llvm::StringRef, uint32_t> forms[] = {
            {"forge_rt_artifact", FORGE_RT_ARTIFACT_VERSION},
            {"forge_rt_named_artifact", FORGE_RT_NAMED_ARTIFACT_VERSION},
            {"forge_rt_crt_artifact", FORGE_RT_CRT_ARTIFACT_VERSION},
            {"forge_rt_function_import_artifact", FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION},
            {"forge_rt_pe_artifact", FORGE_RT_PE_ARTIFACT_VERSION},
            {"forge_rt_protection_artifact", FORGE_RT_PROTECTION_ARTIFACT_VERSION},
            {"forge_rt_query_header_artifact", FORGE_RT_QUERY_HEADER_ARTIFACT_VERSION},
            {"forge_rt_loader_pages_artifact", FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION}};

        for (const auto &[shape, version] : forms) {
            ProcessModule fixture(shape, version);
            auto *zero = llvm::ConstantInt::get(llvm::Type::getInt32Ty(fixture.context), 0);
            llvm::Constant *indices[] = {zero, zero};
            auto *prefix = llvm::ConstantExpr::getInBoundsGetElementPtr(
                fixture.descriptor->getValueType(), fixture.descriptor, indices);
            fixture.accessor->getEntryBlock().getTerminator()->setOperand(0, prefix);
            forge::validateNativeABI(*fixture.module);
            optimize(*fixture.module);
            forge::validateNativeABI(*fixture.module, forge::NativeArtifactRole::Process);
        }

        // An unused spelling is not a runtime binding. The descriptor's renamed
        // implementation is authoritative even when an unrelated decoy exists.
        ProcessModule fixture;
        defineFunction(*fixture.module,
                       llvm::FunctionType::get(llvm::Type::getInt64Ty(fixture.context), false),
                       "forge_process_entry");
        forge::validateNativeABI(*fixture.module);
        optimize(*fixture.module);
        forge::validateNativeABI(*fixture.module);

        llvm::LLVMContext context;
        auto standalone = executionModule(context);
        forge::validateNativeABI(*standalone);
        optimize(*standalone);
        forge::validateNativeABI(*standalone);
    }

    void checkAccessorContracts() {
        for (unsigned fault = 0; fault < 8; ++fault) {
            ProcessModule fixture;
            auto &context = fixture.context;
            auto *pointer = llvm::PointerType::getUnqual(context);

            switch (fault) {
            case 0:
                fixture.replaceAccessor(
                    llvm::FunctionType::get(llvm::Type::getInt64Ty(context), false));
                break;
            case 1:
                fixture.replaceAccessor(llvm::FunctionType::get(pointer, pointer, false));
                break;
            case 2:
                fixture.replaceAccessor(llvm::FunctionType::get(pointer, true));
                break;
            case 3:
                fixture.accessor->setCallingConv(llvm::CallingConv::Fast);
                break;
            case 4:
                fixture.accessor->deleteBody();
                break;
            case 5:
                fixture.accessor->setLinkage(llvm::GlobalValue::InternalLinkage);
                break;
            case 6:
                fixture.accessor->eraseFromParent();
                break;
            case 7:
                fixture.accessor->addRetAttr(llvm::Attribute::InReg);
                break;
            }

            rejectBeforeAndAfterOptimization(fixture, "incompatible process accessor was accepted");
        }

        ProcessModule lostRole;
        optimize(*lostRole.module);
        lostRole.module->getFunction("forge_lifted_artifact")->eraseFromParent();
        auto *target = lostRole.module->getModuleFlag("forge.native.target");
        lostRole.module->eraseNamedMetadata(lostRole.module->getModuleFlagsMetadata());
        lostRole.module->addModuleFlag(llvm::Module::Error, "forge.native.target", target);
        forge::resolveNativeTarget().validateModule(*lostRole.module);
        rejected(
            [&] { forge::validateNativeABI(*lostRole.module, forge::NativeArtifactRole::Process); },
            "optimizer removal of both accessor and process role lost the original contract");
    }

    void checkDescriptorBindings() {
        for (unsigned fault = 0; fault < 6; ++fault) {
            ProcessModule fixture("forge_rt_loader_pages_artifact",
                                  FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION);

            switch (fault) {
            case 0:
                fixture.replaceVersion(99);
                break;
            case 1:
                fixture.replaceVersion(FORGE_RT_PE_ARTIFACT_VERSION);
                break;
            case 2:
                fixture.accessor->getEntryBlock().getTerminator()->setOperand(
                    0,
                    llvm::ConstantPointerNull::get(llvm::PointerType::getUnqual(fixture.context)));
                break;
            case 3:
                fixture.descriptor->setConstant(false);
                break;
            case 4:
                fixture.descriptor->setAlignment(llvm::Align(1));
                break;
            case 5: {
                auto *word = llvm::Type::getInt64Ty(fixture.context);
                auto *unrelated = llvm::cast<llvm::GlobalVariable>(
                    fixture.module->getOrInsertGlobal("unrelated.object", word));
                unrelated->setLinkage(llvm::GlobalValue::PrivateLinkage);
                unrelated->setConstant(true);
                unrelated->setInitializer(
                    llvm::ConstantInt::get(word, FORGE_RT_PE_ARTIFACT_VERSION));
                fixture.accessor->getEntryBlock().getTerminator()->setOperand(0, unrelated);
                break;
            }
            }

            // GlobalOpt may legitimately make unused writable storage constant
            // or increase its alignment; those two cases constrain original IR.
            if (fault == 3 || fault == 4) {
                rejected([&] { forge::validateNativeABI(*fixture.module); },
                         "incompatible descriptor storage was accepted");
            } else {
                rejectBeforeAndAfterOptimization(fixture,
                                                 "incompatible bound descriptor was accepted");
            }
        }
    }

    void checkActualEntryBindings() {
        for (unsigned fault = 0; fault < 6; ++fault) {
            ProcessModule fixture;
            fixture.entry->setName("forge_process_entry");
            auto *pointer = llvm::PointerType::getUnqual(fixture.context);

            if (fault == 0 || fault == 1) {
                auto *type =
                    fault == 0
                        ? llvm::FunctionType::get(llvm::Type::getInt64Ty(fixture.context), pointer,
                                                  false)
                        : llvm::FunctionType::get(llvm::Type::getVoidTy(fixture.context),
                                                  llvm::Type::getInt64Ty(fixture.context), false);
                fixture.replaceEntry(defineFunction(*fixture.module, type, "wrong.actual.entry"));
            } else if (fault == 2) {
                fixture.entry->setCallingConv(llvm::CallingConv::Fast);
            } else if (fault == 3) {
                fixture.entry->addParamAttr(0, llvm::Attribute::Nest);
            } else if (fault == 4) {
                fixture.replaceEntry(llvm::ConstantPointerNull::get(pointer));
            } else {
                auto *unresolved = llvm::Function::Create(fixture.entry->getFunctionType(),
                                                          llvm::GlobalValue::ExternalLinkage,
                                                          "unresolved.entry", *fixture.module);
                fixture.replaceEntry(unresolved);
            }

            rejectBeforeAndAfterOptimization(
                fixture,
                "descriptor's actual entry was accepted because a correctly named decoy exists");
        }
    }

    llvm::Value *callbackChoice(ProcessModule &fixture, llvm::Function *first,
                                llvm::Function *second, bool usePhi) {
        auto &entry = fixture.entry->getEntryBlock();
        llvm::IRBuilder<> ir(entry.getTerminator());
        auto *condition = ir.CreateIsNotNull(fixture.entry->getArg(0));

        if (!usePhi) {
            return ir.CreateSelect(condition, first, second);
        }

        entry.getTerminator()->eraseFromParent();
        auto *left = llvm::BasicBlock::Create(fixture.context, "left", fixture.entry);
        auto *right = llvm::BasicBlock::Create(fixture.context, "right", fixture.entry);
        auto *join = llvm::BasicBlock::Create(fixture.context, "join", fixture.entry);
        ir.SetInsertPoint(&entry);
        ir.CreateCondBr(condition, left, right);
        ir.SetInsertPoint(left);
        ir.CreateBr(join);
        ir.SetInsertPoint(right);
        ir.CreateBr(join);
        ir.SetInsertPoint(join);
        auto *choice = ir.CreatePHI(first->getType(), 2);
        choice->addIncoming(first, left);
        choice->addIncoming(second, right);
        ir.CreateRetVoid();
        return choice;
    }

    void checkServiceCallbackBindings() {
        const std::pair<llvm::StringRef, llvm::StringRef> consumers[] = {
            {"forge_rt_msvcrt_initterm", "forge_probe_call_initializer"},
            {"forge_rt_msvcrt_cexit", "forge_probe_call_termination"},
            {"forge_rt_msvcrt_exit", "forge_probe_call_termination"}};

        for (const auto &[helper, witness] : consumers) {
            for (bool usePhi : {false, true}) {
                ProcessModule fixture;
                auto *type = callbackType(*fixture.observation, witness);
                auto *first = defineFunction(*fixture.module, type, "actual.dispatch");
                auto *second = defineFunction(*fixture.module, type, "actual.fault");
                auto *choice = callbackChoice(fixture, first, second, usePhi);
                fixture.callHelper(helper, choice, &fixture.entry->back());
                forge::validateNativeABI(*fixture.module);
                optimize(*fixture.module);
                forge::validateNativeABI(*fixture.module);
            }

            for (unsigned fault = 0; fault < 5; ++fault) {
                ProcessModule fixture;
                auto *type = callbackType(*fixture.observation, witness);
                auto *dispatch = defineFunction(*fixture.module, type, "actual.dispatch");
                llvm::Value *binding = dispatch;

                if (fault == 0) {
                    auto *wrong = defineFunction(
                        *fixture.module,
                        llvm::FunctionType::get(llvm::Type::getVoidTy(fixture.context), false),
                        "wrong.actual.dispatch");
                    binding = callbackChoice(fixture, dispatch, wrong, true);
                } else if (fault == 1) {
                    dispatch->setCallingConv(llvm::CallingConv::Fast);
                } else if (fault == 2) {
                    dispatch->addParamAttr(0, llvm::Attribute::SwiftSelf);
                } else if (fault == 3) {
                    binding = llvm::ConstantPointerNull::get(
                        llvm::PointerType::getUnqual(fixture.context));
                } else {
                    dispatch->deleteBody();
                    dispatch->setLinkage(llvm::GlobalValue::ExternalLinkage);
                }

                fixture.callHelper(helper, binding, &fixture.entry->back());
                rejectBeforeAndAfterOptimization(
                    fixture, "incompatible bound service callback was accepted");
            }
        }

        // onexit's optional target is a guest integer, not a native callback.
        ProcessModule optional;
        optional.callHelper("forge_rt_msvcrt_onexit");
        forge::validateNativeABI(*optional.module);
        optimize(*optional.module);
        forge::validateNativeABI(*optional.module);
    }

    void checkEscapingHelpers() {
        ProcessModule fixture;
        const auto *reference = fixture.observation->getFunction("forge_rt_leave");
        auto helper =
            fixture.module->getOrInsertFunction(reference->getName(), reference->getFunctionType());
        auto *pointer = llvm::PointerType::getUnqual(fixture.context);
        auto *storage = llvm::cast<llvm::GlobalVariable>(
            fixture.module->getOrInsertGlobal("escaping.runtime.helper", pointer));
        storage->setInitializer(llvm::cast<llvm::Constant>(helper.getCallee()));
        llvm::IRBuilder<> ir(fixture.entry->getEntryBlock().getTerminator());
        auto *loaded = ir.CreateLoad(pointer, storage);
        loaded->setVolatile(true);
        auto *wrongType = llvm::FunctionType::get(ir.getVoidTy(), pointer, false);
        ir.CreateCall(wrongType, loaded, llvm::ConstantPointerNull::get(pointer));
        rejectBeforeAndAfterOptimization(
            fixture, "escaping runtime helper concealed an incompatible indirect call");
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
        ProcessModule fixture;
        auto *entry = fixture.entry;
        forge::validateNativeABI(*fixture.module);

        for (const auto attribute : {llvm::Attribute::Nest, llvm::Attribute::SwiftSelf,
                                     llvm::Attribute::SwiftError, llvm::Attribute::SwiftAsync}) {
            entry->addParamAttr(0, attribute);
            rejected([&] { forge::validateNativeABI(*fixture.module); },
                     "incompatible callback argument register convention was accepted");
            entry->removeParamAttr(0, attribute);
        }

        auto *wrong =
            llvm::FunctionType::get(llvm::Type::getInt64Ty(fixture.context),
                                    {llvm::PointerType::getUnqual(fixture.context)}, false);
        fixture.replaceEntry(defineFunction(*fixture.module, wrong, "wrong.bound.entry"));
        rejected([&] { forge::validateNativeABI(*fixture.module); },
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

    std::unique_ptr<llvm::Module> checkedFunction(const std::filesystem::path &fixture,
                                                  llvm::LLVMContext &context) {
        forge::AnalyzedImage analysis(
            std::make_unique<forge::ParsedImage>(forge::InputFile(fixture),
                                                 forge::ParsePolicy::FunctionAnalysis),
            forge::DebugInfo::Omit);
        return forge::generateIR(analysis,
                                 {0x1000, forge::EntryMode::WindowsX64I64Pair, std::nullopt, true,
                                  true, forge::LiftOutput::Function},
                                 context);
    }

    void checkCheckedForms(const std::filesystem::path &fixtures) {
        for (const auto *name : {"add.exe", "image-ranges-8.exe"}) {
            llvm::LLVMContext context;
            auto module = checkedFunction(fixtures / name, context);
            check(forge::nativeArtifactRole(*module) == forge::NativeArtifactRole::CheckedFunction,
                  "checked emission did not retain its native artifact role");
            forge::validateNativeABI(*module, forge::NativeArtifactRole::CheckedFunction);
            optimize(*module);
            forge::validateNativeABI(*module, forge::NativeArtifactRole::CheckedFunction);
        }
    }

    void checkCheckedAccessors(const std::filesystem::path &fixtures) {
        for (unsigned scenario = 0; scenario != 3; ++scenario) {
            llvm::LLVMContext context;
            auto module = checkedFunction(fixtures / "add.exe", context);
            auto *accessor = module->getFunction("forge_lifted_image");
            check(accessor != nullptr, "checked fixture did not define its image accessor");

            if (scenario == 0) {
                accessor->deleteBody();
            } else if (scenario == 1) {
                accessor->setName("unpublished.image.accessor");
            } else {
                accessor->setLinkage(llvm::GlobalValue::InternalLinkage);
            }

            rejected(
                [&] {
                    forge::validateNativeABI(*module, forge::NativeArtifactRole::CheckedFunction);
                },
                "checked function was admitted without its public accessor definition");
            optimize(*module);
            rejected(
                [&] {
                    forge::validateNativeABI(*module, forge::NativeArtifactRole::CheckedFunction);
                },
                "optimized checked function was admitted without its public accessor definition");
        }
    }
} // namespace

int main(int argc, char **argv) {
    try {
        check(argc == 2, "expected the generated fixture directory");
        checkObservations();
        checkFieldShape();
        checkSignatures();
        checkCallbacks();
        checkCallSites();
        checkAttributePayloads();
        checkArtifactForms();
        checkAccessorContracts();
        checkDescriptorBindings();
        checkActualEntryBindings();
        checkServiceCallbackBindings();
        checkEscapingHelpers();
        checkNativeContract();
        checkCheckedForms(argv[1]);
        checkCheckedAccessors(argv[1]);
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
