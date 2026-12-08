#include "analysis/analysis.h"
#include "lift/lift.h"
#include "output/publication.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"

#include <charconv>
#include <stdexcept>
#include <string_view>

// Experimental caller of the existing production API. It changes neither the
// guest admission contract nor the generated Darwin ARM64 target configuration.
int main(int argc, char **argv) {
    try {
        if (argc != 4) {
            throw std::invalid_argument("expected input.exe entry-rva-hex output.ll");
        }

        const forge::AnalyzedImage analysis(
            std::make_unique<forge::ParsedImage>(forge::InputFile(argv[1]),
                                                 forge::ParsePolicy::FunctionAnalysis),
            forge::DebugInfo::Omit);
        const std::string_view encoded(argv[2]);
        uint32_t entry = 0;
        const auto parsed = std::from_chars(encoded.begin(), encoded.end(), entry, 16);

        if (encoded.empty() || parsed.ec != std::errc{} || parsed.ptr != encoded.end()) {
            throw std::invalid_argument("entry RVA must be a hexadecimal uint32");
        }

        llvm::LLVMContext context;
        const auto module =
            forge::generateIR(analysis, {entry, forge::EntryMode::WindowsX64I64Pair}, context);
        forge::verifyLiftedIR(*module, analysis.image().absolutePath(), entry);
        forge::publishIR(*module, analysis.image(), argv[3]);
        llvm::outs() << llvm::json::Value(
                            llvm::json::Object{{"schema", "forge.cpu3d-lift-inspection.v1"},
                                               {"status", "admitted-and-verified"},
                                               {"entry_rva", forge::hex(entry)},
                                               {"target_triple", module->getTargetTriple().str()},
                                               {"data_layout", module->getDataLayoutStr()}})
                     << '\n';
        return 0;
    } catch (const forge::InspectionError &error) {
        const auto &kind = forge::failureKind(error.kind);
        llvm::errs() << llvm::json::Value(
                            llvm::json::Object{{"schema", "forge.cpu3d-lift-inspection.v1"},
                                               {"status", "rejected"},
                                               {"code", kind.code},
                                               {"stage", kind.stage},
                                               {"message", error.what()}})
                     << '\n';
    } catch (const std::exception &error) {
        llvm::errs() << llvm::json::Value(
                            llvm::json::Object{{"schema", "forge.cpu3d-lift-inspection.v1"},
                                               {"status", "failed"},
                                               {"message", error.what()}})
                     << '\n';
    }

    return 1;
}
