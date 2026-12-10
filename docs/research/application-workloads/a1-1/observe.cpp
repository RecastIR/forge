// Read-only observer of the existing validated entry, recovered group and pre-emission checks.
#include "analysis/analysis.h"
#include "lift/group_analysis.h"
#include "lift/operands.h"
#include "lift/recovery.h"

#include <iostream>

int main(int argc, char **argv) try {
    using namespace forge;
    uint32_t rva = 0;
    if (argc != 3 || llvm::StringRef(argv[2]).getAsInteger(0, rva)) {
        std::cerr << "usage: a1_static_observer PE root-RVA\n";
        return 2;
    }
    const AnalyzedImage image(
        std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::FunctionAnalysis),
        DebugInfo::Omit);
    const x86::RecoveredFunctionGroup group(image, rva);
    const auto base = group.image().module().imageBase;
    const x86::InstructionOperands operands(group.registers(), base);
    for (const auto &[entry, function] : group.functions()) {
        std::cout << "function " << std::hex << entry << " calls " << function.calls.size() << '\n';
        for (const auto &[start, block] : function.graph) {
            std::cout << "block " << start;
            for (const auto next : block.successors) {
                std::cout << ' ' << next;
            }
            std::cout << '\n';
            for (const auto &step : block.steps) {
                const auto kind = step.isDirectCall() || step.flow != x86::Flow::Fallthrough
                                      ? "control"
                                  : x86::integerInstruction(step.opcode) ? "integer"
                                  : x86::stackInstruction(step.opcode)   ? "stack"
                                  : x86::isNoop(step)                    ? "noop"
                                  : operands.resultRegister(step)        ? "result"
                                                                         : "unrecognized";
                std::cout << "step " << step.rva << ' ' << step.opcode.str() << ' ' << kind << '\n';
            }
        }
    }
    std::cout << "root-imports " << group.requiredImports().size() << '\n';
    (void)x86::analyzeGroup(group, base, EntryMode::WindowsX64I64Pair, true);
    std::cout << "checked pair pre-emission analysis passed\n";
    return 0;
} catch (const forge::InspectionError &failure) {
    std::cerr << forge::failureKind(failure.kind).code.str() << " " << failure.what() << '\n';
    if (failure.context.instructionRva) {
        std::cerr << "instruction 0x" << std::hex << *failure.context.instructionRva << ' '
                  << failure.context.opcode << ' ' << failure.context.bytes << '\n';
    }
    return 3;
}
