// Standalone IO.1b research specimen. It neither includes nor links Forge.
#if !defined(__APPLE__) || !defined(__aarch64__)
#error "This qualification profile requires native macOS ARM64"
#endif

#include <dispatch/dispatch.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/event.h>
#include <unistd.h>

#include <array>
#include <atomic>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <utility>

namespace {
    constexpr auto waitSeconds = 10;

    void require(bool condition, const char *description) {
        if (!condition) {
            std::fprintf(stderr, "qualification failed: %s (errno=%d)\n", description, errno);
            std::exit(2);
        }
    }

    class Descriptor {
      public:
        explicit Descriptor(int value) : value_(value) {
            require(value >= 0, "acquire descriptor");
        }

        Descriptor(const Descriptor &) = delete;
        Descriptor &operator=(const Descriptor &) = delete;

        Descriptor(Descriptor &&other) noexcept : value_(other.release()) {}

        Descriptor &operator=(Descriptor &&) = delete;

        ~Descriptor() {
            if (value_ >= 0) {
                close();
            }
        }

        int get() const { return value_; }

        int release() { return std::exchange(value_, -1); }

        int close() {
            const int result = ::close(release());
            // Do not retry an interrupted close against a potentially reused number.
            require(result == 0, "close owned descriptor");
            return result;
        }

      private:
        int value_;
    };

    std::array<Descriptor, 2> makePipe() {
        int pair[2];
        require(pipe(pair) == 0, "pipe");
        return {Descriptor(pair[0]), Descriptor(pair[1])};
    }

    void setNonblocking(int descriptor, bool enabled) {
        const int flags = fcntl(descriptor, F_GETFL);
        require(flags >= 0, "read descriptor flags");
        require(fcntl(descriptor, F_SETFL, enabled ? flags | O_NONBLOCK : flags & ~O_NONBLOCK) == 0,
                "set descriptor flags");
    }

    void waitSemaphore(dispatch_semaphore_t semaphore) {
        const auto deadline = dispatch_time(DISPATCH_TIME_NOW, waitSeconds * NSEC_PER_SEC);
        require(dispatch_semaphore_wait(semaphore, deadline) == 0, "bounded semaphore wait");
    }

    void blockingModes() {
        auto pipe = makePipe();
        setNonblocking(pipe[0].get(), true);
        char byte = 0;
        errno = 0;
        const auto empty = read(pipe[0].get(), &byte, 1);
        const int emptyError = errno;
        require(empty == -1 && emptyError == EAGAIN, "empty nonblocking read");

        setNonblocking(pipe[0].get(), false);
        const int flags = fcntl(pipe[0].get(), F_GETFL);
        require(flags >= 0 && (flags & O_NONBLOCK) == 0, "blocking read flags");
        const auto entered = dispatch_semaphore_create(0);
        const auto finished = dispatch_semaphore_create(0);
        require(entered != nullptr && finished != nullptr, "worker semaphores");
        ssize_t count = -2;
        int workerError = -1;
        std::thread worker([&] {
            dispatch_semaphore_signal(entered);
            errno = 0;
            count = read(pipe[0].get(), &byte, 1);
            workerError = errno;
            dispatch_semaphore_signal(finished);
        });

        // This handshake orders the writer after worker entry, not after a proven
        // kernel sleep. The record makes no minimum-blocking-duration claim.
        waitSemaphore(entered);
        const auto written = write(pipe[1].get(), "A", 1);
        require(written == 1, "release blocking-mode read");
        waitSemaphore(finished);
        worker.join();
        require(count == 1 && byte == 'A', "blocking-mode transfer");
        std::printf("{\"id\":\"IO-H01\",\"empty_return\":%lld,\"empty_errno\":%d,"
                    "\"blocking_nonblock_bit\":%d,\"write_return\":%lld,"
                    "\"read_return\":%lld,\"read_errno\":%d,\"byte\":%d}\n",
                    static_cast<long long>(empty), emptyError, flags & O_NONBLOCK,
                    static_cast<long long>(written), static_cast<long long>(count), workerError,
                    static_cast<unsigned char>(byte));
        dispatch_release(finished);
        dispatch_release(entered);
    }

