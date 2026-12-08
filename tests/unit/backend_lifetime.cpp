#include "../support/allocation_injection.h"
#include "analysis/analysis.h"
#include "lift/lift.h"
#include "output/executable.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/ADT/SmallString.h"
#include "llvm/IR/BasicBlock.h"
#include "llvm/IR/Function.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Type.h"
#include "llvm/IR/ValueHandle.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/raw_ostream.h"

#include <csignal>
#include <cstdlib>
#include <fstream>
#include <string_view>
#include <sys/resource.h>
#include <type_traits>

namespace {
    using namespace forge;

    static_assert(!std::is_copy_constructible_v<NativeCompilation> &&
                  !std::is_move_constructible_v<NativeCompilation>);

    struct TestInputs {
        fs::path fixture, probe;
    };

    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    std::string read(const fs::path &path) {
        auto buffer = llvm::MemoryBuffer::getFile(path.native());

        if (!buffer) {
            throw std::system_error(buffer.getError());
        }

        return (*buffer)->getBuffer().str();
    }

    void write(const fs::path &path, const char *contents) {
        std::ofstream stream(path, std::ios::binary);
        stream.exceptions(std::ios::failbit | std::ios::badbit);
        stream << contents;
        stream.close();
    }

    bool released(const std::vector<test::AllocationRecord> &records, const void *owner) {
        for (auto row = records.rbegin(); row != records.rend(); ++row) {
            if (row->block == owner) {
                return row->released;
            }
        }

        throw std::runtime_error("the owner allocation was not observed");
    }

    // A ValueHandle observes an actual IR object's destruction. Its callback also uses
    // the context, so reversing module/context destruction is exercised under ASan.
    class ModuleDeletion final : public llvm::CallbackVH {
      public:
        explicit ModuleDeletion(llvm::Module &module, bool trackedContext = false)
            : CallbackVH(&*module.begin()), context(&module.getContext()),
              integer(llvm::Type::getInt64Ty(*context)), trackedContext(trackedContext) {}

        bool observed = false, contextValid = false;

      private:
        void deleted() override {
            observed = true;
            const bool contextLive =
                !trackedContext || !released(test::recordedAllocations(), context);
            contextValid = contextLive && llvm::Type::getInt64Ty(*context) == integer;
            context = nullptr;
            integer = nullptr;
            setValPtr(nullptr);
        }

        llvm::LLVMContext *context;
        llvm::Type *integer;
        bool trackedContext;
    };

