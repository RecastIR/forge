#include "instance.h"

#include <algorithm>

using namespace forge::runtime;

namespace {
    // A host lends the descriptor and its storage through the public ABI and detaches it.
    ImagePublication hostImage(const forge_rt_image &image) {
        return {image, AllocationKind::ExternalStorage, AllocationOwner::Host, ReleaseRule::Detach};
    }

    // Managed admission names the image that process preparation already published.
    ImagePublication enteredImage(const forge_rt_image &image, Admission admission) {
        if (admission == Admission::Host) {
            return hostImage(image);
        }

        return {image, AllocationKind::ManagedImage, AllocationOwner::Occurrence,
                ReleaseRule::Retirement};
    }
} // namespace

forge_rt_status forge::runtime::registerImage(forge_rt_instance *instance,
                                              const ImagePublication &image) noexcept {
    return withInstance(instance, [&](auto &process) {
        if (process.managedExecution) {
            return FORGE_RT_INVALID_STATE;
        }

        return process.addressSpace.publish(image);
    });
}

extern "C" forge_rt_status forge_rt_register_image(forge_rt_instance *instance,
                                                   const forge_rt_image *image) noexcept {
    if (!image) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return registerImage(instance, hostImage(*image));
}

extern "C" forge_rt_status forge_rt_detach_image(forge_rt_instance *instance,
                                                 const forge_rt_image *image) noexcept {
    if (!image) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return withInstance(instance, [&](auto &process) {
        if (process.managedExecution) {
            return FORGE_RT_INVALID_STATE;
        }

        auto &addressSpace = process.addressSpace;
        const auto *found = addressSpace.find(*image);

        // Detach releases only what a host registered through this descriptor.
        if (!found || found->release != ReleaseRule::Detach) {
            return FORGE_RT_MAPPING_CONFLICT;
        }

        const bool executing = std::ranges::any_of(
            process.threads, [&](const auto &entry) { return entry.second.image == image; });

        if (executing) {
            return FORGE_RT_BUSY;
        }

        return addressSpace.release(*image, ReleaseRule::Detach) ? FORGE_RT_OK
                                                                 : FORGE_RT_INTERNAL_ERROR;
    });
}

forge_rt_status forge::runtime::enterInvocation(forge_rt_instance *instance,
                                                forge_rt_thread_token thread,
                                                const forge_rt_image *image,
                                                const forge_rt_stack *stack,
                                                forge_rt_invocation_token *outInvocation,
                                                Admission admission) noexcept {
    if (!image || !outInvocation || (stack && !validStack(*stack))) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return withInstance(instance, [&](auto &process) {
        if ((process.managedExecution != nullptr) != (admission == Admission::Process)) {
            return FORGE_RT_INVALID_STATE;
        }

        const auto entry = process.threads.find(thread);

        if (entry == process.threads.end()) {
            return FORGE_RT_INVALID_THREAD;
        }

        auto &active = entry->second;

        if (active.invocation) {
            return FORGE_RT_BUSY;
        }

        const auto invocation = issueToken();

        if (!invocation) {
            return FORGE_RT_RESOURCE_EXHAUSTED;
        }

        const auto entered = enteredImage(*image, admission);
        const auto owner =
            admission == Admission::Host ? AllocationOwner::Host : AllocationOwner::Occurrence;

        // The image and the stack are prepared together. A failure publishes neither.
        const auto status = stack ? process.addressSpace.publish(entered, {*stack, active, owner})
                                  : process.addressSpace.publish(entered);

        if (status != FORGE_RT_OK) {
            return status;
        }

        if (stack) {
            active.stack = *stack;
        }

        active.invocation = invocation;
        active.parent = executingInvocation;
        active.image = image;
        executingInvocation = invocation;
        *outInvocation = invocation;
        return FORGE_RT_OK;
    });
}

forge_rt_status forge::runtime::leaveInvocation(forge_rt_instance *instance,
                                                forge_rt_thread_token thread,
                                                forge_rt_invocation_token invocation,
                                                Admission admission) noexcept {
    return withInstance(instance, [&](auto &process) {
        if ((process.managedExecution != nullptr) != (admission == Admission::Process)) {
            return FORGE_RT_INVALID_STATE;
        }

        const auto entry = process.threads.find(thread);

        if (entry == process.threads.end()) {
            return FORGE_RT_INVALID_THREAD;
        }

        auto &active = entry->second;

        if (!invocation || active.invocation != invocation || executingInvocation != invocation) {
            return FORGE_RT_INVALID_INVOCATION;
        }

        // The thread record holds a stack only between an entry that supplied one and its leave.
        if (active.stack.bytes && !process.addressSpace.releaseStack(active)) {
            return FORGE_RT_INTERNAL_ERROR;
        }

        active.stack = {};
        executingInvocation = active.parent;
        active.parent = 0;
        active.invocation = 0;
        active.image = nullptr;
        return FORGE_RT_OK;
    });
}

extern "C" forge_rt_status forge_rt_enter(forge_rt_instance *instance, forge_rt_thread_token thread,
                                          const forge_rt_image *image, const forge_rt_stack *stack,
                                          forge_rt_invocation_token *outInvocation) noexcept {
    return enterInvocation(instance, thread, image, stack, outInvocation, Admission::Host);
}

extern "C" forge_rt_status forge_rt_leave(forge_rt_instance *instance, forge_rt_thread_token thread,
                                          forge_rt_invocation_token invocation) noexcept {
    return leaveInvocation(instance, thread, invocation, Admission::Host);
}

extern "C" forge_rt_status
forge_rt_current_invocation(forge_rt_instance *instance, forge_rt_thread_token thread,
                            forge_rt_invocation_token *outInvocation) noexcept {
    if (!outInvocation) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return withInstance(instance, [&](const auto &process) {
        const auto entry = process.threads.find(thread);

        if (entry == process.threads.end()) {
            return FORGE_RT_INVALID_THREAD;
        }

        const auto invocation = entry->second.invocation;

        if (!invocation || executingInvocation != invocation) {
            return FORGE_RT_INVALID_INVOCATION;
        }

        *outInvocation = invocation;
        return FORGE_RT_OK;
    });
}
