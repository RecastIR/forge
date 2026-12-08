#include "target/native_abi.h"

#include "diagnostic.h"
#include "forge/native_abi_ir.h"

#include "llvm/ADT/SmallPtrSet.h"
#include "llvm/ADT/SmallVector.h"
#include "llvm/ADT/Twine.h"
#include "llvm/AsmParser/Parser.h"
#include "llvm/IR/Constants.h"
#include "llvm/IR/DataLayout.h"
#include "llvm/IR/DerivedTypes.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/GlobalAlias.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Operator.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"

#include <optional>

namespace forge {
    namespace {
        constexpr llvm::StringLiteral nativePrefix = "forge.native.";
        constexpr llvm::StringLiteral artifactRoleFlag = "forge.native.artifact";

        [[noreturn]] void reject(const llvm::Twine &message) {
            throw InspectionError(("Native ABI mismatch: " + message).str(),
                                  FailureCode::VerificationFailed);
        }

        std::unique_ptr<llvm::Module> parseObservation(llvm::StringRef text,
                                                       llvm::LLVMContext &context) {
            llvm::SMDiagnostic diagnostic;
            auto module = llvm::parseAssemblyString(text, diagnostic, context);

            if (!module) {
                reject("invalid target-compiled observation: " + diagnostic.getMessage());
            }

            return module;
        }

        llvm::SmallVector<uint64_t> observationValues(const llvm::Module &module,
                                                      llvm::StringRef name) {
            const auto *global = module.getNamedGlobal(name);

            if (!global || !global->isConstant() || !global->hasInitializer()) {
                reject("missing constant observation " + name);
            }

            const auto *array = llvm::dyn_cast<llvm::ArrayType>(global->getValueType());

            if (!array || !array->getElementType()->isIntegerTy(64)) {
                reject("invalid observation representation " + name);
            }

            llvm::SmallVector<uint64_t> values;

            for (uint64_t i = 0; i < array->getNumElements(); ++i) {
                const auto *value = llvm::dyn_cast_or_null<llvm::ConstantInt>(
                    global->getInitializer()->getAggregateElement(static_cast<unsigned>(i)));

                if (!value) {
                    reject("noninteger observation " + name);
                }

                values.push_back(value->getZExtValue());
            }

            return values;
        }

        bool sameShape(const llvm::Type *left, const llvm::Type *right) {
            if (left->getTypeID() != right->getTypeID()) {
                return false;
            }

            if (left->isIntegerTy()) {
                return left->getIntegerBitWidth() == right->getIntegerBitWidth();
            }

            if (const auto *pointer = llvm::dyn_cast<llvm::PointerType>(left)) {
                return pointer->getAddressSpace() ==
                       llvm::cast<llvm::PointerType>(right)->getAddressSpace();
            }

            if (const auto *array = llvm::dyn_cast<llvm::ArrayType>(left)) {
                const auto *other = llvm::cast<llvm::ArrayType>(right);
                return array->getNumElements() == other->getNumElements() &&
                       sameShape(array->getElementType(), other->getElementType());
            }

            if (const auto *structure = llvm::dyn_cast<llvm::StructType>(left)) {
                const auto *other = llvm::cast<llvm::StructType>(right);

                if (structure->isOpaque() || other->isOpaque() ||
                    structure->isPacked() != other->isPacked() ||
                    structure->getNumElements() != other->getNumElements()) {
                    return false;
                }

                for (unsigned i = 0; i < structure->getNumElements(); ++i) {
                    if (!sameShape(structure->getElementType(i), other->getElementType(i))) {
                        return false;
                    }
                }

                return true;
            }

            return left->isVoidTy();
        }

