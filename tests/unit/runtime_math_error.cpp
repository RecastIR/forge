#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/service_signature.h>

#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <iterator>
#include <memory>
#include <mutex>
#include <thread>

namespace {
    void require(bool ok, const char *expression, int line) {
        if (!ok) {
            std::fprintf(stderr, "runtime_math_error.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)
    namespace win64 = forge::win64;

    // The setter stores guest bits. It is not the _onexit registration shape and
    // receives no guest buffer, so it creates no callback edge and no memory plan.
    constexpr auto binding = win64::crtSetUserMathErr;
    static_assert(binding.dll == "msvcrt.dll" && binding.name == "__setusermatherr");
    static_assert(binding.result == win64::Value::Void && binding.arguments.size() == 1);
    static_assert(binding.arguments[0].type == win64::Value::Address &&
                  binding.arguments[0].access == win64::Access::None);
    static_assert(binding.lastError == win64::LastError::Preserve &&
                  binding.requirement == win64::Requirement::Process &&
                  binding.control == win64::Control::Returns);
    static_assert(binding.callback == win64::Callback::None && !binding.checkedMemory() &&
                  !binding.returnsProcessStorage);

    constexpr uint32_t initialError = 0x43210000;
    constexpr int32_t initialErrno = 91;
    // Distinct full-width values, including bits no current guest mapping could use.
    constexpr uint64_t handlerA = UINT64_C(0xfedcba9876543210),
                       handlerB = UINT64_C(0x00007ffffffff000), unmapped = UINT64_MAX;
    constexpr uint64_t source = 0x2100;
    constexpr uint8_t payload = 'M';
    constexpr forge_rt_backing backing{1, &payload, nullptr, 0};
    constexpr forge_rt_region_template region{source, 1, 0, 0, FORGE_RT_READ};
    constexpr forge_rt_import setter{"msvcrt.dll", "__setusermatherr"};

    using Process = std::unique_ptr<forge_rt_process, decltype(&forge_rt_process_destroy)>;

    forge_rt_artifact artifactWith(void (*entry)(forge_rt_execution *)) {
        return {.version = FORGE_RT_ARTIFACT_VERSION,
                .base = source,
                .size = 16,
                .entryRva = 8,
                .peEntryRva = 8,
                .backings = &backing,
                .backingCount = 1,
                .regions = &region,
                .regionCount = 1,
                .imports = &setter,
                .importCount = 1,
                .entry = entry};
    }

    Process registered(const forge_rt_artifact &artifact) {
        forge_rt_process *raw = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &raw) == FORGE_RT_OK);
        Process process(raw, forge_rt_process_destroy);
        REQUIRE(forge_rt_process_register(raw, &artifact) == FORGE_RT_OK);
        return process;
    }

    forge_rt_process_result run(const Process &process) {
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process.get(), nullptr, &result) == FORGE_RT_OK);
        return result;
    }

    uint64_t retained(const forge_rt_execution &execution) {
        return execution.instance->windows->mathErrorHandler;
    }

    uint32_t lastError(const forge_rt_execution &execution) {
        uint32_t value = 0;
        REQUIRE(forge_rt_get_last_error(execution.instance, execution.thread, &value) ==
                FORGE_RT_OK);
        return value;
    }

    void returned(forge_rt_execution *execution, uint64_t value) {
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, value, {}, 0};
    }

    void replaceHandlers(forge_rt_execution *execution) {
        const auto instance = execution->instance;
        const auto thread = execution->thread;
        auto &windows = *instance->windows;
        REQUIRE(windows.mathErrorHandler == 0);
        REQUIRE(forge_rt_msvcrt_setusermatherr(instance, 0, handlerA) == FORGE_RT_INVALID_THREAD);
        REQUIRE(windows.mathErrorHandler == 0);

        REQUIRE(forge_rt_set_last_error(instance, thread, initialError) == FORGE_RT_OK);
        windows.crtErrno = initialErrno;

        // Install, replace, clear and reinstall, as measured on Windows and Wine.
        for (const uint64_t handler : {handlerA, handlerB, uint64_t{0}, handlerA, unmapped}) {
            REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, handler) == FORGE_RT_OK);
            REQUIRE(windows.mathErrorHandler == handler && windows.crtErrno == initialErrno);
            REQUIRE(lastError(*execution) == initialError);
            REQUIRE(execution->result.kind == 0);
        }

        std::thread foreign([&] {
            REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, handlerB) ==
                    FORGE_RT_INVALID_INVOCATION);
        });
        foreign.join();
        REQUIRE(windows.mathErrorHandler == unmapped);

        // A terminal result ends the pending invocation. Teardown must not touch the handler.
        REQUIRE(forge_rt_exit_process(instance, thread, 57) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, 0) == FORGE_RT_INVALID_STATE);
        REQUIRE(windows.mathErrorHandler == unmapped && execution->result.value == 57);
    }

    void startsEmpty(forge_rt_execution *execution) {
        REQUIRE(retained(*execution) == 0);
        returned(execution, 42);
    }

    // Two occurrences alternate strictly on separate host threads while both are running.
    struct Interleaving {
        std::mutex mutex;
        std::condition_variable changed;
        unsigned turn = 0, roles = 0;
        forge_rt_execution *executions[2]{};

        void step(unsigned mine, auto action) {
            std::unique_lock lock(mutex);
            changed.wait(lock, [&] { return turn == mine; });
            action();
            ++turn;
            changed.notify_all();
        }
    } *interleaving = nullptr;

    void interleave(forge_rt_execution *execution) {
        auto &shared = *interleaving;
        unsigned role = 0;
        {
            std::lock_guard lock(shared.mutex);
            role = shared.roles++;
            shared.executions[role] = execution;
        }

        const auto instance = execution->instance;
        const auto thread = execution->thread;
        const uint64_t first = role ? handlerB : handlerA, second = role ? unmapped : 0;
        shared.step(role, [&] {
            REQUIRE(retained(*execution) == 0);
            REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, first) == FORGE_RT_OK);
        });
        shared.step(role + 2, [&] {
            const auto &other = *shared.executions[1 - role];
            REQUIRE(retained(*execution) == first && retained(other) == (role ? 0 : handlerB));

            // The other occurrence's identity is rejected from this host thread.
            REQUIRE(forge_rt_msvcrt_setusermatherr(instance, other.thread, second) ==
                    FORGE_RT_INVALID_THREAD);
            REQUIRE(forge_rt_msvcrt_setusermatherr(other.instance, other.thread, second) ==
                    FORGE_RT_INVALID_INVOCATION);
            REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, second) == FORGE_RT_OK);
        });
        shared.step(role + 4, [&] {
            const auto &other = *shared.executions[1 - role];
            REQUIRE(retained(*execution) == second);
            REQUIRE(retained(other) == (role ? 0 : unmapped));
        });
        returned(execution, 60 + role);
    }

    void checkIsolation() {
        Interleaving shared;
        interleaving = &shared;
        const auto artifact = artifactWith(interleave);
        auto first = registered(artifact);
        auto second = registered(artifact);
        forge_rt_process_result results[2]{};
        std::thread runners[]{std::thread([&] { results[0] = run(first); }),
                              std::thread([&] { results[1] = run(second); })};
        for (auto &runner : runners) {
            runner.join();
        }

        interleaving = nullptr;
        REQUIRE(shared.turn == 6);
        REQUIRE(results[0].kind == FORGE_RT_RETURNED && results[1].kind == FORGE_RT_RETURNED);
        REQUIRE(results[0].value + results[1].value == 121);

        // Both occurrences are destroyed while holding registrations.
        // A new occurrence starts at zero.
        first.reset();
        second.reset();
        REQUIRE(run(registered(artifactWith(startsEmpty))).value == 42);
    }

    void checkUnmanagedCallers() {
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 0;
        const forge_rt_image image{source, 16, nullptr, 0};
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        REQUIRE(forge_rt_enter(instance, thread, &image, nullptr, &invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_setusermatherr(nullptr, thread, handlerA) ==
                FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(forge_rt_msvcrt_setusermatherr(instance, thread, handlerA) ==
                FORGE_RT_INVALID_STATE);
        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
    }
} // namespace

void testRuntimeMathError() {
    const auto replacing = artifactWith(replaceHandlers);
    REQUIRE(run(registered(replacing)).value == 57);
    checkIsolation();
    checkUnmanagedCallers();
}
