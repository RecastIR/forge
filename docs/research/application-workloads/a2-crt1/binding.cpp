#include "analysis/analysis.h"
#include "lift/recovery.h"

#include "llvm/Support/raw_ostream.h"

// The observer receives a successful binding before ordered publication can fail.
int main(int argc, char **argv) {
    using namespace forge;
    uint64_t base = 0;
    if (argc != 3 || llvm::StringRef(argv[2]).getAsInteger(0, base)) {
        return 2;
    }

    try {
        const AnalyzedImage image(
            std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::FunctionAnalysis),
            DebugInfo::Omit);
        const auto entry = x86::validateEntry(image, image.module().entryPoint);
        (void)x86::validateGuestBase(entry, base);
        const auto report = [](uint32_t caller, const x86::Step &step,
                               const x86::ExternalCallTarget &target) {
            const auto &binding = target.binding;
            llvm::outs() << caller << ' ' << step.rva << ' ' << target.slot << ' ' << binding.dll
                         << ' ' << binding.name << ' ' << binding.nativeSymbol << ' '
                         << (binding.returningEffects ==
                                     win64::ReturningEffects::ReadOnlyInputsExceptErrno
                                 ? "ReadOnlyInputsExceptErrno"
                                 : "other")
                         << '\n';
        };
        const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                                x86::RecoveryMode::PeEntry, report);
        return 0;
    } catch (const InspectionError &error) {
        llvm::errs() << failureKind(error.kind).code << " " << error.what() << "\n";
        return 1;
    }
}
