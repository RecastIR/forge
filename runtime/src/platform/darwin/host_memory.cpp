#include "host_memory.h"

#include <bit>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <limits>
#include <sys/mman.h>
#include <unistd.h>
#include <utility>

// Test executables compile their own copy of this file with mmap, munmap and sysconf renamed
// to counted substitutes. The archive member therefore holds only these definitions.
namespace forge::runtime::darwin {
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
            return {MappingAcquisition::Status::Exhausted, ENOMEM};
        }

        const auto length = static_cast<size_t>(extent);
        void *start =
            ::mmap(nullptr, length, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);

        if (start == MAP_FAILED) {
            const int error = errno;
            const bool exhausted = error == ENOMEM || error == EAGAIN;
            const auto status = exhausted ? MappingAcquisition::Status::Exhausted
                                          : MappingAcquisition::Status::NativeFailure;
            return {status, error};
        }

        owner.emplace(AnonymousMapping(static_cast<uint8_t *>(start), length));
        return {MappingAcquisition::Status::Acquired, 0};
    }

    AnonymousMapping::AnonymousMapping(AnonymousMapping &&other) noexcept
        : start(std::exchange(other.start, nullptr)), length(std::exchange(other.length, 0)) {}

    AnonymousMapping &AnonymousMapping::operator=(AnonymousMapping &&other) noexcept {
        if (this != &other) {
            [[maybe_unused]] const int error = retire();
            assert(error == 0);
            start = std::exchange(other.start, nullptr);
            length = std::exchange(other.length, 0);
        }

        return *this;
    }

    AnonymousMapping::~AnonymousMapping() {
        // An owner that is still holding a mapping retires it here. The explicit path reports a
        // failure. Here the range can only be abandoned.
        [[maybe_unused]] const int error = retire();
        assert(error == 0);
    }

    int AnonymousMapping::retire() noexcept {
        if (!start) {
            return 0;
        }

        // The range is exactly the one mmap returned, and this owner still holds it, so the
        // host has no valid reason to refuse it. A refusal is reported, and the range is
        // abandoned rather than unmapped twice or lent again.
        auto *bytes = std::exchange(start, nullptr);
        const auto size = std::exchange(length, 0);
        return ::munmap(bytes, size) == 0 ? 0 : errno;
    }
} // namespace forge::runtime::darwin
