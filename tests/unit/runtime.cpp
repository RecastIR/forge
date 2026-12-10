#include <forge/runtime.h>

#include <atomic>
#include <cerrno>
#include <chrono>
#include <cinttypes>
#include <csignal>
#include <cstdio>
#include <latch>
#include <sys/time.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

void testRuntimeMemory();
void testRuntimeAddressSpace();
void testRuntimeCommitment();
void testRuntimeProcess();
void testRuntimeConsoleProcess();
void testRuntimeWrite();
void testRuntimeStartupInfo();
void testRuntimePageProtection();
void testRuntimeMemoryQuery();
void testRuntimePageState();
void testRuntimeMathError();
void testRuntimeCriticalSection();
void testRuntimeDynamicTls();

namespace {
    bool expectStatus(const char *phase, forge_rt_status actual,
                      forge_rt_status expected = FORGE_RT_OK) {
        if (actual != expected) {
            std::fprintf(stderr, "%s: status=%u expected=%u\n", phase, actual, expected);
            return false;
        }

        return true;
    }

    bool checkLastError(const char *phase, forge_rt_instance *runtime, forge_rt_thread_token thread,
                        uint32_t &value, uint32_t expected) {
        const auto status = forge_rt_get_last_error(runtime, thread, &value);

        if (!expectStatus(phase, status)) {
            return false;
        }

        if (value != expected) {
            std::fprintf(stderr, "%s: last_error=%u expected=%u status=%u\n", phase, value,
                         expected, status);
            return false;
        }

        return true;
    }

    bool syscallSucceeded(const char *phase, int result) {
        if (result != 0) {
            std::fprintf(stderr, "%s: result=%d expected=0 errno=%d\n", phase, result, errno);
            return false;
        }

        return true;
    }

    volatile std::sig_atomic_t caughtAlarm = 0;

    void catchAlarm(int) { caughtAlarm = 1; }

    [[noreturn]] void exerciseInterruptedWaits(forge_rt_instance *runtime,
                                               forge_rt_thread_token thread) {
        using namespace std::chrono;
        struct sigaction action{};
        action.sa_handler = catchAlarm;
        sigset_t signals;
        const itimerval periodic{{0, 10000}, {0, 10000}};

        if (!syscallSucceeded("child.handler.sigemptyset", sigemptyset(&action.sa_mask)) ||
            !syscallSucceeded("child.periodic.sigaction", sigaction(SIGALRM, &action, nullptr)) ||
            !syscallSucceeded("child.unblock.sigemptyset", sigemptyset(&signals)) ||
            !syscallSucceeded("child.unblock.sigaddset", sigaddset(&signals, SIGALRM)) ||
            !syscallSucceeded("child.unblock.sigprocmask",
                              sigprocmask(SIG_UNBLOCK, &signals, nullptr)) ||
            !syscallSucceeded("child.periodic.setitimer",
                              setitimer(ITIMER_REAL, &periodic, nullptr))) {
            _exit(2);
        }

        const auto start = steady_clock::now();
        const auto status = forge_rt_sleep(runtime, thread, 80);
        uint32_t error = 0;

        if (!expectStatus("child.interrupted.sleep", status)) {
            _exit(1);
        }

        const auto elapsed = steady_clock::now() - start;
        const auto elapsedNs = static_cast<int64_t>(duration_cast<nanoseconds>(elapsed).count());

        if (elapsed < milliseconds(80)) {
            std::fprintf(
                stderr, "child.interrupted: elapsed_ns=%" PRId64 " minimum_ns=80000000 status=%u\n",
                elapsedNs, status);
            _exit(1);
        }

        const auto observedAlarm = static_cast<int>(caughtAlarm);

        if (!observedAlarm ||
            !checkLastError("child.interrupted.get", runtime, thread, error, 42)) {
            std::fprintf(stderr,
                         "child.interrupted: elapsed_ns=%" PRId64
                         " caught_alarm=%d expected=1 status=%u\n",
                         elapsedNs, observedAlarm, status);
            _exit(1);
        }

        // Catch one alarm and let the next end the child. The adapter test counts pause retries.
        const itimerval twice{{0, 50000}, {0, 50000}};
        action.sa_flags = SA_RESETHAND;

        if (!syscallSucceeded("child.twice.setitimer", setitimer(ITIMER_REAL, &twice, nullptr)) ||
            !syscallSucceeded("child.twice.sigaction", sigaction(SIGALRM, &action, nullptr))) {
            _exit(2);
        }

        const auto unexpected = forge_rt_sleep(runtime, thread, UINT32_MAX);

        // A return already failed. Keep the next alarm from converting diagnostic I/O to a pass.
        syscallSucceeded("child.failure.sigprocmask", sigprocmask(SIG_BLOCK, &signals, nullptr));
        std::fprintf(stderr, "child.indefinite.sleep: status=%u expected=no_return\n", unexpected);
        _exit(1);
    }

