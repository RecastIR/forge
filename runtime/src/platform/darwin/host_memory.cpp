#include "../host/memory.h"

#include <bit>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <limits>
#include <sys/mman.h>
#include <unistd.h>
#include <utility>

// The Darwin implementation of the private host memory declarations. Test executables compile
// their own copy of this file with mmap, munmap and sysconf renamed to counted substitutes. The
// archive member therefore holds only these definitions.
namespace forge::runtime::host {
    uint64_t hostPageSize() noexcept {
        const long reported = ::sysconf(_SC_PAGESIZE);

        if (reported <= 0) {
            return 0;
        }

        const auto size = static_cast<uint64_t>(reported);
        return std::has_single_bit(size) ? size : 0;
    }

    MappingAcquisition AnonymousMapping::acquire(uint64_t extent,
                                                 std::optional<AnonymousMapping> &owner) noexcept {
        assert(!owner && extent != 0);

        if (extent > std::numeric_limits<size_t>::max()) {
            return {MappingAcquisition::Status::Exhausted,
                    {ErrorCategory::ResourceExhausted, ENOMEM}};
        }

        const auto length = static_cast<size_t>(extent);
        void *start =
            ::mmap(nullptr, length, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);

        if (start == MAP_FAILED) {
            const int error = errno;

            if (error == ENOMEM || error == EAGAIN) {
                return {MappingAcquisition::Status::Exhausted,
                        {ErrorCategory::ResourceExhausted, error}};
            }

            return {MappingAcquisition::Status::NativeFailure, {ErrorCategory::Other, error}};
        }

        owner.emplace(AnonymousMapping(static_cast<uint8_t *>(start), length));
        return {MappingAcquisition::Status::Acquired, {}};
    }

    AnonymousMapping::AnonymousMapping(AnonymousMapping &&other) noexcept
        : start(std::exchange(other.start, nullptr)), length(std::exchange(other.length, 0)) {}

    AnonymousMapping &AnonymousMapping::operator=(AnonymousMapping &&other) noexcept {
        if (this != &other) {
            [[maybe_unused]] const auto error = retire();
            assert(!error);
            start = std::exchange(other.start, nullptr);
            length = std::exchange(other.length, 0);
        }

        return *this;
    }

    AnonymousMapping::~AnonymousMapping() {
        // An owner that is still holding a mapping retires it here. The explicit path reports a
        // failure. Here the range can only be abandoned.
        [[maybe_unused]] const auto error = retire();
        assert(!error);
    }

    Error AnonymousMapping::retire() noexcept {
        if (!start) {
            return {};
        }

        // The range is exactly the one mmap returned, and this owner still holds it, so the
        // host has no valid reason to refuse it. A refusal is reported, and the range is
        // abandoned rather than unmapped twice or lent again.
        auto *bytes = std::exchange(start, nullptr);
        const auto size = std::exchange(length, 0);

        if (::munmap(bytes, size) != 0) {
            return {ErrorCategory::Other, errno};
        }

        return {};
    }
} // namespace forge::runtime::host
