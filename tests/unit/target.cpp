#include "analysis/analysis.h"
#include "lift/lift.h"
#include "output/build_environment.h"
#include "output/darwin.h"
#include "output/executable.h"
#include "output/publication.h"
#include "target/configuration.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"
#include "llvm/Target/TargetMachine.h"

#include <cerrno>
#include <fcntl.h>
#include <fstream>
#include <sys/wait.h>
#include <unistd.h>

namespace {
    using namespace forge;

    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    template <typename Operation> void rejects(FailureCode expected, Operation operation) {
        try {
            operation();
        } catch (const InspectionError &error) {
            if (error.kind == expected) {
                return;
            }

            throw std::runtime_error(std::string("unexpected rejection: ") + error.what());
        }

        throw std::runtime_error("invalid target/configuration was accepted");
    }

    void checkNativeRequests() {
        const auto implicit = resolveNativeTarget();
        NativeTargetRequest explicitRequest;
        explicitRequest.triple = implicit.triple();
        explicitRequest.cpu = implicit.cpu();
        explicitRequest.features = implicit.features();
        explicitRequest.minimumDeployment = implicit.minimumDeployment();
        const auto explicitTarget = resolveNativeTarget(explicitRequest);
        check(implicit.identity() == explicitTarget.identity(), "default native profile changed");
        check(implicit.machine().getTargetTriple().isMacOSX() &&
                  implicit.machine().getTargetTriple().getArch() == llvm::Triple::aarch64,
              "build machine selected the execution target");

        NativeTargetRequest windows;
        windows.os = OperatingSystem::Windows;
        windows.architecture = NativeArchitecture::X64;
        windows.abi = NativeABI::WindowsX64;
        windows.objectFormat = windows.executableFormat = NativeFormat::COFF;
        rejects(FailureCode::UnsupportedTarget, [&] { (void)resolveNativeTarget(windows); });
        windows.os = OperatingSystem::Linux;
        rejects(FailureCode::UnsupportedTarget, [&] { (void)resolveNativeTarget(windows); });

        auto wrongABI = NativeTargetRequest{};
        wrongABI.abi = NativeABI::WindowsX64;
        rejects(FailureCode::NativeABI, [&] { (void)resolveNativeTarget(wrongABI); });
        auto wrongFormat = NativeTargetRequest{};
        wrongFormat.objectFormat = NativeFormat::COFF;
        rejects(FailureCode::TargetConfiguration, [&] { (void)resolveNativeTarget(wrongFormat); });

        for (auto member :
             {&NativeTargetRequest::triple, &NativeTargetRequest::cpu,
              &NativeTargetRequest::features, &NativeTargetRequest::minimumDeployment}) {
            auto invalid = NativeTargetRequest{};
            invalid.*member = "unavailable";
            rejects(FailureCode::TargetConfiguration, [&] { (void)resolveNativeTarget(invalid); });
        }

        llvm::LLVMContext context;
        llvm::Module late("late", context);
        llvm::Function::Create(llvm::FunctionType::get(llvm::Type::getVoidTy(context), false),
                               llvm::Function::ExternalLinkage, "already.constructed", late);
        rejects(FailureCode::TargetConfiguration, [&] { implicit.configureModule(late); });
    }

    void checkGuestRequests(const AnalyzedImage &analysis) {
        TargetRequest request;
        const auto target = resolveTarget(analysis.image(), request);
        check(target.guest().addressBits == 64 && target.guest().dataModel == GuestDataModel::LLP64,
              "native layout changed guest data interpretation");

        request.guest.machine = llvm::COFF::IMAGE_FILE_MACHINE_I386;
        rejects(FailureCode::GuestConfiguration,
                [&] { (void)resolveTarget(analysis.image(), request); });
        request = {};
        request.guest.mode = GuestMode::Protected32;
        rejects(FailureCode::GuestConfiguration,
                [&] { (void)resolveTarget(analysis.image(), request); });
        request = {};
        request.guest.addressBits = 32;
        rejects(FailureCode::GuestConfiguration,
                [&] { (void)resolveTarget(analysis.image(), request); });
        request = {};
        request.guest.abi = GuestABI::WindowsX86;
        rejects(FailureCode::GuestConfiguration,
                [&] { (void)resolveTarget(analysis.image(), request); });

        // A conflicting target cannot get as far as invalid entry recovery.
        llvm::LLVMContext context;
        LiftRequest lift{0, EntryMode::WindowsX64I64Pair};
        lift.target = request;
        rejects(FailureCode::GuestConfiguration,
                [&] { (void)generateIR(analysis, lift, context); });
        lift.target = {};
        lift.target.native.os = OperatingSystem::Windows;
        rejects(FailureCode::UnsupportedTarget, [&] { (void)generateIR(analysis, lift, context); });
    }

