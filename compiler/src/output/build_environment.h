#pragma once

#include "diagnostic.h"

#include "llvm/ADT/StringRef.h"

#include <filesystem>
#include <string>
#include <vector>

namespace forge::build {
    // These are compiler build-machine operations, independent of guest files and
    // the generated program's execution host. The current implementation is POSIX.
    void requireTool(const std::filesystem::path &program, llvm::StringRef operation);
    void runTool(const std::filesystem::path &program, const std::vector<std::string> &arguments,
                 const std::filesystem::path &log, FailureCode code, llvm::StringRef operation);
    void checkArtifactPath(const std::filesystem::path &artifact,
                           const std::filesystem::path &output, llvm::StringRef name);
    void snapshotArtifact(const std::filesystem::path &input, const std::filesystem::path &staged);

    class StagingDirectory {
      public:
        explicit StagingDirectory(const std::filesystem::path &destination);
        ~StagingDirectory();
        StagingDirectory(const StagingDirectory &) = delete;
        StagingDirectory &operator=(const StagingDirectory &) = delete;

        const std::filesystem::path &path() const { return directory; }

      private:
        std::filesystem::path directory;
    };
} // namespace forge::build
