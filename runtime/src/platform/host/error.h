#pragma once

#include <cstdint>

namespace forge::runtime::host {
    // Native observations only. Win32 and CRT independently map these categories to
    // their guest contracts. nativeCode remains in the selected implementation's domain;
    // zero means no native code was supplied, including C++ allocation failure.
    enum class ErrorCategory : uint8_t {
        None,
        InvalidResource,
        AccessDenied,
        CapacityExhausted,
        Disconnected,
        WouldBlock,
        ResourceExhausted,
        Other
    };

    struct Error {
        ErrorCategory category = ErrorCategory::None;
        int nativeCode = 0;

        explicit operator bool() const noexcept { return category != ErrorCategory::None; }
    };
} // namespace forge::runtime::host
