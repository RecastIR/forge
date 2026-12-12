#include "analysis/analysis.h"
#include "lift/lift.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"

// Probe the same PE-entry recovery with either guest base. No native publication.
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
        llvm::LLVMContext context;
        ExecutableReadiness readiness;
        (void)generateExecutableIR(image, base, context, readiness);
        return 0;
    } catch (const InspectionError &error) {
        llvm::errs() << failureKind(error.kind).code << " " << error.what() << "\n";
        return 1;
    }
}
