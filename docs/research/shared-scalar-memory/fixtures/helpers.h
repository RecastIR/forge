#ifndef FORGE_RESEARCH_SHARED_SCALAR_HELPERS_H
#define FORGE_RESEARCH_SHARED_SCALAR_HELPERS_H

#include <cstddef>
#include <cstdint>

namespace shared_scalar {
    enum class Order : std::uint8_t { Relaxed, AcquireRelease, Sequential, Unsupported };
    enum class Path : std::uint8_t { Checked, Optimized };

    // Immutable fixture authority. This is not Forge MEM/EXEC authority. The owner supplies a
    // live scalar object of exactly width bits and retains it until both workers have joined.
    struct Access {
        void *address;
        const void *identity;
        std::size_t extent;
        unsigned width;
        bool readable;
        bool writable;
    };

    struct Operations {
        std::uint64_t (*load)(void *);
        void (*store)(void *, std::uint64_t);
    };

    bool checkedLoad(const Access &access, Order order, std::uint64_t &value) noexcept;
    bool checkedStore(const Access &access, Order order, std::uint64_t value) noexcept;
    Operations optimizedOperations(unsigned width, Order order);
    const char *orderName(Order order);
    const char *pathName(Path path);
} // namespace shared_scalar

#endif
