#include "analysis/analysis.h"
#include "lift/recovery.h"

#include "llvm/ADT/StringExtras.h"
#include "llvm/Support/raw_ostream.h"

// Snapshot function lifting only. Keep the image, decoder and CFG alive through rendering.
int main(int argc, char **argv) {
    using namespace forge;
    if (argc != 2) {
        return 2;
    }

    const AnalyzedImage image(
        std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::FunctionAnalysis),
        DebugInfo::Omit);
    const auto entry = x86::validateEntry(image, 0x7fea);
    const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                            x86::RecoveryMode::FunctionLift);
    auto &out = llvm::outs();
    for (const auto &[address, function] : group.functions()) {
        out << "function " << address << " calls " << function.calls.size() << "\n";
        for (const auto &[start, block] : function.graph) {
            out << "block " << start << " exit " << static_cast<unsigned>(block.exit);
            for (auto target : block.successors) {
                out << " " << target;
            }
            out << "\n";

            for (const auto &step : block.steps) {
                out << "step " << step.rva << " " << step.next << " " << step.opcode << " "
                    << llvm::toHex(step.bytes) << " " << static_cast<unsigned>(step.flow) << "\n";
            }
        }
    }
}
