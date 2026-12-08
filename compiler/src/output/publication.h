#pragma once

#include <filesystem>

namespace llvm {
    class Module;
}

namespace forge {
    class ParsedImage;
    class CompilationProfile;

    std::filesystem::path checkedOutputDestination(const ParsedImage &input,
                                                   const std::filesystem::path &output);
    void publishIR(const llvm::Module &module, const ParsedImage &input,
                   const std::filesystem::path &output, CompilationProfile *profile = nullptr);
} // namespace forge