        void checkStructure(llvm::StructType &type, const llvm::DataLayout &layout,
                            const llvm::Module &observation, llvm::StringRef name) {
            const auto values =
                observationValues(observation, ("forge_native_layout_" + name).str());
            const auto *shape = observation.getNamedGlobal(("forge_native_shape_" + name).str());

            if (!shape || !sameShape(&type, shape->getValueType()) ||
                values.size() != 2 + 3 * type.getNumElements()) {
                reject("field types disagree for " + name);
            }

            const auto *native = layout.getStructLayout(&type);

            if (values[0] != native->getSizeInBytes() ||
                values[1] != layout.getABITypeAlign(&type).value()) {
                reject("size or alignment disagrees for " + name);
            }

            for (unsigned i = 0; i < type.getNumElements(); ++i) {
                auto *field = type.getElementType(i);

                if (values[2 + 3 * i] != native->getElementOffset(i) ||
                    values[3 + 3 * i] != layout.getTypeAllocSize(field).getFixedValue() ||
                    values[4 + 3 * i] != layout.getABITypeAlign(field).value()) {
                    reject("field " + llvm::Twine(i) + " offset/size/alignment disagrees for " +
                           name);
                }
            }
        }

        bool sameFunctionShape(const llvm::FunctionType *type, const llvm::FunctionType *other) {
            if (type->isVarArg() != other->isVarArg() ||
                type->getNumParams() != other->getNumParams() ||
                !sameShape(type->getReturnType(), other->getReturnType())) {
                return false;
            }

            for (unsigned i = 0; i < type->getNumParams(); ++i) {
                if (!sameShape(type->getParamType(i), other->getParamType(i))) {
                    return false;
                }
            }

            return true;
        }

        bool sameABIAttribute(llvm::Attribute actual, llvm::Attribute expected) {
            if (!actual.isValid() || !expected.isValid()) {
                return actual.isValid() == expected.isValid();
            }

            if (actual.isTypeAttribute()) {
                return sameShape(actual.getValueAsType(), expected.getValueAsType());
            }

            if (actual.isIntAttribute()) {
                return actual.getValueAsInt() == expected.getValueAsInt();
            }

            return actual.getKindAsEnum() == expected.getKindAsEnum();
        }

        template <class Callable, class Reference>
        bool sameSignature(const Callable &function, const Reference &reference) {
            const auto *type = function.getFunctionType();

            if (function.getCallingConv() != reference.getCallingConv() ||
                !sameFunctionShape(type, reference.getFunctionType())) {
                return false;
            }

            // These attributes alter physical ABI lowering. Inferred value/memory
            // facts such as noundef/captures need not match generated declarations.
            const auto attrs = function.getAttributes();
            const auto expected = reference.getAttributes();

            for (const auto attribute :
                 {llvm::Attribute::SExt, llvm::Attribute::ZExt, llvm::Attribute::NoExt,
                  llvm::Attribute::InReg, llvm::Attribute::StructRet, llvm::Attribute::ByVal,
                  llvm::Attribute::ByRef, llvm::Attribute::InAlloca, llvm::Attribute::Preallocated,
                  llvm::Attribute::Nest, llvm::Attribute::SwiftSelf, llvm::Attribute::SwiftError,
                  llvm::Attribute::SwiftAsync, llvm::Attribute::StackAlignment}) {
                if (!sameABIAttribute(attrs.getRetAttr(attribute),
                                      expected.getRetAttr(attribute))) {
                    return false;
                }

                for (unsigned i = 0; i < type->getNumParams(); ++i) {
                    if (!sameABIAttribute(attrs.getParamAttr(i, attribute),
                                          expected.getParamAttr(i, attribute))) {
                        return false;
                    }
                }
            }

            return true;
        }

        const llvm::CallBase &callbackReference(const llvm::Module &observation,
                                                llvm::StringRef wrapper) {
            const auto *reference = observation.getFunction(wrapper);
            const llvm::CallBase *result = nullptr;

            if (reference) {
                for (const auto &instruction : llvm::instructions(reference)) {
                    const auto *call = llvm::dyn_cast<llvm::CallBase>(&instruction);

                    if (call && !call->getCalledFunction()) {
                        if (result) {
                            reject("ambiguous callback observation " + wrapper);
                        }

                        result = call;
                    }
                }
            }

            if (!result) {
                reject("missing callback observation " + wrapper);
            }

            return *result;
        }

