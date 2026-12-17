#include "../../core/instance.h"
#include "../process_state.h"
#include "../string_scan.h"

#include <bit>
#include <stdexcept>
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

    constexpr int32_t windowsErange = 34;

    bool integerSpace(uint8_t byte) { return byte == ' ' || (byte >= '\t' && byte <= '\r'); }

    forge_rt_status decimalInteger(const GuestBuffer<crtIntegerString> &input, int32_t &result,
                                   bool &overflow) {
        bool leading = true, negative = false;
        uint32_t magnitude = 0;

        for (uint64_t offset = 0; offset < crtIntegerString.size; ++offset) {
            uint8_t byte;
            const auto status = input.readScalar(offset, byte);

            if (status != FORGE_RT_OK) {
                return status;
            }

            if (leading) {
                if (integerSpace(byte)) {
                    continue;
                }

                leading = false;

                if (byte == '+' || byte == '-') {
                    negative = byte == '-';
                    continue;
                }
            }

            if (byte < '0' || byte > '9') {
                result = std::bit_cast<int32_t>(negative ? 0u - magnitude : magnitude);
                return FORGE_RT_OK;
            }

            // Saturate in unsigned arithmetic but still require the first non-digit.
            const uint32_t limit = uint32_t{INT32_MAX} + negative;
            const auto next = uint64_t{magnitude} * 10 + (byte - '0');

            if (next > limit) {
                overflow = true;
                magnitude = limit;
            } else {
                magnitude = static_cast<uint32_t>(next);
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
    return checkedCall(
        instance, thread, result, fault, [&](ServiceInvocation &call, int32_t &value) {
            const auto admitted = forge::runtime::withInstance(instance, [&](const auto &owner) {
                return forge::runtime::checkPendingExecution(owner, thread);
            });

            if (admitted != FORGE_RT_OK) {
                return admitted;
            }

            const auto input = guestBuffer<crtAtoi, 0>(call, std::tie(string));
            bool overflow = false;
            const auto status = decimalInteger(input, value, overflow);

            if (status != FORGE_RT_OK || !overflow) {
                return status;
            }

            return forge::runtime::withInstance(instance, [](auto &owner) {
                owner.windows->crtErrno = windowsErange;
                return FORGE_RT_OK;
            });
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
