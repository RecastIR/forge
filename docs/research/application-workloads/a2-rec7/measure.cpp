// One fixture in a fresh native compiler process. Never execute the IR.
#include "analysis/analysis.h"
#include "lift/executable.h"

#include "llvm/ADT/SmallPtrSet.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/raw_ostream.h"

#include <chrono>
#include <stdexcept>
#include <sys/resource.h>

namespace {
    using namespace forge;
    using Clock = std::chrono::steady_clock;

    void measure(const llvm::Module &module, Clock::time_point start) {
        const auto elapsed =
            std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - start);
        rusage usage{};
        if (getrusage(RUSAGE_SELF, &usage)) {
            throw std::runtime_error("getrusage");
        }

        // These cost controls have just one call site. Count the actual
        // compiled destinations and distinct qword loads feeding switches.
        unsigned instructions = 0, bodies = 0;
        llvm::SmallPtrSet<const llvm::Value *, 2> reads;
        for (const auto &fn : module) {
            for (const auto &step : llvm::instructions(fn)) {
                ++instructions;
                if (!fn.getName().starts_with("forge_guest_")) {
                    continue;
                }

                if (const auto *call = llvm::dyn_cast<llvm::CallBase>(&step)) {
                    const auto *target = call->getCalledFunction();
                    bodies += target && target->getName().starts_with("forge_guest_");
                }

                if (const auto *jump = llvm::dyn_cast<llvm::SwitchInst>(&step)) {
                    const auto *source = llvm::dyn_cast<llvm::LoadInst>(jump->getCondition());
                    if (source && source->getType()->isIntegerTy(64)) {
                        reads.insert(source);
                    }
                }
            }
        }

        llvm::outs() << elapsed.count() << ' ' << usage.ru_maxrss << ' ' << instructions << ' '
                     << bodies << ' ' << reads.size() << '\n';
        module.print(llvm::outs(), nullptr);
    }

#ifdef CHECKED_CALL_OBSERVER
    uint32_t label(const AnalyzedImage &image, llvm::StringRef name) {
        for (const auto &item : image.module().exports) {
            if (llvm::is_contained(item.names, name)) {
                return item.rva;
            }
        }
        throw std::runtime_error("missing fixture label");
    }
#endif
} // namespace

int main(int argc, char **argv) try {
    uint64_t base = 0;
    if (argc != 3 || llvm::StringRef(argv[2]).getAsInteger(0, base)) {
        return 2;
    }

    const llvm::StringRef mode(argv[1]);
    const auto start = Clock::now();
    const forge::AnalyzedImage image(
        std::make_unique<forge::ParsedImage>(forge::InputFile("input.exe"),
                                             forge::ParsePolicy::Inspection),
        forge::DebugInfo::Omit);
    if (mode == "off") {
        llvm::LLVMContext context;
        forge::ExecutableReadiness readiness;
        const auto module = forge::generateExecutableIR(image, base, context, readiness);
        if (!readiness.recoveryComplete) {
            return 2;
        }
        measure(*module, start);
        return 0;
    }

#ifdef CHECKED_CALL_OBSERVER
    forge::x86::CheckedCallExperiment config;
    if (mode == "pair") {
        config.fixture = {label(image, "invoke"), label(image, "alternate")};
    } else if (mode != "one") {
        return 2;
    }

    forge::x86::observeCheckedCallIR(
        image, base, config, [&](const auto &, const auto &module) { measure(module, start); });
    return 0;
#else
    return 2;
#endif
} catch (const forge::InspectionError &error) {
    llvm::errs() << forge::failureKind(error.kind).code << " " << error.what() << '\n';
    return 1;
}