    void reportChild(int status) {
        std::fprintf(stderr, "child.wait: status=%d exit=%d signal=%d expected_signal=%d\n", status,
                     WIFEXITED(status) ? WEXITSTATUS(status) : -1,
                     WIFSIGNALED(status) ? WTERMSIG(status) : 0, SIGALRM);
    }

    bool waitsAcrossSignals(forge_rt_instance *runtime, forge_rt_thread_token thread) {
        using namespace std::chrono;
        const auto child = fork();

        if (child < 0) {
            std::fprintf(stderr, "child.fork: errno=%d\n", errno);
            return false;
        }

        if (child == 0) {
            exerciseInterruptedWaits(runtime, thread);
        }

        const auto start = steady_clock::now();
        const auto deadline = start + seconds(5);
        auto observed = steady_clock::now();
        int status;

        while (observed < deadline) {
            const auto waited = waitpid(child, &status, WNOHANG);

            if (waited == child && WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM) {
                return true;
            }

            if (waited == child) {
                reportChild(status);
                return false;
            }

            if (waited < 0 && errno != EINTR) {
                std::fprintf(stderr, "child.waitpid: errno=%d\n", errno);
                return false;
            }

            std::this_thread::sleep_for(milliseconds(10));
            observed = steady_clock::now();
        }

        const auto killed = kill(child, SIGKILL);
        const int killError = killed == 0 ? 0 : errno;
        pid_t waited;

        do {
            waited = waitpid(child, &status, 0);
        } while (waited < 0 && errno == EINTR);

        const int waitError = waited < 0 ? errno : 0;
        const auto elapsed = duration_cast<nanoseconds>(observed - start);
        std::fprintf(stderr,
                     "child.deadline: limit_ms=5000 kill_errno=%d wait_errno=%d "
                     "elapsed_ns=%" PRId64 "\n",
                     killError, waitError, static_cast<int64_t>(elapsed.count()));

        if (waited == child) {
            reportChild(status);
        }

        return false;
    }

    bool sleepContract(forge_rt_instance *runtime) {
        using namespace std::chrono;
        forge_rt_thread_token thread = 0;
        uint32_t error = 0;

        if (!expectStatus("sleep.null", forge_rt_sleep(nullptr, 0, UINT32_MAX),
                          FORGE_RT_INVALID_ARGUMENT) ||
            !expectStatus("sleep.zero_token", forge_rt_sleep(runtime, 0, UINT32_MAX),
                          FORGE_RT_INVALID_THREAD) ||
            !expectStatus("sleep.create", forge_rt_thread_create(runtime, &thread)) ||
            !expectStatus("sleep.set", forge_rt_set_last_error(runtime, thread, 42)) ||
            !expectStatus("sleep.yield", forge_rt_sleep(runtime, thread, 0)) ||
            !checkLastError("sleep.yield.get", runtime, thread, error, 42)) {
            return false;
        }

        const auto start = steady_clock::now();
        const auto status = forge_rt_sleep(runtime, thread, 10);
        const auto elapsed = steady_clock::now() - start;

        if (status != FORGE_RT_OK || elapsed < milliseconds(10) ||
            !checkLastError("sleep.finite.get", runtime, thread, error, 42)) {
            std::fprintf(stderr,
                         "sleep.finite: status=%u expected=%u elapsed_ns=%" PRId64
                         " minimum_ns=10000000\n",
                         status, FORGE_RT_OK,
                         static_cast<int64_t>(duration_cast<nanoseconds>(elapsed).count()));
            return false;
        }

        return waitsAcrossSignals(runtime, thread) &&
               expectStatus("sleep.destroy", forge_rt_thread_destroy(runtime, thread)) &&
               expectStatus("sleep.retired", forge_rt_sleep(runtime, thread, 0),
                            FORGE_RT_INVALID_THREAD);
    }