        // Current emission uses local definitions, optionally selected by a
        // guard. Optimization may rename/merge those definitions or turn a select
        // into a PHI. No arbitrary load or indirect points-to inference is needed.
        const llvm::Value *transparentPointer(const llvm::Value *value) {
            if (const auto *alias = llvm::dyn_cast<llvm::GlobalAlias>(value)) {
                if (!alias->hasLocalLinkage()) {
                    reject("interposable native binding alias " + alias->getName());
                }

                return alias->getAliasee();
            }

            if (const auto *gep = llvm::dyn_cast<llvm::GEPOperator>(value)) {
                if (!gep->hasAllZeroIndices()) {
                    reject("native binding uses a nonzero address adjustment");
                }

                return gep->getPointerOperand();
            }

            if (const auto *operation = llvm::dyn_cast<llvm::Operator>(value);
                operation && operation->getOpcode() == llvm::Instruction::BitCast) {
                return operation->getOperand(0);
            }

            return value;
        }

        void checkCallbackBinding(const llvm::Value &binding, const llvm::CallBase &reference,
                                  const llvm::Module &module, llvm::StringRef role) {
            llvm::SmallVector<const llvm::Value *> pending{&binding};
            llvm::SmallPtrSet<const llvm::Value *, 16> visited;
            bool foundDefinition = false;

            while (!pending.empty()) {
                const auto *value = pending.pop_back_val();

                if (!value) {
                    reject(role + " callback binding is unresolved");
                }

                if (!visited.insert(value).second) {
                    continue;
                }

                if (!sameShape(value->getType(), reference.getCalledOperand()->getType())) {
                    reject(role + " callback pointer representation disagrees");
                }

                if (const auto *function = llvm::dyn_cast<llvm::Function>(value)) {
                    if (function->getParent() != &module || function->isDeclaration() ||
                        !function->hasLocalLinkage() || !sameSignature(*function, reference)) {
                        reject(role + " callback binding is not a compatible local definition: " +
                               function->getName());
                    }

                    foundDefinition = true;
                } else if (const auto *select = llvm::dyn_cast<llvm::SelectInst>(value)) {
                    pending.append({select->getTrueValue(), select->getFalseValue()});
                } else if (const auto *phi = llvm::dyn_cast<llvm::PHINode>(value)) {
                    for (const auto &incoming : phi->incoming_values()) {
                        pending.push_back(incoming.get());
                    }
                } else if (const auto *freeze = llvm::dyn_cast<llvm::FreezeInst>(value)) {
                    pending.push_back(freeze->getOperand(0));
                } else {
                    const auto *underlying = transparentPointer(value);

                    if (underlying == value) {
                        reject(role + " callback binding is null, unresolved or unsupported");
                    }

                    pending.push_back(underlying);
                }
            }

            if (!foundDefinition) {
                reject(role + " callback binding has no native definition");
            }
        }

        struct PointerOperand {
            llvm::StringRef helper;
            unsigned index;
        };

        PointerOperand pointerOperand(const llvm::Module &observation, llvm::StringRef wrapper,
                                      llvm::StringRef pointer) {
            const auto *function = observation.getFunction(wrapper);
            const auto *global = observation.getNamedGlobal(pointer);
            std::optional<PointerOperand> result;

            if (function && global) {
                for (const auto &instruction : llvm::instructions(function)) {
                    const auto *call = llvm::dyn_cast<llvm::CallBase>(&instruction);

                    if (!call || !call->getCalledFunction()) {
                        continue;
                    }

                    for (unsigned index = 0; index < call->arg_size(); ++index) {
                        const auto *load =
                            llvm::dyn_cast<llvm::LoadInst>(call->getArgOperand(index));

                        if (load && load->getPointerOperand() == global) {
                            if (result) {
                                reject("ambiguous native pointer operand observation " + wrapper);
                            }

                            result = {call->getCalledFunction()->getName(), index};
                        }
                    }
                }
            }

            if (!result) {
                reject("missing native pointer operand observation " + wrapper);
            }

            return *result;
        }

