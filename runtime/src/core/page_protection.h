#pragma once

#include "address_space.h"

#include "forge/process.h"

#include <optional>
#include <span>
#include <vector>

namespace forge::runtime {
    struct Thread;

    // Immutable source facts of one managed image occurrence. The occurrence owns them for the
    // lifetime of its published allocation. They establish initial page state and the geometry
    // that Windows queries can describe. They never hold mutable state.
    struct ImagePageFacts {
        std::span<const forge_rt_section_protection> sections;
        uint32_t sizeOfHeaders = 0; // No explicit header extent in v6.
        std::span<const forge_rt_loader_pages> loaderPages{};

        // The initial logical state at this RVA and the last RVA of its uniform stretch, clipped
        // to the image size. Viewed bytes in an Unknown stretch are committed at publication.
        struct InitialState {
            uint64_t last;
            PageState state;
        };

        InitialState initialState(uint64_t rva, uint64_t imageSize) const noexcept;

        // Inclusive RVAs of the affected run containing or following rva in this section.
        std::optional<PageInterval> nextLoaderWrite(const forge_rt_section_protection &section,
                                                    uint64_t rva) const noexcept;
        bool permitsMapping(uint64_t imageBase, const forge_rt_region_template &row) const noexcept;
    };

    enum class PageAccess : uint8_t { ReadOnly, ReadWrite, ImageCopy, ExecuteRead, None };
    enum class ImageState : uint8_t { Committed, Reserved };

    // A metadata query neither resolves a byte pointer nor grants access to the page.
    struct ImageRegion {
        uint64_t base, allocation, allocationLast, size;
        PageAccess access;
        ImageState state;
    };

    enum class ProtectionResult : uint8_t { Supported, Unmapped, CrossReservation, Unsupported };

    // A validated protection change. It names its allocation by identity and borrows no record.
    struct ProtectionUpdate {
        AllocationId allocation{}; // Set once the range lies in one managed image.
        PageAccess previous = PageAccess::ReadOnly;
    };

    // The realization that an admitted write or probe will stage, read before it is staged.
    // Every byte of the write, or every probe point of the probe, passed admission under the
    // mapping lock that the caller still holds, so the address space is unchanged since. The
    // same replay of that admitted traversal stages it and answers these readers, which
    // allocate nothing. A result that would discard the realization is therefore decided
    // before staging can exhaust resources.
    struct PendingRealization {
        enum class Mode : uint8_t {
            Write, // Every byte realizes what its view places on its page.
            Probe, // The first byte and each later page start, as probeGuestWritePages admits.
        };

        PageInterval bytes;
        Mode mode = Mode::Write;

        // The first byte of this backing range that the realization covers, if any.
        std::optional<uint64_t> firstRealized(const AddressSpace &space, BackingId id,
                                              PageInterval range) const noexcept;
        // The first omitted page in this range of the allocation that it covers, if any.
        std::optional<uint64_t> firstOmitted(const AddressSpace &space, AllocationId id,
                                             PageInterval pages) const noexcept;
        // The last byte of any range of this backing that it covers and that overlaps range.
        std::optional<uint64_t> realizedReach(const AddressSpace &space, BackingId id,
                                              PageInterval range) const noexcept;
        // The last VA of any omitted range of the allocation that it covers and that overlaps
        // pages.
        std::optional<uint64_t> omittedReach(const AddressSpace &space, AllocationId id,
                                             PageInterval pages) const noexcept;
        // Stage the realization, which allocates. Already published ranges are not staged.
        void stage(const AddressSpace &space, StagedRealization &staged) const;
    };

    // Whether this page of a managed image is private: a writable view places realized backing
    // bytes on it, or it is a realized omitted page. Realization is logical state, not a claim
    // that its contents differ from the image. Read-only and execute-only views never make a
    // page private. Pending realization counts as published.
    bool isPrivatePage(const AddressSpace &space, const Allocation &image, uint64_t page,
                       const PendingRealization *pending) noexcept;

    // The caller holds the mapping lock through validation, output transfer and assignment. The
    // output's pending realization counts as already published for the previous protection.
    ProtectionResult queryProtection(const AddressSpace &space, uint64_t address,
                                     PageInterval pages, const PendingRealization *output,
                                     ProtectionUpdate &update);
    // A rejected DWORD may name valid Windows storage omitted or sealed by the image plan.
    bool unavailableProtectionOutput(const AddressSpace &space, uint64_t address);

    // A pending probe counts as already published.
    std::optional<ImageRegion> queryImageRegion(const AddressSpace &space, uint64_t address,
                                                const PendingRealization *probe = nullptr);

    // The image that queryImageRegion would describe at this address, if any. It depends only
    // on published allocations, so no realization, staged or published, changes it.
    const Allocation *queryImage(const AddressSpace &space, uint64_t address);

    bool unavailableQueryOutput(const AddressSpace &space, const Thread &active, uint64_t address);

    // A page-start probe beyond the result bytes may realize an omitted writable image page.
    // This admits the probe point and returns the end of the stretch that it decides, bounded
    // by source state and the next published row. Its realization is pending until staged.
    std::optional<uint64_t> probeOmittedImagePages(const AddressSpace &space, uint64_t address,
                                                   uint64_t last);

    struct GuestWrite {
        uint64_t address;
        size_t size;
        const void *source; // A null source realizes the write probe without storing bytes.
        StagedRealization realization{};
    };

    // Probe the first byte and each subsequent page start. Coalesce admissible runs using
    // existing mapping and access extents. This only classifies the probe and allocates nothing.
    // Its realization is pending: the whole range on success, or the prefix before the faulting
    // probe point, which is always the reported fault address.
    forge_rt_status probeGuestWritePages(const forge_rt_instance &instance, const Thread &active,
                                         const GuestWrite &result, uint64_t length,
                                         forge_rt_memory_fault &fault);

    // Validate the entire span under the caller's mapping lock without borrowing its bytes.
    // Validation allocates nothing.
    forge_rt_status checkGuestAccess(const forge_rt_instance &instance, const Thread &active,
                                     uint64_t address, size_t size, uint32_t access,
                                     forge_rt_memory_fault &fault);
    // Validate the whole write, then stage its realization, which allocates.
    forge_rt_status checkGuestWrite(const forge_rt_instance &instance, const Thread &active,
                                    GuestWrite &write, forge_rt_memory_fault &fault);
    // Reserve realization capacity for these checked writes. No other realization may be
    // published between this preparation and the writes' publication.
    void reserveGuestWrites(forge_rt_instance &instance, std::span<const GuestWrite> writes);
    // Validate every output, then stage and reserve, before a multi-output service makes any
    // observable changes. The first invalid output decides the result without allocation.
    forge_rt_status prepareGuestWrites(forge_rt_instance &instance, const Thread &active,
                                       std::span<GuestWrite> writes, forge_rt_memory_fault &fault);
    // Publish a prepared write: its realization, then its bytes. Nothing here can fail.
    void publishGuestWrite(forge_rt_instance &instance, const GuestWrite &write) noexcept;
    // Prepare and publish staged realization that stores no bytes.
    void realize(forge_rt_instance &instance, const StagedRealization &stage);
} // namespace forge::runtime
