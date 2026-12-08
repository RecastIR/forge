#include "output/executable.h"

#include "compilation_profile.h"
#include "diagnostic.h"
#include "output/build_environment.h"
#include "output/darwin.h"
#include "output/publication.h"
#include "pe/image.h"
#include "target/native_abi.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/IRReader/IRReader.h"
#include "llvm/Support/SourceMgr.h"

#include <algorithm>
#include <utility>

namespace forge {
    namespace {
        fs::path emitObject(const fs::path &directory, const ExecutableToolchain &tools,
                            const ResolvedTarget &target, NativeArtifactRole role, bool optimize,
                            CompilationProfile *profile) {
            auto source = directory / "guest.ll";
            const auto object = directory / "guest.o";
            const auto log = directory / "tool.stderr";

            if (optimize) {
                CompilationPhase phase(profile, CompilationStage::Optimization);
                const auto bitcode = directory / "guest.bc";
                build::runTool(tools.opt,
                               {"-passes=default<O2>", "-verify-each", source, "-o", bitcode}, log,
                               FailureCode::NativeOptimization, "LLVM optimization");
                source = bitcode;

                // An external optimizer must preserve the resolved native contract and the
                // original artifact role copied before the frontend owners were released.
                llvm::LLVMContext context;
                llvm::SMDiagnostic diagnostic;
                const auto optimized = llvm::parseIRFile(source.native(), diagnostic, context);

                if (!optimized) {
                    throw InspectionError("optimizer did not produce a readable LLVM module",
                                          FailureCode::NativeOptimization);
                }

                target.validateModule(*optimized);
                validateNativeABI(*optimized, role);

                if (profile) {
                    profile->recordArtifact(CompilationArtifact::OptimizedBitcode, bitcode);
                }
            }

            CompilationPhase codegen(profile, CompilationStage::CodeGeneration);
            build::runTool(tools.llc,
                           {optimize ? "-O2" : "-O0", "-filetype=obj", "-relocation-model=pic",
                            "-code-model=small", "-mcpu=" + target.cpu(),
                            "-mattr=" + target.features(), source, "-o", object},
                           log, FailureCode::NativeCodegen, "native object generation");
            const auto observation = darwin::verifyObject(object, target, profile != nullptr);

            if (profile) {
                profile->recordArtifact(CompilationArtifact::NativeObject, object,
                                        observation.textBytes);
            }

            return object;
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
            verifyBackendIR(module);
            const auto target = resolveNativeTarget(this->tools.target);
            target.validateModule(module);
            role = product == NativeOutput::Executable ? NativeArtifactRole::Process
                                                       : nativeArtifactRole(module);
            validateNativeABI(module, role);
            build::requireTool(this->tools.llc, "native object generation");

            if (optimize) {
                build::requireTool(this->tools.opt, "LLVM optimization");
            }

            if (product == NativeOutput::Executable) {
                darwin::validateLinker(this->tools);
                build::checkArtifactPath(this->tools.startup, destination, "Forge startup");
                build::checkArtifactPath(this->tools.runtime, destination, "Forge runtime");
            }

            captureToolPaths(this->tools);
            staging.emplace(destination);
            publishIR(module, this->input, staging->path() / "guest.ll", profile);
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

    NativeCompilation::~NativeCompilation() = default;

    void NativeCompilation::publish(CompilationProfile *profile) try {
        if (attempted) {
            throw InspectionError("native compilation publication was already attempted",
                                  FailureCode::PublicationInternal);
        }

        attempted = true;
        (void)checkedOutputDestination(input, destination);
        const auto target = resolveNativeTarget(tools.target);
        const auto &directory = staging->path();
        auto stagedTools = tools;
        uint32_t requiredDeployment = 0;

        if (product == NativeOutput::Executable) {
            // Recheck mutable path aliases at the delayed publication boundary, then inspect
            // and link the same private archive snapshots owned by this handoff's staging.
            build::checkArtifactPath(tools.startup, destination, "Forge startup");
            build::checkArtifactPath(tools.runtime, destination, "Forge runtime");
            stagedTools.startup = directory / "startup.a";
            stagedTools.runtime = directory / "runtime.a";
            build::snapshotArtifact(tools.startup, stagedTools.startup);
            build::snapshotArtifact(tools.runtime, stagedTools.runtime);
            requiredDeployment =
                std::max(darwin::validateArchive(stagedTools.startup, darwin::ArchiveRole::Startup,
                                                 stagedTools.linkFlags),
                         darwin::validateArchive(stagedTools.runtime, darwin::ArchiveRole::Runtime,
                                                 stagedTools.linkFlags));
        }

        auto native = emitObject(directory, stagedTools, target, role, optimize, profile);

        if (product == NativeOutput::Executable) {
            const auto generated = darwin::verifyProduct(native, darwin::Product::Object, false);
            requiredDeployment = std::max(requiredDeployment, generated.minimumDeployment);
            native = darwin::linkExecutable(native, stagedTools, requiredDeployment, profile);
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
