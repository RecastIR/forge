#include "analysis_input.h"

#include "compilation_profile.h"

namespace forge::cli {
    AnalyzedImage analyzeInput(const fs::path &input, DebugInfo debugInfo, FailureCode &stage,
                               CompilationProfile *profile) {
        std::unique_ptr<ParsedImage> image;
        {
            CompilationPhase phase(profile, CompilationStage::InputParsing);
            stage = FailureCode::InputInternal;
            InputFile file(input);
            stage = FailureCode::PeInternal;
            image = std::make_unique<ParsedImage>(file, ParsePolicy::FunctionAnalysis);
        }

        CompilationPhase phase(profile, CompilationStage::FunctionDiscovery);
        stage = FailureCode::AnalysisInternal;
        return AnalyzedImage(std::move(image), debugInfo);
    }
} // namespace forge::cli
