#include "../../runtime/src/startup.h"

#include <array>
#include <cstdio>
#include <cstdlib>

// The helper is tested against controlled process-ABI outcomes so failures can
// establish cleanup and result precedence without relying on native termination.
struct forge_rt_process {};

namespace {
    using namespace forge::runtime::startup;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_startup_contract.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    forge_rt_process process;
    forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                               0x400000,
                               0x2000,
                               0x1000,
                               0x1000,
                               nullptr,
                               0,
                               nullptr,
                               0,
                               nullptr,
                               0,
                               nullptr};
    const forge_rt_process_startup Inputs{};
    Stage failureStage = Stage::Completed;
    unsigned creates = 0, registrations = 0, runs = 0, destructions = 0;
    forge_rt_process_result delivered{};

    void reset(Stage stage = Stage::Completed) {
        failureStage = stage;
        creates = registrations = runs = destructions = 0;
        delivered = {FORGE_RT_RETURNED, FORGE_RT_OK, UINT64_C(0xfedcba9876543210), {}, 0};
    }

    void checkAdmission() {
        reset();
        REQUIRE(runArtifact(nullptr, Inputs).stage == Stage::Artifact);
        const auto version = artifact.version;
        artifact.version = FORGE_RT_LOADER_PAGES_ARTIFACT_VERSION + 1;
        REQUIRE(runArtifact(&artifact, Inputs).status == FORGE_RT_ABI_MISMATCH);
        artifact.version = version;
        artifact.peEntryRva = 0;
        REQUIRE(runArtifact(&artifact, Inputs).stage == Stage::MissingEntry);
        artifact.peEntryRva = artifact.entryRva + 1;
        REQUIRE(runArtifact(&artifact, Inputs).stage == Stage::EntryMismatch);
        artifact.peEntryRva = artifact.entryRva;
        REQUIRE(creates == 0 && registrations == 0 && runs == 0 && destructions == 0);
    }

    void checkFailures() {
        for (const auto stage : {Stage::Create, Stage::Register, Stage::Run, Stage::Destroy}) {
            reset(stage);
            const auto outcome = runArtifact(&artifact, Inputs);
            REQUIRE(outcome.stage == stage && outcome.status == FORGE_RT_RESOURCE_EXHAUSTED);
            REQUIRE(creates == 1);
            REQUIRE(registrations == (stage != Stage::Create ? 1U : 0U));
            REQUIRE(runs == (stage == Stage::Run || stage == Stage::Destroy ? 1U : 0U));
            REQUIRE(destructions == (stage != Stage::Create ? 1U : 0U));
        }
    }

    void checkFullResults() {
        constexpr std::array<uint64_t, 6> values{
            0, 42, 255, 256, UINT32_C(0x80000001), UINT64_C(0xfedcba9876543210)};

        for (const auto kind : {FORGE_RT_RETURNED, FORGE_RT_EXIT_PROCESS, FORGE_RT_EXECUTION_FAULT,
                                FORGE_RT_UNSUPPORTED, FORGE_RT_RUNTIME_FAILURE}) {
            for (const auto value : values) {
                reset();
                delivered = {
                    kind,
                    FORGE_RT_INTERNAL_ERROR,
                    value,
                    {UINT64_C(0xaabbccddeeff0011), FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED},
                    FORGE_RT_FAULT_MEMORY};
                const auto outcome = runArtifact(&artifact, Inputs);
                REQUIRE(outcome.stage == Stage::Completed && outcome.status == FORGE_RT_OK);
                REQUIRE(creates == 1 && registrations == 1 && runs == 1 && destructions == 1);
                REQUIRE(outcome.result.kind == delivered.kind);
                REQUIRE(outcome.result.status == delivered.status);
                REQUIRE(outcome.result.value == value && outcome.result.fault == delivered.fault);
                REQUIRE(outcome.result.memory.address == delivered.memory.address);
                REQUIRE(outcome.result.memory.access == delivered.memory.access);
                REQUIRE(outcome.result.memory.reason == delivered.memory.reason);
            }
        }
    }
} // namespace

extern "C" forge_rt_status forge_rt_process_create(uint32_t version,
                                                   forge_rt_process **outProcess) noexcept {
    REQUIRE(version == FORGE_RT_ABI_VERSION);
    ++creates;

    if (failureStage == Stage::Create) {
        return FORGE_RT_RESOURCE_EXHAUSTED;
    }

    *outProcess = &process;
    return FORGE_RT_OK;
}

extern "C" forge_rt_status
forge_rt_process_register_with_startup(forge_rt_process *owner, const forge_rt_artifact *registered,
                                       const forge_rt_process_startup *startup) noexcept {
    REQUIRE(owner == &process && registered == &artifact && startup == &Inputs);
    ++registrations;
    return failureStage == Stage::Register ? FORGE_RT_RESOURCE_EXHAUSTED : FORGE_RT_OK;
}

extern "C" forge_rt_status forge_rt_process_run(forge_rt_process *owner,
                                                const forge_rt_entry_inputs *entry,
                                                forge_rt_process_result *result) noexcept {
    REQUIRE(owner == &process && !entry);
    ++runs;

    if (failureStage == Stage::Run) {
        return FORGE_RT_RESOURCE_EXHAUSTED;
    }

    *result = delivered;
    return FORGE_RT_OK;
}

extern "C" forge_rt_status forge_rt_process_destroy(forge_rt_process *owner) noexcept {
    REQUIRE(owner == &process);
    ++destructions;
    return failureStage == Stage::Destroy ? FORGE_RT_RESOURCE_EXHAUSTED : FORGE_RT_OK;
}

int main() {
    checkAdmission();
    checkFailures();
    checkFullResults();
}
