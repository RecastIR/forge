#pragma once

#include "forge/process.h"

namespace forge::runtime::startup {
    enum class Stage {
        Completed,
        Artifact,
        MissingEntry,
        EntryMismatch,
        Create,
        Register,
        Run,
        Destroy
    };

    struct Outcome {
        Stage stage;
        forge_rt_status status;
        forge_rt_process_result result;
    };

    // Borrow immutable artifact/code until the synchronous run and its destruction
    // finish. Registration copies the startup values it consumes. This helper owns
    // the process handle and returns the complete guest result; native entry, signal
    // policy, result rendering and process termination belong to the platform startup.
    Outcome runArtifact(const forge_rt_artifact *artifact,
                        const forge_rt_process_startup &inputs) noexcept;
} // namespace forge::runtime::startup
