#include "../../runtime/src/platform/darwin/output.h"
#include "../../runtime/src/platform/host/output.h"
#include "../support/allocation_injection.h"

#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <sys/resource.h>
#include <unistd.h>
#include <utility>

namespace {
    using namespace forge::runtime;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_host_output.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    void checkNativeErrors() {
        using Category = host::ErrorCategory;
        const std::array observations{std::pair{0, Category::None},
                                      std::pair{EBADF, Category::InvalidResource},
                                      std::pair{EACCES, Category::AccessDenied},
                                      std::pair{EPERM, Category::AccessDenied},
                                      std::pair{EROFS, Category::AccessDenied},
                                      std::pair{ENOSPC, Category::CapacityExhausted},
                                      std::pair{EDQUOT, Category::CapacityExhausted},
                                      std::pair{EFBIG, Category::CapacityExhausted},
                                      std::pair{EPIPE, Category::Disconnected},
                                      std::pair{ECONNRESET, Category::Disconnected},
                                      std::pair{EAGAIN, Category::WouldBlock},
                                      std::pair{EMFILE, Category::ResourceExhausted},
                                      std::pair{ENFILE, Category::ResourceExhausted},
                                      std::pair{ENOMEM, Category::ResourceExhausted},
                                      std::pair{EIO, Category::Other},
                                      std::pair{EINVAL, Category::Other}};

        for (const auto &[code, category] : observations) {
            errno = EINTR;
            const auto error = darwin::outputError(code);
            REQUIRE(error.category == category && error.nativeCode == code);
            REQUIRE(static_cast<bool>(error) == (code != 0) && errno == EINTR);
        }
    }

    void checkCaptureAndRelease() {
        using Status = host::CaptureResult::Status;
        using Category = host::ErrorCategory;
        const int saved = fcntl(STDOUT_FILENO, F_DUPFD_CLOEXEC, 3);
        REQUIRE(saved >= 3);
        int pipeEnds[2];
        REQUIRE(pipe(pipeEnds) == 0);
        REQUIRE(dup2(pipeEnds[1], STDOUT_FILENO) == STDOUT_FILENO);
        std::optional<host::OutputResource> owner;
        const auto captured = host::OutputResource::capture(host::StandardStream::Output, owner);
        REQUIRE(captured.status == Status::Captured && !captured.error);

        if (!owner) {
            std::fputs("successful capture did not supply an output owner\n", stderr);
            std::abort();
        }

        REQUIRE(owner->kind() == host::StreamKind::Pipe && owner->writable());

        struct rlimit previous{};
        REQUIRE(getrlimit(RLIMIT_NOFILE, &previous) == 0);
        const struct rlimit tooFew{2, previous.rlim_max};
        REQUIRE(setrlimit(RLIMIT_NOFILE, &tooFew) == 0);
        const auto limited = host::OutputResource::capture(host::StandardStream::Output, owner);
        REQUIRE(setrlimit(RLIMIT_NOFILE, &previous) == 0);
        REQUIRE(limited.status == Status::ResourceExhausted && owner);
        REQUIRE(limited.error.category == Category::ResourceExhausted);
        REQUIRE(limited.error.nativeCode == EINVAL);

        // Acquiring the opaque owner may fail after duplication. Both the acquired
        // duplicate and the previous owner's reference must settle independently.
        const int available = fcntl(STDOUT_FILENO, F_DUPFD_CLOEXEC, 3);
        REQUIRE(available >= 3 && close(available) == 0);
        forge::test::failAllocation(1);
        const auto exhausted = host::OutputResource::capture(host::StandardStream::Output, owner);
        REQUIRE(!forge::test::injectionPending());
        forge::test::failAllocation(0);
        REQUIRE(exhausted.status == Status::ResourceExhausted);
        REQUIRE(exhausted.error.category == Category::ResourceExhausted);
        REQUIRE(exhausted.error.nativeCode == 0);
        REQUIRE(fcntl(STDOUT_FILENO, F_DUPFD_CLOEXEC, 3) == available);
        REQUIRE(close(available) == 0);

        // Negative admission control: 99 fits the fixed uint8_t representation,
        // but deliberately does not name an admitted standard stream.
        // NOLINTNEXTLINE(clang-analyzer-optin.core.EnumCastOutOfRange)
        const auto invalidStream = static_cast<host::StandardStream>(99);
        const auto invalid = host::OutputResource::capture(invalidStream, owner);
        REQUIRE(invalid.status == Status::NativeFailure && owner);
        REQUIRE(close(STDOUT_FILENO) == 0);
        const auto missing = host::OutputResource::capture(host::StandardStream::Output, owner);
        REQUIRE(missing.status == Status::Unavailable && owner);
        REQUIRE(missing.error.category == Category::InvalidResource);
        REQUIRE(dup2(saved, STDOUT_FILENO) == STDOUT_FILENO && close(saved) == 0);
        REQUIRE(close(pipeEnds[1]) == 0);

        // Only the independent captured reference keeps this pipe alive. A move
        // transfers it; destroying the moved-from wrapper must not close it twice.
        std::optional<host::OutputResource> moved(std::move(owner));
        owner.reset();

        if (!moved) {
            std::fputs("move did not transfer the captured output owner\n", stderr);
            std::abort();
        }

        constexpr std::array<uint8_t, 3> payload{0, 0xff, 0x41};
        const auto written = moved->write(payload);
        REQUIRE(written.count == payload.size() && !written.error && !written.inspectionFailed);
        std::array<uint8_t, payload.size()> observed{};
        REQUIRE(read(pipeEnds[0], observed.data(), observed.size()) ==
                static_cast<ssize_t>(observed.size()));
        REQUIRE(observed == payload);
        moved.reset();
        uint8_t extra;
        REQUIRE(read(pipeEnds[0], &extra, 1) == 0 && close(pipeEnds[0]) == 0);
    }
} // namespace

int main() {
    checkNativeErrors();
    checkCaptureAndRelease();
}
