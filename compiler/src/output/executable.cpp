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
#include "llvm/IRReader/IRReader.h"
#include "llvm/Support/SourceMgr.h"

#include <algorithm>

namespace forge {
    namespace {
        enum class NativeProduct : uint8_t { Object, Executable };

        fs::path emitObject(const llvm::Module &module, const ParsedImage &input,
                            const fs::path &directory, const ExecutableToolchain &tools,
                            const ResolvedTarget &target, NativeArtifactRole role, bool optimize,
                            CompilationProfile *profile) {
            auto source = directory / "guest.ll";
            const auto object = directory / "guest.o";
            const auto log = directory / "tool.stderr";
            publishIR(module, input, source, profile);

            if (optimize) {
                CompilationPhase phase(profile, CompilationStage::Optimization);
                const auto bitcode = directory / "guest.bc";
                build::runTool(tools.opt,
                               {"-passes=default<O2>", "-verify-each", source, "-o", bitcode}, log,
                               FailureCode::NativeOptimization, "LLVM optimization");
                source = bitcode;

                // An external optimizer must preserve the resolved native contract.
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

        void publish(const llvm::Module &module, const ParsedImage &input, const fs::path &output,
                     const ExecutableToolchain &tools, bool optimize, NativeProduct product,
                     CompilationProfile *profile) try {
            const auto destination = checkedOutputDestination(input, output);
            const auto target = resolveNativeTarget(tools.target);
            target.validateModule(module);
            const auto role = product == NativeProduct::Executable ? NativeArtifactRole::Process
                                                                   : nativeArtifactRole(module);
            validateNativeABI(module, role);
            build::requireTool(tools.llc, "native object generation");

            if (optimize) {
                build::requireTool(tools.opt, "LLVM optimization");
            }

            if (product == NativeProduct::Executable) {
                darwin::validateLinker(tools);
                build::checkArtifactPath(tools.startup, destination, "Forge startup");
                build::checkArtifactPath(tools.runtime, destination, "Forge runtime");
            }

            const build::StagingDirectory staging(destination);
            const auto &directory = staging.path();
            auto stagedTools = tools;
            uint32_t requiredDeployment = 0;

            if (product == NativeProduct::Executable) {
                stagedTools.startup = directory / "startup.a";
                stagedTools.runtime = directory / "runtime.a";
                build::snapshotArtifact(tools.startup, stagedTools.startup);
                build::snapshotArtifact(tools.runtime, stagedTools.runtime);
                requiredDeployment = std::max(
                    darwin::validateArchive(stagedTools.startup, darwin::ArchiveRole::Startup,
                                            stagedTools.linkFlags),
                    darwin::validateArchive(stagedTools.runtime, darwin::ArchiveRole::Runtime,
                                            stagedTools.linkFlags));
            }

            auto native =
                emitObject(module, input, directory, stagedTools, target, role, optimize, profile);

            if (product == NativeProduct::Executable) {
                const auto generated =
                    darwin::verifyProduct(native, darwin::Product::Object, false);
                requiredDeployment = std::max(requiredDeployment, generated.minimumDeployment);
                native = darwin::linkExecutable(native, stagedTools, requiredDeployment, profile);
            }

            CompilationPhase publication(profile, CompilationStage::NativePublication);

            if (auto error = llvm::sys::fs::rename(
                    native.native(), checkedOutputDestination(input, destination).native())) {
                throw InspectionError(error.message(), FailureCode::OutputReplace);
            }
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
    } // namespace

    void publishNativeObject(const llvm::Module &module, const ParsedImage &input,
                             const fs::path &output, const ExecutableToolchain &tools,
                             bool optimize, CompilationProfile *profile) {
        publish(module, input, output, tools, optimize, NativeProduct::Object, profile);
    }

    void publishExecutable(const llvm::Module &module, const ParsedImage &input,
                           const fs::path &output, const ExecutableToolchain &tools, bool optimize,
                           CompilationProfile *profile) {
        publish(module, input, output, tools, optimize, NativeProduct::Executable, profile);
    }
} // namespace forge
