#pragma once

#include "error.h"

#include <cstddef>
#include <memory>
#include <optional>
#include <span>

namespace forge::runtime::host {
    enum class StandardStream : uint8_t { Input, Output, Error };
    enum class StreamKind : uint8_t { RegularFile, TerminalOrNull, Pipe, Socket, OtherDevice };

    struct CaptureResult {
        enum class Status : uint8_t { Captured, Unavailable, ResourceExhausted, NativeFailure };
        Status status;
        Error error;
    };

    struct WriteProgress {
        size_t count;
        Error error;
        bool inspectionFailed = false;
    };

    class OutputResource {
      public:
        // Borrow the host's current standard stream only during capture. On success the
        // resource owns an independent native reference; failure preserves owner. Neither
        // a native resource value nor its storage is a guest handle or guest address.
        static CaptureResult capture(StandardStream stream,
                                     std::optional<OutputResource> &owner) noexcept;
        OutputResource(OutputResource &&other) noexcept;
        OutputResource(const OutputResource &) = delete;
        OutputResource &operator=(const OutputResource &) = delete;
        OutputResource &operator=(OutputResource &&) = delete;
        ~OutputResource();

        // These observations and operations require a captured, non-moved-from owner.
        StreamKind kind() const noexcept;
        bool writable() const noexcept;
        bool outputSignalsSafe(bool hostHandlesOutputSignals) const noexcept;
        size_t writeChunkSize(size_t capacity) const noexcept;

        // The owner must remain live, and the embedding host must provide safe output
        // signal policy, through the synchronous operation. Bytes are borrowed until
        // return. count is the exact committed prefix even when error is nonzero.
        // write requires spans bounded by writeChunkSize; writeSome may stop early.
        WriteProgress write(std::span<const uint8_t> bytes) const noexcept;
        WriteProgress writeSome(std::span<const uint8_t> bytes) const noexcept;

      private:
        struct Implementation;
        explicit OutputResource(std::unique_ptr<Implementation> captured) noexcept;
        std::unique_ptr<Implementation> implementation;
    };
} // namespace forge::runtime::host
