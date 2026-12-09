#include "../host/wait.h"

#include <cerrno>
#include <sched.h>
#include <time.h>
#include <unistd.h>

namespace forge::runtime::host {
    Error yieldThread() noexcept {
        return ::sched_yield() == 0 ? Error{} : Error{ErrorCategory::Other, errno};
    }

    Error waitForMilliseconds(uint32_t milliseconds) noexcept {
        timespec remaining{static_cast<time_t>(milliseconds / 1000),
                           static_cast<long>(milliseconds % 1000) * 1000000L};

        while (::nanosleep(&remaining, &remaining) != 0) {
            if (errno != EINTR) {
                return {ErrorCategory::Other, errno};
            }
        }

        return {};
    }

    Error waitIndefinitely() noexcept {
        while (::pause() == -1 && errno == EINTR) {
            // A caught signal wakes pause. Block again after its handler returns.
        }

        return {ErrorCategory::Other, errno};
    }
} // namespace forge::runtime::host
