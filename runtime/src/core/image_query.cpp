#include "instance.h"
#include "page_protection.h"

#include <algorithm>

// The sparse-query test counts privacy steps and replays of pending realization in a test-only
// copy of this file. The shipped archive contains neither the probes nor a branch.
#ifdef FORGE_RUNTIME_TEST_QUERY
void forgeQueryPrivacyStep() noexcept;
void forgeQueryReplayStep() noexcept;
#endif

namespace forge::runtime {
    namespace {
        // The views of an allocation that may hold bytes of guest VAs at or after this address.
        std::span<const View> viewsFrom(const AddressSpace &space, const Allocation &image,
                                        uint64_t address) {
            const auto views = space.views(image);
            auto first = std::ranges::upper_bound(views, address, {}, &View::start);

            if (first != views.begin() &&
                std::prev(first)->start + (std::prev(first)->size - 1) >= address) {
                --first;
            }

            return {first, views.end()};
        }

        // The backing-relative bytes that this view places on [first, last], which it overlaps.
        PageInterval placed(const View &view, uint64_t first, uint64_t last) {
            const auto start = std::max(first, view.start);
            const auto end = std::min(last, view.start + (view.size - 1));
            const auto offset = view.offset + (start - view.start);
            return {offset, offset + (end - start)};
        }

        // Each read of pending realization replays its admitted traversal once.
        void countReplay() noexcept {
#ifdef FORGE_RUNTIME_TEST_QUERY
            forgeQueryReplayStep();
#endif
        }

        std::optional<uint64_t> firstRealized(const AddressSpace &space, BackingId id,
                                              PageInterval bytes,
                                              const PendingRealization *pending) {
            auto found = space.firstRealized(id, bytes);

            if (pending) {
                countReplay();

                if (const auto covered = pending->firstRealized(space, id, bytes)) {
                    found = found ? std::min(*found, *covered) : *covered;
                }
            }

            return found;
        }

        std::optional<uint64_t> firstOmitted(const AddressSpace &space, AllocationId id,
                                             PageInterval pages,
                                             const PendingRealization *pending) {
            auto found = space.firstOmitted(id, pages);

            if (pending) {
                countReplay();

                if (const auto covered = pending->firstOmitted(space, id, pages)) {
                    found = found ? std::min(*found, *covered) : *covered;
                }
            }

            return found;
        }

        std::optional<uint64_t> furthest(std::optional<uint64_t> left,
                                         std::optional<uint64_t> right) {
            if (!left || !right) {
                return left ? left : right;
            }

            return std::max(*left, *right);
        }

        // The last VA through which realization that touches this page stays contiguous: the end
        // of the furthest realized omitted range on the page, or of the furthest realized bytes
        // that one writable view places from this page on, rounded to its page end. Every page
        // up to there is private, because one view lends contiguous realized bytes to each.
        // None means the page is pristine.
        std::optional<uint64_t> privateExtent(const AddressSpace &space, const Allocation &image,
                                              uint64_t page, const PendingRealization *pending) {
#ifdef FORGE_RUNTIME_TEST_QUERY
            forgeQueryPrivacyStep();
#endif
            const PageInterval pages{page & ~guestPageMask, page | guestPageMask};
            auto extent = space.omittedReach(image.id, pages);

            if (pending) {
                countReplay();
                extent = furthest(extent, pending->omittedReach(space, image.id, pages));
            }

            for (const auto &view : viewsFrom(space, image, pages.first)) {
                if (view.start > pages.last) {
                    break;
                }

                if (!(view.permissions & FORGE_RT_WRITE)) {
                    continue;
                }

                const auto bytes = placed(view, pages.first, pages.last);
                auto reach = space.realizedReach(view.backing, bytes);

                if (pending) {
                    countReplay();
                    reach = furthest(reach, pending->realizedReach(space, view.backing, bytes));
                }

                if (reach) {
                    // Project the realized end through this view, within the bytes it places.
                    const auto placedLast = view.offset + (view.size - 1);
                    const auto last = view.start + (std::min(*reach, placedLast) - view.offset);
                    extent = furthest(extent, last | guestPageMask);
                }
            }

            return extent;
        }