    void readinessIsNotCompletion() {
        auto pipe = makePipe();
        setNonblocking(pipe[0].get(), true);
        Descriptor queue(kqueue());
        struct kevent change{};
        EV_SET(&change, static_cast<uintptr_t>(pipe[0].get()), EVFILT_READ, EV_ADD | EV_ENABLE, 0,
               0, nullptr);
        require(kevent(queue.get(), &change, 1, nullptr, 0, nullptr) == 0, "register readiness");

        const auto written = write(pipe[1].get(), "B", 1);
        require(written == 1, "seed readiness");
        struct kevent event{};
        const struct timespec deadline{waitSeconds, 0};
        const int events = kevent(queue.get(), nullptr, 0, &event, 1, &deadline);
        require(events == 1 && event.filter == EVFILT_READ &&
                    event.ident == static_cast<uintptr_t>(pipe[0].get()) &&
                    (event.flags & (EV_ERROR | EV_EOF)) == 0,
                "read readiness notification");

        char first = 0;
        const auto consumed = read(pipe[0].get(), &first, 1);
        require(consumed == 1 && first == 'B', "other consumer drains readiness");
        char destination = 'Z';
        errno = 0;
        const auto late = read(pipe[0].get(), &destination, 1);
        const int lateError = errno;
        require(late == -1 && lateError == EAGAIN && destination == 'Z',
                "readiness grants no transfer reservation");
        std::printf("{\"id\":\"IO-H02\",\"events\":%d,\"event_filter\":%d,"
                    "\"event_error_eof_bits\":%u,\"event_available\":%lld,"
                    "\"write_return\":%lld,\"drain_return\":%lld,\"drain_byte\":%d,"
                    "\"late_return\":%lld,\"late_errno\":%d,\"late_byte\":%d}\n",
                    events, static_cast<int>(event.filter),
                    static_cast<unsigned int>(event.flags & (EV_ERROR | EV_EOF)),
                    static_cast<long long>(event.data), static_cast<long long>(written),
                    static_cast<long long>(consumed), static_cast<unsigned char>(first),
                    static_cast<long long>(late), lateError,
                    static_cast<unsigned char>(destination));
    }

    void retainedDescriptor() {
        auto pipe = makePipe();
        Descriptor retained(dup(pipe[0].get()));
        const int originalNumber = pipe[0].get();
        const int retainedNumber = retained.get();
        const auto scheduled = dispatch_semaphore_create(0);
        const auto execute = dispatch_semaphore_create(0);
        const auto finished = dispatch_semaphore_create(0);
        require(scheduled != nullptr && execute != nullptr && finished != nullptr,
                "handoff semaphores");
        ssize_t count = -2;
        char byte = 0;
        int workerClose = -1;
        std::thread worker([descriptor = std::move(retained), &count, &byte, &workerClose,
                            scheduled, execute, finished]() mutable {
            dispatch_semaphore_signal(scheduled);
            waitSemaphore(execute);
            count = read(descriptor.get(), &byte, 1);
            workerClose = descriptor.close();
            dispatch_semaphore_signal(finished);
        });

        waitSemaphore(scheduled);
        const int originalClose = pipe[0].close();
        const auto written = write(pipe[1].get(), "C", 1);
        require(written == 1, "seed retained endpoint");
        dispatch_semaphore_signal(execute);
        waitSemaphore(finished);
        worker.join();
        require(count == 1 && byte == 'C', "retained worker uses admitted endpoint");
        std::printf("{\"id\":\"IO-H03\",\"original_fd\":%d,\"retained_fd\":%d,"
                    "\"original_close\":%d,\"write_return\":%lld,\"read_return\":%lld,"
                    "\"byte\":%d,\"worker_close\":%d}\n",
                    originalNumber, retainedNumber, originalClose, static_cast<long long>(written),
                    static_cast<long long>(count), static_cast<unsigned char>(byte), workerClose);
        dispatch_release(finished);
        dispatch_release(execute);
        dispatch_release(scheduled);
    }

    struct SourceState {
        int descriptor;
        dispatch_semaphore_t entered;
        dispatch_semaphore_t release;
        dispatch_semaphore_t cancelled;
        std::atomic<int> handlerEntries{0};
        std::atomic<int> handlerFinished{0};
        std::atomic<int> cancellationCalls{0};
        ssize_t readReturn = -2;
        char byte = 0;
        int closeReturn = -1;
    };

