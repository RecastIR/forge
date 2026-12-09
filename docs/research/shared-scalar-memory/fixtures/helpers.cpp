#include "helpers.h"

#include <stdexcept>

// These symbols use a uniform native ABI. Width conversion occurs inside LLVM IR so C ABI
// sign/zero-extension attributes on narrow integer arguments are not guessed.
#define DECLARE_ACCESS(BITS, MODE)                                                                 \
    extern "C" std::uint64_t scalar_load_##BITS##_##MODE(void *);                                  \
    extern "C" void scalar_store_##BITS##_##MODE(void *, std::uint64_t);
#define DECLARE_WIDTH(BITS)                                                                        \
    DECLARE_ACCESS(BITS, relaxed)                                                                  \
    DECLARE_ACCESS(BITS, acqrel)                                                                   \
    DECLARE_ACCESS(BITS, seq_cst)
DECLARE_WIDTH(8)
DECLARE_WIDTH(16)
DECLARE_WIDTH(32)
DECLARE_WIDTH(64)
#undef DECLARE_WIDTH
#undef DECLARE_ACCESS

namespace shared_scalar {
    namespace {
        bool validOrder(Order order) {
            return order == Order::Relaxed || order == Order::AcquireRelease ||
                   order == Order::Sequential;
        }

        bool validAccess(const Access &access, bool writing) {
            const bool validWidth =
                access.width == 8 || access.width == 16 || access.width == 32 || access.width == 64;

            if (!validWidth || !access.address || access.address != access.identity) {
                return false;
            }

            const auto bytes = access.width / 8;

            if (access.extent < bytes || reinterpret_cast<std::uintptr_t>(access.address) % bytes) {
                return false;
            }

            return writing ? access.writable : access.readable;
        }

        template <typename T> std::uint64_t loadScalar(void *address, Order order) {
            static_assert(__atomic_always_lock_free(sizeof(T), nullptr));

            // Clang's atomic builtins on volatile pointers are an explicit compiler extension.
            // No std::atomic<T> object is overlaid on these real, live T objects.
            auto *value = static_cast<volatile T *>(address);

            switch (order) {
            case Order::Relaxed:
                return __atomic_load_n(value, __ATOMIC_RELAXED);
            case Order::AcquireRelease:
                return __atomic_load_n(value, __ATOMIC_ACQUIRE);
            case Order::Sequential:
                return __atomic_load_n(value, __ATOMIC_SEQ_CST);
            case Order::Unsupported:
                break;
            }

            return 0;
        }

        template <typename T> void storeScalar(void *address, Order order, std::uint64_t value) {
            static_assert(__atomic_always_lock_free(sizeof(T), nullptr));
            auto *destination = static_cast<volatile T *>(address);
            const auto narrowed = static_cast<T>(value);

            switch (order) {
            case Order::Relaxed:
                __atomic_store_n(destination, narrowed, __ATOMIC_RELAXED);
                return;
            case Order::AcquireRelease:
                __atomic_store_n(destination, narrowed, __ATOMIC_RELEASE);
                return;
            case Order::Sequential:
                __atomic_store_n(destination, narrowed, __ATOMIC_SEQ_CST);
                return;
            case Order::Unsupported:
                return;
            }
        }
    } // namespace

    // Kept out of line to preserve a distinct runtime-mediated path in the native experiment.
    // Optimization fixtures separately investigate inlining and call effects.
    __attribute__((noinline)) bool checkedLoad(const Access &access, Order order,
                                               std::uint64_t &value) noexcept {
        if (!validOrder(order) || !validAccess(access, false)) {
            return false;
        }

        switch (access.width) {
        case 8:
            value = loadScalar<std::uint8_t>(access.address, order);
            break;
        case 16:
            value = loadScalar<std::uint16_t>(access.address, order);
            break;
        case 32:
            value = loadScalar<std::uint32_t>(access.address, order);
            break;
        case 64:
            value = loadScalar<std::uint64_t>(access.address, order);
            break;
        default:
            return false;
        }

        return true;
    }

    __attribute__((noinline)) bool checkedStore(const Access &access, Order order,
                                                std::uint64_t value) noexcept {
        if (!validOrder(order) || !validAccess(access, true)) {
            return false;
        }

        switch (access.width) {
        case 8:
            storeScalar<std::uint8_t>(access.address, order, value);
            break;
        case 16:
            storeScalar<std::uint16_t>(access.address, order, value);
            break;
        case 32:
            storeScalar<std::uint32_t>(access.address, order, value);
            break;
        case 64:
            storeScalar<std::uint64_t>(access.address, order, value);
            break;
        default:
            return false;
        }

        return true;
    }

    Operations optimizedOperations(unsigned width, Order order) {
#define SELECT_ORDER(BITS)                                                                         \
    switch (order) {                                                                               \
    case Order::Relaxed:                                                                           \
        return {scalar_load_##BITS##_relaxed, scalar_store_##BITS##_relaxed};                      \
    case Order::AcquireRelease:                                                                    \
        return {scalar_load_##BITS##_acqrel, scalar_store_##BITS##_acqrel};                        \
    case Order::Sequential:                                                                        \
        return {scalar_load_##BITS##_seq_cst, scalar_store_##BITS##_seq_cst};                      \
    default:                                                                                       \
        break;                                                                                     \
    }
        switch (width) {
        case 8:
            SELECT_ORDER(8)
            break;
        case 16:
            SELECT_ORDER(16)
            break;
        case 32:
            SELECT_ORDER(32)
            break;
        case 64:
            SELECT_ORDER(64)
            break;
        default:
            break;
        }
#undef SELECT_ORDER
        throw std::invalid_argument("unsupported scalar width or ordering");
    }

    const char *orderName(Order order) {
        switch (order) {
        case Order::Relaxed:
            return "relaxed";
        case Order::AcquireRelease:
            return "acqrel";
        case Order::Sequential:
            return "seq_cst";
        case Order::Unsupported:
            break;
        }

        throw std::invalid_argument("unsupported scalar ordering");
    }

    const char *pathName(Path path) { return path == Path::Checked ? "checked" : "optimized"; }
} // namespace shared_scalar