        struct CallbackOperand {
            PointerOperand operand;
            const llvm::CallBase *signature;
        };

        CallbackOperand callbackOperand(const llvm::Module &observation, llvm::StringRef wrapper,
                                        llvm::StringRef pointer, llvm::StringRef signature) {
            return {pointerOperand(observation, wrapper, pointer),
                    &callbackReference(observation, signature)};
        }

        llvm::SmallVector<const llvm::CallBase *> nativeCalls(const llvm::Function &function,
                                                              const llvm::Function &reference) {
            llvm::SmallVector<const llvm::Value *> pending{&function};
            llvm::SmallPtrSet<const llvm::Value *, 8> visited;
            llvm::SmallVector<const llvm::CallBase *> calls;

            while (!pending.empty()) {
                const auto *value = pending.pop_back_val();

                if (!value) {
                    reject("native callable binding is unresolved");
                }

                if (!visited.insert(value).second) {
                    continue;
                }

                for (const auto &use : value->uses()) {
                    const auto *user = use.getUser();
                    const auto *call = llvm::dyn_cast<llvm::CallBase>(user);

                    if (!call) {
                        if (transparentPointer(user) != value) {
                            reject("unsupported escaping runtime helper binding " +
                                   function.getName());
                        }

                        pending.push_back(user);
                        continue;
                    }

                    if (!call->isCallee(&use) || !sameSignature(*call, reference)) {
                        reject("runtime call-site signature or binding disagrees for " +
                               function.getName());
                    }

                    calls.push_back(call);
                }
            }

            return calls;
        }

        void checkRuntimeUses(const llvm::Function &function, const llvm::Function &reference,
                              llvm::ArrayRef<CallbackOperand> callbacks) {
            for (const auto *call : nativeCalls(function, reference)) {
                for (const auto &callback : callbacks) {
                    if (function.getName() == callback.operand.helper) {
                        checkCallbackBinding(*call->getArgOperand(callback.operand.index),
                                             *callback.signature, *function.getParent(),
                                             callback.operand.helper);
                    }
                }
            }
        }

        const llvm::GlobalVariable &descriptorStorage(const llvm::Value *value) {
            llvm::SmallPtrSet<const llvm::Value *, 8> visited;

            while (value && visited.insert(value).second) {
                if (const auto *global = llvm::dyn_cast<llvm::GlobalVariable>(value)) {
                    if (!global->hasLocalLinkage() || !global->isConstant() ||
                        !global->hasInitializer() || global->isExternallyInitialized() ||
                        global->isThreadLocal()) {
                        reject("artifact accessor requires immutable local descriptor storage");
                    }

                    return *global;
                }

                const auto *underlying = transparentPointer(value);

                if (underlying == value) {
                    break;
                }

                value = underlying;
            }

            reject("artifact accessor does not return a supported constant descriptor");
        }

        const llvm::Constant &constantField(const llvm::Constant &record, uint64_t offset,
                                            const llvm::DataLayout &layout) {
            auto *type = llvm::dyn_cast<llvm::StructType>(record.getType());

            if (!type || type->isOpaque() || !type->isSized()) {
                reject("artifact field does not address a complete native record");
            }

            const auto size = layout.getTypeAllocSize(type);

            if (size.isScalable() || offset >= size.getFixedValue()) {
                reject("artifact field does not address a fixed native record");
            }

            const auto *structure = layout.getStructLayout(type);
            const auto index = structure->getElementContainingOffset(offset);
            const auto fieldOffset = structure->getElementOffset(index);
            const auto *field = record.getAggregateElement(index);

            if (!field) {
                reject("artifact field has no constant initializer");
            }

            if (field->getType()->isStructTy()) {
                return constantField(*field, offset - fieldOffset, layout);
            }

            if (fieldOffset != offset) {
                reject("artifact field points inside a native value");
            }

            return *field;
        }

