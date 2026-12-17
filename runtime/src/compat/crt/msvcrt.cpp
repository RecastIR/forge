#include "../../core/instance.h"
#include "../../core/page_protection.h"
#include "../process_state.h"
#include "../string_scan.h"

#include <bit>
#include <stdexcept>
#include <type_traits>
#include <vector>

using namespace forge::win64;

namespace {
    template <typename Result, typename Operation>
    forge_rt_status checkedCall(forge_rt_instance *instance, forge_rt_thread_token thread,
                                Result *result, forge_rt_memory_fault *fault, Operation operation) {
        if (!result || !fault) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        forge_rt_memory_fault detail{};
        ServiceInvocation call{instance, thread, detail};
        const auto active = call.resolveCurrent();
        if (active != FORGE_RT_OK) {
            return active;
        }

        Result value{};
        const auto status = operation(call, value);
        if (status == FORGE_RT_OK) {
            *result = value;
        } else if (status == FORGE_RT_GUEST_FAULT) {
            *fault = detail;
        }
        return status;
    }

    // Validate the live managed occurrence and publish a null return's only
    // guest write under one lock. Each subsequent read acquires its own lock.
    forge_rt_status admitComparison(const ServiceInvocation &call, bool absent, int32_t &order) {
        return forge::runtime::withInstance(call.instance, [&](auto &owner) {
            const auto status = forge::runtime::checkPendingExecution(owner, call.thread);
            if (status == FORGE_RT_OK && absent) {
                owner.windows->crtErrno = 22;
                order = INT32_MAX;
            }

            return status;
        });
    }

    constexpr int32_t windowsEinval = 22, windowsErange = 34;

    uint32_t integerDigit(uint8_t byte) {
        if (byte >= '0' && byte <= '9') {
            return byte - '0';
        }

        if (byte >= 'A' && byte <= 'Z') {
            return byte - 'A' + 10;
        }

        if (byte >= 'a' && byte <= 'z') {
            return byte - 'a' + 10;
        }

        return 36;
    }

    struct IntegerCursor {
        const GuestBuffer<crtIntegerString> &input;
        uint32_t radix;
        uint64_t fetched = 0, consumed = 0;
        uint8_t byte = 0;
        bool negative = false;

        forge_rt_status next() {
            if (fetched == crtIntegerString.size) {
                return FORGE_RT_RESOURCE_EXHAUSTED;
            }

            return input.readScalar(fetched++, byte);
        }

        forge_rt_status prefix() {
            do {
                const auto status = next();

                if (status != FORGE_RT_OK) {
                    return status;
                }
            } while (byte == ' ' || (byte >= '\t' && byte <= '\r'));

            if (byte == '+' || byte == '-') {
                negative = byte == '-';
                const auto status = next();

                if (status != FORGE_RT_OK) {
                    return status;
                }
            }

            const bool allowHex = radix == 0 || radix == 16;

            if (!radix) {
                radix = byte == '0' ? 8 : 10;
            }

            if (byte != '0' || !allowHex) {
                return FORGE_RT_OK;
            }

            // Keep the zero as a digit until a hex digit commits the tentative x/X.
            consumed = fetched;
            const auto status = next();

            if (status != FORGE_RT_OK) {
                return status;
            }

            if (byte == 'x' || byte == 'X') {
                radix = 16;
                return next();
            }

            return FORGE_RT_OK;
        }
    };

    struct IntegerConversion {
        uint32_t bits = 0;
        uint64_t consumed = 0;
        int32_t error = 0;
    };

    forge_rt_status scanInteger(const GuestBuffer<crtIntegerString> &input, int32_t base,
                                bool unsignedResult, IntegerConversion &conversion) {
        if (base != 0 && (base < 2 || base > 36)) {
            conversion.error = windowsEinval;
            return FORGE_RT_OK;
        }

        IntegerCursor cursor{input, static_cast<uint32_t>(base)};
        auto status = cursor.prefix();

        if (status != FORGE_RT_OK) {
            return status;
        }

        const uint32_t limit = unsignedResult ? UINT32_MAX : uint32_t{INT32_MAX} + cursor.negative;
        uint32_t magnitude = 0;

        for (;;) {
            const auto digit = integerDigit(cursor.byte);

            if (digit >= cursor.radix) {
                break;
            }

            // Widen before multiplying. After saturation, keep scanning through the suffix
            // boundary so a required read can still fault and endptr stays exact.
            const auto next = uint64_t{magnitude} * cursor.radix + digit;

            if (next > limit) {
                magnitude = limit;
                conversion.error = windowsErange;
            } else {
                magnitude = static_cast<uint32_t>(next);
            }

            cursor.consumed = cursor.fetched;
            status = cursor.next();

            if (status != FORGE_RT_OK) {
                return status;
            }
        }

        // Negate representable unsigned magnitudes modulo 2^32. An unsigned
        // overflow stays at ULONG_MAX even when the input had a minus sign.
        const bool negate = cursor.negative && (!unsignedResult || !conversion.error);
        conversion.bits = negate ? 0u - magnitude : magnitude;
        conversion.consumed = cursor.consumed;
        return FORGE_RT_OK;
    }

