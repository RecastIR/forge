#include "startup.h"

namespace forge::runtime::startup {
    Outcome runArtifact(const forge_rt_artifact *artifact,
                        const forge_rt_process_startup &inputs) noexcept {
        if (!artifact || artifact->version < FORGE_RT_ARTIFACT_VERSION ||
            artifact->version > FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION) {
            return {Stage::Artifact, FORGE_RT_ABI_MISMATCH, {}};
        }

        if (!artifact->peEntryRva) {
            return {Stage::MissingEntry, FORGE_RT_INVALID_ARGUMENT, {}};
        }

        if (artifact->entryRva != artifact->peEntryRva) {
            return {Stage::EntryMismatch, FORGE_RT_INVALID_ARGUMENT, {}};
        }

        forge_rt_process *process = nullptr;
        auto status = forge_rt_process_create(FORGE_RT_ABI_VERSION, &process);

        if (status != FORGE_RT_OK) {
            return {Stage::Create, status, {}};
        }

        forge_rt_process_result result{};
        auto stage = Stage::Register;
        status = forge_rt_process_register_with_startup(process, artifact, &inputs);

        if (status == FORGE_RT_OK) {
            stage = Stage::Run;
            status = forge_rt_process_run(process, nullptr, &result);
        }

        // The current admitted invocation is synchronous. Always retire its native
        // owner before returning, including registration failure and terminal outcomes.
        const auto destroyed = forge_rt_process_destroy(process);

        if (status != FORGE_RT_OK) {
            return {stage, status, result};
        }

        if (destroyed != FORGE_RT_OK) {
            return {Stage::Destroy, destroyed, result};
        }

        return {Stage::Completed, FORGE_RT_OK, result};
    }
} // namespace forge::runtime::startup
