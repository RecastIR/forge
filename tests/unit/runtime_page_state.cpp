#include "../../runtime/src/core/instance.h"
#include "../../runtime/src/core/page_protection.h"
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <optional>
#include <span>
#include <vector>

namespace {
    using namespace forge::runtime;
    constexpr uint64_t page = guestPageSize;
    constexpr uint32_t r = FORGE_RT_READ, rw = r | FORGE_RT_WRITE, rx = r | FORGE_RT_EXECUTE;
    static_assert(guestPageSize == 4096 && guestPageSize == FORGE_RT_GUEST_PAGE_SIZE);

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_page_state.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    constexpr PageState committed(uint32_t permissions) {
        return {Commitment::Committed, permissions};
    }

    // Runs are ordered and disjoint, partition each allocation exactly and never repeat a state
    // between neighbours of one allocation.
    void checkPartition(const AddressSpace &space) {
        const auto runs = space.pageRuns();
        size_t at = 0;

        for (const auto &allocation : space.allocations()) {
            auto next = allocation.base;
            const auto first = at;

            while (at < runs.size() && runs[at].allocation == allocation.id) {
                REQUIRE(runs[at].first == next && runs[at].last >= runs[at].first);
                REQUIRE(at == first || runs[at - 1].state != runs[at].state);
                next = runs[at].last + 1;
                ++at;
            }

            REQUIRE(at > first && next == allocation.base + allocation.size);
        }

        REQUIRE(at == runs.size());
    }

    // A managed image whose rows view writable template backings, published with its facts.
    struct Image {
        struct Row {
            uint64_t rva, size;
            size_t backing;
            uint64_t offset;
            uint32_t permissions;
        };

        Image(uint64_t base, uint64_t size, std::vector<forge_rt_section_protection> table,
              const std::vector<uint64_t> &backingSizes, const std::vector<Row> &layout,
              uint32_t headers = 0)
            : sections(std::move(table)), claims(backingSizes.size()) {
            for (const auto bytes : backingSizes) {
                storage.emplace_back(bytes, uint8_t{0xa5});
            }

            for (size_t i = 0; i < storage.size(); ++i) {
                sources.push_back(BackingSource::of(std::span(storage[i]),
                                                    BackingKind::ImageTemplate,
                                                    StorageOwner::Occurrence, &claims[i]));
            }

            for (const auto &row : layout) {
                rows.push_back({base + row.rva, row.size, storage[row.backing].data() + row.offset,
                                row.permissions, &claims[row.backing]});
                placements.push_back({row.backing, row.offset});
            }

            image = {base, size, rows.data(), rows.size()};
            facts = {sections, headers};
        }

        forge_rt_status publish(AddressSpace &space,
                                ReleaseRule release = ReleaseRule::Retirement) {
            std::ranges::fill(claims, 0);
            return space.publish({image,
                                  AllocationKind::ManagedImage,
                                  AllocationOwner::Occurrence,
                                  release,
                                  &facts,
                                  {sources, placements}});
        }

        std::vector<forge_rt_section_protection> sections;
        std::vector<std::vector<uint8_t>> storage;
        std::vector<uint64_t> claims;
        std::vector<forge_rt_image_region> rows;
        std::vector<BackingSource> sources;
        std::vector<RowPlacement> placements;
        forge_rt_image image{};
        ImagePageFacts facts;
    };

    const View &viewAt(const AddressSpace &space, uint64_t address) {
        const auto views = space.views();
        const auto found = std::ranges::find_if(views, [&](const View &view) {
            return address >= view.start && address - view.start < view.size;
        });
        REQUIRE(found != views.end());
        return *found;
    }

    // Write one byte through the view lending it, as a checked write publishes its realization.
    void writeAt(AddressSpace &space, uint64_t address) {
        StagedRealization stage;
        space.stageRealization(viewAt(space, address), {address, address}, stage);
        space.prepareRealization(stage.backing.size(), stage.omitted.size());
        space.publishRealization(stage);
    }

    std::optional<PageAccess> accessAt(const AddressSpace &space, uint64_t address) {
        const auto region = queryImageRegion(space, address);
        return region ? std::optional(region->access) : std::nullopt;
    }

    uint64_t sizeAt(const AddressSpace &space, uint64_t address) {
        const auto region = queryImageRegion(space, address);
        REQUIRE(region.has_value());
        return region ? region->size : 0;
    }

