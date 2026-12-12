#include "analysis_input.h"
#include "commands/lift.h"
#include "pe/dependencies.h"
#include "report.h"

#include <string_view>

void survey(const forge::ParsedImage &image);

// The CLI's parser-free command implementation owns executable recovery and diagnostics.
int main(int argc, char **argv) {
    using namespace forge;

    if (argc != 3) {
        return 2;
    }

    const std::string_view action(argv[1]);
    const fs::path input(argv[2]);

    try {
        if (action == "inspect") {
            const auto report = inspect(input, {});
            printReport(report, true, false, llvm::outs());
            printDiagnostics(report, llvm::errs());
            return report.strictFailure ? 3 : 0;
        }

        if (action == "analyze") {
            auto stage = FailureCode::InputInternal;
            const auto analysis = cli::analyzeInput(input, DebugInfo::Enrich, stage);
            printAnalysis(analysis, true, llvm::outs());
            printFindings(analysis, input, llvm::errs());
            return analysis.findings().empty() ? 0 : 3;
        }

        if (action == "layout") {
            const ParsedImage image(InputFile(input), ParsePolicy::FunctionAnalysis);
            image.validateExecutableLayout(image.module().imageBase);
            return 0;
        }

        if (action == "sites") {
            const ParsedImage image(InputFile(input), ParsePolicy::FunctionAnalysis);
            survey(image);
            return 0;
        }

        if (action == "lift") {
            cli::LiftOptions options;
            options.input = input;
            options.output = "qr-native";
            options.executable = true;
            options.jsonDiagnostics = true;
            options.profile = true;
            return cli::executeLift(options, llvm::errs());
        }
    } catch (const InspectionError &error) {
        printFailure(error, input, llvm::errs());
        return 1;
    }

    return 2;
}
