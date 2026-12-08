#include "output/executable.h"

#include "compilation_profile.h"
#include "diagnostic.h"
#include "output/publication.h"
#include "pe/image.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/IR/Verifier.h"
#include "llvm/Object/MachO.h"
#include "llvm/Support/Program.h"
#include "llvm/Support/raw_ostream.h"

#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <optional>
#include <tuple>
#include <unistd.h>
#include <utility>

namespace forge {
    namespace fs = std::filesystem;

    namespace {
        using namespace llvm;

#if defined(__APPLE__) && defined(__aarch64__)
        constexpr bool nativeHost = true;
#else
        constexpr bool nativeHost = false;
#endif

        std::string diagnosticText(const fs::path &path) {
            std::array<char, 8192> bytes{};
            std::ifstream stream(path, std::ios::binary);
            stream.read(bytes.data(), bytes.size());
            return StringRef(bytes.data(), static_cast<size_t>(stream.gcount())).trim().str();
        }

        void runTool(const fs::path &program, const std::vector<std::string> &arguments,
                     const fs::path &log, FailureCode code, StringRef operation) {
            if (program.empty() || !sys::fs::can_execute(program.native())) {
                throw InspectionError(operation.str() + " requires executable tool " +
                                          (program.empty() ? "(unconfigured)" : program.string()),
                                      FailureCode::NativeTool);
            }

            SmallVector<StringRef> argv{program.native()};
            argv.append(arguments.begin(), arguments.end());
            const std::optional<StringRef> redirects[]{StringRef(), StringRef(), log.native()};
            std::string reason;
            const auto status =
                sys::ExecuteAndWait(program.native(), argv, std::nullopt, redirects, 0, 0, &reason);

            if (status != 0) {
                auto detail = diagnosticText(log);

                if (!reason.empty()) {
                    detail = reason + (detail.empty() ? "" : "\n" + detail);
                }

                throw InspectionError(operation.str() + " failed (" + program.string() +
                                          ", status " + std::to_string(status) + ")" +
                                          (detail.empty() ? "" : ": " + detail),
                                      code);
            }
        }

        void checkArchive(const fs::path &archive, const fs::path &output, StringRef name) {
            std::error_code error;

            if (!fs::is_regular_file(archive, error)) {
                throw InspectionError("missing " + name.str() + " archive: " + archive.string(),
                                      FailureCode::NativeTool);
            }

            if (fs::equivalent(archive, output, error)) {
                throw InspectionError("--output aliases the " + name.str() + " archive",
                                      FailureCode::OutputAlias);
            }
        }

        std::optional<uint64_t> verifyMachO(const fs::path &path, NativeOutput product,
                                            bool measureText) {
            const bool executable = product == NativeOutput::Executable;
            const auto code = executable ? FailureCode::NativeLink : FailureCode::NativeCodegen;
            auto binary = object::createBinary(path.native());

            if (!binary) {
                throw InspectionError("cannot read native output: " + toString(binary.takeError()),
                                      code);
            }

            const auto *mach = dyn_cast<object::MachOObjectFile>(binary->getBinary());
            const auto requiredType = executable ? MachO::MH_EXECUTE : MachO::MH_OBJECT;

            if (!mach || !mach->is64Bit() || mach->getHeader64().cputype != MachO::CPU_TYPE_ARM64 ||
                mach->getHeader64().filetype != requiredType) {
                throw InspectionError(executable
                                          ? "linker output must be a thin ARM64 Mach-O executable"
                                          : "codegen output must be a thin ARM64 Mach-O object",
                                      code);
            }

            const bool macOS = llvm::any_of(mach->load_commands(), [&](const auto &command) {
                return command.C.cmd == MachO::LC_VERSION_MIN_MACOSX ||
                       (command.C.cmd == MachO::LC_BUILD_VERSION &&
                        mach->getBuildVersionLoadCommand(command).platform ==
                            MachO::PLATFORM_MACOS);
            });

            if (!macOS) {
                throw InspectionError("native Mach-O output must target macOS", code);
            }

            if (executable && !sys::fs::can_execute(path.native())) {
                throw InspectionError("linked Mach-O lacks execute permission", code);
            }

            if (!measureText) {
                return std::nullopt;
            }

            // Count instruction-bearing sections in the already opened object. This includes
            // section padding/stubs, and the linked executable also includes runtime code.
            uint64_t textBytes = 0;

            for (const auto &section : mach->sections()) {
                if (section.isText()) {
                    const auto bytes = section.getSize();

                    if (bytes > UINT64_MAX - textBytes) {
                        return std::nullopt;
                    }

                    textBytes += bytes;
                }
            }

            return textBytes;
        }

