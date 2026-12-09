#pragma once

#include "../host/error.h"

namespace forge::runtime::darwin {
    // Classify a captured errno without consulting or changing the current errno.
    host::Error outputError(int error) noexcept;
} // namespace forge::runtime::darwin