        llvm::StringRef descriptorType(const llvm::Module &observation, uint64_t version) {
            constexpr llvm::StringLiteral prefix = "forge_native_artifact_version_";
            llvm::StringRef result;

            for (const auto &global : observation.globals()) {
                if (!global.getName().starts_with(prefix)) {
                    continue;
                }

                const auto values = observationValues(observation, global.getName());

                if (values.size() != 1) {
                    reject("invalid artifact version observation");
                }

                if (values.front() == version) {
                    if (!result.empty()) {
                        reject("ambiguous artifact version observation");
                    }

                    result = global.getName().drop_front(prefix.size());
                }
            }

            if (result.empty()) {
                reject("unsupported generated artifact version " + llvm::Twine(version));
            }

            return result;
        }

        void checkArtifact(const llvm::Module &module, const llvm::Module &observation) {
            constexpr llvm::StringLiteral name = "forge_lifted_artifact";
            const auto *accessor = module.getFunction(name);
            const auto *reference = observation.getFunction(name);

            if (!accessor || !reference || !sameSignature(*accessor, *reference) ||
                !sameShape(accessor->getType(), reference->getType()) ||
                !accessor->hasExternalLinkage() || accessor->isDeclaration() ||
                accessor->size() != 1) {
                reject("process artifact requires the defined external C artifact accessor");
            }

            const auto *returned =
                llvm::dyn_cast<llvm::ReturnInst>(accessor->back().getTerminator());

            if (!returned || !returned->getReturnValue()) {
                reject("artifact accessor must return its immutable descriptor");
            }

            for (const auto &instruction : accessor->front()) {
                if (!llvm::isa<llvm::ReturnInst, llvm::GetElementPtrInst, llvm::BitCastInst>(
                        instruction)) {
                    reject("artifact accessor contains unsupported computation");
                }
            }

            const auto &storage = descriptorStorage(returned->getReturnValue());
            const auto &layout = module.getDataLayout();
            const auto fields =
                observationValues(observation, "forge_native_artifact_binding_offsets");

            if (storage.getParent() != &module || fields.size() != 2) {
                reject("invalid artifact binding observations");
            }

            const auto &descriptor = *storage.getInitializer();
            const auto *version =
                llvm::dyn_cast<llvm::ConstantInt>(&constantField(descriptor, fields[0], layout));
            auto *type = llvm::dyn_cast<llvm::StructType>(descriptor.getType());

            if (!version || version->getBitWidth() > 64 || !type) {
                reject("artifact descriptor version is not a constant native scalar");
            }

            checkStructure(*type, layout, observation,
                           descriptorType(observation, version->getZExtValue()));

            if (storage.getAlign() && *storage.getAlign() < layout.getABITypeAlign(type)) {
                reject("artifact descriptor storage has insufficient native alignment");
            }

            checkCallbackBinding(constantField(descriptor, fields[1], layout),
                                 callbackReference(observation, "forge_probe_call_entry"), module,
                                 "process entry");
        }

