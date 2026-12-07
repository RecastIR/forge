#pragma once

#include "analysis/analysis.h"
#include "diagnostic.h"

namespace forge {
    class CompilationProfile;
}

namespace forge::cli {
    // On an unclassified exception, stage identifies the operation that was in progress.
    AnalyzedImage analyzeInput(const fs::path &input, DebugInfo debugInfo, FailureCode &stage,
                               CompilationProfile *profile = nullptr);
} // namespace forge::cli
