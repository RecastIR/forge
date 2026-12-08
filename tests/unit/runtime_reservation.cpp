#include "../../runtime/src/core/instance.h"
#include "../support/address_space_test_access.h"
#include "../support/allocation_injection.h"
#include "../support/native_injection.h"
#include <forge/runtime.h>

#include <array>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <mutex>
#include <new>
#include <optional>
#include <vector>

#ifdef __APPLE__
#include <mach/mach.h>
#endif

// Structural qualification of sparse private reservations: their records, native backing,
// admission, rollback, release and retirement. Nothing here depends on wall-clock time or on
// host residency, which is printed for information only.
namespace {
    using namespace forge::runtime;
    using namespace forge::test;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_reservation.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require(static_cast<bool>(__VA_ARGS__), #__VA_ARGS__, __LINE__)

    constexpr uint64_t page = guestPageSize;
    constexpr uint64_t granule = guestAllocationGranularity;
    constexpr uint64_t mebibyte = uint64_t{1} << 20U;
    constexpr uint64_t gibibyte = uint64_t{1} << 30U;
    constexpr uint32_t everyAccess[]{FORGE_RT_READ, FORGE_RT_WRITE, FORGE_RT_EXECUTE};

    uint64_t hostPage() { return realHostPageSize(); }

    uint64_t roundToHostPage(uint64_t size, uint64_t host) {
        return (size + host - 1) & ~(host - 1);
    }

    std::optional<uint64_t> reserve(AddressSpace &space, uint64_t size,
                                    std::optional<uint64_t> base = std::nullopt) {
        uint64_t placed = 0;
        const auto status = space.reserve({base, size}, placed);
        return status == FORGE_RT_OK ? std::optional(placed) : std::nullopt;
    }

    // Every record count, identity and account that a refused operation must leave unchanged.
    struct Snapshot {
        size_t allocations, backings, views, runs;
        uint64_t committed, mapped, live;

        friend bool operator==(const Snapshot &, const Snapshot &) = default;
    };

    Snapshot snapshot(const AddressSpace &space) {
        return {space.allocations().size(), space.backings().size(), space.views().size(),
                space.pageRuns().size(),    space.committed(),       space.mappedExtent(),
                liveNativeMappings()};
    }

    // The four records of one published reservation, checked against its declared shape.
    const Backing &requireShape(const AddressSpace &space, uint64_t base, uint64_t size,
                                uint64_t host) {
        const auto *allocation = space.allocationAt(base);
        REQUIRE(allocation && allocation->base == base && allocation->size == size);
        REQUIRE(allocation->kind == AllocationKind::PrivateReservation);
        REQUIRE(allocation->owner == AllocationOwner::AddressSpace);
        REQUIRE(allocation->release == ReleaseRule::Release);
        REQUIRE(!allocation->image && !allocation->stackOwner && !allocation->facts);

        const auto views = space.views(*allocation);
        REQUIRE(views.size() == 1);
        const auto &view = views.front();
        REQUIRE(view.start == base && view.size == size && view.offset == 0);
        REQUIRE(view.permissions == unrestrictedPermissions);

        const auto *backing = space.backing(view.backing);
        REQUIRE(backing && backing->allocation == allocation->id);
        REQUIRE(backing->kind == BackingKind::AnonymousPrivate);
        REQUIRE(backing->owner == StorageOwner::AddressSpace);
        REQUIRE(backing->size == size && backing->alignment == host && !backing->claim);
        REQUIRE(view.bytes == backing->bytes);
        REQUIRE(reinterpret_cast<uintptr_t>(backing->bytes) % host == 0);
        REQUIRE(establishesCongruence(*backing, view) == (host >= congruenceModulus));

        // One reserved run without permission covers the reservation exactly.
        const auto *first = space.pageRun(base);
        REQUIRE(first && first->first == base && first->last == base + (size - 1));
        REQUIRE(first->allocation == allocation->id);
        REQUIRE(first->state == (PageState{Commitment::Reserved, 0}));
        return *backing;
    }

    // Native backing grants nothing: every access kind is refused at the byte it names.
    void requireInaccessible(const AddressSpace &space, uint64_t base, uint64_t size) {
        const uint64_t points[]{base, base + size / 2, base + (size - 1)};

        for (const auto address : points) {
            for (const auto access : everyAccess) {
                REQUIRE(space.deniedAccess({address, address}, access) == address);
            }
        }

        REQUIRE(space.deniedAccess({base, base + (size - 1)}, FORGE_RT_READ) == base);
    }

    uint64_t residentBytes() {
#ifdef __APPLE__
        task_vm_info_data_t info{};
        mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
        const auto status =
            task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&info), &count);
        return status == KERN_SUCCESS ? info.resident_size : 0;
#else
        return 0;
#endif
    }

    void testGeometry() {
        const auto host = hostPage();
        REQUIRE(darwin::hostPageSize() == host);
        REQUIRE(host >= page && (host & (host - 1)) == 0);
        std::printf("host page %" PRIu64 " bytes, guest page %" PRIu64 ", granularity %" PRIu64
                    "\n",
                    host, page, granule);
    }

    // One reservation of each representative extent in a fresh address space.
    void testExtents() {
        const auto host = hostPage();
        const uint64_t extents[]{page, 2 * page, 5 * page, 64 * mebibyte, gibibyte, 8 * gibibyte};
        const auto baseline = liveNativeMappings();

        for (const auto size : extents) {
            AddressSpace space;
            resetNativeCount();
            const auto resident = residentBytes();
            const auto base = reserve(space, size);

            // Placement is the guest's own first fit, whatever the host returned.
            REQUIRE(base == guestUserFirst);
            REQUIRE(space.allocations().size() == 1 && space.backings().size() == 1);
            REQUIRE(space.views().size() == 1 && space.pageRuns().size() == 1);
            const auto &backing = requireShape(space, *base, size, host);
            REQUIRE(space.committed() == 0);
            REQUIRE(space.mappedExtent() == roundToHostPage(size, host));
            REQUIRE(space.realizedRanges().empty() && space.omittedRealizations().empty());
            requireInaccessible(space, *base, size);

            // Reserving is one anonymous mapping of the rounded extent and nothing else.
            REQUIRE(nativeAcquisitionCount() == 1 && nativeReleaseCount() == 0);
            const auto records = nativeMappings();
            REQUIRE(records.back().start == backing.bytes);
            REQUIRE(records.back().extent == roundToHostPage(size, host));
            REQUIRE(liveNativeMappings() == baseline + 1);

            // A later reservation takes the next granule and leaves this backing in place.
            const auto *bytes = backing.bytes;
            const auto next = reserve(space, page);
            const auto expected = (*base + size + granule - 1) & ~(granule - 1);
            REQUIRE(next == expected);
            REQUIRE(space.backing(BackingId{1})->bytes == bytes);
            REQUIRE(space.releaseReservation(*next) == FORGE_RT_OK);
            REQUIRE(space.backing(BackingId{1})->bytes == bytes);

            std::printf("reserved %" PRIu64 " bytes at guest 0x%" PRIx64 ", host %p, mapping %zu"
                        " bytes, resident change %+" PRId64 " bytes\n",
                        size, *base, static_cast<const void *>(bytes), records.back().extent,
                        static_cast<int64_t>(residentBytes()) - static_cast<int64_t>(resident));

            REQUIRE(space.releaseReservation(*base) == FORGE_RT_OK);
            REQUIRE(space.allocations().empty() && space.backings().empty());
            REQUIRE(space.views().empty() && space.pageRuns().empty());
            REQUIRE(space.mappedExtent() == 0 && nativeReleaseCount() == 2);
            REQUIRE(liveNativeMappings() == baseline);
        }
    }

    // Larger reservations are admitted where the host grants the address space. Either outcome
    // must leave an exact balance.
    void testLargestExtent() {
        constexpr uint64_t size = 64 * gibibyte;
        AddressSpace space;
        const auto before = snapshot(space);
        const auto base = reserve(space, size);

        if (!base) {
            REQUIRE(snapshot(space) == before);
            std::printf("a %" PRIu64 " GiB reservation was refused by the host\n", size / gibibyte);
            return;
        }

        requireShape(space, *base, size, hostPage());
        requireInaccessible(space, *base, size);
        REQUIRE(space.committed() == 0 && space.mappedExtent() == size);
        std::printf("a %" PRIu64 " GiB reservation was admitted\n", size / gibibyte);
        REQUIRE(space.releaseReservation(*base) == FORGE_RT_OK);
        REQUIRE(snapshot(space) == before);
    }

    // Guest placement and identities depend only on the guest operations, never on where the
    // host places the mappings. Two address spaces never share a mapping.
    void testIndependentPlacement() {
        AddressSpace first, second;
        const auto baseline = liveNativeMappings();

        for (auto *space : {&first, &second}) {
            REQUIRE(reserve(*space, 3 * page) == guestUserFirst);
            REQUIRE(reserve(*space, page, 0x50000000) == 0x50000000);
            REQUIRE(reserve(*space, page) == guestUserFirst + granule);
        }

        for (size_t i = 0; i < 3; ++i) {
            const auto &left = first.backings()[i];
            const auto &right = second.backings()[i];
            REQUIRE(left.id == right.id && left.allocation == right.allocation);
            REQUIRE(left.bytes != right.bytes);

            // Distinct mappings of runtime-owned storage are disjoint.
            const auto *leftEnd = left.bytes + left.size;
            const auto *rightEnd = right.bytes + right.size;
            REQUIRE(leftEnd <= right.bytes || rightEnd <= left.bytes);
        }

        // Releasing one occurrence's reservation leaves the other's mapping owned.
        const auto *kept = second.backing(BackingId{2})->bytes;
        REQUIRE(first.releaseReservation(0x50000000) == FORGE_RT_OK);
        REQUIRE(second.backing(BackingId{2})->bytes == kept);
        REQUIRE(liveNativeMappings() == baseline + 5);
        REQUIRE(first.retire() == FORGE_RT_OK && second.retire() == FORGE_RT_OK);
        REQUIRE(liveNativeMappings() == baseline);
    }

    // Every invalid or unplaceable request is refused before any preparation or acquisition.
    void testAdmission() {
        constexpr uint64_t top = guestUserLast + 1 - granule;
        AddressSpace space;
        REQUIRE(reserve(space, page, 0x50000000));
        const auto before = snapshot(space);
        resetNativeCount();

        const auto refused = [&](ReservationRequest request, forge_rt_status expected) {
            uint64_t placed = 0x1234;
            REQUIRE(space.reserve(request, placed) == expected);
            REQUIRE(placed == 0x1234 && snapshot(space) == before);
        };

        refused({std::nullopt, 0}, FORGE_RT_INVALID_ARGUMENT);
        refused({std::nullopt, page + 1}, FORGE_RT_INVALID_ARGUMENT);
        refused({std::nullopt, page - 1}, FORGE_RT_INVALID_ARGUMENT);
        refused({0x50001000, page}, FORGE_RT_INVALID_ARGUMENT);
        refused({0x60000000 + page, page}, FORGE_RT_INVALID_ARGUMENT);
        refused({0, page}, FORGE_RT_INVALID_ARGUMENT);
        refused({top + granule, page}, FORGE_RT_INVALID_ARGUMENT);
        refused({top, granule + page}, FORGE_RT_INVALID_ARGUMENT);
        refused({guestUserFirst, ~guestPageMask}, FORGE_RT_INVALID_ARGUMENT);
        refused({std::numeric_limits<uint64_t>::max() & ~(granule - 1), page},
                FORGE_RT_INVALID_ARGUMENT);
        refused({0x50000000, page}, FORGE_RT_MAPPING_CONFLICT);
        refused({0x4fff0000, 2 * granule}, FORGE_RT_MAPPING_CONFLICT);
        refused({std::nullopt, guestUserLast + 1}, FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(nativeAcquisitionCount() == 0);

        // The envelope's last granule is admitted, ending exactly at its last byte.
        REQUIRE(reserve(space, granule, top) == top);
        REQUIRE(space.allocationAt(guestUserLast)->base == top);
        REQUIRE(space.releaseReservation(top) == FORGE_RT_OK);

        // A reservation conflicts with any other allocation, not only reservations.
        std::array<uint8_t, 16> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region row{0x70000000, bytes.size(), bytes.data(),
                                        FORGE_RT_READ | FORGE_RT_WRITE, &claim};
        const forge_rt_image image{0x70000000, granule, &row, 1};
        REQUIRE(space.publish({image, AllocationKind::ExternalStorage, AllocationOwner::Host,
                               ReleaseRule::Detach}) == FORGE_RT_OK);
        uint64_t placed = 0;
        REQUIRE(space.reserve({0x70000000, page}, placed) == FORGE_RT_MAPPING_CONFLICT);

        // An external allocation is not a reservation, and an interior address is not a base.
        REQUIRE(space.releaseReservation(0x70000000) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(space.releaseReservation(0x50000000 + page) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(space.releaseReservation(0x60000000) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(space.allocationAt(0x50000000) && nativeReleaseCount() == 1);
        REQUIRE(space.release(image, ReleaseRule::Detach));
        REQUIRE(space.retire() == FORGE_RT_OK);
    }

    // An unusable host page size is a host configuration failure that changes nothing. A
    // smaller host page changes only the native rounding.
    void testHostGeometry() {
        AddressSpace space;
        const auto before = snapshot(space);
        resetNativeCount();

        for (const long reported : {0L, -1L, 3000L}) {
            overrideHostPageSize(reported);
            uint64_t placed = 0;
            REQUIRE(space.reserve({std::nullopt, page}, placed) == FORGE_RT_HOST_CONFIGURATION);
            REQUIRE(snapshot(space) == before && nativeAcquisitionCount() == 0);
        }

        overrideHostPageSize(static_cast<long>(page));
        const auto first = reserve(space, page);
        const auto second = reserve(space, 5 * page);
        REQUIRE(first && second);
        requireShape(space, *first, page, page);
        requireShape(space, *second, 5 * page, page);
        REQUIRE(space.mappedExtent() == 6 * page);
        overrideHostPageSize(std::nullopt);

        // The identities continue from the refusals, which consumed none.
        REQUIRE(space.allocations()[0].id.value == 1 && space.allocations()[1].id.value == 2);
        REQUIRE(space.retire() == FORGE_RT_OK);
    }

    // A failure in preparation or acquisition publishes nothing, consumes no identity and leaves
    // no mapping. The retry then succeeds with the identities the failure did not use.
    void testRollback() {
        AddressSpace space;
        REQUIRE(reserve(space, page));
        const auto before = snapshot(space);
        uint64_t placed = 0;

        // Count the bookkeeping allocations of a reservation in an equivalent space.
        uint64_t points = 0;
        {
            AddressSpace reference;
            REQUIRE(reserve(reference, page));
            resetAllocationCount();
            REQUIRE(reserve(reference, 2 * page));
            points = allocationCount();
            REQUIRE(reference.retire() == FORGE_RT_OK);
        }

        REQUIRE(points > 0);

        for (uint64_t ordinal = 1; ordinal <= points + 1; ++ordinal) {
            AddressSpace fresh;
            REQUIRE(reserve(fresh, page));
            const auto state = snapshot(fresh);
            resetNativeCount();
            failAllocation(ordinal);
            bool thrown = false;

            try {
                thrown = fresh.reserve({std::nullopt, 2 * page}, placed) != FORGE_RT_OK;
            } catch (const std::bad_alloc &) {
                thrown = true;
            }

            const bool consumed = !injectionPending();
            failAllocation(0);
            REQUIRE(consumed == (ordinal <= points) && thrown == consumed);

            if (consumed) {
                REQUIRE(snapshot(fresh) == state && nativeAcquisitionCount() == 0);
            }

            REQUIRE(fresh.retire() == FORGE_RT_OK);
        }

        for (const int error : {ENOMEM, EAGAIN, EINVAL}) {
            failNativeAcquisition(1, error);
            const auto status = space.reserve({std::nullopt, 2 * page}, placed);
            REQUIRE(!nativeInjectionPending());
            REQUIRE(status ==
                    (error == EINVAL ? FORGE_RT_INTERNAL_ERROR : FORGE_RT_RESOURCE_EXHAUSTED));
            REQUIRE(snapshot(space) == before);
        }

        // Identity exhaustion is refused before acquisition.
        AddressSpaceTestAccess::leaveIdentities(space, 0);
        resetNativeCount();
        REQUIRE(space.reserve({std::nullopt, page}, placed) == FORGE_RT_RESOURCE_EXHAUSTED);
        AddressSpaceTestAccess::leaveBackingIdentities(space, 0);
        AddressSpaceTestAccess::leaveIdentities(space, 1);
        REQUIRE(space.reserve({std::nullopt, page}, placed) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(snapshot(space) == before && nativeAcquisitionCount() == 0);
        REQUIRE(space.retire() == FORGE_RT_OK);

        // The retry receives the identities the failures left unused.
        AddressSpace retried;
        REQUIRE(reserve(retried, page));
        failNativeAcquisition(1);
        REQUIRE(retried.reserve({std::nullopt, page}, placed) == FORGE_RT_RESOURCE_EXHAUSTED);
        const auto retry = reserve(retried, page);
        REQUIRE(retry && retried.allocationAt(*retry)->id.value == 2);
        REQUIRE(retried.backings().back().id.value == 2);
        REQUIRE(retried.retire() == FORGE_RT_OK);
    }

    // Reservations charge nothing, so a spent commitment budget still admits them.
    void testCommitment() {
        AddressSpace space;
        AddressSpaceTestAccess::limitCommitment(space, 0);
        REQUIRE(!space.admitsCommitment(1));
        const auto base = reserve(space, gibibyte);
        REQUIRE(base && space.committed() == 0);
        REQUIRE(space.releaseReservation(*base) == FORGE_RT_OK && space.committed() == 0);
    }

    // Release retires exactly the mapping of its reservation, and the guest range is reusable
    // with new identities.
    void testRelease() {
        AddressSpace space;
        const auto baseline = liveNativeMappings();
        REQUIRE(reserve(space, page, 0x50000000));
        REQUIRE(reserve(space, page, 0x50010000));
        resetNativeCount();
        REQUIRE(space.releaseReservation(0x50000000) == FORGE_RT_OK);
        REQUIRE(nativeReleaseCount() == 1 && liveNativeMappings() == baseline + 1);
        REQUIRE(space.allocationAt(0x50010000) && !space.allocationAt(0x50000000));
        REQUIRE(space.releaseReservation(0x50000000) == FORGE_RT_INVALID_ARGUMENT);
        REQUIRE(nativeReleaseCount() == 1);

        REQUIRE(reserve(space, 2 * page, 0x50000000) == 0x50000000);
        const auto *reused = space.allocationAt(0x50000000);
        REQUIRE(reused->id.value == 3 && space.backings().back().id.value == 3);
        requireShape(space, 0x50000000, 2 * page, hostPage());

        // Explicit release followed by retirement returns each mapping once.
        REQUIRE(space.releaseReservation(0x50010000) == FORGE_RT_OK);
        resetNativeCount();
        REQUIRE(space.retire() == FORGE_RT_OK && nativeReleaseCount() == 1);
        REQUIRE(space.retire() == FORGE_RT_OK && nativeReleaseCount() == 1);
        REQUIRE(liveNativeMappings() == baseline);
    }

    // A refused unmap is reported, never as success, and the range is never lent again.
    void testReleaseFailure() {
        AddressSpace space;
        const auto baseline = liveNativeMappings();
        REQUIRE(reserve(space, page, 0x50000000));
        REQUIRE(reserve(space, page, 0x50010000));
        REQUIRE(reserve(space, page, 0x50020000));
        const auto *abandoned = space.backing(BackingId{1})->bytes;

        failNativeRelease(1);
        REQUIRE(space.releaseReservation(0x50000000) == FORGE_RT_INTERNAL_ERROR);
        REQUIRE(!nativeReleaseFailurePending());
        REQUIRE(!space.allocationAt(0x50000000) && !space.backing(BackingId{1}));
        REQUIRE(space.mappedExtent() == 2 * hostPage());
        REQUIRE(abandonedNativeMappings() == 1 && liveNativeMappings() == baseline + 2);

        // The released range is reusable, with new identities and other host bytes.
        REQUIRE(reserve(space, page, 0x50000000));
        REQUIRE(space.backings().back().id.value == 4);
        REQUIRE(space.backings().back().bytes != abandoned);

        // Retirement returns every other mapping after a refusal.
        resetNativeCount();
        failNativeRelease(2);
        REQUIRE(space.retire() == FORGE_RT_INTERNAL_ERROR);
        REQUIRE(nativeReleaseCount() == 3 && space.mappedExtent() == 0);
        REQUIRE(abandonedNativeMappings() == 2 && liveNativeMappings() == baseline);
        REQUIRE(space.retire() == FORGE_RT_OK);
        releaseAbandonedMappings();
        REQUIRE(abandonedNativeMappings() == 0);
    }

    // Destroying a function-level instance retires its reservations and reports a refusal,
    // after which the instance holds nothing and a repeated destroy releases it.
    void testInstanceRetirement() {
        const auto baseline = liveNativeMappings();

        for (const bool refuse : {false, true}) {
            forge_rt_instance *instance = nullptr;
            REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);

            {
                const std::lock_guard lock(instance->mutex);
                REQUIRE(reserve(instance->addressSpace, page));
                REQUIRE(reserve(instance->addressSpace, 8 * page));
            }

            resetNativeCount();
            failNativeRelease(refuse ? 1 : 0);
            const auto status = forge_rt_destroy(instance);
            REQUIRE(nativeReleaseCount() == 2 && liveNativeMappings() == baseline);

            if (refuse) {
                REQUIRE(status == FORGE_RT_INTERNAL_ERROR);
                REQUIRE(instance->addressSpace.allocations().empty());
                REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
                releaseAbandonedMappings();
            } else {
                REQUIRE(status == FORGE_RT_OK);
            }

            REQUIRE(nativeReleaseCount() == 2);
        }
    }

    // A failed preparation leaves nothing for retirement to return.
    void testFailedPreparationRetirement() {
        const auto baseline = liveNativeMappings();
        AddressSpace space;
        uint64_t placed = 0;
        failAllocation(1);
        bool thrown = false;

        try {
            static_cast<void>(space.reserve({std::nullopt, page}, placed));
        } catch (const std::bad_alloc &) {
            thrown = true;
        }

        REQUIRE(thrown && !injectionPending());
        resetNativeCount();
        REQUIRE(space.retire() == FORGE_RT_OK && nativeReleaseCount() == 0);
        REQUIRE(liveNativeMappings() == baseline);
    }

    // The checked access path refuses every reserved byte with the existing permission fault,
    // writes nothing and realizes nothing.
    void testCheckedAccess() {
        forge_rt_instance *instance = nullptr;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        forge_rt_thread_token thread = 0;
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);

        std::array<uint8_t, 16> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region row{0x1000, bytes.size(), bytes.data(),
                                        FORGE_RT_READ | FORGE_RT_WRITE, &claim};
        const forge_rt_image image{0x1000, 0x1000, &row, 1};
        forge_rt_invocation_token invocation = 0;
        REQUIRE(forge_rt_enter(instance, thread, &image, nullptr, &invocation) == FORGE_RT_OK);

        uint64_t base = 0;
        constexpr uint64_t size = 4 * page;

        {
            const std::lock_guard lock(instance->mutex);
            REQUIRE(instance->addressSpace.reserve({std::nullopt, size}, base) == FORGE_RT_OK);
        }

        const uint64_t starts[]{base, base + page + 3, base + size - 2};

        for (const auto address : starts) {
            std::array<uint8_t, 2> buffer{0xa5, 0x5a};
            forge_rt_memory_fault fault{};
            REQUIRE(forge_rt_read_guest(instance, thread, invocation, address, buffer.size(),
                                        buffer.data(), buffer.size(),
                                        &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == address && fault.access == FORGE_RT_READ);
            REQUIRE(fault.reason == FORGE_RT_FAULT_PERMISSION);
            REQUIRE(buffer[0] == 0xa5 && buffer[1] == 0x5a);

            REQUIRE(forge_rt_write_guest(instance, thread, invocation, address, buffer.size(),
                                         buffer.data(), buffer.size(),
                                         &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == address && fault.access == FORGE_RT_WRITE);
            REQUIRE(fault.reason == FORGE_RT_FAULT_PERMISSION);

            REQUIRE(forge_rt_validate_guest(instance, thread, invocation, address, 1,
                                            FORGE_RT_READ | FORGE_RT_WRITE,
                                            &fault) == FORGE_RT_GUEST_FAULT);
            REQUIRE(fault.address == address && fault.reason == FORGE_RT_FAULT_PERMISSION);
        }

        {
            const std::lock_guard lock(instance->mutex);
            const auto &space = instance->addressSpace;
            REQUIRE(space.realizedRanges().empty() && space.committed() == bytes.size());
            REQUIRE(space.pageRun(base)->state == (PageState{Commitment::Reserved, 0}));
        }

        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
    }
} // namespace

int main() {
    const auto baseline = liveNativeMappings();
    testGeometry();
    testExtents();
    testLargestExtent();
    testIndependentPlacement();
    testAdmission();
    testHostGeometry();
    testRollback();
    testCommitment();
    testRelease();
    testReleaseFailure();
    testInstanceRetirement();
    testFailedPreparationRetirement();
    testCheckedAccess();
    REQUIRE(liveNativeMappings() == baseline && abandonedNativeMappings() == 0);
    std::printf("runtime_reservation: %zu native mappings acquired and returned\n",
                nativeMappings().size());
    return 0;
}