        const llvm::GlobalVariable &imageStorage(const llvm::Value &binding,
                                                 const llvm::Function *accessor = nullptr,
                                                 const llvm::GlobalVariable *expected = nullptr) {
            llvm::SmallVector<const llvm::Value *> pending{&binding};
            llvm::SmallPtrSet<const llvm::Value *, 16> visited;
            const llvm::GlobalVariable *result = expected;
            bool foundStorage = false;

            while (!pending.empty()) {
                const auto *value = pending.pop_back_val();

                if (!value) {
                    reject("checked image binding is unresolved");
                }

                if (!visited.insert(value).second) {
                    continue;
                }

                if (const auto *select = llvm::dyn_cast<llvm::SelectInst>(value)) {
                    pending.append({select->getTrueValue(), select->getFalseValue()});
                    continue;
                }

                if (const auto *phi = llvm::dyn_cast<llvm::PHINode>(value)) {
                    for (const auto &incoming : phi->incoming_values()) {
                        pending.push_back(incoming.get());
                    }

                    continue;
                }

                if (const auto *freeze = llvm::dyn_cast<llvm::FreezeInst>(value)) {
                    pending.push_back(freeze->getOperand(0));
                    continue;
                }

                const auto *underlying = transparentPointer(value);

                if (underlying != value) {
                    pending.push_back(underlying);
                    continue;
                }

                const auto *call = llvm::dyn_cast<llvm::CallBase>(value);
                const llvm::GlobalVariable *storage = nullptr;

                if (accessor && expected && call && call->getCalledFunction() == accessor) {
                    storage = expected;
                } else {
                    storage = &descriptorStorage(value);
                }

                if (result && result != storage) {
                    reject("checked image binding does not identify the accessor's descriptor");
                }

                result = storage;
                foundStorage = true;
            }

            if (!foundStorage) {
                reject("checked image binding has no immutable descriptor");
            }

            return *result;
        }

        void checkImageRows(const llvm::GlobalVariable &storage, const llvm::Module &observation) {
            const auto &layout = storage.getParent()->getDataLayout();
            const auto offsets =
                observationValues(observation, "forge_native_image_binding_offsets");

            if (offsets.size() != 2) {
                reject("invalid checked image binding observation");
            }

            const auto &image = *storage.getInitializer();
            const auto &regions = constantField(image, offsets[0], layout);
            const auto *count =
                llvm::dyn_cast<llvm::ConstantInt>(&constantField(image, offsets[1], layout));

            if (!count || count->getBitWidth() > 64) {
                reject("checked image row count is not a constant native scalar");
            }

            if (count->isZero()) {
                if (!regions.isNullValue()) {
                    reject("empty checked image has an unsupported region binding");
                }

                return;
            }

            const auto &table = descriptorStorage(&regions);
            const auto *array = llvm::dyn_cast<llvm::ArrayType>(table.getValueType());
            auto *row = array ? llvm::dyn_cast<llvm::StructType>(array->getElementType()) : nullptr;

            if (table.getParent() != storage.getParent() || !array || !row ||
                array->getNumElements() != count->getZExtValue()) {
                reject("checked image row binding disagrees with its descriptor");
            }

            checkStructure(*row, layout, observation, "forge_rt_image_region");

            if (table.getAlign() && *table.getAlign() < layout.getABITypeAlign(row)) {
                reject("checked image row storage has insufficient native alignment");
            }
        }

        struct ImageBinding {
            const llvm::Function *accessor;
            const llvm::GlobalVariable *descriptor;
        };

