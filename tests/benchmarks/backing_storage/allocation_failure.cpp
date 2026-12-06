#include "allocation_failure.h"

#include <cstdlib>
#include <new>

namespace forge::research {
    namespace {
        bool armed = false;
        uint64_t remaining = 0;
        uint64_t succeeded = 0;

        // The behavior of the default operator new, with an injected failure first.
        void *allocate(std::size_t size) {
            if (armed) {
                if (remaining == 0) {
                    throw std::bad_alloc();
                }

                --remaining;
                ++succeeded;
            }

            // malloc may return null for a request of zero bytes, which operator new may not.
            const std::size_t bytes = size == 0 ? 1 : size;

            for (;;) {
                if (void *result = std::malloc(bytes)) {
                    return result;
                }

                const std::new_handler handler = std::get_new_handler();

                if (handler == nullptr) {
                    throw std::bad_alloc();
                }

                handler();
            }
        }

        void *allocateOrNull(std::size_t size) noexcept {
            try {
                return allocate(size);
            } catch (const std::bad_alloc &) {
                return nullptr;
            }
        }
    } // namespace

    void failAllocationAfter(uint64_t successes) noexcept {
        armed = true;
        remaining = successes;
        succeeded = 0;
    }

    void neverFailAllocation() noexcept { armed = false; }

    uint64_t allocationsSinceArmed() noexcept { return succeeded; }
} // namespace forge::research

// The replaced forms all allocate with malloc and free with free, so every pairing the
// standard allows stays matched. Over-aligned forms are not replaced and keep their defaults.
void *operator new(std::size_t size) { return forge::research::allocate(size); }

void *operator new[](std::size_t size) { return forge::research::allocate(size); }

void *operator new(std::size_t size, const std::nothrow_t &) noexcept {
    return forge::research::allocateOrNull(size);
}

void *operator new[](std::size_t size, const std::nothrow_t &) noexcept {
    return forge::research::allocateOrNull(size);
}

void operator delete(void *pointer) noexcept { std::free(pointer); }

void operator delete[](void *pointer) noexcept { std::free(pointer); }

void operator delete(void *pointer, std::size_t) noexcept { std::free(pointer); }

void operator delete[](void *pointer, std::size_t) noexcept { std::free(pointer); }

void operator delete(void *pointer, const std::nothrow_t &) noexcept { std::free(pointer); }

void operator delete[](void *pointer, const std::nothrow_t &) noexcept { std::free(pointer); }