        fs::path emitObject(const fs::path &directory, const ExecutableToolchain &tools,
                            bool optimize, CompilationProfile *profile) {
            auto source = directory / "guest.ll";
            const auto object = directory / "guest.o";
            const auto log = directory / "tool.stderr";
            if (optimize) {
                CompilationPhase phase(profile, CompilationStage::Optimization);
                const auto bitcode = directory / "guest.bc";
                runTool(tools.opt, {"-passes=default<O2>", "-verify-each", source, "-o", bitcode},
                        log, FailureCode::NativeOptimization, "LLVM optimization");
                source = bitcode;

                if (profile) {
                    profile->recordArtifact(CompilationArtifact::OptimizedBitcode, bitcode);
                }
            }

            CompilationPhase codegen(profile, CompilationStage::CodeGeneration);
            runTool(tools.llc,
                    {optimize ? "-O2" : "-O0", "-filetype=obj", "-relocation-model=pic", source,
                     "-o", object},
                    log, FailureCode::NativeCodegen, "ARM64 object generation");
            const auto textBytes = verifyMachO(object, NativeOutput::Object, profile != nullptr);

            if (profile) {
                profile->recordArtifact(CompilationArtifact::NativeObject, object, textBytes);
            }

            return object;
        }

        fs::path linkExecutable(const fs::path &object, const ExecutableToolchain &tools,
                                CompilationProfile *profile) {
            CompilationPhase phase(profile, CompilationStage::NativeLinking);
            const auto directory = object.parent_path();
            const auto executable = directory / "program";
            std::vector<std::string> link{"--sdk", tools.sdk, "clang++", "-arch", "arm64"};
            link.insert(link.end(), tools.linkFlags.begin(), tools.linkFlags.end());
            link.insert(link.end(), {object, fs::absolute(tools.startup),
                                     fs::absolute(tools.runtime), "-o", executable});
            runTool(tools.xcrun, link, directory / "tool.stderr", FailureCode::NativeLink,
                    "macOS link using SDK " + tools.sdk);
            const auto textBytes =
                verifyMachO(executable, NativeOutput::Executable, profile != nullptr);

            if (profile) {
                profile->recordArtifact(CompilationArtifact::Executable, executable, textBytes);
            }

            return executable;
        }

        void captureToolPaths(ExecutableToolchain &tools) {
            for (auto *path :
                 {&tools.opt, &tools.llc, &tools.xcrun, &tools.startup, &tools.runtime}) {
                if (!path->empty()) {
                    *path = fs::absolute(*path);
                }
            }
        }

        void verifyBackendIR(const llvm::Module &module) {
            std::string message;
            llvm::raw_string_ostream reason(message);

            // Public callers can supply their own module. A completed handoff must never
            // certify malformed IR merely because serialization wrote all of its bytes.
            if (llvm::verifyModule(module, &reason)) {
                throw InspectionError("LLVM verifier: " + message, FailureCode::VerificationFailed);
            }
        }
    } // namespace