        ImageBinding checkImageAccessor(const llvm::Module &module,
                                        const llvm::Module &observation) {
            constexpr llvm::StringLiteral name = "forge_lifted_image";
            const auto *accessor = module.getFunction(name);
            const auto *reference = observation.getFunction(name);

            if (!accessor || !reference || !sameSignature(*accessor, *reference) ||
                !sameShape(accessor->getType(), reference->getType()) ||
                !accessor->hasExternalLinkage() || accessor->isDeclaration()) {
                reject("checked function requires the defined external C image accessor");
            }

            (void)nativeCalls(*accessor, *reference);
            const llvm::GlobalVariable *storage = nullptr;

            // The checked accessor can initialize backing, including an inlined
            // once-guard. Only its returned descriptor relationship is constrained
            // here; arbitrary initialization correctness is not inferred from ABI.
            for (const auto &instruction : llvm::instructions(accessor)) {
                const auto *returned = llvm::dyn_cast<llvm::ReturnInst>(&instruction);

                if (returned) {
                    if (!returned->getReturnValue()) {
                        reject("checked image accessor has no descriptor return value");
                    }

                    storage = &imageStorage(*returned->getReturnValue(), nullptr, storage);
                }
            }

            if (!storage || storage->getParent() != &module) {
                reject("checked image accessor has no supported descriptor return");
            }

            auto *type = llvm::dyn_cast<llvm::StructType>(storage->getValueType());

            if (!type) {
                reject("checked image accessor returns an incompatible native object");
            }

            const auto &layout = module.getDataLayout();
            checkStructure(*type, layout, observation, "forge_rt_image");

            if (storage->getAlign() && *storage->getAlign() < layout.getABITypeAlign(type)) {
                reject("checked image descriptor has insufficient native alignment");
            }

            checkImageRows(*storage, observation);
            return {accessor, storage};
        }

        void checkImageEntry(const llvm::Module &module, const llvm::Module &observation) {
            const auto image = checkImageAccessor(module, observation);
            const auto operand =
                pointerOperand(observation, "forge_probe_bind_image", "forge_probe_image_binding");
            const auto *helper = module.getFunction(operand.helper);
            const auto *reference = observation.getFunction(operand.helper);

            if (!helper || !reference) {
                reject("checked function requires its image entry binding");
            }

            const auto calls = nativeCalls(*helper, *reference);

            if (calls.empty()) {
                reject("checked function has no image entry binding");
            }

            for (const auto *call : calls) {
                (void)imageStorage(*call->getArgOperand(operand.index), image.accessor,
                                   image.descriptor);
            }
        }
    } // namespace

    void setNativeArtifactRole(llvm::Module &module, NativeArtifactRole role) {
        if (module.getModuleFlag(artifactRoleFlag)) {
            reject("native artifact role was already established");
        }

        llvm::StringRef value = "function-v1";

        if (role == NativeArtifactRole::Process) {
            value = "process-v1";
        } else if (role == NativeArtifactRole::CheckedFunction) {
            value = "checked-function-v1";
        }

        module.addModuleFlag(llvm::Module::Error, artifactRoleFlag,
                             llvm::MDString::get(module.getContext(), value));
    }

    NativeArtifactRole nativeArtifactRole(const llvm::Module &module) {
        const auto *flag = module.getModuleFlag(artifactRoleFlag);

        if (!flag) {
            return NativeArtifactRole::StandaloneFunction;
        }

        const auto *value = llvm::dyn_cast<llvm::MDString>(flag);

        if (value && value->getString() == "process-v1") {
            return NativeArtifactRole::Process;
        }

        if (value && value->getString() == "function-v1") {
            return NativeArtifactRole::StandaloneFunction;
        }

        if (value && value->getString() == "checked-function-v1") {
            return NativeArtifactRole::CheckedFunction;
        }

        reject("unknown native artifact role");
    }

    llvm::StructType *nativeStruct(llvm::LLVMContext &context, llvm::StringRef name,
                                   llvm::ArrayRef<llvm::Type *> fields) {
        const auto qualified = (nativePrefix + name).str();
        auto *type = llvm::StructType::getTypeByName(context, qualified);

        if (type) {
            if (type->isOpaque() || type->isPacked() || type->elements() != fields) {
                reject("conflicting constructions of " + name);
            }

            return type;
        }

        return llvm::StructType::create(context, fields, qualified);
    }

    llvm::Constant *nativeConstant(llvm::LLVMContext &context, llvm::StringRef name,
                                   llvm::ArrayRef<llvm::Constant *> fields) {
        llvm::SmallVector<llvm::Type *> types;

        for (const auto *field : fields) {
            types.push_back(field->getType());
        }

        return llvm::ConstantStruct::get(nativeStruct(context, name, types), fields);
    }

