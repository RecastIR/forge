#include "analysis_input.h"
#include "compilation_profile.h"
#include "lift/lift.h"
#include "output/executable.h"
#include "output/publication.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"

#include <string_view>

namespace {
    void compile(int argc, char **argv, forge::CompilationProfile &profile,
                 forge::FailureCode &stage) {
        if (argc < 8) {
            throw std::invalid_argument("expected input output opt llc startup runtime O0|O2 "
                                        "[native|ir|object] [link-flags...]");
        }

        const std::string_view optimization(argv[7]);
        const std::string_view mode = argc > 8 ? argv[8] : "native";

        if ((optimization != "O0" && optimization != "O2") ||
            (mode != "native" && mode != "ir" && mode != "object")) {
            throw std::invalid_argument("invalid optimization or output mode");
        }

        if (mode == "ir" && optimization == "O2") {
            throw std::invalid_argument("IR-only output does not run optimization; select O0");
        }

        forge::ExecutableToolchain tools;
        tools.opt = argv[3];
        tools.llc = argv[4];
        tools.startup = argv[5];
        tools.runtime = argv[6];
        tools.xcrun = "/usr/bin/xcrun";

        if (argc > 9) {
            tools.linkFlags.assign(argv + 9, argv + argc);
        }

        std::optional<forge::PublicationIdentity> input;
        std::optional<llvm::LLVMContext> context;
        std::unique_ptr<llvm::Module> module;
        forge::ExecutableReadiness readiness;
        {
            const auto analysis =
                forge::cli::analyzeInput(argv[1], forge::DebugInfo::Omit, stage, &profile);
            profile.recordAnalysis(analysis);
            stage = forge::FailureCode::PublicationInternal;
            input.emplace(analysis.image());
            (void)forge::checkedOutputDestination(*input, argv[2]);
            stage = forge::FailureCode::LiftingInternal;
            context.emplace();
            module =
                forge::generateExecutableIR(analysis, std::nullopt, *context, readiness, &profile);
        }

        profile.recordRelease(forge::CompilationOwner::AnalyzedImage);
        stage = forge::FailureCode::PublicationInternal;
        std::optional<forge::NativeCompilation> native;

        if (mode == "ir") {
            forge::publishIR(*module, *input, argv[2], &profile);
        } else {
            const auto product =
                mode == "object" ? forge::NativeOutput::Object : forge::NativeOutput::Executable;
            native.emplace(*module, *input, argv[2], tools, optimization == "O2", product,
                           &profile);
        }

        module.reset();
        profile.recordRelease(forge::CompilationOwner::LLVMModule);
        context.reset();
        profile.recordRelease(forge::CompilationOwner::LLVMContext);

        if (native) {
            native->publish(&profile);
        }
    }

    void printFailure(const forge::InspectionError &error) {
        const auto &kind = forge::failureKind(error.kind);
        llvm::errs() << llvm::json::Value(
                            llvm::json::Object{{"schema", "forge.compilation-diagnostic.v1"},
                                               {"code", kind.code},
                                               {"stage", kind.stage},
                                               {"category", kind.category},
                                               {"message", error.what()}})
                     << '\n';
    }
} // namespace

int main(int argc, char **argv) {
    forge::CompilationProfile profile;
    forge::CompilationPhase total(&profile, forge::CompilationStage::Compilation);
    auto stage = forge::FailureCode::InputInternal;
    bool success = false;

    try {
        compile(argc, argv, profile, stage);
        success = true;
    } catch (const forge::InspectionError &error) {
        printFailure(error);
    } catch (const std::exception &error) {
        printFailure(forge::InspectionError(error.what(), stage));
    }

    total.finish(!success);
    profile.print(llvm::errs(), success);
    return success ? 0 : 1;
}
