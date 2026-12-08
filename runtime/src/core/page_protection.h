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

    // Whether this page of a managed image is private: a writable view places realized backing
    // bytes on it, or it is a realized omitted page. Realization is logical state, not a claim
    // that its contents differ from the image. Read-only and execute-only views never make a
    // page private. Staged realization counts as published.
    bool isPrivatePage(const AddressSpace &space, const Allocation &image, uint64_t page,
                       const StagedRealization *staged) noexcept;

    // The caller holds the mapping lock through validation, output transfer and assignment. The
    // staged output realization counts as already published for the previous protection.
    ProtectionResult queryProtection(const AddressSpace &space, uint64_t address,
                                     PageInterval pages, const StagedRealization &output,
                                     ProtectionUpdate &update);
    // A rejected DWORD may name valid Windows storage omitted or sealed by the image plan.
    bool unavailableProtectionOutput(const AddressSpace &space, uint64_t address);

    // A staged probe counts as already published.
    std::optional<ImageRegion> queryImageRegion(const AddressSpace &space, uint64_t address,
                                                const StagedRealization *probe = nullptr);

    // The image that queryImageRegion would describe at this address, if any. It depends only
    // on published allocations, so no realization, staged or published, changes it.
    const Allocation *queryImage(const AddressSpace &space, uint64_t address);

    bool unavailableQueryOutput(const AddressSpace &space, const Thread &active, uint64_t address);

    // A page-start probe beyond the result bytes may realize an omitted writable
    // image page. The returned end is bounded by source state and the next published row.
    // Without a stage it only measures that extent.
    std::optional<uint64_t> probeOmittedImagePages(const AddressSpace &space, uint64_t address,
                                                   uint64_t last, StagedRealization *probe);

    struct GuestWrite {
        uint64_t address;
        size_t size;
        const void *source; // A null source realizes the write probe without storing bytes.
        StagedRealization realization{};
    };

    // Probe the first byte and each subsequent page start. Coalesce admissible
    // runs using existing mapping and access extents. Return only staged effects,
    // including the successful prefix on a later inaccessible page. Without a stage the same
    // traversal only classifies the probe and allocates nothing. Staging allocates. With an
    // unchanged address space a staging pass reaches the same outcome as a validation pass.
    forge_rt_status probeGuestWritePages(const forge_rt_instance &instance, const Thread &active,
                                         const GuestWrite &result, uint64_t length,
                                         StagedRealization *probe, forge_rt_memory_fault &fault);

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
