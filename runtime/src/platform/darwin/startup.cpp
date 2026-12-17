#include "../../startup.h"

#include <cinttypes>
#include <csignal>
#include <cstdio>

namespace {
    constexpr int failureExit = 125;

    int runtimeFailure(const char *stage, forge_rt_status status) {
        if (status == FORGE_RT_HOST_CONFIGURATION) {
            std::fprintf(stderr, "forge: host standard stream configuration failed stage=%s\n",
                         stage);
            return failureExit;
        }

        std::fprintf(stderr, "forge: runtime failure stage=%s status=%" PRIu32 "\n", stage, status);
        return failureExit;
    }

    int exitStatus(const forge_rt_process_result &result) {
        switch (result.kind) {
        case FORGE_RT_EXIT_PROCESS:
        case FORGE_RT_RETURNED: {
            const auto dword = static_cast<uint32_t>(result.value);
            return static_cast<int>(dword & 0xffU);
        }
        case FORGE_RT_EXECUTION_FAULT:
            if (result.value) {
                std::fprintf(stderr,
                             "forge: bounded call RVA 0x%" PRIx64 " table RVA 0x%" PRIx32 "\n",
                             result.value >> 32, static_cast<uint32_t>(result.value));
            }
            switch (result.fault) {
            case FORGE_RT_FAULT_MEMORY:
                std::fprintf(stderr,
                             "forge: guest memory fault address=0x%" PRIx64 " access=%" PRIu32
                             " reason=%" PRIu32 "\n",
                             result.memory.address, result.memory.access, result.memory.reason);
                break;
            case FORGE_RT_FAULT_CONTROL:
                std::fputs("forge: guest control fault\n", stderr);
                break;
            case FORGE_RT_FAULT_ABI:
                std::fputs("forge: guest ABI fault\n", stderr);
                break;
            default:
                return runtimeFailure("result", FORGE_RT_INTERNAL_ERROR);
            }

            return failureExit;
        case FORGE_RT_UNSUPPORTED:
            if (result.status == FORGE_RT_CRITICAL_SECTION_UNINITIALIZED) {
                std::fputs("forge: uninitialized critical section\n", stderr);
            } else if (result.status == FORGE_RT_CRITICAL_SECTION_ALREADY_INITIALIZED) {
                std::fputs("forge: critical section is already initialized\n", stderr);
            } else if (result.status == FORGE_RT_CRITICAL_SECTION_CONTENTION) {
                std::fputs("forge: unsupported critical-section contention\n", stderr);
            } else if (result.status == FORGE_RT_CRITICAL_SECTION_UNOWNED) {
                std::fputs("forge: leave of an unowned critical section\n", stderr);
            } else if (result.status == FORGE_RT_CRITICAL_SECTION_NONOWNER) {
                std::fputs("forge: critical-section leave by a non-owner\n", stderr);
            } else if (result.status == FORGE_RT_CRITICAL_SECTION_OWNED) {
                std::fputs("forge: delete of an owned critical section\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_FORMAT) {
                std::fputs("forge: unsupported legacy MSVCRT vfprintf format or limit\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_STREAM) {
                std::fputs("forge: unsupported legacy MSVCRT stream operation\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_MEMORY_QUERY) {
                std::fputs("forge: unsupported guest memory query\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_PAGE_PROTECTION) {
                std::fputs("forge: unsupported guest page protection change\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME) {
                std::fputs("forge: unsupported GetEnvironmentVariableW name or scan limit\n",
                           stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_STARTUP_TITLE) {
                std::fputs("forge: GetStartupInfoA/W requires an ASCII startup title\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_ERROR_ROUTING) {
                std::fputs("forge: unsupported MSVCRT diagnostic routing\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_WILDCARDS) {
                std::fputs("forge: unsupported MSVCRT __getmainargs wildcard expansion\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_NEW_MODE) {
                std::fputs("forge: unsupported MSVCRT __getmainargs new-handler mode\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CRT_ARGV_ALIAS) {
                std::fputs("forge: unsupported MSVCRT __getmainargs output overlap with __argv\n",
                           stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CALLBACK_RETURN) {
                std::fputs("forge: unsupported guest access to a native callback return slot\n",
                           stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_INITIALIZER_TARGET) {
                std::fputs("forge: unsupported MSVCRT initializer target\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_TERMINATION_TARGET) {
                std::fputs("forge: unproven MSVCRT termination callback for registration site\n",
                           stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_TERMINATION_REENTRY) {
                std::fputs("forge: unsupported recursive MSVCRT cleanup or handler limit\n",
                           stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_INITIALIZER_RANGE) {
                std::fputs("forge: unsupported MSVCRT initializer table range\n", stderr);
            } else if (result.status == FORGE_RT_UNSUPPORTED_CALLBACK_ARGUMENT) {
                std::fputs("forge: unsupported guest access above the callback home space\n",
                           stderr);
            } else {
                std::fputs("forge: unsupported guest execution\n", stderr);
            }
            return failureExit;
        case FORGE_RT_RUNTIME_FAILURE:
            return runtimeFailure("execution", result.status);
        default:
            return runtimeFailure("result", FORGE_RT_INTERNAL_ERROR);
        }
    }
} // namespace

int main(int argc, char **argv, char **environment) {
    // This executable owns its host process. A broken pipe or exceeded file-size limit
    // must reach the Windows service as a write error, including after earlier progress.
    struct sigaction action{};
    action.sa_handler = SIG_IGN;

    if (sigemptyset(&action.sa_mask) != 0 || ::sigaction(SIGPIPE, &action, nullptr) != 0 ||
        ::sigaction(SIGXFSZ, &action, nullptr) != 0) {
        return runtimeFailure("output-signals", FORGE_RT_HOST_CONFIGURATION);
    }

    size_t environmentCount = 0;

    while (environment && environment[environmentCount]) {
        ++environmentCount;
    }

    const forge_rt_process_startup inputs{nullptr, static_cast<size_t>(argc > 0 ? argc - 1 : 0),
                                          argc > 0 ? argv + 1 : nullptr, environmentCount,
                                          environment};
    const auto outcome = forge::runtime::startup::runArtifact(forge_lifted_artifact(), inputs);
    using Stage = forge::runtime::startup::Stage;

    switch (outcome.stage) {
    case Stage::Completed:
        return exitStatus(outcome.result);
    case Stage::Artifact:
        return runtimeFailure("artifact", outcome.status);
    case Stage::MissingEntry:
        std::fputs("forge: runtime failure: PE image has no entry point\n", stderr);
        return failureExit;
    case Stage::EntryMismatch:
        std::fputs("forge: runtime failure: compiled entry differs from PE entry point\n", stderr);
        return failureExit;
    case Stage::Create:
        return runtimeFailure("create", outcome.status);
    case Stage::Register:
        return runtimeFailure("register", outcome.status);
    case Stage::Run:
        return runtimeFailure("run", outcome.status);
    case Stage::Destroy:
        return runtimeFailure("destroy", outcome.status);
    }

    return runtimeFailure("startup", FORGE_RT_INTERNAL_ERROR);
}
