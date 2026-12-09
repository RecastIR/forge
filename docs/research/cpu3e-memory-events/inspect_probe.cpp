#include "pe/dependencies.h"
#include "report.h"

#include "llvm/Support/raw_ostream.h"

#include <exception>
#include <string_view>

// Supplemental research caller. Both PE inspection and JSON rendering are the
// production implementations; this supplies only the argument shape needed by
// the existing FixtureMetadata test helper, without a second PE parser.
int main(int argc, char **argv) {
    if (argc != 5 || std::string_view(argv[1]) != "inspect" ||
        std::string_view(argv[3]) != "--format" || std::string_view(argv[4]) != "json") {
        llvm::errs() << "expected inspect input.exe --format json\n";
        return 2;
    }

    try {
        const auto report = forge::inspect(argv[2], {});
        forge::printReport(report, true, false, llvm::outs());
        return 0;
    } catch (const std::exception &error) {
        llvm::errs() << error.what() << '\n';
        return 1;
    }
}