    NativeCompilation::NativeCompilation(const llvm::Module &module, PublicationIdentity input,
                                         fs::path output, ExecutableToolchain tools, bool optimize,
                                         NativeOutput product, CompilationProfile *profile)
        : input(std::move(input)), output(std::move(output)), tools(std::move(tools)),
          optimize(optimize), product(product) {
        try {
            destination = checkedOutputDestination(this->input, this->output);

            if (product == NativeOutput::Executable) {
                if (!nativeHost) {
                    throw InspectionError("native executable linking requires macOS ARM64",
                                          FailureCode::NativeHost);
                }

                checkArchive(this->tools.startup, destination, "Forge startup");
                checkArchive(this->tools.runtime, destination, "Forge runtime");
            }

            captureToolPaths(this->tools);
            verifyBackendIR(module);

            // Private staging on the destination filesystem lets the linker sign the executable
            // in place. The destination becomes visible only after verification.
            const char *prefix = destination.filename().native().starts_with('.')
                                     ? "forge-link-XXXXXX"
                                     : ".forge-link-XXXXXX";
            auto pattern = (destination.parent_path() / prefix).string();

            if (!::mkdtemp(pattern.data())) {
                throw InspectionError("cannot create native build directory: " +
                                          std::error_code(errno, std::generic_category()).message(),
                                      FailureCode::OutputCreate);
            }

            llvm::scope_exit cleanup([&] {
                // Keep the original tool or publication error on rollback.
                std::ignore = llvm::sys::fs::remove_directories(pattern);
            });
            directory = pattern;
            publishIR(module, this->input, directory / "guest.ll", profile);
            cleanup.release();
        } catch (InspectionError &failure) {
            failure.context.input = this->input.originalPath();
            failure.context.output = this->output;
            throw;
        } catch (const std::exception &error) {
            InspectionError failure(error.what(), FailureCode::PublicationInternal);
            failure.context.input = this->input.originalPath();
            failure.context.output = this->output;
            throw failure;
        }
    }

    NativeCompilation::~NativeCompilation() {
        std::ignore = llvm::sys::fs::remove_directories(directory.native());
    }

    void NativeCompilation::publish(CompilationProfile *profile) try {
        if (attempted) {
            throw InspectionError("native compilation publication was already attempted",
                                  FailureCode::PublicationInternal);
        }

        attempted = true;
        (void)checkedOutputDestination(input, destination);
        auto native = emitObject(directory, tools, optimize, profile);

        if (product == NativeOutput::Executable) {
            native = linkExecutable(native, tools, profile);
        }

        CompilationPhase publication(profile, CompilationStage::NativePublication);

        if (auto error = llvm::sys::fs::rename(
                native.native(), checkedOutputDestination(input, destination).native())) {
            throw InspectionError(error.message(), FailureCode::OutputReplace);
        }
    } catch (InspectionError &failure) {
        failure.context.input = input.originalPath();
        failure.context.output = output;
        throw;
    } catch (const std::exception &error) {
        InspectionError failure(error.what(), FailureCode::PublicationInternal);
        failure.context.input = input.originalPath();
        failure.context.output = output;
        throw failure;
    }

    void publishNativeObject(const llvm::Module &module, const ParsedImage &input,
                             const fs::path &output, const ExecutableToolchain &tools,
                             bool optimize, CompilationProfile *profile) try {
        NativeCompilation compilation(module, PublicationIdentity(input), output, tools, optimize,
                                      NativeOutput::Object, profile);
        compilation.publish(profile);
    } catch (InspectionError &failure) {
        failure.context.input = input.module().path;
        failure.context.output = output;
        throw;
    } catch (const std::exception &error) {
        InspectionError failure(error.what(), FailureCode::PublicationInternal);
        failure.context.input = input.module().path;
        failure.context.output = output;
        throw failure;
    }

    void publishExecutable(const llvm::Module &module, const ParsedImage &input,
                           const fs::path &output, const ExecutableToolchain &tools, bool optimize,
                           CompilationProfile *profile) try {
        NativeCompilation compilation(module, PublicationIdentity(input), output, tools, optimize,
                                      NativeOutput::Executable, profile);
        compilation.publish(profile);
    } catch (InspectionError &failure) {
        failure.context.input = input.module().path;
        failure.context.output = output;
        throw;
    } catch (const std::exception &error) {
        InspectionError failure(error.what(), FailureCode::PublicationInternal);
        failure.context.input = input.module().path;
        failure.context.output = output;
        throw failure;
    }
} // namespace forge
