#include "output/executable.h"
#include "analysis/analysis.h"
#include "lift/lift.h"

#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"

#include <optional>
#include <string_view>

namespace {
    struct Options {
        std::filesystem::path input, output;
        forge::ExecutableToolchain tools;
        std::optional<uint64_t> guestBase;
        forge::NativeOutput product = forge::NativeOutput::Executable;
        bool detached = false, ir = false, optimize = false;
    };

    Options parseOptions(int argc, char **argv) {
        Options result;
        std::optional<bool> optimization;

        while (argc > 1) {
            const std::string_view option(argv[1]);

            if (option == "--detached") {
                result.detached = true;
            } else if (option == "--optimize" || option == "--unoptimized") {
                optimization = option == "--optimize";
            } else if (option == "--guest-base" && argc >= 4) {
                uint64_t value;

                if (llvm::StringRef(argv[2]).getAsInteger(0, value)) {
                    throw std::invalid_argument("invalid guest base");
                }

                result.guestBase = value;
                --argc;
                ++argv;
            } else {
                break;
            }

            --argc;
            ++argv;
        }

        const bool object = argc == 6 && std::string_view(argv[2]) == "--object";

        if (argc != 2 && !object && argc < 9) {
            throw std::invalid_argument("expected PE [--object output opt llc | output opt llc "
                                        "xcrun startup runtime sdk flags...]");
        }

        result.input = argv[1];
        result.ir = argc == 2;
        result.product = object ? forge::NativeOutput::Object : forge::NativeOutput::Executable;
        // Preserve the original driver defaults: objects use O2, executables use O0.
        result.optimize = optimization.value_or(object);

        if (object) {
            result.output = argv[3];
            result.tools.opt = argv[4];
            result.tools.llc = argv[5];
        } else if (!result.ir) {
            result.output = argv[2];
            result.tools = {argv[3], argv[4], argv[5], argv[6], argv[7], argv[8], {}};
            result.tools.linkFlags.assign(argv + 9, argv + argc);
        }

        return result;
    }

    void publishBorrowed(const llvm::Module &module, const forge::AnalyzedImage &analysis,
                         const Options &options) {
        try {
            if (options.product == forge::NativeOutput::Object) {
                forge::publishNativeObject(module, analysis.image(), options.output, options.tools,
                                           options.optimize);
            } else {
                forge::publishExecutable(module, analysis.image(), options.output, options.tools,
                                         options.optimize);
            }
        } catch (...) {
            forge::verifyLiftedIR(module, options.input, analysis.module().entryPoint);
            throw;
        }

        // The borrowed APIs must leave their caller's IR and context usable.
        forge::verifyLiftedIR(module, options.input, analysis.module().entryPoint);
    }
} // namespace

int main(int argc, char **argv) try {
    const auto options = parseOptions(argc, argv);
    std::optional<forge::NativeCompilation> native;
    {
        forge::AnalyzedImage analysis(
            std::make_unique<forge::ParsedImage>(forge::InputFile(options.input),
                                                 forge::ParsePolicy::FunctionAnalysis),
            forge::DebugInfo::Omit);
        llvm::LLVMContext context;
        forge::ExecutableReadiness readiness;
        const auto module =
            forge::generateExecutableIR(analysis, options.guestBase, context, readiness);

        if (options.ir) {
            module->print(llvm::outs(), nullptr);
            return 0;
        }

        if (options.detached) {
            native.emplace(*module, forge::PublicationIdentity(analysis.image()), options.output,
                           options.tools, options.optimize, options.product);
        } else {
            publishBorrowed(*module, analysis, options);
        }
    }

    if (native) {
        native->publish();
    }
} catch (const forge::InspectionError &error) {
    llvm::errs() << forge::failureKind(error.kind).code << ": " << error.what() << '\n';
    return 1;
} catch (const std::exception &error) {
    llvm::errs() << "executable contract: " << error.what() << '\n';
    return 1;
}
