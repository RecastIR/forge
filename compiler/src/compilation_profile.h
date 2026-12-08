#pragma once

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <optional>
#include <vector>

namespace llvm {
    class Module;
    class raw_ostream;
} // namespace llvm

namespace forge {
    class AnalyzedImage;

    namespace x86 {
        class RecoveredFunctionGroup;
    }

    enum class CompilationStage {
        Compilation,
        InputParsing,
        FunctionDiscovery,
        Recovery,
        GroupAnalysis,
        IRConstruction,
        IRVerification,
        IRSerialization,
        Optimization,
        CodeGeneration,
        NativeLinking,
        NativePublication
    };

    enum class CompilationArtifact { SerializedIR, OptimizedBitcode, NativeObject, Executable };

    enum class CompilationOwner : uint8_t { AnalyzedImage, LLVMModule, LLVMContext };

    // Measurements belong to one invocation. They retain numbers, never source/IR borrows.
    // RSS and CPU describe this process only; high-water RSS is cumulative, not stage-local.
    class CompilationProfile {
      public:
        void recordAnalysis(const AnalyzedImage &analysis);
        void recordRecovery(const x86::RecoveredFunctionGroup &group);
        void recordIR(const llvm::Module &module);
        void recordArtifact(CompilationArtifact artifact, const std::filesystem::path &path,
                            std::optional<uint64_t> textBytes = std::nullopt);
        // Call only after destruction. These observations are emitted in a separate record so
        // the historical compilation-profile.v1 stage and replay contract remains unchanged.
        void recordRelease(CompilationOwner owner);
        void print(llvm::raw_ostream &out, bool success) const;

      private:
        friend class CompilationPhase;

        struct Boundary {
            std::chrono::steady_clock::time_point steady;
            int64_t unixNs;
            std::optional<double> cpuSeconds;
            std::optional<uint64_t> rssBytes, processPeakRssBytes;
        };

        struct Measurement {
            CompilationStage stage;
            Boundary start, end;
            bool complete = false, failed = false;
        };

        struct Release {
            CompilationOwner owner;
            Boundary after;
        };

        static Boundary sample() noexcept;
        void printReleases(llvm::raw_ostream &out, bool success) const;
        size_t begin(CompilationStage stage);
        void end(size_t index, bool failed) noexcept;

        std::vector<Measurement> stages;
        std::vector<Release> releases;
        std::optional<uint64_t> catalogueFunctions, executableSectionBytes;
        std::optional<uint64_t> recoveredFunctions, recoveredInstructions, recoveredBlocks,
            recoveredCodeBytes, callGraphEdges, callbackTargetEdges, llvmInstructions;
        std::optional<uint64_t> serializedIRBytes, optimizedBitcodeBytes, nativeObjectBytes,
            executableBytes, nativeObjectTextBytes, executableTextBytes;
    };

    // A null profile performs no clock, RSS or counting work. Scope completion performs no
    // throwing C++ allocation and does not replace an unwinding compiler diagnostic.
    class CompilationPhase {
      public:
        CompilationPhase(CompilationProfile *profile, CompilationStage stage);
        ~CompilationPhase();
        CompilationPhase(const CompilationPhase &) = delete;
        CompilationPhase &operator=(const CompilationPhase &) = delete;
        void finish(bool failed = false) noexcept;

      private:
        CompilationProfile *profile;
        size_t index = 0;
        int exceptions = 0;
    };
} // namespace forge
