#pragma once

#include "lift/lift.h"
#include "lift/recovery.h"

namespace forge::x86 {
    std::optional<uint32_t> crtDataExport(const Import &descriptor, const Symbol &symbol);

    // Test/observer only. Both arguments of inspect expire on return. No executable
    // readiness, native handoff or publishable module escapes this operation.
    void observeCheckedCallIR(
        const AnalyzedImage &analysis, uint64_t base, CheckedCallExperiment experiment,
        llvm::function_ref<void(const RecoveredFunctionGroup &, const llvm::Module &)> inspect);

    void recordExecutableRequirements(const AnalyzedImage &analysis,
                                      ExecutableReadiness &readiness);

    void recordExecutableRecovery(ExecutableReadiness &readiness,
                                  const RecoveredFunctionGroup &group,
                                  const InspectionError *failure = nullptr);

    void validateExecutableStartup(const ValidatedEntry &entry, const RecoveredFunctionGroup &group,
                                   uint64_t guestBase, ExecutableReadiness &readiness);
} // namespace forge::x86
