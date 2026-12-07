#include "commands/lift.h"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/ADT/SmallString.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/MemoryBuffer.h"

#include <string_view>

namespace {
    std::string readIR(const std::filesystem::path &path) {
        const auto buffer = llvm::MemoryBuffer::getFile(path.native());

        if (!buffer) {
            throw std::system_error(buffer.getError());
        }

        return (*buffer)->getBuffer().str();
    }

    void checkProfile(llvm::StringRef diagnostic, bool success, size_t irBytes,
                      bool recoveryStarted = true) {
        // The executor emits the profile after handled diagnostics. Its outer CLI caller
        // may subsequently append usage text when the executor rethrows an exception.
        diagnostic = diagnostic.trim();
        const auto newline = diagnostic.rfind('\n');

        if (newline != llvm::StringRef::npos) {
            diagnostic = diagnostic.drop_front(newline + 1);
        }

        auto parsed = llvm::json::parse(diagnostic);

        if (!parsed) {
            throw std::runtime_error(llvm::toString(parsed.takeError()));
        }

        const auto *object = parsed->getAsObject();
        const auto *counts = object ? object->getObject("counts") : nullptr;
        const auto *stages = object ? object->getArray("stages") : nullptr;

        if (!counts || !stages || object->getString("schema") != "forge.compilation-profile.v1" ||
            object->getBoolean("success") != success ||
            counts->getInteger("catalogue_functions") != 1) {
            throw std::runtime_error("missing or incorrect compilation profile");
        }

        if (success) {
            if (counts->getInteger("recovered_functions") != 1 ||
                counts->getInteger("recovered_basic_blocks") != 1 ||
                counts->getInteger("call_graph_edges") != 0 ||
                counts->getInteger("serialized_ir_bytes") != static_cast<int64_t>(irBytes) ||
                counts->getInteger("recovered_instructions").value_or(0) <= 0 ||
                counts->getInteger("llvm_instructions").value_or(0) <= 0) {
                throw std::runtime_error(
                    "profile counts disagree with the single-function fixture");
            }
        } else if (counts->getInteger("recovered_instructions") ||
                   counts->getInteger("llvm_instructions") ||
                   counts->getInteger("serialized_ir_bytes")) {
            throw std::runtime_error(
                "failed compilation reported measurements for uncompleted stages");
        }

        bool sawRecovery = false, sawSerialization = false;

        for (const auto &value : *stages) {
            const auto *row = value.getAsObject();

            if (!row || row->getBoolean("complete") != true ||
                row->getNumber("wall_seconds").value_or(-1) < 0 ||
                !row->getInteger("start_unix_ns") || !row->getInteger("end_unix_ns")) {
                throw std::runtime_error("incomplete stage measurement");
            }

            if (row->getString("stage") == "recovery") {
                sawRecovery = true;

                if (row->getBoolean("failed") != !success) {
                    throw std::runtime_error("recovery failure was not retained in profile");
                }
            }

            sawSerialization |= row->getString("stage") == "ir_serialization";
        }

        if (sawRecovery != recoveryStarted || sawSerialization != success) {
            throw std::runtime_error("profile contains incorrect stage boundaries");
        }
    }
} // namespace

int main(int argc, char **argv) try {
    if (argc != 2) {
        throw std::invalid_argument("expected the add.exe fixture");
    }

    llvm::SmallString<128> directory;

    if (auto error = llvm::sys::fs::createUniqueDirectory("forge-lift-command", directory)) {
        throw std::system_error(error);
    }

    llvm::scope_exit cleanup([&] {
        if (auto error = llvm::sys::fs::remove_directories(directory)) {
            llvm::errs() << "removing " << directory << ": " << error.message() << '\n';
        }
    });
    forge::cli::LiftOptions options;
    options.input = argv[1];
    options.output = std::filesystem::path(directory.c_str()) / "function.ll";
    options.request.startRva = 0x1000;
    options.jsonDiagnostics = true;
    std::string diagnostic;
    llvm::raw_string_ostream err(diagnostic);

    if (forge::cli::executeLift(options, err) != 0 || !diagnostic.empty()) {
        throw std::runtime_error("lift did not succeed silently: " + diagnostic);
    }

    const auto ir = readIR(options.output);

    if (ir.find("@forge_lifted_1000(") == std::string::npos) {
        throw std::runtime_error("missing lifted function");
    }

    options.request.startRva += 1;

    if (forge::cli::executeLift(options, err) != 1 || readIR(options.output) != ir) {
        throw std::runtime_error("invalid entry must fail and preserve the previous IR");
    }

    auto parsed = llvm::json::parse(diagnostic);

    if (!parsed) {
        throw std::runtime_error(llvm::toString(parsed.takeError()));
    }

    const auto *object = parsed->getAsObject();
    const auto *context = object ? object->getObject("context") : nullptr;

    if (!context || object->getString("code") != "ENTRY_INVALID_START" ||
        context->getString("entry_rva") != "0x1001" ||
        context->getString("input") != options.input.native()) {
        throw std::runtime_error("incorrect lift diagnostic: " + diagnostic);
    }

    options.profile = true;
    options.request.startRva = 0x1000;
    diagnostic.clear();

    if (forge::cli::executeLift(options, err) != 0 || readIR(options.output) != ir) {
        throw std::runtime_error("profiling changed the generated module");
    }

    checkProfile(diagnostic, true, ir.size());
    options.request.startRva += 1;
    diagnostic.clear();

    if (forge::cli::executeLift(options, err) != 1 || readIR(options.output) != ir ||
        diagnostic.find("ENTRY_INVALID_START") == std::string::npos) {
        throw std::runtime_error("profiling changed failure diagnostics or output preservation");
    }

    checkProfile(diagnostic, false, ir.size());

    const auto image = readIR(options.input);
    options.output = options.input;
    diagnostic.clear();
    bool rejectedAlias = false;

    try {
        (void)forge::cli::executeLift(options, err);
    } catch (const std::invalid_argument &error) {
        rejectedAlias = true;

        if (std::string_view(error.what()).find("--output must differ") == std::string_view::npos) {
            throw;
        }
    }

    if (!rejectedAlias || readIR(options.input) != image) {
        throw std::runtime_error("profiled output alias changed rejection or input preservation");
    }

    checkProfile(diagnostic, false, 0, /*recoveryStarted=*/false);
} catch (const std::exception &error) {
    llvm::errs() << "lift command: " << error.what() << '\n';
    return 1;
}
