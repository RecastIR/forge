#pragma once

#include "error.h"

namespace forge::runtime::host {
    // Native waits block only the calling native thread, retain no guest storage and
    // do not own guest thread identity, last error, retirement, or cancellation. A
    // successful indefinite wait does not return. nativeCode is diagnostic only.
    Error yieldThread() noexcept;
    Error waitForMilliseconds(uint32_t milliseconds) noexcept;
    Error waitIndefinitely() noexcept;
} // namespace forge::runtime::host