    struct IntegerArguments {
        uint64_t string;
        uint64_t endPtr = 0;
        int32_t base = 10;
    };

    // The caller holds the instance lock. All reads precede a possibly overlapping
    // output. Prepare the entire pointer before changing it or mapped errno.
    forge_rt_status publishInteger(forge_rt_instance &owner, ServiceInvocation &call,
                                   IntegerArguments args, const IntegerConversion &conversion) {
        using namespace forge::runtime;

        if (args.endPtr) {
            // A converted input includes a checked stop byte at or beyond this
            // offset. Otherwise the offset is zero. The sum cannot wrap.
            const auto end = args.string + conversion.consumed;
            static_assert(crtIntegerEnd.size == sizeof(end));
            GuestWrite write{args.endPtr, sizeof(end), &end};
            const auto status = prepareGuestWrites(owner, owner.threads.at(call.thread),
                                                   std::span(&write, 1), call.fault);

            if (status != FORGE_RT_OK) {
                return status;
            }

            publishGuestWrite(owner, write);
        }

        if (conversion.error) {
            owner.windows->crtErrno = conversion.error;
        }

        return FORGE_RT_OK;
    }

    template <class Result>
    forge_rt_status convertInteger(ServiceInvocation &call,
                                   const GuestBuffer<crtIntegerString> &input,
                                   IntegerArguments args, Result &result) {
        const auto admitted = forge::runtime::withInstance(call.instance, [&](const auto &owner) {
            return forge::runtime::checkPendingExecution(owner, call.thread);
        });

        if (admitted != FORGE_RT_OK) {
            return admitted;
        }

        IntegerConversion conversion;
        const auto status = scanInteger(input, args.base, std::is_unsigned_v<Result>, conversion);

        if (status != FORGE_RT_OK) {
            return status;
        }

        // checkedCall keeps this private until publication succeeds.
        result = std::bit_cast<Result>(conversion.bits);

        if (!args.endPtr && !conversion.error) {
            return FORGE_RT_OK;
        }

        return forge::runtime::withInstance(call.instance, [&](auto &owner) {
            return publishInteger(owner, call, args, conversion);
        });
    }

    forge_rt_status findByte(const GuestBuffer<crtSearchString> &input, uint64_t address,
                             uint8_t target, uint64_t &result) {
        for (uint64_t offset = 0; offset < crtSearchString.size; ++offset) {
            uint8_t byte;
            const auto status = input.readScalar(offset, byte);

            if (status != FORGE_RT_OK) {
                return status;
            }

            // The successful read checked this exact sum. A hit needs no later byte.
            if (byte == target || !byte) {
                result = byte == target ? address + offset : 0;
                return FORGE_RT_OK;
            }
        }

        return FORGE_RT_RESOURCE_EXHAUSTED;
    }

    int32_t normalizedOrder(uint8_t left, uint8_t right) { return (left > right) - (left < right); }

    int32_t foldedDifference(uint8_t left, uint8_t right) {
        const auto fold = [](uint8_t byte) -> int32_t {
            return byte >= 'A' && byte <= 'Z' ? byte + ('a' - 'A') : byte;
        };
        return fold(left) - fold(right);
    }

    template <Argument arg, class Order>
    forge_rt_status compare(const GuestBuffer<arg> &left, const GuestBuffer<arg> &right,
                            uint64_t count, int32_t &result, Order order) {
        for (uint64_t i = 0; i < count; ++i) {
            uint8_t a, b;
            auto status = left.readScalar(i, a);

            if (status != FORGE_RT_OK) {
                return status;
            }

            status = right.readScalar(i, b);

            if (status != FORGE_RT_OK) {
                return status;
            }

            const auto difference = order(a, b);
            if (!a || difference) {
                result = difference;
                return FORGE_RT_OK;
            }
        }

        result = 0;
        return FORGE_RT_OK;
    }
} // namespace

extern "C" forge_rt_status forge_rt_msvcrt_strlen(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint64_t address,
                                                  uint64_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, uint64_t &length) {
                           const auto string = guestBuffer<crtStrlen, 0>(call, std::tie(address));
                           return forge::runtime::scanString(string, UINT64_MAX, length);
                       });
}

extern "C" forge_rt_status forge_rt_msvcrt_strchr(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint64_t address,
                                                  int32_t character, uint64_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, uint64_t &match) {
                           const auto args = std::tie(address, character);
                           const auto input = guestBuffer<crtStrchr, 0>(call, args);
                           return findByte(input, address, static_cast<uint8_t>(character), match);
                       });
}

