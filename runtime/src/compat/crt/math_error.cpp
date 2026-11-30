#include "../../core/instance.h"
#include "../process_state.h"
#include "forge/msvcrt_process.h"

using namespace forge::runtime;

// Registration only. The handler is guest address bits: never dereferenced, translated or
// called here. Delivering a CRT math error is a separate admitted capability.
extern "C" forge_rt_status forge_rt_msvcrt_setusermatherr(forge_rt_instance *instance,
                                                          forge_rt_thread_token thread,
                                                          uint64_t handler) noexcept {
    return withInstance(instance, [&](auto &owner) {
        const auto status = checkPendingExecution(owner, thread);
        if (status != FORGE_RT_OK) {
            return status;
        }

        owner.windows->mathErrorHandler = handler;
        return FORGE_RT_OK;
    });
}
