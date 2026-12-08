#pragma once

#include "llvm/Support/FileSystem.h"

#include <filesystem>

namespace llvm {
    class Module;
}

namespace forge {
    class ParsedImage;
    class CompilationProfile;

    // Owned observations needed by source protection and diagnostics. Capturing them
    // neither borrows the image/snapshot nor reopens its original directory entry.
    // Physical identity is distinct from byte-content identity; no bytes are retained.
    class PublicationIdentity {
      public:
        explicit PublicationIdentity(const ParsedImage &input);

        llvm::sys::fs::UniqueID id() const { return identity; }

        const std::filesystem::path &originalPath() const { return sourcePath; }

        const std::filesystem::path &absolutePath() const { return openedPath; }

      private:
        llvm::sys::fs::UniqueID identity;
        std::filesystem::path sourcePath, openedPath;
    };

    std::filesystem::path checkedOutputDestination(const PublicationIdentity &input,
                                                   const std::filesystem::path &output);
    std::filesystem::path checkedOutputDestination(const ParsedImage &input,
                                                   const std::filesystem::path &output);

    // Both overloads borrow the caller's module and preserve its ownership.
    void publishIR(const llvm::Module &module, const PublicationIdentity &input,
                   const std::filesystem::path &output, CompilationProfile *profile = nullptr);
    void publishIR(const llvm::Module &module, const ParsedImage &input,
                   const std::filesystem::path &output, CompilationProfile *profile = nullptr);
} // namespace forge