    std::unique_ptr<AnalyzedImage> analyze(const fs::path &path) {
        return std::make_unique<AnalyzedImage>(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::FunctionAnalysis),
            DebugInfo::Omit);
    }

    void checkFiles(const fs::path &directory, bool launched) {
        size_t files = 0;

        for (const auto &entry : fs::directory_iterator(directory)) {
            check(entry.path().filename() == "output" ||
                      (launched && entry.path().filename() == "backend"),
                  "native compilation left an unpublished temporary");
            ++files;
        }

        check(files == (launched ? 2U : 1U), "native compilation lost a retained file");
    }

    void configureProbe(const fs::path &directory, const char *action) {
        const auto marker = directory / "backend";
        check(setenv("FORGE_TEST_BACKEND_MARKER", marker.c_str(), 1) == 0 &&
                  setenv("FORGE_TEST_BACKEND_ACTION", action, 1) == 0,
              "cannot configure the child tool probe");
    }

    // This same binary acts as a real external tool. A constructor that starts a tool
    // prematurely leaves the marker before the test's frontend owners are released.
    int backendProbe(int argc, char **argv) {
        const auto *marker = std::getenv("FORGE_TEST_BACKEND_MARKER");
        const auto *action = std::getenv("FORGE_TEST_BACKEND_ACTION");
        check(marker && action, "backend probe lacks its test configuration");
        std::ofstream stream(marker, std::ios::app);
        stream.exceptions(std::ios::failbit | std::ios::badbit);
        stream << argv[1] << '\n';
        stream.close();

        if (std::string_view(action) != "invalid-object") {
            return 67;
        }

        for (int index = 1; index + 1 < argc; ++index) {
            if (std::string_view(argv[index]) == "-o") {
                write(argv[index + 1], "this is not a native object");
                return 0;
            }
        }

        throw std::runtime_error("backend probe did not receive an output path");
    }

    void checkDetachedOwners(const TestInputs &inputs, const fs::path &directory, bool optimize,
                             bool publish) {
        fs::create_directory(directory);
        write(directory / "output", "previous output");
        configureProbe(directory, "fail");
        ExecutableToolchain tools;
        tools.opt = tools.llc = inputs.probe;
        test::startRecording();
        auto analysis = analyze(inputs.fixture);
        auto context = std::make_unique<llvm::LLVMContext>();
        ExecutableReadiness readiness;
        auto module = generateExecutableIR(*analysis, std::nullopt, *context, readiness);
        ModuleDeletion deletion(*module, true);
        const void *analysisOwner = analysis.get(), *imageOwner = &analysis->image(),
                   *moduleOwner = module.get(), *contextOwner = context.get();
        test::pauseRecording();
        auto native = std::make_unique<NativeCompilation>(
            *module, PublicationIdentity(analysis->image()), directory / "output", tools, optimize,
            NativeOutput::Object);
        check(!fs::exists(directory / "backend"), "preparation launched a backend tool");
        const auto retained = test::recordedAllocations();
        check(!deletion.observed && !released(retained, analysisOwner) &&
                  !released(retained, imageOwner) && !released(retained, moduleOwner) &&
                  !released(retained, contextOwner),
              "preparation consumed a borrowed frontend owner");

        // No analysis, image, module or context owner crosses the handoff. The retained
        // allocation records contain addresses only and never dereference freed objects.
        analysis.reset();
        module.reset();
        check(deletion.observed && deletion.contextValid,
              "IR destruction did not occur while its context was valid");
        context.reset();
        const auto records = test::stopRecording();
        check(released(records, analysisOwner) && released(records, imageOwner) &&
                  released(records, moduleOwner) && released(records, contextOwner),
              "frontend owner survived the native backend handoff");

        if (publish) {
            try {
                native->publish();
                throw std::runtime_error("accepted a failed external backend");
            } catch (const InspectionError &error) {
                check(error.kind ==
                          (optimize ? FailureCode::NativeOptimization : FailureCode::NativeCodegen),
                      "backend failure lost its stage classification");
                check(error.context.input == inputs.fixture &&
                          error.context.output == directory / "output",
                      "backend failure lost detached diagnostic provenance");
            }

            const auto invocation = read(directory / "backend");
            check(invocation == (optimize ? "-passes=default<O2>\n" : "-O0\n"),
                  "backend configuration changed or failure launched another stage");

            try {
                native->publish();
                throw std::runtime_error("a completed backend attempt was reusable");
            } catch (const InspectionError &error) {
                check(error.kind == FailureCode::PublicationInternal,
                      "repeated handoff lost its invalid-state diagnostic");
            }

            check(read(directory / "backend") == invocation, "repeated handoff launched a tool");
        }

        native.reset();
        check(read(directory / "output") == "previous output",
              "failed or abandoned handoff replaced the old output");
        checkFiles(directory, publish);
    }

    void checkBorrowedOwners(const TestInputs &inputs, const fs::path &directory,
                             bool invalidObject) {
        fs::create_directory(directory);
        write(directory / "output", "previous output");
        configureProbe(directory, invalidObject ? "invalid-object" : "fail");
        auto analysis = analyze(inputs.fixture);
        llvm::LLVMContext context;
        ExecutableReadiness readiness;
        auto module = generateExecutableIR(*analysis, std::nullopt, context, readiness);
        ModuleDeletion deletion(*module);
        ExecutableToolchain tools;
        tools.llc = inputs.probe;

        try {
            publishNativeObject(*module, analysis->image(), directory / "output", tools, false);
            throw std::runtime_error("accepted a failed or invalid native object");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::NativeCodegen,
                  "native object failure lost its classification");
        }

        check(!deletion.observed, "borrowed publication destroyed its caller's module");
        verifyLiftedIR(*module, inputs.fixture, analysis->module().entryPoint);
        check(read(directory / "output") == "previous output",
              "failed borrowed publication replaced the destination");
        checkFiles(directory, true);
    }

    void checkPreparationFailures(const TestInputs &inputs, const fs::path &directory,
                                  bool invalidIR) {
        fs::create_directory(directory);
        write(directory / "output", "previous output");
        configureProbe(directory, "fail");
        auto analysis = analyze(inputs.fixture);
        llvm::LLVMContext context;
        ExecutableReadiness readiness;
        auto module = generateExecutableIR(*analysis, std::nullopt, context, readiness);
        ExecutableToolchain tools;
        tools.llc = inputs.probe;

        if (invalidIR) {
            auto *type = llvm::FunctionType::get(llvm::Type::getVoidTy(context), false);
            auto *function = llvm::Function::Create(type, llvm::Function::ExternalLinkage,
                                                    "unterminated", module.get());
            (void)llvm::BasicBlock::Create(context, "entry", function);
        }

        rlimit limit{};
        struct sigaction previous{}, ignored{};

        if (!invalidIR) {
            check(getrlimit(RLIMIT_FSIZE, &limit) == 0, "cannot inspect the file-size limit");
            ignored.sa_handler = SIG_IGN;
            sigemptyset(&ignored.sa_mask);
            check(sigaction(SIGXFSZ, &ignored, &previous) == 0,
                  "cannot retain failed serialization as an I/O diagnostic");
        }

        llvm::scope_exit restore([&] {
            if (!invalidIR) {
                (void)setrlimit(RLIMIT_FSIZE, &limit);
                (void)sigaction(SIGXFSZ, &previous, nullptr);
            }
        });

        if (!invalidIR) {
            const rlimit bounded{64, limit.rlim_max};
            check(setrlimit(RLIMIT_FSIZE, &bounded) == 0, "cannot bound serialized output");
        }

        try {
            NativeCompilation native(*module, PublicationIdentity(analysis->image()),
                                     directory / "output", tools, false, NativeOutput::Object);
            throw std::runtime_error("accepted an incomplete backend handoff");
        } catch (const InspectionError &error) {
            check(invalidIR ? error.kind == FailureCode::VerificationFailed
                            : error.kind == FailureCode::OutputWrite ||
                                  error.kind == FailureCode::OutputClose,
                  "preparation failure lost its verification or serialization diagnostic");
        }

        check(!fs::exists(directory / "backend"), "failed preparation launched a backend");
        check(read(directory / "output") == "previous output",
              "failed preparation replaced an existing destination");
        checkFiles(directory, false);
    }
} // namespace

