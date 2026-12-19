// A2.REC.8 offline probe. Runs the production PE-entry recovery and lifting on one
// synthetic image and prints the verified module. It never executes generated code.
#include "analysis/analysis.h"
#include "diagnostic.h"
#include "lift/lift.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/Format.h"
#include "llvm/Support/raw_ostream.h"

#include <exception>
#include <memory>
#include <stdexcept>

int main(int argc, char **argv) try {
    using namespace forge;

    if (argc != 2) {
        throw std::runtime_error("expected one PE path");
    }

    const AnalyzedImage analysis(
        std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::Inspection),
        DebugInfo::Omit);

    // Exported labels name the fixture's bodies. They are observations of the linked
    // image and take no part in recovery.
    for (const auto &item : analysis.module().exports) {
        for (const auto &name : item.names) {
            llvm::outs() << "; label " << name << ' ' << llvm::format_hex_no_prefix(item.rva, 1)
                         << '\n';
        }
    }

    llvm::LLVMContext context;
    ExecutableReadiness readiness;
    const auto module = generateExecutableIR(analysis, std::nullopt, context, readiness);
    verifyLiftedIR(*module, analysis.module().path, analysis.module().entryPoint);
    module->print(llvm::outs(), nullptr);
    return 0;
} catch (const forge::InspectionError &error) {
    llvm::errs() << forge::failureKind(error.kind).code << ' ' << error.what() << '\n';
    return 1;
} catch (const std::exception &error) {
    llvm::errs() << error.what() << '\n';
    return 2;
}
