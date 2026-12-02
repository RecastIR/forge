#include "../../core/instance.h"
#include "../../core/page_protection.h"
#include "../process_state.h"

#include "forge/guest_range.h"
#include "forge/service_signature.h"

namespace {
    using namespace forge::runtime;
    namespace win64 = forge::win64;

    forge_rt_status initializeSection(forge_rt_instance &instance, const Thread &active,
                                      uint64_t address, forge_rt_memory_fault &fault) {
        auto &sections = instance.windows->criticalSections;
        if (sections.contains(address)) {
            return FORGE_RT_CRITICAL_SECTION_ALREADY_INITIALIZED;
        }

        constexpr auto storage = win64::initializeCriticalSection.arguments.front();
        static_assert(storage.access == win64::Access::Output);
        constexpr std::array<uint8_t, storage.size> opaque{};
        GuestWrite write{address, opaque.size(), opaque.data()};
        const auto status = prepareGuestWrites(instance, active, std::span(&write, 1), fault);
        if (status != FORGE_RT_OK) {
            return status;
        }

        if (sections.size() >= CriticalSection::objectLimit) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        // All page tracking capacity is reserved. Map insertion is the last fallible step.
        sections.try_emplace(address);
        publishGuestWrite(instance, write);
        return FORGE_RT_OK;
    }

    forge_rt_status enterSection(CriticalSection &section, forge_rt_thread_token thread) {
        if (section.owner && section.owner != thread) {
            return FORGE_RT_CRITICAL_SECTION_CONTENTION;
        }

        if (section.depth == CriticalSection::maxDepth) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        section.owner = thread;
        ++section.depth;
        return FORGE_RT_OK;
    }

    forge_rt_status leaveSection(CriticalSection &section, forge_rt_thread_token thread) {
        if (!section.owner) {
            return FORGE_RT_CRITICAL_SECTION_UNOWNED;
        }

        if (section.owner != thread) {
            return FORGE_RT_CRITICAL_SECTION_NONOWNER;
        }

        if (--section.depth == 0) {
            section.owner = 0;
        }
        return FORGE_RT_OK;
    }

    template <const win64::ServiceBinding &service>
    forge_rt_status updateSection(forge_rt_instance &process, const Thread &active,
                                  forge_rt_thread_token thread, forge::GuestAddress address,
                                  forge_rt_memory_fault &fault) {
        constexpr auto storage = service.arguments.front();
        const auto checked = checkGuestAccess(process, active, address.value, storage.size,
                                              storage.permissions(), fault);
        if (checked != FORGE_RT_OK) {
            return checked;
        }

        auto &sections = process.windows->criticalSections;
        const auto it = sections.find(address.value);
        if (it == sections.end()) {
            return FORGE_RT_CRITICAL_SECTION_UNINITIALIZED;
        }

        if constexpr (&service == &win64::enterCriticalSection) {
            return enterSection(it->second, thread);
        } else if constexpr (&service == &win64::leaveCriticalSection) {
            return leaveSection(it->second, thread);
        } else {
            static_assert(&service == &win64::deleteCriticalSection);
            if (it->second.owner) {
                return FORGE_RT_CRITICAL_SECTION_OWNED;
            }

            sections.erase(it);
            return FORGE_RT_OK;
        }
    }

    template <const win64::ServiceBinding &service>
    forge_rt_status criticalSectionCall(forge_rt_instance *instance, forge_rt_thread_token thread,
                                        forge::GuestAddress address, forge_rt_memory_fault *fault) {
        if (!fault) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        return withInstance(instance, [&](auto &process) {
            const auto admission = checkPendingExecution(process, thread);
            if (admission != FORGE_RT_OK) {
                return admission;
            }

            if (!address.value) {
                *fault = {0, service.arguments.front().permissions(), FORGE_RT_FAULT_UNMAPPED};
                return FORGE_RT_GUEST_FAULT;
            }

            const auto &active = process.threads.at(thread);
            if constexpr (&service == &win64::initializeCriticalSection) {
                return initializeSection(process, active, address.value, *fault);
            } else {
                return updateSection<service>(process, active, thread, address, *fault);
            }
        });
    }
} // namespace

extern "C" forge_rt_status
forge_rt_initialize_critical_section(forge_rt_instance *instance, forge_rt_thread_token thread,
                                     uint64_t address, forge_rt_memory_fault *fault) noexcept {
    return criticalSectionCall<win64::initializeCriticalSection>(instance, thread, {address},
                                                                 fault);
}

extern "C" forge_rt_status forge_rt_enter_critical_section(forge_rt_instance *instance,
                                                           forge_rt_thread_token thread,
                                                           uint64_t address,
                                                           forge_rt_memory_fault *fault) noexcept {
    return criticalSectionCall<win64::enterCriticalSection>(instance, thread, {address}, fault);
}

extern "C" forge_rt_status forge_rt_leave_critical_section(forge_rt_instance *instance,
                                                           forge_rt_thread_token thread,
                                                           uint64_t address,
                                                           forge_rt_memory_fault *fault) noexcept {
    return criticalSectionCall<win64::leaveCriticalSection>(instance, thread, {address}, fault);
}

extern "C" forge_rt_status forge_rt_delete_critical_section(forge_rt_instance *instance,
                                                            forge_rt_thread_token thread,
                                                            uint64_t address,
                                                            forge_rt_memory_fault *fault) noexcept {
    return criticalSectionCall<win64::deleteCriticalSection>(instance, thread, {address}, fault);
}