        // The last page end of a uniform privacy stretch starting at this page, bounded by limit.
        // A private stretch advances by whole realized intervals, never page by page. A pristine
        // stretch ends before the first later page that holds a realized byte of a writable view
        // or is a realized omitted page.
        struct Privacy {
            bool isPrivate;
            uint64_t last;
        };

        Privacy privacyFrom(const AddressSpace &space, const Allocation &image, uint64_t page,
                            uint64_t limit, const PendingRealization *pending) {
            if (const auto extent = privateExtent(space, image, page, pending)) {
                auto last = std::min(*extent, limit);

                // Each step passes the end of the furthest interval that touches its page.
                while (last < limit) {
                    const auto next = privateExtent(space, image, last + 1, pending);

                    if (!next) {
                        break;
                    }

                    last = std::min(*next, limit);
                }

                return {true, last};
            }

            auto last = limit;

            if (const auto next = firstOmitted(space, image.id, {page, limit}, pending)) {
                last = *next - 1;
            }

            for (const auto &view : viewsFrom(space, image, page)) {
                if (view.start > last) {
                    break;
                }

                if (!(view.permissions & FORGE_RT_WRITE)) {
                    continue;
                }

                const auto bytes = placed(view, page, last);

                if (const auto offset = firstRealized(space, view.backing, bytes, pending)) {
                    // This page is pristine, so the first realized byte lies on a later page.
                    last = ((view.start + (*offset - view.offset)) & ~guestPageMask) - 1;
                }
            }

            return {false, last};
        }

        struct Run {
            uint64_t last;
            // An ordinary writable section with loader fixups can be either pristine or private.
            std::optional<PageAccess> access;
            ImageState state = ImageState::Committed;
        };

        // The source geometry that Forge can describe at this RVA: the last RVA of the
        // describable stretch, and the section it belongs to, if any. Facts decide support;
        // page runs decide state.
        struct Geometry {
            uint64_t last;
            const forge_rt_section_protection *section;
        };

        std::optional<Geometry> geometry(const Allocation &image, uint64_t rva) {
            const auto &facts = *image.facts;
            const auto after = std::ranges::upper_bound(facts.sections, rva, {},
                                                        &forge_rt_section_protection::rva);

            if (after == facts.sections.begin()) {
                if (facts.sections.empty() || facts.sections.front().rva < guestPageSize) {
                    return {};
                }

                if (facts.sizeOfHeaders) {
                    const auto headersLast = (uint64_t{facts.sizeOfHeaders} - 1) | guestPageMask;
                    return Geometry{
                        rva <= headersLast ? headersLast : facts.sections.front().rva - 1, nullptr};
                }

                // v6 establishes the first header page. Its table alone cannot
                // distinguish further header pages from reserved alignment padding.
                if (rva != 0) {
                    return {};
                }

                return Geometry{guestPageMask, nullptr};
            }

            const auto &section = *std::prev(after);
            const auto end = (uint64_t{section.rva} + section.size - 1) | guestPageMask;

            if ((section.rva & guestPageMask) || rva > end || end > image.size - 1 ||
                (after != facts.sections.end() && after->rva <= end) ||
                (section.attributes & FORGE_RT_FIXED_PROTECTION)) {
                return {};
            }

            return Geometry{end, &section};
        }

