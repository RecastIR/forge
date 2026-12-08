#pragma once

#include "llvm/ADT/ArrayRef.h"
#include "llvm/ADT/StringRef.h"

#include <cstdint>
#include <vector>

namespace llvm {
    class Constant;
    class LLVMContext;
    class Module;
    class StructType;
    class Type;
} // namespace llvm

namespace forge {
    // These types describe the native C boundary, never a guest address model.
    // Repeated construction in one LLVMContext must supply the same field types.
    llvm::StructType *nativeStruct(llvm::LLVMContext &context, llvm::StringRef name,
                                   llvm::ArrayRef<llvm::Type *> fields);
    llvm::Constant *nativeConstant(llvm::LLVMContext &context, llvm::StringRef name,
                                   llvm::ArrayRef<llvm::Constant *> fields);

    // Compare emitted native structures/helpers with the independent target-C
    // observation embedded at build time. Throws a classified error on mismatch.
    void validateNativeABI(const llvm::Module &module);

    // Exact little-endian bytes expected in each role-specific native archive.
    // Callers must additionally validate object architecture, target and role.
    std::vector<uint8_t> expectedNativeABIContract();

    // The retained target-compiled observation is also the negative-test input.
    llvm::StringRef nativeABIObservation();
    void validateNativeABI(const llvm::Module &module, llvm::StringRef observation);
} // namespace forge