    // Headers, measured padding, rounded section tails, holes and lent bytes in holes each get
    // their own initial state. Uniform storage needs one run.
    void checkInitialState() {
        constexpr uint64_t base = 0x140000000;
        Image image(base, 8 * page,
                    {{2 * page, 0x800, rx}, {3 * page, 2 * page, rw}, {6 * page, page, r}},
                    {8 * page},
                    {{0, 0x400, 0, 0, r},
                     {3 * page, 2 * page, 0, 3 * page, rw},
                     {5 * page + 0x10, 32, 0, 5 * page + 0x10, rw}},
                    0x400);
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        checkPartition(space);
        const std::array<std::pair<uint64_t, PageState>, 9> expected{{
            {base, committed(r)},
            {base + page, {Commitment::Reserved, 0}},
            {base + 2 * page, committed(rx)},
            {base + 3 * page, committed(rw)},
            {base + 5 * page, {}},
            {base + 5 * page + 0x10, committed(unrestrictedPermissions)},
            {base + 5 * page + 0x30, {}},
            {base + 6 * page, committed(r)},
            {base + 7 * page, {}},
        }};
        const auto runs = space.pageRuns();
        REQUIRE(runs.size() == expected.size());

        for (size_t i = 0; i < runs.size(); ++i) {
            REQUIRE(runs[i].first == expected[i].first && runs[i].state == expected[i].second);
        }

        REQUIRE(accessAt(space, base) == PageAccess::ReadOnly && sizeAt(space, base) == page);
        const auto padding = queryImageRegion(space, base + page);
        REQUIRE(padding && padding->state == ImageState::Reserved &&
                padding->access == PageAccess::None);
        REQUIRE(accessAt(space, base + 2 * page) == PageAccess::ExecuteRead);
        // A section next to a hole without known state has no known forward extent.
        REQUIRE(!queryImageRegion(space, base + 3 * page));
        REQUIRE(!queryImageRegion(space, base + 5 * page) &&
                !queryImageRegion(space, base + 7 * page));

        // State decides access within the lent bytes. No state admits bytes outside every run.
        REQUIRE(space.deniedAccess({base + 2 * page, base + 2 * page}, FORGE_RT_WRITE) ==
                base + 2 * page);
        REQUIRE(space.deniedAccess({base + page, base + page}, FORGE_RT_READ) == base + page);
        REQUIRE(
            !space.deniedAccess({base + 5 * page + 0x10, base + 5 * page + 0x2f}, FORGE_RT_WRITE));
        REQUIRE(space.deniedAccess({base + 5 * page + 0x20, base + 5 * page + 0x40},
                                   FORGE_RT_READ) == base + 5 * page + 0x30);
        REQUIRE(space.deniedAccess({base + 8 * page, base + 8 * page}, FORGE_RT_READ) ==
                base + 8 * page);

        // A row on reserved padding contradicts the descriptor. Nothing is published or claimed.
        Image contradiction(base, 8 * page, {{2 * page, page, rx}}, {page},
                            {{page + 8, 8, 0, 0, rw}}, 0x400);
        AddressSpace rejected;
        REQUIRE(contradiction.publish(rejected) == FORGE_RT_INTERNAL_ERROR);
        REQUIRE(rejected.allocations().empty() && rejected.pageRuns().empty() &&
                contradiction.claims.front() == 0);

        // A uniform allocation without source facts is one run, however large.
        std::vector<uint8_t> bytes(64 * page);
        uint64_t claim = 0;
        const forge_rt_image_region whole{base, bytes.size(), bytes.data(), rw, &claim};
        const forge_rt_image hosted{base, bytes.size(), &whole, 1};
        AddressSpace uniform;
        REQUIRE(uniform.publish({hosted, AllocationKind::ExternalStorage, AllocationOwner::Host,
                                 ReleaseRule::Detach}) == FORGE_RT_OK);
        REQUIRE(uniform.pageRuns().size() == 1 &&
                uniform.pageRuns().front().state == committed(unrestrictedPermissions));
    }