extern "C" forge_rt_status forge_rt_msvcrt_strcmp(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint64_t left,
                                                  uint64_t right, int32_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, int32_t &order) {
                           const auto args = std::tie(left, right);
                           return compare(guestBuffer<crtStrcmp, 0>(call, args),
                                          guestBuffer<crtStrcmp, 1>(call, args), UINT64_MAX, order,
                                          normalizedOrder);
                       });
}

extern "C" forge_rt_status forge_rt_msvcrt_stricmp(forge_rt_instance *instance,
                                                   forge_rt_thread_token thread, uint64_t left,
                                                   uint64_t right, int32_t *result,
                                                   forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, int32_t &order) {
                           const auto args = std::tie(left, right);
                           const auto first = guestBuffer<crtStricmp, 0>(call, args);
                           const auto second = guestBuffer<crtStricmp, 1>(call, args);

                           // Forge handles an absent argument before reading either input, even if
                           // the other address is inaccessible. Publish only to the live
                           // occurrence's cell.
                           const bool absent = first.absent() || second.absent();
                           const auto admitted = admitComparison(call, absent, order);
                           if (admitted != FORGE_RT_OK || absent) {
                               return admitted;
                           }

                           return compare(first, second, UINT64_MAX, order, foldedDifference);
                       });
}

extern "C" forge_rt_status forge_rt_msvcrt_atoi(forge_rt_instance *instance,
                                                forge_rt_thread_token thread, uint64_t string,
                                                int32_t *result,
                                                forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, int32_t &value) {
                           const auto input = guestBuffer<crtAtoi, 0>(call, std::tie(string));
                           return convertInteger(call, input, {.string = string}, value);
                       });
}

extern "C" forge_rt_status forge_rt_msvcrt_strtol(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint64_t string,
                                                  uint64_t endPtr, int32_t base, int32_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    return checkedCall(
        instance, thread, result, fault, [&](ServiceInvocation &call, int32_t &value) {
            const auto input = guestBuffer<crtStrtol, 0>(call, std::tie(string, endPtr, base));
            return convertInteger(call, input, {.string = string, .endPtr = endPtr, .base = base},
                                  value);
        });
}

extern "C" forge_rt_status forge_rt_msvcrt_strtoul(forge_rt_instance *instance,
                                                   forge_rt_thread_token thread, uint64_t string,
                                                   uint64_t endPtr, int32_t base, uint32_t *result,
                                                   forge_rt_memory_fault *fault) noexcept {
    return checkedCall(
        instance, thread, result, fault, [&](ServiceInvocation &call, uint32_t &value) {
            const auto input = guestBuffer<crtStrtoul, 0>(call, std::tie(string, endPtr, base));
            return convertInteger(call, input, {.string = string, .endPtr = endPtr, .base = base},
                                  value);
        });
}

extern "C" forge_rt_status forge_rt_msvcrt_strncmp(forge_rt_instance *instance,
                                                   forge_rt_thread_token thread, uint64_t left,
                                                   uint64_t right, uint64_t count, int32_t *result,
                                                   forge_rt_memory_fault *fault) noexcept {
    return checkedCall(
        instance, thread, result, fault, [&](ServiceInvocation &call, int32_t &order) {
            const auto args = std::tie(left, right, count);
            return compare(guestBuffer<crtStrncmp, 0>(call, args),
                           guestBuffer<crtStrncmp, 1>(call, args), count, order, normalizedOrder);
        });
}

extern "C" forge_rt_status forge_rt_msvcrt_memcpy(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread,
                                                  uint64_t destination, uint64_t source,
                                                  uint64_t count, uint64_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    return checkedCall(instance, thread, result, fault,
                       [&](ServiceInvocation &call, uint64_t &address) {
                           address = destination;
                           if (count == 0) {
                               return FORGE_RT_OK;
                           }

                           const auto args = std::tie(destination, source, count);
                           const auto input = guestBuffer<crtMemcpy, 1>(call, args);
                           const auto output = guestBuffer<crtMemcpy, 0>(call, args);
                           auto status = input.validate();
                           if (status != FORGE_RT_OK) {
                               return status;
                           }
                           status = output.validate();
                           if (status != FORGE_RT_OK) {
                               return status;
                           }

                           // Each checked transfer covers the whole range. No destination bytes
                           // have been changed if a source mapping disappears or staging cannot be
                           // allocated.
                           try {
                               std::vector<uint8_t> bytes(count);
                               status = input.read(0, bytes);
                               return status == FORGE_RT_OK ? output.write(0, bytes) : status;
                           } catch (const std::bad_alloc &) {
                               return FORGE_RT_RESOURCE_EXHAUSTED;
                           } catch (const std::length_error &) {
                               return FORGE_RT_RESOURCE_EXHAUSTED;
                           }
                       });
}
