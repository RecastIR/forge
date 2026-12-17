#include "analysis/analysis.h"
#include "compilation_profile.h"
#include "lift/recovery.h"

#include "llvm/Support/raw_ostream.h"

// Measure only group construction, including unwinding on refusal. The chosen
// base is validated up front. Discovery uses RVAs. No binding observer or IR.
int main(int argc, char **argv) {
    using namespace forge;
    uint64_t base = 0;
    if (argc != 3 || llvm::StringRef(argv[2]).getAsInteger(0, base)) {
        return 2;
    }

    CompilationProfile profile;
    try {
        const AnalyzedImage image(
            std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::FunctionAnalysis),
            DebugInfo::Omit);
        const auto entry = x86::validateEntry(image, image.module().entryPoint);
        (void)x86::validateGuestBase(entry, base);

        CompilationPhase phase(&profile, CompilationStage::Recovery);
        const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                                x86::RecoveryMode::PeEntry);
        phase.finish();
        profile.recordRecovery(group);
        profile.print(llvm::outs(), true);
        return 0;
    } catch (const InspectionError &error) {
        llvm::errs() << failureKind(error.kind).code << " " << error.what() << "\n";
        profile.print(llvm::outs(), false);
        return 1;
    }
}
