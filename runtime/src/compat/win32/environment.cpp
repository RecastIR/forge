#include "../../core/instance.h"
#include "../process_state.h"
#include "forge/service_memory.h"

#include <algorithm>
#include <new>
#include <stdexcept>
#include <string>
#include <string_view>

using namespace forge::runtime;
using namespace forge::win64;

namespace {
    constexpr uint32_t errorEnvvarNotFound = 203;
    constexpr auto nameArgument = getEnvironmentVariableW.arguments[0];

    forge_rt_status readName(const GuestBuffer<nameArgument> &input, std::string &name) {
        for (uint32_t i = 0; i < nameArgument.size; ++i) {
            uint16_t unit;
            const auto status = input.readScalar(utf16Bytes(i), unit);
            if (status != FORGE_RT_OK) {
                return status;
            }

            if (!unit) {
                return name.empty() ? FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME : FORGE_RT_OK;
            }

            if (unit > 127 || unit == '=') {
                return FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME;
            }

            name.push_back(static_cast<char>(unit));
        }

        return FORGE_RT_UNSUPPORTED_ENVIRONMENT_NAME;
    }

    // Registration guarantees ASCII, a nonempty key, '=' and a NUL in every entry.
    // Keep the NUL in the returned view so even an empty value has one unit to copy.
    std::optional<std::u16string_view> findValue(std::u16string_view block, std::string_view name) {
        const auto fold = [](int c) { return c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c; };

        while (!block.empty()) {
            const auto equal = block.find(u'=');
            const auto end = block.find(u'\0', equal + 1);

            if (std::ranges::equal(block.substr(0, equal), name, {}, fold, fold)) {
                return block.substr(equal + 1, end - equal);
            }

            block.remove_prefix(end + 1);
        }

        return std::nullopt;
    }
} // namespace

extern "C" forge_rt_status
forge_rt_get_environment_variable_w(forge_rt_instance *instance, forge_rt_thread_token thread,
                                    uint64_t name, uint64_t buffer, uint32_t capacity,
                                    uint32_t *result, forge_rt_memory_fault *fault) noexcept try {
    if (!result || !fault) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    const auto admitted = withInstance(
        instance, [&](const auto &owner) { return checkPendingExecution(owner, thread); });
    if (admitted != FORGE_RT_OK) {
        return admitted;
    }

    // The active invocation pins this private snapshot independently of writable CRT storage.
    const auto &environment = instance->windows->parameters.environment;
    if (!environment) {
        return FORGE_RT_INVALID_STATE;
    }

    ServiceInvocation call{instance, thread, *fault, executingInvocation};
    const auto args = std::tie(name, buffer, capacity);
    std::string key;
    const auto scanned = readName(guestBuffer<getEnvironmentVariableW, 0>(call, args), key);
    if (scanned != FORGE_RT_OK) {
        return scanned;
    }

    const auto value = findValue(*environment, key);
    if (!value) {
        const auto status = forge_rt_set_last_error(instance, thread, errorEnvvarNotFound);
        if (status == FORGE_RT_OK) {
            *result = 0;
        }

        return status;
    }

    // The 1 MiB ASCII startup budget bounds the unit count, including the terminator.
    const auto required = static_cast<uint32_t>(value->size());
    if (capacity < required) {
        *result = required;
        return FORGE_RT_OK;
    }

    const auto output = guestBuffer<getEnvironmentVariableW, 1>(call, args);
    const auto *bytes = reinterpret_cast<const uint8_t *>(value->data());
    const auto status = output.write(0, {bytes, utf16Bytes(required)});
    if (status == FORGE_RT_OK) {
        *result = required - 1;
    }

    return status;
} catch (const std::bad_alloc &) {
    return FORGE_RT_RESOURCE_EXHAUSTED;
} catch (const std::length_error &) {
    return FORGE_RT_RESOURCE_EXHAUSTED;
} catch (...) {
    return FORGE_RT_INTERNAL_ERROR;
}
