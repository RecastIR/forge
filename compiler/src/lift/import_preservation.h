#pragma once

#include "forge/process.h"
#include "forge/service_signature.h"
#include "lift/service_location.h"

namespace forge::x86 {
    // The caller supplies the unique binding for this CALL and checks the live frame.
    // Displacement is relative to RSP immediately before the return address is pushed.
    inline const char *importPreservationFailure(const win64::ServiceBinding &binding,
                                                 int64_t displacement, bool managedStack) {
        constexpr int64_t slotBytes = sizeof(uint64_t);

        // A qword starting below RSP either touches the push or lies outside the frame.
        // Compare starts to avoid forming an unchecked signed end.
        if (displacement <= -2 * slotBytes || displacement > FORGE_RT_STACK_SIZE - slotBytes) {
            return "invalid saved stack interval";
        }

        if (displacement < 0) {
            return "saved import overlaps return-address push";
        }

        const auto start = static_cast<uint64_t>(displacement);

        if (start < ServiceLocation{4}.callerOffset()) {
            return "saved import overlaps home area";
        }

        // All stack arguments occupy full positional slots, even for narrow values.
        const auto count = binding.arguments.size();

        if (count > FORGE_RT_STACK_SIZE / sizeof(uint64_t) ||
            start < ServiceLocation{count}.callerOffset()) {
            return "saved import overlaps outgoing stack arguments";
        }

        if (binding.control != win64::Control::Returns || !binding.error().empty()) {
            return "invalid returning service binding";
        }

        for (const auto &argument : binding.arguments) {
            if (argument.writes()) {
                return "service may write through an output argument";
            }
        }

        // error() checks the declaration's prototype, control, callback and scope rules.
        // Only the current managed occurrence separates its four-byte errno cell from
        // the invocation stack, including on a successful CRT error return.
        switch (binding.returningEffects) {
        case win64::ReturningEffects::ReadOnlyInputs:
            return nullptr;
        case win64::ReturningEffects::ReadOnlyInputsExceptErrno:
            return managedStack ? nullptr : "unproved managed errno disjointness";
        case win64::ReturningEffects::Unknown:
            return "unknown returning service effects";
        }

        return "invalid returning service binding";
    }
} // namespace forge::x86