int main(int argc, char **argv) try {
    if (argc > 1 && (std::string_view(argv[1]).starts_with("-O") ||
                     std::string_view(argv[1]).starts_with("-passes="))) {
        return backendProbe(argc, argv);
    }

    if (argc != 2) {
        throw std::invalid_argument("expected the executable-return.exe fixture");
    }

    llvm::SmallString<128> temporary;

    if (auto error = llvm::sys::fs::createUniqueDirectory("forge-backend-lifetime", temporary)) {
        throw std::system_error(error);
    }

    const fs::path directory(temporary.c_str());
    const TestInputs inputs{argv[1], fs::absolute(argv[0])};
    llvm::scope_exit cleanup([&] {
        if (auto error = llvm::sys::fs::remove_directories(temporary)) {
            llvm::errs() << "removing " << temporary << ": " << error.message() << '\n';
        }

        (void)unsetenv("FORGE_TEST_BACKEND_MARKER");
        (void)unsetenv("FORGE_TEST_BACKEND_ACTION");
    });
    checkDetachedOwners(inputs, directory / "o0", false, true);
    checkDetachedOwners(inputs, directory / "o2", true, true);
    checkDetachedOwners(inputs, directory / "abandoned", false, false);
    checkBorrowedOwners(inputs, directory / "borrowed-failure", false);
    checkBorrowedOwners(inputs, directory / "invalid-object", true);
    checkPreparationFailures(inputs, directory / "invalid-ir", true);
    checkPreparationFailures(inputs, directory / "serialization", false);
} catch (const std::exception &error) {
    llvm::errs() << "backend lifetime: " << error.what() << '\n';
    return 1;
}
