#include "page_protection.h"

#include "instance.h"

#include <algorithm>

namespace forge::runtime {
    namespace {
        constexpr uint32_t readWrite = FORGE_RT_READ | FORGE_RT_WRITE;

        uint64_t firstSectionRva(std::span<const forge_rt_section_protection> sections,
                                 uint64_t imageSize) {
            return sections.empty() ? imageSize
                                    : std::min<uint64_t>(sections.front().rva, imageSize);
        }

        // The bytes before the first section. Headers need a first section at or beyond the
        // first page to have known state.
        ImagePageFacts::InitialState headerState(const ImagePageFacts &facts, uint64_t rva,
                                                 uint64_t first) {
            constexpr PageState unknown{};

            if (facts.sections.empty() || first < guestPageSize) {
                return {first - 1, unknown};
            }

            // v6 establishes only the first header page.
            if (!facts.sizeOfHeaders) {
                return rva < guestPageSize
                           ? ImagePageFacts::InitialState{guestPageMask,
                                                          {Commitment::Committed, FORGE_RT_READ}}
                           : ImagePageFacts::InitialState{first - 1, unknown};
            }

            // v7 measures the header extent. The remaining alignment padding is reserved.
            const auto headersLast =
                std::min((uint64_t{facts.sizeOfHeaders} - 1) | guestPageMask, first - 1);

            if (rva <= headersLast) {
                return {headersLast, {Commitment::Committed, FORGE_RT_READ}};
            }

            return {first - 1, {Commitment::Reserved, 0}};
        }
    } // namespace

    ImagePageFacts::InitialState ImagePageFacts::initialState(uint64_t rva,
                                                              uint64_t imageSize) const noexcept {
        const auto after =
            std::ranges::upper_bound(sections, rva, {}, &forge_rt_section_protection::rva);

        if (after == sections.begin()) {
            return headerState(*this, rva, firstSectionRva(sections, imageSize));
        }

        // Windows commits section tail padding at page granularity.
        const auto &section = *std::prev(after);
        const auto end = uint64_t{section.rva} + section.size;
        const auto next =
            after == sections.end() ? imageSize : std::min<uint64_t>(after->rva, imageSize);
        const auto tail = section.size ? ((end - 1) | guestPageMask) + 1 : end;
        const auto limit = std::min({tail, next, imageSize});

        if (rva < limit) {
            return {limit - 1,
                    {Commitment::Committed, section.attributes & unrestrictedPermissions}};
        }

        return {next - 1, PageState{}};
    }

    std::optional<PageInterval>
    ImagePageFacts::nextLoaderWrite(const forge_rt_section_protection &section,
                                    uint64_t rva) const noexcept {
        if (!(section.attributes & FORGE_RT_LOADER_MAY_WRITE)) {
            return {};
        }

        const auto end = uint64_t{section.rva} + section.size;
        if (loaderPages.empty() || (section.rva & guestPageMask)) {
            return PageInterval{section.rva & ~guestPageMask, (end - 1) | guestPageMask};
        }

        const auto run = std::ranges::lower_bound(loaderPages, rva & ~guestPageMask, {},
                                                  &forge_rt_loader_pages::lastRva);
        if (run == loaderPages.end() || run->firstRva >= end) {
            return {};
        }
        return PageInterval{run->firstRva, run->lastRva | guestPageMask};
    }

    bool ImagePageFacts::permitsMapping(uint64_t imageBase,
                                        const forge_rt_region_template &row) const noexcept {
        if (row.start < imageBase || !row.size) {
            return false;
        }
        const auto rva = row.start - imageBase;
        const auto after =
            std::ranges::upper_bound(sections, rva, {}, &forge_rt_section_protection::rva);
        if (after == sections.begin()) {
            // Headers precede the first section. They have a fixed read-only backing.
            if (sizeOfHeaders && (rva >= sizeOfHeaders || row.size > sizeOfHeaders - rva)) {
                return false;
            }
            return row.permissions == FORGE_RT_READ &&
                   (sections.empty() || row.size <= sections.front().rva - rva);
        }

        const auto &section = *std::prev(after);
        const auto offset = rva - section.rva;
        return offset < section.size && row.size <= section.size - offset &&
               (row.permissions & section.attributes) == row.permissions;
    }