        std::optional<Run> describe(const AddressSpace &space, const Allocation &image,
                                    uint64_t page, const PendingRealization *pending) {
            const auto rva = page - image.base;
            const auto source = geometry(image, rva);

            if (!source) {
                return {};
            }

            // The authoritative run must describe the whole page.
            const auto *run = space.pageRun(page);

            if (!run || run->last < (page | guestPageMask)) {
                return {};
            }

            const auto runLast = (run->last | guestPageMask) == run->last
                                     ? run->last
                                     : (run->last & ~guestPageMask) - 1;
            auto last = std::min(image.base + source->last, runLast);

            if (run->state.commitment == Commitment::Reserved) {
                return Run{last, PageAccess::None, ImageState::Reserved};
            }

            if (run->state.commitment != Commitment::Committed) {
                return {};
            }

            const auto permissions = run->state.permissions;

            if (permissions == FORGE_RT_READ) {
                return Run{last, PageAccess::ReadOnly};
            }

            if (permissions == (FORGE_RT_READ | FORGE_RT_EXECUTE)) {
                return Run{last, PageAccess::ExecuteRead};
            }

            if (permissions != (FORGE_RT_READ | FORGE_RT_WRITE) || !source->section) {
                return {};
            }

            const auto privacy = privacyFrom(space, image, page, last, pending);

            if (privacy.isPrivate) {
                return Run{privacy.last, PageAccess::ReadWrite};
            }

            last = privacy.last;

            if (const auto loader = image.facts->nextLoaderWrite(*source->section, rva)) {
                if (loader->first <= rva) {
                    return Run{std::min(last, image.base + loader->last), std::nullopt};
                }

                last = std::min(last, image.base + loader->first - 1);
            }

            return Run{last, PageAccess::ImageCopy};
        }

        const Allocation *describedImage(const AddressSpace &space, uint64_t page) {
            const auto *image = space.allocationAt(page);

            if (!image || !image->facts || ((image->base | image->size) & guestPageMask)) {
                return nullptr;
            }

            return image;
        }
    } // namespace

    bool isPrivatePage(const AddressSpace &space, const Allocation &image, uint64_t page,
                       const PendingRealization *pending) noexcept {
        return privateExtent(space, image, page, pending).has_value();
    }

    const Allocation *queryImage(const AddressSpace &space, uint64_t address) {
        return describedImage(space, address & ~guestPageMask);
    }

    std::optional<ImageRegion> queryImageRegion(const AddressSpace &space, uint64_t address,
                                                const PendingRealization *probe) {
        const auto page = address & ~guestPageMask;
        const auto *image = queryImage(space, page);

        if (!image) {
            return {};
        }

        auto run = describe(space, *image, page, probe);

        if (!run || !run->access) {
            return {};
        }

        const auto access = *run->access;
        const auto last = image->base + (image->size - 1);

        while (run->last < last) {
            const auto next = describe(space, *image, run->last + 1, probe);

            if (!next || (!next->access &&
                          (access == PageAccess::ImageCopy || access == PageAccess::ReadWrite))) {
                return {};
            }

            if (next->access != access || next->state != run->state) {
                break;
            }

            run = next;
        }

        return ImageRegion{page, image->base, last, run->last - page + 1, access, run->state};
    }

    std::optional<uint64_t> probeOmittedImagePages(const AddressSpace &space, uint64_t address,
                                                   uint64_t last) {
        const auto *image = describedImage(space, address);

        if (!image) {
            return {};
        }

        const auto run = describe(space, *image, address, nullptr);

        if (!run ||
            (run->access != PageAccess::ImageCopy && run->access != PageAccess::ReadWrite)) {
            return {};
        }

        last = std::min(last, run->last);

        const auto views = space.views(*image);
        const auto next = std::ranges::upper_bound(views, address, {}, &View::start);

        if (next != views.end()) {
            last = std::min(last, next->start - 1);
        }

        // Only the probed page starts are realized, once the probe is staged. The pages stay
        // without backing or access.
        return last | guestPageMask;
    }

    bool unavailableQueryOutput(const AddressSpace &space, const Thread &active, uint64_t address) {
        const auto *image = space.allocationAt(address);

        if (!image) {
            return false;
        }

        if (!image->facts) {
            return active.image && image->image == active.image;
        }

        const auto page = address & ~guestPageMask;

        if ((image->base | image->size) & guestPageMask) {
            return true;
        }

        const auto run = describe(space, *image, page, nullptr);
        return !run || !run->access || run->access == PageAccess::ReadWrite ||
               run->access == PageAccess::ImageCopy;
    }
} // namespace forge::runtime
