#include "analysis/analysis.h"
#include "lift/recovery.h"

#include "llvm/Object/ObjectFile.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
    using namespace forge;

    llvm::json::Object failure(const InspectionError &error) {
        const auto &context = error.context;
        llvm::json::Object result{{"status", "rejected"},
                                  {"code", failureKind(error.kind).code},
                                  {"message", std::string(error.what())},
                                  {"opcode", context.opcode},
                                  {"bytes", context.bytes}};
        if (context.instructionRva) {
            result["instruction_rva"] = *context.instructionRva;
        }
        if (context.branchTarget) {
            result["branch_target"] = *context.branchTarget;
        }
        if (context.sourceCall) {
            result["caller_rva"] = context.sourceCall->caller;
            result["call_site_rva"] = context.sourceCall->instruction;
        }
        return result;
    }

    llvm::json::Object recover(const std::filesystem::path &path, uint32_t entry) {
        const auto started = std::chrono::steady_clock::now();
        llvm::json::Object result;
        try {
            const AnalyzedImage analysis(
                std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::FunctionAnalysis),
                DebugInfo::Omit);
            const x86::RecoveredFunctionGroup group(analysis, entry);
            size_t instructions = 0, blocks = 0, edges = 0;
            for (const auto &[rva, function] : group.functions()) {
                (void)rva;
                blocks += function.graph.size();
                for (const auto &[blockRva, block] : function.graph) {
                    (void)blockRva;
                    instructions += block.steps.size();
                    edges += block.successors.size();
                }
            }
            result =
                llvm::json::Object{{"status", "recovered"},
                                   {"functions", static_cast<int64_t>(group.functions().size())},
                                   {"instructions", static_cast<int64_t>(instructions)},
                                   {"blocks", static_cast<int64_t>(blocks)},
                                   {"intraprocedural_edges", static_cast<int64_t>(edges)}};
        } catch (const InspectionError &error) {
            result = failure(error);
        }
        result["parse_analyze_recover_nanoseconds"] =
            static_cast<int64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(
                                     std::chrono::steady_clock::now() - started)
                                     .count());
        return result;
    }

    void replace(std::string &bytes, uint64_t offset, const std::string &payload) {
        if (offset > bytes.size() || payload.size() > bytes.size() - offset) {
            throw std::runtime_error("specimen edit outside captured input");
        }
        bytes.replace(static_cast<size_t>(offset), payload.size(), payload);
    }

    std::string call(uint32_t instruction, uint32_t target) {
        const int64_t relative = int64_t(target) - instruction - 5;
        if (relative < INT32_MIN || relative > INT32_MAX) {
            throw std::runtime_error("specimen CALL displacement outside rel32");
        }
        const auto bits = static_cast<uint32_t>(relative);
        std::string result(1, '\xe8');
        for (unsigned shift = 0; shift < 32; shift += 8) {
            result += static_cast<char>((bits >> shift) & 255U);
        }
        return result;
    }
} // namespace

int main(int argc, char **argv) try {
    if (argc != 3) {
        throw std::runtime_error("usage: recover ORIGINAL_LEAVES.exe OUTPUT_DIRECTORY");
    }
    const std::filesystem::path input(argv[1]), output(argv[2]);
    // Inspection retains export metadata needed to select the existing fixture's caller.
    // Candidate recovery above uses FunctionAnalysis, matching the CLI recovery path.
    const AnalyzedImage original(
        std::make_unique<ParsedImage>(InputFile(input), ParsePolicy::Inspection), DebugInfo::Omit);
    uint32_t caller = 0, start = 0;
    for (const auto &symbol : original.module().exports) {
        if (std::find(symbol.names.begin(), symbol.names.end(), "call_leaves") !=
            symbol.names.end()) {
            caller = symbol.rva;
        }
    }
    for (const auto &section : original.module().sections) {
        if (section.name == ".probe") {
            start = section.rva;
        }
    }
    if (!caller || !start || start > UINT32_MAX - 8) {
        throw std::runtime_error("expected existing leaves fixture entries");
    }
    const auto callerBytes = original.image().mapRva(caller, 21);
    const auto probeBytes = original.image().mapRva(start, 9);
    if (!callerBytes || !probeBytes) {
        throw std::runtime_error("fixture edit is not mapped");
    }
    // The offsets and edited bytes must belong to the same captured image.
    const std::string source = original.image().object().getMemoryBufferRef().getBuffer().str();
    llvm::json::Array results;
    for (const bool shared : {false, true}) {
        for (const bool reverse : {false, true}) {
            auto bytes = source;
            std::string body("\x48\x83\xec\x28\x89\xc8", 6);
            for (const uint32_t target :
                 {start + (reverse ? 4U : 0U), start + (reverse ? 0U : 4U)}) {
                body += call(caller + static_cast<uint32_t>(body.size()), target);
            }
            body += std::string("\x48\x83\xc4\x28\xc3", 5);
            const std::string probe = shared
                                          ? std::string("\xeb\x06\xcc\xcc\xeb\x02\xcc\xcc\xc3", 9)
                                          : std::string("\xeb\x06\xcc\xcc\xc3\xcc\xcc\xcc\xc3", 9);
            replace(bytes, callerBytes->fileOffset, body);
            replace(bytes, probeBytes->fileOffset, probe);
            const std::string name = std::string(shared ? "shared" : "disjoint") +
                                     (reverse ? "-reverse.exe" : "-forward.exe");
            const auto path = output / name;
            std::ofstream written(path, std::ios::binary | std::ios::trunc);
            written.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
            written.close();
            if (!written) {
                throw std::runtime_error("cannot write specimen");
            }
            auto observed = recover(path, caller);
            observed["input"] = name;
            observed["entry_rva"] = caller;
            observed["probe_rva"] = start;
            observed["probe_file_offset"] = static_cast<int64_t>(probeBytes->fileOffset);
            observed["source_test"] = "test_inferred_leaf_boundaries_and_effects";
            const auto status = observed.getString("status");
            const auto message = observed.getString("message");
            const auto code = observed.getString("code");
            if ((shared && (!status || *status != "rejected" || !message ||
                            !message->contains("overlaps decoded function") || !code ||
                            *code != "LIFT_UNSUPPORTED_CONTROL_FLOW")) ||
                (!shared && (!status || *status != "recovered"))) {
                throw std::runtime_error(
                    "production result disagrees with existing fixture expectation");
            }
            results.push_back(std::move(observed));
        }
    }
    llvm::outs() << llvm::formatv("{0:2}\n", llvm::json::Value(std::move(results)));
    return 0;
} catch (const std::exception &error) {
    llvm::errs() << error.what() << '\n';
    return 1;
}