    void sourceHandler(void *opaque) {
        auto &state = *static_cast<SourceState *>(opaque);
        state.handlerEntries.fetch_add(1);
        dispatch_semaphore_signal(state.entered);
        waitSemaphore(state.release);
        state.readReturn = read(state.descriptor, &state.byte, 1);
        state.handlerFinished.store(1);
    }

    void sourceCancelled(void *opaque) {
        auto &state = *static_cast<SourceState *>(opaque);
        state.closeReturn = close(state.descriptor);
        state.cancellationCalls.fetch_add(1);
        dispatch_semaphore_signal(state.cancelled);
    }

    void cancellationDoesNotInterruptHandler() {
        auto pipe = makePipe();
        setNonblocking(pipe[0].get(), true);
        const auto queue = dispatch_queue_create("forge.io1b.cancel", DISPATCH_QUEUE_SERIAL);
        const auto entered = dispatch_semaphore_create(0);
        const auto release = dispatch_semaphore_create(0);
        const auto cancelled = dispatch_semaphore_create(0);
        require(queue != nullptr && entered != nullptr && release != nullptr &&
                    cancelled != nullptr,
                "dispatch cancellation owners");
        SourceState state{pipe[0].get(), entered, release, cancelled};
        const auto source = dispatch_source_create(
            DISPATCH_SOURCE_TYPE_READ, static_cast<uintptr_t>(state.descriptor), 0, queue);
        require(source != nullptr, "dispatch read source");
        dispatch_set_context(source, &state);
        dispatch_source_set_event_handler_f(source, sourceHandler);
        dispatch_source_set_cancel_handler_f(source, sourceCancelled);
        // The cancellation callback now owns closure. State and semaphores live
        // through its completion; source cancellation cannot free them early.
        pipe[0].release();
        dispatch_resume(source);
        const auto written = write(pipe[1].get(), "D", 1);
        require(written == 1, "trigger controlled source handler");
        waitSemaphore(entered);

        dispatch_source_cancel(source);
        const int requested = dispatch_source_testcancel(source) != 0;
        const int beforeFinished = state.handlerFinished.load();
        const int beforeCancelled = state.cancellationCalls.load();
        const int openAtRequest = fcntl(state.descriptor, F_GETFD) >= 0;
        require(requested == 1 && beforeFinished == 0 && beforeCancelled == 0 && openAtRequest == 1,
                "cancel request retains running handler and descriptor");
        dispatch_semaphore_signal(release);
        waitSemaphore(cancelled);
        // A barrier on the serial queue ensures the cancellation callback has
        // returned before its stack context and synchronization owners retire.
        dispatch_sync_f(queue, nullptr, [](void *) {});
        require(state.handlerEntries.load() == 1 && state.handlerFinished.load() == 1 &&
                    state.cancellationCalls.load() == 1 && state.readReturn == 1 &&
                    state.byte == 'D' && state.closeReturn == 0,
                "terminal handler and cleanup settlement");
        std::printf(
            "{\"id\":\"IO-H04\",\"write_return\":%lld,\"cancel_requested\":%d,"
            "\"finished_at_request\":%d,\"cleanup_at_request\":%d,\"fd_open_at_request\":%d,"
            "\"handler_entries\":%d,\"handler_finished\":%d,\"cleanup_calls\":%d,"
            "\"read_return\":%lld,\"byte\":%d,\"close_return\":%d}\n",
            static_cast<long long>(written), requested, beforeFinished, beforeCancelled,
            openAtRequest, state.handlerEntries.load(), state.handlerFinished.load(),
            state.cancellationCalls.load(), static_cast<long long>(state.readReturn),
            static_cast<unsigned char>(state.byte), state.closeReturn);
        dispatch_release(source);
        dispatch_release(cancelled);
        dispatch_release(release);
        dispatch_release(entered);
        dispatch_release(queue);
    }

