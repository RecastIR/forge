#include "../../core/instance.h"
#include "../process_state.h"

namespace forge::runtime {
    uint64_t DynamicTls::ThreadValues::read(uint32_t index) const noexcept {
        if (index < baseSlots) {
            return base[index];
        }

        return expansion ? (*expansion)[index - baseSlots] : 0;
    }

    uint64_t &DynamicTls::ThreadValues::slot(uint32_t index) noexcept {
        return index < baseSlots ? base[index] : (*expansion)[index - baseSlots];
    }

    void DynamicTls::ThreadValues::prepare(uint32_t index) {
        if (index >= baseSlots && !expansion) {
            expansion = std::make_unique<Expansion>();
        }
    }
} // namespace forge::runtime

using namespace forge::runtime;

namespace {
    constexpr uint32_t errorNotEnoughMemory = 8, errorInvalidParameter = 87;

    template <typename Result>
    forge_rt_status tlsCall(forge_rt_instance *instance, forge_rt_thread_token thread,
                            Result *result, auto operation) noexcept {
        if (!result) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        return withInstance(instance, [&](auto &owner) {
            const auto status = checkPendingExecution(owner, thread);
            if (status != FORGE_RT_OK) {
                return status;
            }

            auto &lastError = owner.threads.at(thread).lastError;
            *result = operation(owner.windows->tls, lastError);
            return FORGE_RT_OK;
        });
    }
} // namespace

extern "C" forge_rt_status forge_rt_tls_alloc(forge_rt_instance *instance,
                                              forge_rt_thread_token thread,
                                              uint32_t *result) noexcept {
    return tlsCall(instance, thread, result, [](DynamicTls &tls, uint32_t &lastError) {
        uint32_t index = 0;
        while (index < DynamicTls::indexLimit && tls.allocated[index]) {
            ++index;
        }

        if (index == DynamicTls::indexLimit) {
            lastError = errorNotEnoughMemory;
            return UINT32_MAX;
        }

        // Expansion may throw. Publish the index only after its backing is ready.
        tls.primary.prepare(index);
        tls.primary.slot(index) = 0;
        tls.allocated[index] = true;
        return index;
    });
}

extern "C" forge_rt_status forge_rt_tls_free(forge_rt_instance *instance,
                                             forge_rt_thread_token thread, uint32_t index,
                                             int32_t *result) noexcept {
    return tlsCall(instance, thread, result, [index](DynamicTls &tls, uint32_t &lastError) {
        if (index >= DynamicTls::indexLimit || !tls.allocated[index]) {
            lastError = errorInvalidParameter;
            return 0;
        }

        tls.primary.slot(index) = 0;
        tls.allocated[index] = false;
        return 1;
    });
}

extern "C" forge_rt_status forge_rt_tls_set_value(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint32_t index,
                                                  uint64_t value, int32_t *result) noexcept {
    return tlsCall(instance, thread, result, [index, value](DynamicTls &tls, uint32_t &lastError) {
        if (index >= DynamicTls::indexLimit) {
            lastError = errorInvalidParameter;
            return 0;
        }

        // Windows accepts an in-range slot even without a live allocation bit.
        tls.primary.prepare(index);
        tls.primary.slot(index) = value;
        return 1;
    });
}

extern "C" forge_rt_status forge_rt_tls_get_value(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint32_t index,
                                                  uint64_t *result) noexcept {
    return tlsCall(instance, thread, result, [index](const DynamicTls &tls, uint32_t &lastError) {
        if (index >= DynamicTls::indexLimit) {
            lastError = errorInvalidParameter;
            return uint64_t{0};
        }

        lastError = 0;
        return tls.primary.read(index);
    });
}
