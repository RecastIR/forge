#include "output/build_environment.h"
#include "pe/input.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/Program.h"

#include <array>
#include <cerrno>
#include <cstdlib>
#include <fstream>
#include <optional>
#include <tuple>
#include <unistd.h>

namespace forge::build {
    namespace {
        std::string diagnosticText(const fs::path &path) {
            std::array<char, 8192> bytes{};
            std::ifstream stream(path, std::ios::binary);
            stream.read(bytes.data(), bytes.size());
            return llvm::StringRef(bytes.data(), static_cast<size_t>(stream.gcount())).trim().str();
        }
    } // namespace

    void requireTool(const fs::path &program, llvm::StringRef operation) {
        if (program.empty() || !llvm::sys::fs::can_execute(program.native())) {
            throw InspectionError(operation.str() + " requires executable tool " +
                                      (program.empty() ? "(unconfigured)" : program.string()),
                                  FailureCode::NativeTool);
        }
    }

    void runTool(const fs::path &program, const std::vector<std::string> &arguments,
                 const fs::path &log, FailureCode code, llvm::StringRef operation) {
        requireTool(program, operation);
        llvm::SmallVector<llvm::StringRef> argv{program.native()};
        argv.append(arguments.begin(), arguments.end());
        const std::optional<llvm::StringRef> redirects[]{llvm::StringRef(), llvm::StringRef(),
                                                         log.native()};
        std::string reason;
        const auto status = llvm::sys::ExecuteAndWait(program.native(), argv, std::nullopt,
                                                      redirects, 0, 0, &reason);

        if (status != 0) {
            auto detail = diagnosticText(log);

            if (!reason.empty()) {
                detail = reason + (detail.empty() ? "" : "\n" + detail);
            }

            throw InspectionError(operation.str() + " failed (" + program.string() + ", status " +
                                      std::to_string(status) + ")" +
                                      (detail.empty() ? "" : ": " + detail),
                                  code);
        }
    }

    void checkArtifactPath(const fs::path &artifact, const fs::path &output, llvm::StringRef name) {
        std::error_code error;

        if (!fs::is_regular_file(artifact, error)) {
            throw InspectionError("missing " + name.str() + " archive: " + artifact.string(),
                                  FailureCode::NativeTool);
        }

        if (fs::equivalent(artifact, output, error)) {
            throw InspectionError("--output aliases the " + name.str() + " archive",
                                  FailureCode::OutputAlias);
        }
    }

    void snapshotArtifact(const fs::path &input, const fs::path &staged) {
        // Reuse descriptor-bound owned input acquisition. Link the private copy that
        // admission inspected, even if the original archive pathname is replaced.
        const InputFile opened(input);
        const auto bytes = opened.read();
        // Ordinary file streams own even descriptors 0–2 when a build machine's
        // standard streams are closed. LLVM raw_fd_ostream reserves those numbers.
        std::ofstream output(staged, std::ios::binary);

        if (!output) {
            throw InspectionError("cannot stage native archive: " + staged.string(),
                                  FailureCode::OutputCreate);
        }

        auto remaining = bytes->getBuffer();

        while (!remaining.empty() && output) {
            const auto chunk = remaining.take_front(1024 * 1024);
            output.write(chunk.data(), static_cast<std::streamsize>(chunk.size()));
            remaining = remaining.drop_front(chunk.size());
        }

        output.flush();
        const bool written = output.good();
        output.close();

        if (!written || !output) {
            throw InspectionError("cannot finish native archive snapshot: " + staged.string(),
                                  FailureCode::OutputWrite);
        }
    }

    StagingDirectory::StagingDirectory(const fs::path &destination) {
        // Keep native linker/signing work on the destination filesystem and private
        // until verification. Preserve the opposite-prefix alias protection.
        const char *prefix = destination.filename().native().starts_with('.')
                                 ? "forge-link-XXXXXX"
                                 : ".forge-link-XXXXXX";
        auto pattern = (destination.parent_path() / prefix).string();

        if (!::mkdtemp(pattern.data())) {
            throw InspectionError("cannot create native build directory: " +
                                      std::error_code(errno, std::generic_category()).message(),
                                  FailureCode::OutputCreate);
        }

        llvm::scope_exit rollback(
            [&] { std::ignore = llvm::sys::fs::remove_directories(pattern); });
        directory = pattern;
        rollback.release();
    }

    StagingDirectory::~StagingDirectory() {
        // Rollback must retain the original compilation or publication failure.
        std::ignore = llvm::sys::fs::remove_directories(directory.native());
    }
} // namespace forge::build
