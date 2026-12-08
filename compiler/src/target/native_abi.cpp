#include "target/native_abi.h"

#include "diagnostic.h"
#include "forge/native_abi_ir.h"

#include "llvm/ADT/SmallVector.h"
#include "llvm/ADT/Twine.h"
#include "llvm/AsmParser/Parser.h"
#include "llvm/IR/Constants.h"
#include "llvm/IR/DataLayout.h"
#include "llvm/IR/DerivedTypes.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"

namespace forge {
    namespace {
        constexpr llvm::StringLiteral nativePrefix = "forge.native.";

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
                            const llvm::Module &observation) {
            const auto name = type.getName().drop_front(nativePrefix.size());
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

        void checkRuntimeCalls(const llvm::Function &function, const llvm::Module &observation) {
            for (const auto &instruction : llvm::instructions(function)) {
                const auto *call = llvm::dyn_cast<llvm::CallBase>(&instruction);

                if (!call) {
                    continue;
                }

                const auto *callee =
                    llvm::dyn_cast<llvm::Function>(call->getCalledOperand()->stripPointerCasts());

                if (!callee || !callee->getName().starts_with("forge_rt_")) {
                    continue;
                }

                const auto *reference = observation.getFunction(callee->getName());

                if (!reference || !sameSignature(*call, *reference)) {
                    reject("runtime call-site signature disagrees for " + callee->getName());
                }
            }
        }

        void checkCallback(const llvm::Function &function, const llvm::Module &observation,
                           llvm::StringRef wrapper) {
            const auto *reference = observation.getFunction(wrapper);

            if (reference) {
                for (const auto &instruction : llvm::instructions(reference)) {
                    const auto *call = llvm::dyn_cast<llvm::CallBase>(&instruction);

                    if (call && !call->getCalledFunction()) {
                        if (!sameSignature(function, *call)) {
                            reject("native callback signature disagrees for " + function.getName());
                        }

                        return;
                    }
                }
            }

            reject("missing callback signature observation " + wrapper);
        }
    } // namespace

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

    void validateNativeABI(const llvm::Module &module, llvm::StringRef text) {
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
                checkStructure(*type, layout, *observation);
            }
        }

        for (const auto &function : module) {
            const auto name = function.getName();
            checkRuntimeCalls(function, *observation);

            if (name == "forge_process_entry") {
                checkCallback(function, *observation, "forge_probe_call_entry");
            } else if (name.starts_with("forge_initterm_") ||
                       name == "forge_initializer_frame_fault") {
                checkCallback(function, *observation, "forge_probe_call_initializer");
            } else if (name == "forge_termination_dispatch" ||
                       name == "forge_termination_frame_fault") {
                checkCallback(function, *observation, "forge_probe_call_termination");
            }

            if (!function.getName().starts_with("forge_rt_")) {
                continue;
            }

            const auto *reference = observation->getFunction(function.getName());

            if (!reference || !sameSignature(function, *reference)) {
                reject("runtime helper signature disagrees for " + function.getName());
            }
        }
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