    bool observeRetirement(forge_rt_instance *runtime, forge_rt_thread_token thread,
                           const std::atomic<bool> &replaced) {
        uint32_t value = 0;
        bool retired = false;

        while (!replaced.load()) {
            // Removal may occur between these calls. A token that has already failed
            // validation must never start succeeding again.
            const auto set = forge_rt_set_last_error(runtime, thread, 7);
            const auto get = forge_rt_get_last_error(runtime, thread, &value);
            const bool wrote = !retired && set == FORGE_RT_OK;

            if (!wrote && set != FORGE_RT_INVALID_THREAD) {
                std::fprintf(
                    stderr, "retirement.reader.set: status=%u expected=%s get=%u retired=%d\n", set,
                    retired ? "invalid_thread" : "ok_or_invalid_thread", get, retired);
                return false;
            }

            if (get == FORGE_RT_INVALID_THREAD) {
                retired = true;
                continue;
            }

            if (get != FORGE_RT_OK || !wrote || value != 7) {
                std::fprintf(stderr,
                             "retirement.reader.get: status=%u expected=%s set=%u "
                             "output_slot=%u expected_on_success=7 retired=%d\n",
                             get, wrote ? "ok_or_invalid_thread" : "invalid_thread", set, value,
                             retired);
                return false;
            }
        }

        return expectStatus("retirement.retired.set", forge_rt_set_last_error(runtime, thread, 19),
                            FORGE_RT_INVALID_THREAD) &&
               expectStatus("retirement.retired.get",
                            forge_rt_get_last_error(runtime, thread, &value),
                            FORGE_RT_INVALID_THREAD);
    }

    bool raceDestruction(forge_rt_instance *runtime) {
        forge_rt_thread_token original = 0;

        if (!expectStatus("retirement.create", forge_rt_thread_create(runtime, &original))) {
            return false;
        }

        if (!expectStatus("retirement.set", forge_rt_set_last_error(runtime, original, 23))) {
            return false;
        }

        std::latch started(1);
        std::atomic<bool> replaced{false};
        bool readerPassed = true;
        std::thread reader([&] {
            uint32_t value = 0;
            readerPassed =
                checkLastError("retirement.reader.initial.get", runtime, original, value, 23);
            readerPassed &= expectStatus("retirement.reader.initial.set",
                                         forge_rt_set_last_error(runtime, original, 7));
            started.count_down();

            readerPassed &= observeRetirement(runtime, original, replaced);
        });

        started.wait();
        uint32_t observed = 0;
        const bool transferred =
            checkLastError("retirement.transfer.get", runtime, original, observed, 7);
        const auto destroyed = forge_rt_thread_destroy(runtime, original);
        forge_rt_thread_token replacement = 0;
        const auto created = forge_rt_thread_create(runtime, &replacement);
        replaced.store(true);
        reader.join();

        uint32_t value = 42;

        if (transferred && readerPassed && destroyed == FORGE_RT_OK && created == FORGE_RT_OK &&
            checkLastError("retirement.replacement.get", runtime, replacement, value, 0) &&
            expectStatus("retirement.replacement.destroy",
                         forge_rt_thread_destroy(runtime, replacement))) {
            return true;
        }

        std::fprintf(stderr,
                     "retirement: original=%" PRIu64 " replacement=%" PRIu64
                     " destroy_status=%u create_status=%u expected=%u\n",
                     original, replacement, destroyed, created, FORGE_RT_OK);
        return false;
    }
} // namespace

int main() {
    forge_rt_instance *runtime = nullptr;

    if (!expectStatus("instance.create", forge_rt_create(FORGE_RT_ABI_VERSION, &runtime))) {
        return 1;
    }

    // The wait probes install timers and signal policy only in a single-threaded child.
    bool passed = sleepContract(runtime);
    testRuntimeMemory();
    testRuntimeAddressSpace();
    testRuntimeCommitment();
    testRuntimeProcess();
    testRuntimeConsoleProcess();
    testRuntimeWrite();
    testRuntimeStartupInfo();
    testRuntimePageProtection();
    testRuntimeMemoryQuery();
    testRuntimePageState();
    testRuntimeMathError();
    testRuntimeCriticalSection();
    testRuntimeDynamicTls();

    for (unsigned trial = 0; trial < 64 && passed; ++trial) {
        passed = raceDestruction(runtime);

        if (!passed) {
            std::fprintf(stderr, "retirement: trial=%u/64\n", trial + 1);
        }
    }

    const auto cleanup = forge_rt_destroy(runtime);

    if (!passed || cleanup != FORGE_RT_OK) {
        std::fprintf(stderr,
                     "Guest thread access or destruction violated its lifetime contract: "
                     "checks_passed=%d instance.destroy status=%u expected=%u\n",
                     passed, cleanup, FORGE_RT_OK);
        return 1;
    }

    return 0;
}
