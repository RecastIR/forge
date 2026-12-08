#include "output.h"

#include "../host/output.h"
#include "io.h"

#include <new>
#include <utility>

namespace forge::runtime::darwin {
    host::Error outputError(int error) noexcept {
        using Category = host::ErrorCategory;

        switch (error) {
        case 0:
            return {};
        case EBADF:
            return {Category::InvalidResource, error};
        case EACCES:
        case EPERM:
        case EROFS:
            return {Category::AccessDenied, error};
        case ENOSPC:
        case EDQUOT:
        case EFBIG:
            return {Category::CapacityExhausted, error};
        case EPIPE:
        case ECONNRESET:
            return {Category::Disconnected, error};
        case EAGAIN:
            return {Category::WouldBlock, error};
        case EMFILE:
        case ENFILE:
        case ENOMEM:
            return {Category::ResourceExhausted, error};
        default:
            return {Category::Other, error};
        }
    }
} // namespace forge::runtime::darwin

namespace forge::runtime::host {
    struct OutputResource::Implementation {
        explicit Implementation(darwin::Descriptor captured) noexcept
            : descriptor(std::move(captured)) {}

        darwin::Descriptor descriptor;
    };

    OutputResource::OutputResource(std::unique_ptr<Implementation> captured) noexcept
        : implementation(std::move(captured)) {}

    OutputResource::OutputResource(OutputResource &&other) noexcept = default;
    OutputResource::~OutputResource() = default;

    CaptureResult OutputResource::capture(StandardStream stream,
                                          std::optional<OutputResource> &owner) noexcept {
        int source;

        switch (stream) {
        case StandardStream::Input:
            source = 0;
            break;
        case StandardStream::Output:
            source = 1;
            break;
        case StandardStream::Error:
            source = 2;
            break;
        default:
            return {CaptureResult::Status::NativeFailure, {ErrorCategory::Other, 0}};
        }

        std::optional<darwin::Descriptor> descriptor;
        const auto captured = darwin::Descriptor::capture(source, descriptor);
        const auto error = darwin::outputError(captured.error);
        using NativeStatus = darwin::CaptureResult::Status;

        switch (captured.status) {
        case NativeStatus::Unavailable:
            return {CaptureResult::Status::Unavailable, error};
        case NativeStatus::ResourceExhausted:
            // The descriptor adapter also classifies EINVAL under a low soft
            // descriptor limit as exhaustion. Preserve that observed distinction.
            return {CaptureResult::Status::ResourceExhausted,
                    {ErrorCategory::ResourceExhausted, captured.error}};
        case NativeStatus::NativeFailure:
            return {CaptureResult::Status::NativeFailure, error};
        case NativeStatus::Captured:
            break;
        }

        try {
            auto capturedOwner = std::make_unique<Implementation>(std::move(*descriptor));
            owner.emplace(OutputResource(std::move(capturedOwner)));
            return {CaptureResult::Status::Captured, {}};
        } catch (const std::bad_alloc &) {
            // The local native owner releases the duplicate on allocation failure.
            return {CaptureResult::Status::ResourceExhausted,
                    {ErrorCategory::ResourceExhausted, 0}};
        }
    }

    StreamKind OutputResource::kind() const noexcept { return implementation->descriptor.kind(); }

    bool OutputResource::writable() const noexcept { return implementation->descriptor.writable(); }

    bool OutputResource::outputSignalsSafe(bool hostHandlesOutputSignals) const noexcept {
        return implementation->descriptor.outputSignalsSafe(hostHandlesOutputSignals);
    }

    size_t OutputResource::writeChunkSize(size_t capacity) const noexcept {
        return implementation->descriptor.writeChunkSize(capacity);
    }

    WriteProgress OutputResource::write(std::span<const uint8_t> bytes) const noexcept {
        const auto written = implementation->descriptor.write(bytes);
        return {written.count, darwin::outputError(written.error), written.inspectionFailed};
    }

    WriteProgress OutputResource::writeSome(std::span<const uint8_t> bytes) const noexcept {
        const auto written = implementation->descriptor.writeSome(bytes);
        return {written.count, darwin::outputError(written.error), written.inspectionFailed};
    }
} // namespace forge::runtime::host