    llvm::StringRef nativeABIObservation() { return native_abi_observation::ir; }

    void validateNativeABI(const llvm::Module &module, llvm::StringRef text,
                           NativeArtifactRole requiredRole) {
        if (nativeArtifactRole(module) != requiredRole) {
            reject("native artifact role disagrees with the required output contract");
        }

        llvm::LLVMContext context;
        const auto observation = parseObservation(text, context);
        const auto &layout = module.getDataLayout();

        if (module.getTargetTriple() != observation->getTargetTriple() ||
            module.getDataLayoutStr() != observation->getDataLayoutStr() ||
            !layout.isLittleEndian() || layout.getPointerSizeInBits(0) != 64) {
            reject("target, native pointer representation or data layout disagrees with probe");
        }

        for (auto *type : module.getIdentifiedStructTypes()) {
            if (type->getName().starts_with(nativePrefix)) {
                checkStructure(*type, layout, *observation,
                               type->getName().drop_front(nativePrefix.size()));
            }
        }

        const CallbackOperand callbacks[] = {
            callbackOperand(*observation, "forge_probe_bind_initializer",
                            "forge_probe_initializer_binding", "forge_probe_call_initializer"),
            callbackOperand(*observation, "forge_probe_bind_cexit",
                            "forge_probe_termination_binding", "forge_probe_call_termination"),
            callbackOperand(*observation, "forge_probe_bind_exit",
                            "forge_probe_termination_binding", "forge_probe_call_termination")};

        for (const auto &value : module.global_values()) {
            if (!value.getName().starts_with("forge_rt_")) {
                continue;
            }

            const auto *function = llvm::dyn_cast<llvm::Function>(&value);
            const auto *reference = observation->getFunction(value.getName());
            const auto *inventory =
                observation->getNamedGlobal(("forge_native_function_" + value.getName()).str());

            if (!function || !reference || !inventory || !function->isDeclaration() ||
                !function->hasExternalLinkage() || !sameSignature(*function, *reference) ||
                !sameShape(function->getType(), reference->getType())) {
                reject("runtime helper declaration disagrees for " + value.getName());
            }

            checkRuntimeUses(*function, *reference, callbacks);
        }

        if (requiredRole == NativeArtifactRole::Process) {
            checkArtifact(module, *observation);
        } else if (module.getNamedValue("forge_lifted_artifact")) {
            reject("standalone function module declares a process artifact accessor");
        }

        if (requiredRole == NativeArtifactRole::CheckedFunction) {
            checkImageEntry(module, *observation);
        } else if (module.getNamedValue("forge_lifted_image") ||
                   (module.getFunction("forge_rt_enter") &&
                    !module.getFunction("forge_rt_enter")->use_empty())) {
            reject("nonchecked artifact has a checked image binding");
        }
    }

    void validateNativeABI(const llvm::Module &module, llvm::StringRef observation) {
        validateNativeABI(module, observation, nativeArtifactRole(module));
    }

    void validateNativeABI(const llvm::Module &module, NativeArtifactRole requiredRole) {
        validateNativeABI(module, nativeABIObservation(), requiredRole);
    }

    void validateNativeABI(const llvm::Module &module) {
        validateNativeABI(module, nativeABIObservation());
    }

    std::vector<uint8_t> expectedNativeABIContract() {
        llvm::LLVMContext context;
        const auto observation = parseObservation(nativeABIObservation(), context);
        const auto values = observationValues(*observation, "forge_probe_native_contract");
        std::vector<uint8_t> bytes;
        bytes.reserve(values.size() * sizeof(uint64_t));

        for (const auto value : values) {
            for (unsigned shift = 0; shift < 64; shift += 8) {
                bytes.push_back(static_cast<uint8_t>(value >> shift));
            }
        }

        return bytes;
    }
} // namespace forge
