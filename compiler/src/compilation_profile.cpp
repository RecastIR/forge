#include "compilation_profile.h"

#include "analysis/analysis.h"
#include "lift/recovery.h"

#include "llvm/IR/Module.h"
#include "llvm/Support/ErrorHandling.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"

#include <cstdio>
#include <exception>
#include <sys/resource.h>
#include <unistd.h>

#if defined(__APPLE__)
#include <mach/mach.h>
#endif

namespace forge {
    namespace {
        const char *stageName(CompilationStage stage) {
            switch (stage) {
            case CompilationStage::Compilation:
                return "compilation";
            case CompilationStage::InputParsing:
                return "input_parsing";
            case CompilationStage::FunctionDiscovery:
                return "function_discovery";
            case CompilationStage::Recovery:
                return "recovery";
            case CompilationStage::GroupAnalysis:
                return "group_analysis";
            case CompilationStage::IRConstruction:
                return "ir_construction";
            case CompilationStage::IRVerification:
                return "ir_verification";
            case CompilationStage::IRSerialization:
                return "ir_serialization";
            case CompilationStage::Optimization:
                return "optimization";
            case CompilationStage::CodeGeneration:
                return "code_generation";
            case CompilationStage::NativeLinking:
                return "native_linking";
            case CompilationStage::NativePublication:
                return "native_publication";
            }

            llvm_unreachable("unknown compilation stage");
        }

        const char *ownerName(CompilationOwner owner) {
            switch (owner) {
            case CompilationOwner::AnalyzedImage:
                return "analyzed_image";
            case CompilationOwner::LLVMModule:
                return "llvm_module";
            case CompilationOwner::LLVMContext:
                return "llvm_context";
            }

            llvm_unreachable("unknown compilation owner");
        }

        std::optional<uint64_t> currentRss() noexcept {
#if defined(__APPLE__)
            mach_task_basic_info_data_t info{};
            mach_msg_type_number_t count = MACH_TASK_BASIC_INFO_COUNT;

            if (task_info(mach_task_self(), MACH_TASK_BASIC_INFO,
                          reinterpret_cast<task_info_t>(&info), &count) == KERN_SUCCESS) {
                return info.resident_size;
            }
#elif defined(__linux__)
            if (auto *file = std::fopen("/proc/self/statm", "r")) {
                unsigned long long totalPages = 0, residentPages = 0;
                const int fields = std::fscanf(file, "%llu %llu", &totalPages, &residentPages);
                std::fclose(file);
                const auto pageBytes = sysconf(_SC_PAGESIZE);

                if (fields == 2 && pageBytes > 0) {
                    return residentPages * static_cast<uint64_t>(pageBytes);
                }
            }
#endif

            return std::nullopt;
        }

        llvm::json::Value number(std::optional<uint64_t> value) {
            return value ? llvm::json::Value(*value) : llvm::json::Value(nullptr);
        }
    } // namespace

    CompilationProfile::Boundary CompilationProfile::sample() noexcept {
        Boundary result{};
        result.steady = std::chrono::steady_clock::now();
        result.unixNs = std::chrono::duration_cast<std::chrono::nanoseconds>(
                            std::chrono::system_clock::now().time_since_epoch())
                            .count();
        result.rssBytes = currentRss();
        rusage usage{};

        if (getrusage(RUSAGE_SELF, &usage) == 0) {
            result.cpuSeconds = static_cast<double>(usage.ru_utime.tv_sec) +
                                static_cast<double>(usage.ru_stime.tv_sec) +
                                (static_cast<double>(usage.ru_utime.tv_usec) +
                                 static_cast<double>(usage.ru_stime.tv_usec)) /
                                    1'000'000.0;
#if defined(__APPLE__)
            result.processPeakRssBytes = static_cast<uint64_t>(usage.ru_maxrss);
#else
            result.processPeakRssBytes = static_cast<uint64_t>(usage.ru_maxrss) * 1024;
#endif
        }

        return result;
    }

    size_t CompilationProfile::begin(CompilationStage stage) {
        const auto start = sample();
        stages.push_back({stage, start, start});
        return stages.size() - 1;
    }

    void CompilationProfile::end(size_t index, bool failed) noexcept {
        auto &measurement = stages[index];
        measurement.end = sample();
        measurement.complete = true;
        measurement.failed = failed;
    }

    void CompilationProfile::recordAnalysis(const AnalyzedImage &analysis) {
        catalogueFunctions = analysis.functions().size();
        executableSectionBytes = 0;

        for (const auto &section : analysis.module().sections) {
            if (section.permissions[2] == 'x') {
                *executableSectionBytes += section.initializedSize();
            }
        }
    }

    void CompilationProfile::recordRecovery(const x86::RecoveredFunctionGroup &group) {
        recoveredFunctions = group.functions().size();
        recoveredInstructions = recoveredBlocks = recoveredCodeBytes = callGraphEdges =
            callbackTargetEdges = 0;

        for (const auto &[rva, function] : group.functions()) {
            *recoveredBlocks += function.graph.size();

            for (const auto &[blockRva, block] : function.graph) {
                *recoveredInstructions += block.steps.size();

                for (const auto &step : block.steps) {
                    *recoveredCodeBytes += step.bytes.size();
                }
            }

            for (const auto &[instruction, call] : function.calls) {
                *callGraphEdges += call.guestTargets().size();

                if (const auto *external = call.external()) {
                    if (external->initializers) {
                        *callbackTargetEdges += external->initializers->targets.size();
                    }

                    if (external->registration) {
                        for (const auto &[origin, target] : external->registration->targets) {
                            *callbackTargetEdges += target != 0;
                        }
                    }
                }
            }
        }
    }