    void checkArchiveSnapshot(const fs::path &directory) {
        const auto input = directory / "archive.input";
        const auto staged = directory / "archive.snapshot";
        std::ofstream(input, std::ios::binary) << "owned native archive bytes";
        const auto child = ::fork();
        check(child >= 0, "cannot fork the closed-stream snapshot control");

        if (child == 0) {
            for (int fd = STDIN_FILENO; fd <= STDERR_FILENO; ++fd) {
                if (::close(fd) != 0 && errno != EBADF) {
                    ::_exit(1);
                }
            }

            try {
                build::snapshotArtifact(input, staged);

                for (int fd = STDIN_FILENO; fd <= STDERR_FILENO; ++fd) {
                    if (::fcntl(fd, F_GETFD) != -1 || errno != EBADF) {
                        ::_exit(2);
                    }
                }
            } catch (const std::exception &) {
                ::_exit(3);
            }

            ::_exit(0);
        }

        int status = 0;
        pid_t waited;

        do {
            waited = ::waitpid(child, &status, 0);
        } while (waited < 0 && errno == EINTR);

        check(waited == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
              "archive snapshot failed or retained a reused standard descriptor");
        const auto bytes = InputFile(staged).read();
        check(bytes->getBuffer() == "owned native archive bytes", "archive snapshot changed bytes");
    }

    void checkPublication(const AnalyzedImage &analysis) {
        llvm::SmallString<128> temporary;

        if (const auto error = llvm::sys::fs::createUniqueDirectory("forge-target", temporary)) {
            throw std::system_error(error);
        }

        llvm::scope_exit cleanup([&] { (void)llvm::sys::fs::remove_directories(temporary); });
        const fs::path directory(temporary.c_str());
        const auto output = directory / "output";
        std::ofstream(output) << "previous valid output";
        llvm::LLVMContext context;
        auto module = generateIR(analysis, {0x1000, EntryMode::WindowsX64I64Pair}, context);
        const auto target = resolveTarget(analysis.image());
        target.validateModule(*module);
        check(module->getDataLayout() == target.machine().createDataLayout(),
              "IR layout did not come from the selected target machine");

        const auto triple = module->getTargetTriple();
        module->setTargetTriple(llvm::Triple("x86_64-pc-windows-msvc"));
        rejects(FailureCode::TargetConfiguration,
                [&] { publishIR(*module, analysis.image(), output); });
        module->setTargetTriple(triple);
        const auto layout = module->getDataLayout();
        module->setDataLayout("e-p:32:32");
        rejects(FailureCode::TargetConfiguration,
                [&] { publishNativeObject(*module, analysis.image(), output, {}, false); });
        module->setDataLayout(layout);

        auto &function = *module->getFunction("forge_lifted");
        function.addFnAttr("target-features", "+sve");
        rejects(FailureCode::TargetConfiguration,
                [&] { publishIR(*module, analysis.image(), output); });
        function.removeFnAttr("target-features");

        ExecutableToolchain tools;
        tools.target.os = OperatingSystem::Windows;
        rejects(FailureCode::UnsupportedTarget,
                [&] { publishNativeObject(*module, analysis.image(), output, tools, false); });
        tools.target = {};
        rejects(FailureCode::NativeTool,
                [&] { publishNativeObject(*module, analysis.image(), output, tools, false); });

        const auto bytes = llvm::MemoryBuffer::getFile(output.native());
        check(bytes && (*bytes)->getBuffer() == "previous valid output",
              "rejected configuration replaced a previous valid product");
        size_t entries = 0;

        for (const auto &entry : fs::directory_iterator(directory)) {
            (void)entry;
            ++entries;
        }

        check(entries == 1, "rejected configuration leaked output staging");
        checkArchiveSnapshot(directory);
    }
} // namespace

int main(int argc, char **argv) try {
    if (argc == 3 && std::string_view(argv[1]) == "--object") {
        const auto target = forge::resolveNativeTarget();
        const auto observation = forge::darwin::verifyObject(argv[2], target, false);
        llvm::outs() << observation.minimumDeployment << '\n';
        return 0;
    }

    if (argc >= 4 && std::string_view(argv[1]) == "--archive") {
        const std::string_view role(argv[2]);
        check(role == "runtime" || role == "startup", "invalid archive role");
        const auto kind = role == "runtime" ? forge::darwin::ArchiveRole::Runtime
                                            : forge::darwin::ArchiveRole::Startup;
        const std::vector<std::string> linkFlags(argv + 4, argv + argc);
        llvm::outs() << forge::darwin::validateArchive(argv[3], kind, linkFlags) << '\n';
        return 0;
    }

    check(argc == 2, "expected an add.exe fixture");
    const forge::AnalyzedImage analysis(
        std::make_unique<forge::ParsedImage>(forge::InputFile(argv[1]),
                                             forge::ParsePolicy::FunctionAnalysis),
        forge::DebugInfo::Omit);
    checkNativeRequests();
    checkGuestRequests(analysis);
    checkPublication(analysis);
} catch (const forge::InspectionError &error) {
    llvm::errs() << forge::failureKind(error.kind).code << ": " << error.what() << '\n';
    return 1;
} catch (const std::exception &error) {
    llvm::errs() << "target contract: " << error.what() << '\n';
    return 1;
}