    // Sub-page allocations keep byte-exact state. Neither the page they share nor its padding
    // acquires state, and Windows page operations stay unsupported there.
    void checkSubPage() {
        constexpr uint64_t base = 0x20000;
        std::array<uint8_t, 48> bytes{};
        uint64_t claims[2]{};
        const forge_rt_image_region first{base + 100, 32, bytes.data(), rw, &claims[0]};
        const forge_rt_image_region second{base + 200, 16, bytes.data() + 32, rw, &claims[1]};
        const forge_rt_image left{base + 100, 32, &first, 1}, right{base + 200, 16, &second, 1};
        AddressSpace space;

        for (const auto *image : {&left, &right}) {
            REQUIRE(space.publish({*image, AllocationKind::ExternalStorage, AllocationOwner::Host,
                                   ReleaseRule::Detach}) == FORGE_RT_OK);
        }

        checkPartition(space);
        const auto runs = space.pageRuns();
        REQUIRE(runs.size() == 2 && runs[0].first == base + 100 && runs[0].last == base + 131 &&
                runs[1].first == base + 200 && runs[1].last == base + 215);
        REQUIRE(space.deniedAccess({base + 99, base + 99}, FORGE_RT_READ) == base + 99);
        REQUIRE(space.deniedAccess({base + 120, base + 140}, FORGE_RT_READ) == base + 132);
        REQUIRE(!space.deniedAccess({base + 100, base + 131}, FORGE_RT_WRITE));

        const StagedRealization none;

        for (const auto address : {base + 100, base + 150, base + 4095}) {
            ProtectionUpdate update;
            const PageInterval pages{base, base + page - 1};
            REQUIRE(queryProtection(space, address, pages, none, update) ==
                    ProtectionResult::Unsupported);
            REQUIRE(update.allocation == AllocationId{} && !queryImageRegion(space, address));
        }
    }

