// Measurement driver for the A2.REC.5 image scan. It is compiled only against a disposable
// copy of the compiler sources that scan_cost.py has instrumented. It is not a test.
#include "analysis/analysis.h"
#include "lift/lift.h"
#include "lift/recovery.h"
#include "lift/scan_probe.h"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"

#include <sys/resource.h>

namespace {
    using namespace forge;
    using Clock = std::chrono::steady_clock;

    struct Sites {
        uint64_t guarded = 0, proved = 0;
    };

    Sites count(const x86::RecoveredFunctionGroup &group) {
        Sites sites;
        for (const auto &[rva, function] : group.functions()) {
            for (const auto &[site, call] : function.calls) {
                if (call.external() || call.table() || !call.guest().writableCell) {
                    continue;
                }

                const auto basis = call.guest().writableCell->basis;
                ++(basis == x86::CellAdmission::GuardedInitialTarget ? sites.guarded
                                                                     : sites.proved);
            }
        }

        return sites;
    }

    // One row: outcome, guarded and proved sites, attempts, scans, reuses, windows,
    // relocations, windows in one full scan, scan ns, total ns and peak RSS in bytes.
    void row(llvm::StringRef outcome, Sites sites, uint64_t fullScan, Clock::duration total) {
        rusage usage{};
        getrusage(RUSAGE_SELF, &usage);
        const auto ns = [](Clock::duration time) {
            return std::chrono::duration_cast<std::chrono::nanoseconds>(time).count();
        };
        const auto &cost = probe::cost;
        llvm::outs() << outcome << '\t' << sites.guarded << '\t' << sites.proved << '\t'
                     << cost.attempts << '\t' << cost.scans << '\t' << cost.reuses << '\t'
                     << cost.windows << '\t' << cost.relocations << '\t' << fullScan << '\t'
                     << ns(cost.scan) << '\t' << ns(total) << '\t' << usage.ru_maxrss << '\n';
    }
} // namespace

int main(int argc, char **argv) {
    if (argc != 3) {
        llvm::errs() << "expected recover, observe or generate, and a PE\n";
        return 2;
    }

    const llvm::StringRef mode(argv[1]);
    const AnalyzedImage analysis(
        std::make_unique<ParsedImage>(InputFile(argv[2]), ParsePolicy::FunctionAnalysis),
        DebugInfo::Omit);

    uint64_t fullScan = 0;
    for (const auto &section : analysis.module().sections) {
        if (section.permissions[2] == 'x' && section.virtualSize >= 4) {
            fullScan += section.virtualSize - 3;
        }
    }

    Sites sites;
    const auto start = Clock::now();
    try {
        if (mode == "generate") {
            llvm::LLVMContext context;
            ExecutableReadiness readiness;
            const auto module = generateExecutableIR(analysis, std::nullopt, context, readiness);
            for (const auto &call : readiness.calls) {
                if (call.writableCell) {
                    const auto basis = call.writableCell->basis;
                    ++(basis == x86::CellAdmission::GuardedInitialTarget ? sites.guarded
                                                                         : sites.proved);
                }
            }
        } else {
            // An observer makes recovery replay its settled attempt once.
            const auto observer = [](uint32_t, const x86::Step &, const x86::ExternalCallTarget &) {
            };
            const auto entry = x86::validateEntry(analysis, analysis.module().entryPoint);
            const x86::RecoveredFunctionGroup group(
                entry, win64::services, nullptr, x86::RecoveryMode::PeEntry,
                mode == "observe" ? x86::ImportBindingObserver(observer) : nullptr);
            sites = count(group);
        }
    } catch (const InspectionError &error) {
        row(failureKind(error.kind).code, sites, fullScan, Clock::now() - start);
        return 0;
    }

    row("recovered", sites, fullScan, Clock::now() - start);
    return 0;
}
