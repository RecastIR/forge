#pragma once

#include "output/build_environment.h"
#include "output/publication.h"
#include "target/configuration.h"
#include "target/native_abi.h"

#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <vector>

namespace llvm {
    class Module;
}

namespace forge {
    class ParsedImage;
    class CompilationProfile;

    struct ExecutableToolchain {
        std::filesystem::path opt, llc, xcrun, startup, runtime;
        std::string sdk = "macosx";
        std::vector<std::string> linkFlags;
        NativeTargetRequest target = {};
    };

    enum class NativeOutput : uint8_t { Object, Executable };

    // Owns private serialized IR and publication inputs, never compiler or LLVM borrows.
    // Construction verifies and serializes synchronously without launching tools. The caller
    // may then destroy its analysis, module and context before publish starts the backend.
    class NativeCompilation {
      public:
        NativeCompilation(const llvm::Module &module, PublicationIdentity input,
                          std::filesystem::path output, ExecutableToolchain tools, bool optimize,
                          NativeOutput product, CompilationProfile *profile = nullptr);
        ~NativeCompilation();
        NativeCompilation(const NativeCompilation &) = delete;
        NativeCompilation &operator=(const NativeCompilation &) = delete;

        // A single attempt, including failure. Destruction removes unpublished staging.
        void publish(CompilationProfile *profile = nullptr);

      private:
        PublicationIdentity input;
        std::filesystem::path output, destination;
        std::optional<build::StagingDirectory> staging;
        ExecutableToolchain tools;
        bool optimize, attempted = false;
        NativeOutput product;
        NativeArtifactRole role = NativeArtifactRole::StandaloneFunction;
    };

    // These APIs borrow their module/image without destroying or invalidating either.
    // Emit the thin ARM64 Mach-O object without requiring a macOS host or linker.
    void publishNativeObject(const llvm::Module &module, const ParsedImage &input,
                             const std::filesystem::path &output, const ExecutableToolchain &tools,
                             bool optimize, CompilationProfile *profile = nullptr);

    // Link a verified PE-entry process module and atomically publish the ARM64 Mach-O.
    void publishExecutable(const llvm::Module &module, const ParsedImage &input,
                           const std::filesystem::path &output, const ExecutableToolchain &tools,
                           bool optimize, CompilationProfile *profile = nullptr);
} // namespace forge