    // Assigning pages splits and merges runs without touching other state or allocations.
    void checkAssignment() {
        constexpr uint64_t base = 0x7ff000000000;
        Image image(base, 5 * page, {{page, 4 * page, rw}}, {4 * page},
                    {{page, 4 * page, 0, 0, rw}});
        Image neighbour(base + 5 * page, 2 * page, {{0, 2 * page, rw}}, {2 * page},
                        {{0, 2 * page, 0, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK && neighbour.publish(space) == FORGE_RT_OK);
        checkPartition(space);
        const std::vector initial(space.pageRuns().begin(), space.pageRuns().end());
        REQUIRE(initial.size() == 3 && initial[1].state == initial[2].state);
        const auto id = space.allocations().front().id;

        const auto assign = [&](uint64_t first, uint64_t pages, uint32_t permissions) {
            space.prepareAssignment();
            space.assignPages(id, {first, first + pages * page - 1}, committed(permissions));
            checkPartition(space);
        };

        assign(base + 2 * page, 1, r);
        REQUIRE(space.pageRuns().size() == 5);
        REQUIRE(space.deniedAccess({base + page, base + 3 * page}, FORGE_RT_WRITE) ==
                base + 2 * page);
        assign(base + 3 * page, 1, r);
        REQUIRE(space.pageRuns().size() == 5);
        REQUIRE(accessAt(space, base + 2 * page) == PageAccess::ReadOnly &&
                sizeAt(space, base + 2 * page) == 2 * page);
        assign(base + page, 4, r); // Merges with the read-only header page.
        REQUIRE(space.pageRuns().size() == 2);
        assign(base + page, 4, rw);

        // Equal states of adjacent allocations stay separate runs.
        const auto runs = space.pageRuns();
        REQUIRE(std::ranges::equal(runs, initial, [](const PageRun &left, const PageRun &right) {
            return left.first == right.first && left.last == right.last &&
                   left.allocation == right.allocation && left.state == right.state;
        }));
    }

    // A write realizes exactly the bytes its own view places on the touched pages. Partial and
    // noncongruent aliases observe them. Read-only aliases and other backings never do.
    void checkAliases(uint64_t base) {
        constexpr uint64_t half = page / 2;
        Image image(base, 8 * page, {{0, 8 * page, rw}}, {2 * page, page},
                    {{0, page, 0, 0, rw},
                     {2 * page, page, 0, half, rw},
                     {4 * page, page, 0, page, rw},
                     {6 * page, page, 0, 0, r},
                     {7 * page, page, 1, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);

        for (uint64_t va = base; va < base + 8 * page; va += page) {
            REQUIRE(accessAt(space, va) == PageAccess::ImageCopy);
        }

        writeAt(space, base + 2 * page + 8);
        const auto backings = space.backings();
        const auto exactly = [&](uint64_t first, uint64_t last) {
            const auto realized = space.realizedRanges();
            return realized.size() == 1 && realized[0].backing == backings[0].id &&
                   realized[0].first == first && realized[0].last == last;
        };
        REQUIRE(exactly(half, half + page - 1));

        const PageAccess expected[]{PageAccess::ReadWrite, PageAccess::ImageCopy,
                                    PageAccess::ReadWrite, PageAccess::ImageCopy,
                                    PageAccess::ReadWrite, PageAccess::ImageCopy,
                                    PageAccess::ImageCopy, PageAccess::ImageCopy};
        constexpr uint64_t pages[]{1, 1, 1, 1, 1, 3, 2, 1};

        for (uint64_t i = 0; i < 8; ++i) {
            REQUIRE(accessAt(space, base + i * page) == expected[i]);
            REQUIRE(sizeAt(space, base + i * page) == pages[i] * page);
        }

        // Observing an alias realizes nothing further, recursively or otherwise. The read-only
        // alias keeps its ceiling.
        REQUIRE(exactly(half, half + page - 1) && viewAt(space, base + 6 * page).permissions == r);

        // A later write through another view adds only the bytes that view places on its page.
        writeAt(space, base + 4 * page + page - 1);
        REQUIRE(exactly(half, 2 * page - 1));
        REQUIRE(std::ranges::none_of(space.realizedRanges(), [&](const RealizedRange &range) {
            return range.backing == backings[1].id;
        }));
    }

    // Views of different backings on one guest page realize independently.
    void checkSharedPage() {
        constexpr uint64_t base = 0x123456000;
        Image image(base, 4 * page, {{page, 3 * page, rw}}, {page, 2 * page},
                    {{page, 0x100, 0, 0, rw},
                     {page + 0x800, 0x100, 1, 0x10, rw},
                     {2 * page, page, 1, 0x10, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        writeAt(space, base + page);
        REQUIRE(space.realizedRanges().size() == 1);
        REQUIRE(accessAt(space, base + page) == PageAccess::ReadWrite);
        REQUIRE(accessAt(space, base + 2 * page) == PageAccess::ImageCopy);

        writeAt(space, base + page + 0x800);
        REQUIRE(space.realizedRanges().size() == 2);
        REQUIRE(accessAt(space, base + 2 * page) == PageAccess::ReadWrite);
        REQUIRE(accessAt(space, base + 3 * page) == PageAccess::ImageCopy);
    }

    // A realized omitted page lends nothing and grants nothing, but it is private.
    void checkOmitted() {
        constexpr uint64_t base = 0x10000;
        Image image(base, 5 * page, {{page, 4 * page, rw}}, {2 * page},
                    {{page + 0x100, 0x100, 0, 0, rw}, {3 * page, page, 0, page, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        const auto views = space.views().size();
        const auto backings = space.backings().size();
        REQUIRE(accessAt(space, base + page) == PageAccess::ImageCopy &&
                sizeAt(space, base + page) == 4 * page);

        // A probe reaches the materialized part of page 1, then page 2, which has no row.
        StagedRealization probe;
        space.stageRealization(viewAt(space, base + page + 0x100),
                               {base + page + 0x100, base + page + 0x1ff}, probe);
        const auto end =
            probeOmittedImagePages(space, base + 2 * page, base + 2 * page + 8, &probe);
        REQUIRE(end == base + 3 * page - 1 && probe.backing.size() == 1 &&
                probe.omitted.size() == 1);

        // The staged probe is visible to the query that follows it, then published.
        const auto staged = queryImageRegion(space, base + page, &probe);
        REQUIRE(staged && staged->access == PageAccess::ReadWrite && staged->size == 2 * page);
        REQUIRE(accessAt(space, base + page) == PageAccess::ImageCopy);
        space.prepareRealization(probe.backing.size(), probe.omitted.size());
        space.publishRealization(probe);
        REQUIRE(accessAt(space, base + page) == PageAccess::ReadWrite &&
                sizeAt(space, base + page) == 2 * page);
        REQUIRE(accessAt(space, base + 3 * page) == PageAccess::ImageCopy &&
                sizeAt(space, base + 3 * page) == 2 * page);
        REQUIRE(space.views().size() == views && space.backings().size() == backings);
        REQUIRE(space.omittedRealizations().size() == 1 &&
                space.omittedRealizations()[0].first == base + 2 * page &&
                space.omittedRealizations()[0].last == base + 3 * page - 1);

        // The materialized backing gained only the bytes its row places on page 1.
        REQUIRE(space.realizedRanges().size() == 1 && space.realizedRanges()[0].first == 0 &&
                space.realizedRanges()[0].last == 0xff);
    }

    // Removal takes page state and realization with the allocation. Reuse starts afresh.
    void checkRetirement() {
        constexpr uint64_t base = 0x40000000;
        Image image(base, 3 * page, {{page, 2 * page, rw}}, {page}, {{page, page, 0, 0, rw}});
        Image other(base + 3 * page, 2 * page, {{0, 2 * page, rw}}, {page}, {{0, page, 0, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space, ReleaseRule::Detach) == FORGE_RT_OK);
        REQUIRE(other.publish(space) == FORGE_RT_OK);
        const auto first = space.allocations().front().id;
        writeAt(space, base + page);
        writeAt(space, base + 3 * page);
        StagedRealization omitted;
        space.stageOmitted(first, {base + 2 * page, base + 3 * page - 1}, omitted);
        space.prepareRealization(0, 1);
        space.publishRealization(omitted);
        space.prepareAssignment();
        space.assignPages(first, {base + page, base + 2 * page - 1}, committed(r));
        REQUIRE(space.realizedRanges().size() == 2 && space.omittedRealizations().size() == 1);

        REQUIRE(space.release(image.image, ReleaseRule::Detach));
        checkPartition(space);
        REQUIRE(space.realizedRanges().size() == 1 && space.omittedRealizations().empty());
        REQUIRE(accessAt(space, base + 3 * page) == PageAccess::ReadWrite);

        // Staged realization that names the released records is skipped at publication.
        StagedRealization stale;
        stale.backing.push_back({BackingId{1}, 0, page - 1});
        stale.omitted.push_back({first, base + 2 * page, base + 3 * page - 1});
        REQUIRE(image.publish(space, ReleaseRule::Detach) == FORGE_RT_OK);
        space.prepareRealization(1, 1);
        space.publishRealization(stale);
        REQUIRE(space.allocations().front().id != first);
        REQUIRE(accessAt(space, base + page) == PageAccess::ImageCopy &&
                sizeAt(space, base + page) == 2 * page);
        REQUIRE(space.realizedRanges().size() == 1 && space.omittedRealizations().empty());

        space.retire();
        REQUIRE(space.pageRuns().empty() && space.realizedRanges().empty() &&
                space.omittedRealizations().empty());
    }

    // Stack bytes realize nothing. Their marks stay execution-safety state of the thread.
    void checkStack() {
        constexpr uint64_t base = 0x1000, stackBase = 0x5000;
        std::array<uint8_t, 16> bytes{};
        std::array<uint8_t, 64> stackBytes{}, marks{};
        uint64_t claim = 0;
        const forge_rt_image_region row{base, bytes.size(), bytes.data(), rw, &claim};
        const forge_rt_image image{base, 0x100, &row, 1};
        const forge_rt_stack stack{stackBase, stackBytes.size(), stackBytes.data(), marks.data(),
                                   stackBase + stackBytes.size() - 8};
        forge_rt_instance *instance = nullptr;
        forge_rt_thread_token thread = 0;
        forge_rt_invocation_token invocation = 0;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        REQUIRE(forge_rt_thread_create(instance, &thread) == FORGE_RT_OK);
        REQUIRE(forge_rt_enter(instance, thread, &image, &stack, &invocation) == FORGE_RT_OK);
        const uint32_t value = 7;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, stackBase + 8, 4, &value, 4,
                                     &fault) == FORGE_RT_OK);
        REQUIRE(forge_rt_write_guest(instance, thread, invocation, base, 4, &value, 4, &fault) ==
                FORGE_RT_OK);
        const auto &space = instance->addressSpace;
        const auto *run = space.pageRun(stackBase + 8);
        REQUIRE(run && run->first == stackBase && run->last == stackBase + 63 &&
                run->state == committed(unrestrictedPermissions));
        REQUIRE(space.realizedRanges().empty() && marks[8] == FORGE_RT_MARK_CONCRETE);
        checkPartition(space);
        REQUIRE(forge_rt_leave(instance, thread, invocation) == FORGE_RT_OK);
        REQUIRE(space.pageRun(stackBase + 8) == nullptr);
        REQUIRE(forge_rt_detach_image(instance, &image) == FORGE_RT_OK);
        REQUIRE(space.pageRuns().empty());
        REQUIRE(forge_rt_destroy(instance) == FORGE_RT_OK);
    }
} // namespace

void testRuntimePageState() {
    checkInitialState();
    checkSubPage();
    checkAssignment();

    // Guest page geometry is independent of where an image lies.
    for (const uint64_t base : {UINT64_C(0x10000), UINT64_C(0x140000000), UINT64_C(0x123457000),
                                UINT64_C(0x7ffffffe0000)}) {
        checkAliases(base);
    }

    checkSharedPage();
    checkOmitted();
    checkRetirement();
    checkStack();
}
