#include "../../core/instance.h"
#include "virtual_memory.h"

#include "forge/guest_range.h"

#include <array>
#include <bit>
#include <cassert>
#include <cstring>

namespace {
    using namespace forge::runtime;
    using namespace forge::runtime::win32;

    // MEMORY_BASIC_INFORMATION on Windows x64 has a two-byte PartitionId at 20,
    // two alignment bytes at 22, and four bytes of tail padding at 44.
    using QueryBytes = std::array<uint8_t, 48>;
    static_assert(sizeof(QueryBytes) == 48);

    template <size_t offset, typename T> void store(QueryBytes &bytes, T value) {
        static_assert(std::endian::native == std::endian::little);
        static_assert(offset + sizeof(T) <= sizeof(bytes));
        std::memcpy(bytes.data() + offset, &value, sizeof(value));
    }

    QueryBytes imageInformation(const ImageRegion &region) {
        QueryBytes bytes{};
        store<0>(bytes, region.base);
        store<8>(bytes, region.allocation);
        store<16>(bytes, uint32_t{0x80}); // SEC_IMAGE allocation protection.
        store<24>(bytes, region.size);
        store<32>(bytes,
                  region.state == ImageState::Committed ? uint32_t{0x1000} : uint32_t{0x2000});
        store<36>(bytes, windowsProtection(region.access));
        store<40>(bytes, uint32_t{0x1000000}); // MEM_IMAGE.
        return bytes;
    }

    // Stage the admitted part of a probe that the classifying traversal decided, which
    // allocates: every probe point before the faulting one, which is the fault address.
    void stagePrefix(const forge_rt_instance &owner, uint64_t output, uint64_t fault,
                     StagedRealization &probe) {
        if (fault > output) {
            const PendingRealization prefix{{output, fault - 1}, PendingRealization::Mode::Probe};
            prefix.stage(owner.addressSpace, probe);
        }
    }

    forge_rt_status queryMemory(forge_rt_instance &owner, Thread &thread, uint64_t address,
                                forge::GuestAddress destination, uint64_t length, uint64_t &result,
                                forge_rt_memory_fault &fault) {
        const auto output = destination.value;
        StagedRealization probe;
        const auto fail = [&](uint32_t error) {
            // A later invalid page or query VA can follow successful write probes. Publishing
            // their realization precedes either observable scalar result.
            realize(owner, probe);
            thread.lastError = error;
            result = 0;
            return FORGE_RT_OK;
        };

        if (length < sizeof(QueryBytes)) {
            return fail(badLength);
        }
        if (output < lowestUser || output % 8 || output > highestUser ||
            length - 1 > highestUser - output) {
            return fail(inaccessible);
        }

        // The traversal only classifies the probe and allocates nothing, so an outcome that
        // discards the probed prefix keeps its precedence over a resource failure. Staging the
        // prefix, which a later Windows failure still publishes, follows.
        forge_rt_memory_fault detail{};
        GuestWrite write{output, sizeof(QueryBytes), nullptr};
        const auto checked = probeGuestWritePages(owner, thread, write, length, detail);

        if (checked != FORGE_RT_OK) {
            if (checked != FORGE_RT_GUEST_FAULT || detail.reason == FORGE_RT_FAULT_STACK) {
                fault = detail;
                return checked;
            }
            if (unavailableQueryOutput(owner.addressSpace, thread, detail.address)) {
                return FORGE_RT_UNSUPPORTED_MEMORY_QUERY;
            }
            stagePrefix(owner, output, detail.address, probe);
            return fail(inaccessible);
        }

        const PendingRealization probed{{output, output + (length - 1)},
                                        PendingRealization::Mode::Probe};

        if (address > highestUser) {
            probed.stage(owner.addressSpace, probe);
            return fail(invalidParameter);
        }

        // Admission of the result bytes allocates nothing either. The page-start probe samples
        // none of their interior bytes, so they can still fault here. An output that a Windows
        // query could make writable is unsupported whatever the target, which decides it
        // before staging. Any other fault is reported after the target description, as before.
        const auto ready =
            checkGuestAccess(owner, thread, output, sizeof(QueryBytes), FORGE_RT_WRITE, detail);

        if (ready == FORGE_RT_GUEST_FAULT && detail.reason != FORGE_RT_FAULT_STACK &&
            unavailableQueryOutput(owner.addressSpace, thread, detail.address)) {
            return FORGE_RT_UNSUPPORTED_MEMORY_QUERY;
        }

        // A target outside every describable Windows user image is unsupported whatever the
        // probe realizes. An embedder can reserve guest VAs that cannot hold such an image.
        // The description of a target inside one counts the pending probe as published. Both
        // results, and the fault of the result bytes, discard the probe, so all are decided
        // before staging.
        const auto *image = queryImage(owner.addressSpace, address);

        if (!image || image->base < lowestUser || image->base + (image->size - 1) > highestUser) {
            return FORGE_RT_UNSUPPORTED_MEMORY_QUERY;
        }

        const auto region = queryImageRegion(owner.addressSpace, address, &probed);

        if (!region) {
            return FORGE_RT_UNSUPPORTED_MEMORY_QUERY;
        }

        if (ready != FORGE_RT_OK) {
            fault = detail;
            return ready;
        }

        // Only the description's success publishes, so staging allocates here.
        probed.stage(owner.addressSpace, probe);
        const auto bytes = imageInformation(*region);
        write.source = bytes.data();
        [[maybe_unused]] const auto staged = checkGuestWrite(owner, thread, write, detail);
        assert(staged == FORGE_RT_OK);

        // The result's own realization joins every probed page. publishGuestWrite publishes
        // both before transferring bytes or marking the stack.
        write.realization.append(probe);
        reserveGuestWrites(owner, std::span(&write, 1));
        publishGuestWrite(owner, write);
        result = bytes.size();
        return FORGE_RT_OK;
    }
} // namespace

extern "C" forge_rt_status forge_rt_virtual_query(forge_rt_instance *instance,
                                                  forge_rt_thread_token thread, uint64_t address,
                                                  uint64_t output, uint64_t length,
                                                  uint64_t *result,
                                                  forge_rt_memory_fault *fault) noexcept {
    if (!result || !fault) {
        return FORGE_RT_INVALID_ARGUMENT;
    }

    return forge::runtime::withInstance(instance, [&](auto &owner) {
        const auto admitted = forge::runtime::checkPendingExecution(owner, thread);
        if (admitted != FORGE_RT_OK) {
            return admitted;
        }

        return queryMemory(owner, owner.threads.at(thread), address, {output}, length, *result,
                           *fault);
    });
}
