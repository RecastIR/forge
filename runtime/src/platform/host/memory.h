#pragma once

#include "error.h"

#include <cstddef>
#include <cstdint>
#include <optional>

namespace forge::runtime::host {
    // The host page size, or zero when the host reports none that is a power of two. It is
    // discovered on every call and never assumed. It is unrelated to the guest page size.
    uint64_t hostPageSize() noexcept;

    // Exhausted reports a native refusal for lack of memory or mapping resources; every other
    // refusal is NativeFailure. error carries the classified native code either way.
    struct MappingAcquisition {
        enum class Status : uint8_t { Acquired, Exhausted, NativeFailure };
        Status status;
        Error error;
    };

    // Exclusive ownership of one anonymous private host mapping. It knows nothing about guest
    // addresses, commitment, protection or identities, and its native start never becomes a
    // guest value. The mapping is readable and writable from the start and the host
    // materializes its pages on first use, so acquisition never initializes the extent. Its
    // start is aligned to the host page that the native mapping call guarantees.
    class AnonymousMapping {
      public:
        // Success transfers a mapping of extent bytes to an empty owner. Failure leaves the
        // owner empty and reports the native error. The extent is a nonzero multiple of the
        // host page that the caller discovered.
        static MappingAcquisition acquire(uint64_t extent,
                                          std::optional<AnonymousMapping> &owner) noexcept;

        AnonymousMapping(AnonymousMapping &&other) noexcept;
        AnonymousMapping &operator=(AnonymousMapping &&other) noexcept;
        AnonymousMapping(const AnonymousMapping &) = delete;
        AnonymousMapping &operator=(const AnonymousMapping &) = delete;
        ~AnonymousMapping();

        // An empty owner, as left by a move, holds no mapping.
        bool owns() const noexcept { return start != nullptr; }

        uint8_t *bytes() const noexcept { return start; }

        size_t extent() const noexcept { return length; }

        // Return the exact owned range to the host while a failure can still be reported. No
        // error on success, else the classified native error. Either way the owner is empty
        // afterwards: a range the host refused to unmap is abandoned, never unmapped again and
        // never reused.
        Error retire() noexcept;

      private:
        AnonymousMapping(uint8_t *start, size_t length) noexcept : start(start), length(length) {}

        uint8_t *start;
        size_t length;
    };
} // namespace forge::runtime::host