    void descriptorReuse() {
        auto original = makePipe();
        auto replacement = makePipe();
        Descriptor retained(dup(original[0].get()));
        const int reusedNumber = original[0].get();
        const int retainedNumber = retained.get();
        const int replacementNumber = replacement[0].get();
        const auto oldWritten = write(original[1].get(), "E", 1);
        const auto newWritten = write(replacement[1].get(), "F", 1);
        require(oldWritten == 1 && newWritten == 1, "seed distinct endpoints");
        const int replaced = dup2(replacement[0].get(), original[0].get());
        require(replaced == reusedNumber, "force descriptor-number reuse");
        char oldByte = 0;
        char newByte = 0;
        const auto oldRead = read(retained.get(), &oldByte, 1);
        const auto newRead = read(original[0].get(), &newByte, 1);
        require(oldRead == 1 && oldByte == 'E' && newRead == 1 && newByte == 'F',
                "retained identity survives integer replacement");
        std::printf(
            "{\"id\":\"IO-H05\",\"reused_fd\":%d,\"retained_fd\":%d,"
            "\"replacement_fd\":%d,\"dup2_return\":%d,\"old_write_return\":%lld,"
            "\"new_write_return\":%lld,\"retained_read_return\":%lld,"
            "\"replacement_read_return\":%lld,\"retained_byte\":%d,\"replacement_byte\":%d}\n",
            reusedNumber, retainedNumber, replacementNumber, replaced,
            static_cast<long long>(oldWritten), static_cast<long long>(newWritten),
            static_cast<long long>(oldRead), static_cast<long long>(newRead),
            static_cast<unsigned char>(oldByte), static_cast<unsigned char>(newByte));
    }

    void partialTransfersAndErrors() {
        auto input = makePipe();
        const auto written = write(input[1].get(), "GHI", 3);
        require(written == 3, "seed short transfer");
        const int writerClose = input[1].close();
        std::array<unsigned char, 8> buffer{};
        const auto first = read(input[0].get(), buffer.data(), buffer.size());
        const auto terminal = read(input[0].get(), buffer.data() + 3, buffer.size() - 3);
        require(first == 3 && terminal == 0 && buffer[0] == 'G' && buffer[1] == 'H' &&
                    buffer[2] == 'I',
                "short transfer then EOF preserves delivered prefix");

        // A subsequent failed native write cannot undo an earlier committed
        // write. This is not a claim that one syscall reports bytes plus errno.
        auto output = makePipe();
        const auto committed = write(output[1].get(), "J", 1);
        char observed = 0;
        const auto consumed = read(output[0].get(), &observed, 1);
        require(committed == 1 && consumed == 1 && observed == 'J', "observe committed prefix");
        const int readerClose = output[0].close();
        struct sigaction ignore{};
        struct sigaction previous{};
        ignore.sa_handler = SIG_IGN;
        require(sigemptyset(&ignore.sa_mask) == 0 && sigaction(SIGPIPE, &ignore, &previous) == 0,
                "suppress test-local SIGPIPE termination");
        errno = 0;
        const auto failed = write(output[1].get(), "K", 1);
        const int failedError = errno;
        require(sigaction(SIGPIPE, &previous, nullptr) == 0, "restore SIGPIPE disposition");
        require(failed == -1 && failedError == EPIPE, "failed subsequent write");
        std::printf("{\"id\":\"IO-H06\",\"write_return\":%lld,\"writer_close\":%d,"
                    "\"requested\":%zu,\"first_read\":%lld,\"terminal_read\":%lld,"
                    "\"byte0\":%d,\"byte1\":%d,\"byte2\":%d,\"committed_write\":%lld,"
                    "\"observed_read\":%lld,\"observed_byte\":%d,\"reader_close\":%d,"
                    "\"failed_write\":%lld,\"failed_errno\":%d}\n",
                    static_cast<long long>(written), writerClose, buffer.size(),
                    static_cast<long long>(first), static_cast<long long>(terminal), buffer[0],
                    buffer[1], buffer[2], static_cast<long long>(committed),
                    static_cast<long long>(consumed), static_cast<unsigned char>(observed),
                    readerClose, static_cast<long long>(failed), failedError);
    }
} // namespace

int main() {
    blockingModes();
    readinessIsNotCompletion();
    retainedDescriptor();
    cancellationDoesNotInterruptHandler();
    descriptorReuse();
    partialTransfersAndErrors();
    require(std::fflush(stdout) == 0, "flush observations");
}
