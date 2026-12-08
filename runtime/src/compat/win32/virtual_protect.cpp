#include "../../core/instance.h"
#include "virtual_memory.h"

#include <bit>
#include <cassert>

namespace {
    using namespace forge::runtime::win32;
    constexpr uint32_t guard = 0x100, noCache = 0x200, writeCombine = 0x400;
    constexpr uint32_t enclaveUnvalidated = 0x20000000, targetsNoUpdate = 0x40000000,
                       enclaveThreadControl = 0x80000000;

    bool invalidProtection(uint32_t flags) {
        const auto base = flags & 0xffU;
        const auto modifiers = flags & (guard | noCache | writeCombine);
        return !std::has_single_bit(base) || (modifiers && base == noAccess) ||
               std::popcount(modifiers) > 1;
    }

    forge_rt_status probeOutput(forge_rt_instance &owner, const forge::runtime::Thread &active,
                                forge::runtime::GuestWrite &out, forge_rt_memory_fault &fault) {
        if (out.address < lowestUser || out.address > highestUser - (out.size - 1)) {
            fault = {out.address, FORGE_RT_WRITE, FORGE_RT_FAULT_UNMAPPED};
            return FORGE_RT_GUEST_FAULT;
        }

        // Admission allocates nothing. Staging the output's realization follows the argument
        // checks that can still discard it.
        const auto status =
            checkGuestAccess(owner, active, out.address, out.size, FORGE_RT_WRITE, fault);
        if (status == FORGE_RT_GUEST_FAULT && fault.reason != FORGE_RT_FAULT_STACK &&
            unavailableProtectionOutput(owner.addressSpace, fault.address)) {
            return FORGE_RT_UNSUPPORTED_PAGE_PROTECTION;
        }

        return status;
    }

    // Stage the realization of an output that probeOutput admitted. The address space has not
    // changed under the lock since, so the repeated admission succeeds.
    void stageAdmittedOutput(forge_rt_instance &owner, const forge::runtime::Thread &active,
                             forge::runtime::GuestWrite &out) {
        forge_rt_memory_fault fault{};
        [[maybe_unused]] const auto staged = checkGuestWrite(owner, active, out, fault);
        assert(staged == FORGE_RT_OK);
    }

    forge_rt_status changePages(forge_rt_instance &owner, forge::runtime::Thread &active,
                                uint64_t address, uint64_t size, uint32_t protection,
                                uint64_t output, int32_t &result, forge_rt_memory_fault &fault) {
        using namespace forge::runtime;
        const auto fail = [&](uint32_t error) {
            active.lastError = error;
            result = 0;
            return FORGE_RT_OK;
        };

        if (invalidProtection(protection)) {
            return fail(invalidParameter);
        }

        forge_rt_memory_fault outputFault{};
        GuestWrite out{output, sizeof(uint32_t), nullptr};
        const auto checked = probeOutput(owner, active, out, outputFault);
        if (checked == FORGE_RT_GUEST_FAULT) {
            if (outputFault.reason == FORGE_RT_FAULT_STACK) {
                fault = outputFault;
                return checked;
            }

            return fail(inaccessible);
        }

        if (checked != FORGE_RT_OK) {
            return checked;
        }

        // Windows probes a valid protection mask and the output before checking zero size.
        if (!size) {
            // The Windows write probe realizes a pristine output page even though the
            // zero-length call preserves the DWORD and subsequently fails.
            stageAdmittedOutput(owner, active, out);
            realize(owner, out.realization);
            return fail(invalidParameter);
        }

        if (address > highestUser || size - 1 > highestUser - address) {
            return fail(invalidParameter);
        }

        // The previous protection counts the output's pending realization as published. Every
        // result that discards it is decided before staging, which allocates.
        const PageInterval pages{address & ~guestPageMask, (address + (size - 1)) | guestPageMask};
        const PageInterval outBytes{output, output + sizeof(uint32_t) - 1};
        const PendingRealization pendingOutput{outBytes};
        ProtectionUpdate update;
        const auto status = address < lowestUser ? ProtectionResult::Unmapped
                                                 : queryProtection(owner.addressSpace, address,
                                                                   pages, &pendingOutput, update);
        // The enclave-unvalidated bit is ignored on an ordinary image data page
        // for this measured read-only request.
        const bool requestsReadOnly =
            protection == readOnly || protection == (enclaveUnvalidated | readOnly);
        uint32_t error = 0;
        if (status == ProtectionResult::Unmapped || status == ProtectionResult::CrossReservation) {
            error = invalidAddress;
        } else if (update.allocation != AllocationId{} &&
                   ((protection & (noCache | writeCombine)) ||
                    ((protection & targetsNoUpdate) && !(protection & 0xf0)) ||
                    protection == (enclaveThreadControl | readOnly))) {
            error = invalidParameter;
        } else if (status != ProtectionResult::Supported ||
                   (!requestsReadOnly && protection != readWrite)) {
            return FORGE_RT_UNSUPPORTED_PAGE_PROTECTION;
        }

        // Both remaining outcomes publish the output. Every fallible step precedes the first
        // observable effect.
        stageAdmittedOutput(owner, active, out);
        auto &space = owner.addressSpace;

        if (!error) {
            space.prepareAssignment();
        }

        reserveGuestWrites(owner, std::span(&out, 1));

        // After successful argument probing, NT publishes PAGE_NOACCESS for a range
        // rejection. This output side effect is observable even though BOOL is false.
        const auto old = error ? noAccess : windowsProtection(update.previous);
        const bool losesOutput = !error && requestsReadOnly && outBytes.first <= pages.last &&
                                 outBytes.last >= pages.first;
        out.source = losesOutput ? nullptr : &old;
        publishGuestWrite(owner, out);

        if (error) {
            return fail(error);
        }

        // NT can successfully protect its own output: the later DWORD store is then
        // inaccessible and leaves the guest bytes untouched. No partial store is visible.
        const auto permissions =
            protection == readWrite ? FORGE_RT_READ | FORGE_RT_WRITE : uint32_t{FORGE_RT_READ};
        space.assignPages(update.allocation, pages, {Commitment::Committed, permissions});
        result = 1;
        return FORGE_RT_OK;
    }
} // namespace

extern "C" forge_rt_status forge_rt_virtual_protect(forge_rt_instance *instance,
                                                    forge_rt_thread_token thread, uint64_t address,
                                                    uint64_t size, uint32_t protection,
                                                    uint64_t oldProtection, int32_t *result,
                                                    forge_rt_memory_fault *fault) noexcept {
    if (!result || !fault) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return forge::runtime::withInstance(instance, [&](auto &owner) {
        const auto admission = forge::runtime::checkPendingExecution(owner, thread);
        if (admission != FORGE_RT_OK) {
            return admission;
        }

        return changePages(owner, owner.threads.at(thread), address, size, protection,
                           oldProtection, *result, *fault);
    });
}