    namespace {
        // A committed Windows image page can have bytes the compiler did not materialize.
        // Admit only ranges completely covered by private source data AND by writable views of
        // claimed backing.
        bool eligible(const AddressSpace &space, const Allocation &allocation, PageInterval pages) {
            const auto sections = allocation.facts->sections;
            const auto views = space.views(allocation);
            const auto first = pages.first - allocation.base;
            const auto last = pages.last - allocation.base;
            auto section =
                std::ranges::upper_bound(sections, first, {}, &forge_rt_section_protection::rva);
            if (section == sections.begin()) {
                return false;
            }

            uint64_t pos = first;
            for (--section; pos <= last; ++section) {
                if (section == sections.end() || section->rva > pos ||
                    (section->attributes & ~FORGE_RT_LOADER_MAY_WRITE) != readWrite) {
                    return false;
                }

                const auto end = uint64_t{section->rva} + section->size;
                if (end <= pos) {
                    return false;
                }
                pos = end;
            }

            auto view = std::ranges::upper_bound(views, pages.first, {}, &View::start);
            if (view == views.begin()) {
                return false;
            }

            pos = pages.first;
            for (--view; view != views.end(); ++view) {
                if (view->start > pos || pos - view->start >= view->size ||
                    view->permissions != readWrite || !space.backing(view->backing)->claim) {
                    return false;
                }

                const auto end = view->start + (view->size - 1);
                if (end >= pages.last) {
                    return true;
                }
                pos = end + 1;
            }

            return false;
        }
    } // namespace

    bool unavailableProtectionOutput(const AddressSpace &space, uint64_t address) {
        const auto *allocation = space.allocationAt(address);

        if (!allocation || !allocation->facts) {
            return false;
        }

        // The page's logical state must admit the store, as an effective read-only page does not.
        if (space.deniedAccess({address, address}, FORGE_RT_WRITE)) {
            return false;
        }

        const auto offset = address - allocation->base;
        const auto sections = allocation->facts->sections;
        const auto end =
            std::ranges::upper_bound(sections, offset, {}, &forge_rt_section_protection::rva);
        if (end == sections.begin()) {
            return false;
        }

        const auto &section = *std::prev(end);
        // Windows also backs section tail padding at page granularity.
        return (section.attributes & FORGE_RT_WRITE) &&
               offset / guestPageSize <= (uint64_t{section.rva} + section.size - 1) / guestPageSize;
    }

    ProtectionResult queryProtection(const AddressSpace &space, uint64_t address,
                                     PageInterval pages, const PendingRealization *output,
                                     ProtectionUpdate &update) {
        const auto allocations = space.allocations();
        const auto *allocation = space.allocationAt(address);

        if (!allocation) {
            // A sub-page heap or parameter block only describes the bytes Forge lends.
            // Padding on either side is on a page of unknown Windows allocation extent.
            const auto pageEnd = pages.first | guestPageMask;
            const auto next =
                std::ranges::upper_bound(allocations, pages.first, {}, &Allocation::base);
            auto it = next == allocations.begin() ? next : std::prev(next);
            for (; it != allocations.end() && it->base <= pageEnd; ++it) {
                if (!it->facts && it->base + (it->size - 1) >= pages.first) {
                    return ProtectionResult::Unsupported;
                }
            }

            return ProtectionResult::Unmapped;
        }

        // Synthetic parameter, heap, and active stack extents do not establish a
        // Windows allocation boundary, including when page rounding extends before them.
        if (!allocation->facts) {
            return ProtectionResult::Unsupported;
        }

        if (pages.first < allocation->base || pages.last - allocation->base >= allocation->size) {
            return ProtectionResult::CrossReservation;
        }

        update.allocation = allocation->id;

        if (!eligible(space, *allocation, pages)) {
            return ProtectionResult::Unsupported;
        }

        // An effective read-only first page reports read-only. Realization never widens it.
        if (space.deniedAccess({pages.first, pages.first}, FORGE_RT_WRITE)) {
            return ProtectionResult::Supported;
        }

        if (isPrivatePage(space, *allocation, pages.first, output)) {
            update.previous = PageAccess::ReadWrite;
            return ProtectionResult::Supported;
        }

        const auto &facts = *allocation->facts;
        const auto rva = pages.first - allocation->base;
        const auto source = std::prev(
            std::ranges::upper_bound(facts.sections, rva, {}, &forge_rt_section_protection::rva));
        const auto loader = facts.nextLoaderWrite(*source, rva);

        if (loader && loader->first <= rva) {
            return ProtectionResult::Unsupported;
        }

        update.previous = PageAccess::ImageCopy;
        return ProtectionResult::Supported;
    }

    void reserveGuestWrites(forge_rt_instance &instance, std::span<const GuestWrite> writes) {
        // Each staged entry adds at most one record, however earlier entries merge.
        size_t ranges = 0, pages = 0;

        for (const auto &write : writes) {
            ranges += write.realization.backing.size();
            pages += write.realization.omitted.size();
        }

        instance.addressSpace.prepareRealization(ranges, pages);
    }

    void realize(forge_rt_instance &instance, const StagedRealization &stage) {
        auto &space = instance.addressSpace;
        space.prepareRealization(stage.backing.size(), stage.omitted.size());
        space.publishRealization(stage);
    }
} // namespace forge::runtime