    void CompilationProfile::recordIR(const llvm::Module &module) {
        llvmInstructions = 0;

        for (const auto &function : module) {
            for (const auto &block : function) {
                *llvmInstructions += block.size();
            }
        }
    }

    void CompilationProfile::recordArtifact(CompilationArtifact artifact,
                                            const std::filesystem::path &path,
                                            std::optional<uint64_t> textBytes) {
        std::error_code error;
        const auto bytes = std::filesystem::file_size(path, error);
        const std::optional<uint64_t> value = error ? std::nullopt : std::optional<uint64_t>(bytes);

        switch (artifact) {
        case CompilationArtifact::SerializedIR:
            serializedIRBytes = value;
            break;
        case CompilationArtifact::OptimizedBitcode:
            optimizedBitcodeBytes = value;
            break;
        case CompilationArtifact::NativeObject:
            nativeObjectBytes = value;
            nativeObjectTextBytes = textBytes;
            break;
        case CompilationArtifact::Executable:
            executableBytes = value;
            executableTextBytes = textBytes;
            break;
        }
    }

    void CompilationProfile::recordRelease(CompilationOwner owner) {
        releases.push_back({owner, sample()});
    }

    void CompilationProfile::printReleases(llvm::raw_ostream &out, bool success) const {
        if (releases.empty()) {
            return;
        }

        llvm::json::Array observations;

        for (const auto &release : releases) {
            observations.push_back(llvm::json::Object{
                {"owner", ownerName(release.owner)},
                {"released_unix_ns", release.after.unixNs},
                {"parent_rss_bytes", number(release.after.rssBytes)},
                {"parent_lifetime_peak_rss_bytes", number(release.after.processPeakRssBytes)}});
        }

        out << llvm::json::Value(llvm::json::Object{{"schema", "forge.compilation-lifetimes.v1"},
                                                    {"pid", static_cast<int64_t>(getpid())},
                                                    {"success", success},
                                                    {"releases", std::move(observations)}})
            << '\n';
    }

    void CompilationProfile::print(llvm::raw_ostream &out, bool success) const {
        // Preserve the existing convention that the ordinary profile is the final JSON row.
        printReleases(out, success);
        llvm::json::Array rows;

        for (const auto &measurement : stages) {
            const auto &start = measurement.start;
            const auto &end = measurement.end;
            const double wall = std::chrono::duration<double>(end.steady - start.steady).count();
            llvm::json::Value cpu = nullptr;

            if (start.cpuSeconds && end.cpuSeconds) {
                cpu = *end.cpuSeconds - *start.cpuSeconds;
            }

            rows.push_back(llvm::json::Object{
                {"stage", stageName(measurement.stage)},
                {"complete", measurement.complete},
                {"failed", measurement.failed},
                {"start_unix_ns", start.unixNs},
                {"end_unix_ns", end.unixNs},
                {"wall_seconds", wall},
                {"parent_cpu_seconds", std::move(cpu)},
                {"parent_rss_start_bytes", number(start.rssBytes)},
                {"parent_rss_end_bytes", number(end.rssBytes)},
                {"parent_lifetime_peak_rss_start_bytes", number(start.processPeakRssBytes)},
                {"parent_lifetime_peak_rss_end_bytes", number(end.processPeakRssBytes)}});
        }

        out << llvm::json::Value(llvm::json::Object{
                   {"schema", "forge.compilation-profile.v1"},
                   {"pid", static_cast<int64_t>(getpid())},
                   {"success", success},
                   {"stages", std::move(rows)},
                   {"counts",
                    llvm::json::Object{
                        {"catalogue_functions", number(catalogueFunctions)},
                        {"executable_section_bytes", number(executableSectionBytes)},
                        {"recovered_functions", number(recoveredFunctions)},
                        {"recovered_instructions", number(recoveredInstructions)},
                        {"recovered_basic_blocks", number(recoveredBlocks)},
                        {"recovered_code_bytes", number(recoveredCodeBytes)},
                        {"call_graph_edges", number(callGraphEdges)},
                        {"callback_target_edges", number(callbackTargetEdges)},
                        {"llvm_instructions", number(llvmInstructions)},
                        {"serialized_ir_bytes", number(serializedIRBytes)},
                        {"optimized_bitcode_bytes", number(optimizedBitcodeBytes)},
                        {"native_object_bytes", number(nativeObjectBytes)},
                        {"native_object_text_bytes", number(nativeObjectTextBytes)},
                        {"final_executable_bytes", number(executableBytes)},
                        {"final_executable_text_bytes", number(executableTextBytes)}}}})
            << '\n';
    }

    CompilationPhase::CompilationPhase(CompilationProfile *profile, CompilationStage stage)
        : profile(profile) {
        if (profile) {
            exceptions = std::uncaught_exceptions();
            index = profile->begin(stage);
        }
    }

    CompilationPhase::~CompilationPhase() { finish(std::uncaught_exceptions() > exceptions); }

    void CompilationPhase::finish(bool failed) noexcept {
        if (profile) {
            profile->end(index, failed);
            profile = nullptr;
        }
    }
} // namespace forge
