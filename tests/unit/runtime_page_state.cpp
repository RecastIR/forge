#include "../../runtime/src/core/instance.h"
#include "../../runtime/src/core/page_protection.h"
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <optional>
#include <span>
#include <sys/mman.h>
#include <vector>

namespace forge::runtime {
    // The test-only copy of the image query, which counts private-stretch steps.
    std::optional<ImageRegion> forgeTestQueryImageRegion(const AddressSpace &space,
                                                         uint64_t address,
                                                         const PendingRealization *probe);
} // namespace forge::runtime

namespace {
    uint64_t privacySteps = 0;
    uint64_t replaySteps = 0;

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

    // A managed image with explicitly selected immutable templates; other backings are mutable
    // occurrence storage. Permissions alone never select a backing's content-stability contract.
    struct Image {
        struct Row {
            uint64_t rva, size;
            size_t backing;
            uint64_t offset;
            uint32_t permissions;
        };

        // A reserved span replaces the storage of the only backing. Nothing may touch its bytes.
        Image(uint64_t base, uint64_t size, std::vector<forge_rt_section_protection> table,
              const std::vector<uint64_t> &backingSizes, const std::vector<Row> &layout,
              uint32_t headers = 0, std::span<uint8_t> reserved = {},
              const std::vector<size_t> &immutable = {})
            : sections(std::move(table)), claims(backingSizes.size()) {
            if (!reserved.empty()) {
                REQUIRE(backingSizes.size() == 1 && backingSizes.front() == reserved.size());
                storage.push_back(reserved);
            } else {
                for (const auto bytes : backingSizes) {
                    owned.emplace_back(bytes, uint8_t{0xa5});
                    storage.emplace_back(owned.back());
                }
            }

            for (size_t i = 0; i < storage.size(); ++i) {
                const bool fixed = std::ranges::find(immutable, i) != immutable.end();
                sources.push_back(
                    BackingSource::of(storage[i], BackingKind::ImageTemplate,
                                      fixed ? StorageOwner::Artifact : StorageOwner::Occurrence,
                                      fixed ? nullptr : &claims[i]));
            }

            for (const auto &row : layout) {
                rows.push_back({base + row.rva, row.size, storage[row.backing].data() + row.offset,
                                row.permissions, sources[row.backing].claim});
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
        std::vector<std::vector<uint8_t>> owned;
        std::vector<std::span<uint8_t>> storage;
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

        for (const auto address : {base + 100, base + 150, base + 4095}) {
            ProtectionUpdate update;
            const PageInterval pages{base, base + page - 1};
            REQUIRE(queryProtection(space, address, pages, nullptr, update) ==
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

        // A probe reaches the materialized part of page 1, then page 2, which has no row. Its
        // unlent page start decides a stretch that ends before the next row.
        REQUIRE(probeOmittedImagePages(space, base + 2 * page, base + 2 * page + 8) ==
                base + 3 * page - 1);
        const PendingRealization pending{{base + page + 0x100, base + 2 * page + 8},
                                         PendingRealization::Mode::Probe};

        // The pending probe is visible to the query that follows it, then staged and published.
        const auto staged = queryImageRegion(space, base + page, &pending);
        REQUIRE(staged && staged->access == PageAccess::ReadWrite && staged->size == 2 * page);
        REQUIRE(accessAt(space, base + page) == PageAccess::ImageCopy);
        StagedRealization probe;
        pending.stage(space, probe);
        REQUIRE(probe.backing.size() == 1 && probe.omitted.size() == 1);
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

        REQUIRE(space.retire() == FORGE_RT_OK);
        REQUIRE(space.pageRuns().empty() && space.realizedRanges().empty() &&
                space.omittedRealizations().empty());
    }

    // Guest address space that no access may touch. Publication and queries never read bytes.
    class Reservation {
      public:
        explicit Reservation(size_t size)
            : length(size), base(mmap(nullptr, size, PROT_NONE, MAP_PRIVATE | MAP_ANON, -1, 0)) {
            REQUIRE(base != MAP_FAILED);
        }

        Reservation(const Reservation &) = delete;
        Reservation &operator=(const Reservation &) = delete;

        ~Reservation() { munmap(base, length); }

        std::span<uint8_t> bytes() const { return {static_cast<uint8_t *>(base), length}; }

      private:
        size_t length;
        void *base;
    };

    void publishStage(AddressSpace &space, const StagedRealization &stage) {
        space.prepareRealization(stage.backing.size(), stage.omitted.size());
        space.publishRealization(stage);
    }

    // Realize these guest bytes through the view that lends the first one.
    void realizeGuest(AddressSpace &space, uint64_t first, uint64_t last) {
        StagedRealization stage;
        space.stageRealization(viewAt(space, first), {first, last}, stage);
        publishStage(space, stage);
    }

    // The counted query. A step is one evaluation of the privacy of a page. A private stretch
    // takes one per realization record it crosses plus one that ends it, and the query adds
    // the steps that describe a neighbouring run. A replay is one read of pending realization,
    // which walks only the views and gaps of the pending bytes. None of that grows with the
    // guest pages of a homogeneous stretch.
    struct Counted {
        std::optional<ImageRegion> region;
        uint64_t steps;
        uint64_t replays;
    };

    Counted counted(const AddressSpace &space, uint64_t address,
                    const PendingRealization *pending = nullptr) {
        privacySteps = 0;
        replaySteps = 0;
        auto region = forgeTestQueryImageRegion(space, address, pending);
        return {region, privacySteps, replaySteps};
    }

    bool describes(const Counted &query, PageAccess access, uint64_t size) {
        return query.region && query.region->access == access && query.region->size == size;
    }

    // One metadata shape at a small and at a multi-gigabyte extent. Each scenario returns the
    // steps and replays of its private queries, which must be equal at both extents. Steps stay
    // small. A PE section size is 32 bits, so the large extent is 3.75 GiB, 983,040 pages.
    constexpr uint64_t smallExtent = 32 * page, largeExtent = 0xf0000000;
    constexpr uint64_t stepBound = 3;
    using Steps = std::vector<std::pair<uint64_t, uint64_t>>;

    void record(Steps &steps, const Counted &query) {
        steps.emplace_back(query.steps, query.replays);
    }

    void checkScaling(Steps (*scenario)(uint64_t)) {
        static_assert(largeExtent <= UINT32_MAX && largeExtent % (2 * page) == 0);
        const auto small = scenario(smallExtent);
        const auto large = scenario(largeExtent);
        REQUIRE(!small.empty() && small == large);
        REQUIRE(std::ranges::all_of(small, [](auto steps) { return steps.first <= stepBound; }));
    }

    // Every record a query could change. Queries and alias projections only observe.
    struct Records {
        std::vector<std::array<uint64_t, 3>> realized, omitted;
        std::vector<std::array<uint64_t, 5>> runs;
        std::vector<std::array<uint64_t, 6>> views;
        std::vector<std::array<uint64_t, 9>> allocations, backings;
        uint64_t commitment;

        bool operator==(const Records &) const = default;
    };

    Records records(const AddressSpace &space) {
        Records state{};
        state.commitment = space.committed();

        for (const auto &allocation : space.allocations()) {
            state.allocations.push_back({allocation.id.value, allocation.base, allocation.size,
                                         static_cast<uint64_t>(allocation.kind),
                                         static_cast<uint64_t>(allocation.owner),
                                         static_cast<uint64_t>(allocation.release),
                                         reinterpret_cast<uintptr_t>(allocation.image),
                                         reinterpret_cast<uintptr_t>(allocation.stackOwner),
                                         reinterpret_cast<uintptr_t>(allocation.facts)});
        }

        for (const auto &backing : space.backings()) {
            state.backings.push_back(
                {backing.id.value, backing.allocation.value, backing.size, backing.alignment,
                 static_cast<uint64_t>(backing.kind), static_cast<uint64_t>(backing.owner),
                 reinterpret_cast<uintptr_t>(backing.bytes),
                 reinterpret_cast<uintptr_t>(backing.claim), backing.claim ? *backing.claim : 0});
        }

        for (const auto &range : space.realizedRanges()) {
            state.realized.push_back({range.backing.value, range.first, range.last});
        }

        for (const auto &pages : space.omittedRealizations()) {
            state.omitted.push_back({pages.allocation.value, pages.first, pages.last});
        }

        for (const auto &run : space.pageRuns()) {
            state.runs.push_back({run.first, run.last, run.allocation.value,
                                  static_cast<uint64_t>(run.state.commitment),
                                  run.state.permissions});
        }

        for (const auto &view : space.views()) {
            state.views.push_back({view.start, view.size, view.backing.value, view.offset,
                                   view.permissions, reinterpret_cast<uintptr_t>(view.bytes)});
        }

        return state;
    }

    // One realized interval is one private stretch. Its extent, its gaps and its permission
    // boundaries come from interval and run boundaries, not from a page walk.
    Steps realizedStretch(uint64_t size) {
        constexpr uint64_t base = 0x200000000;
        const auto pages = size / page;
        const Reservation storage(size);
        const auto section = static_cast<uint32_t>(size);
        Image image(base, page + size, {{page, section, rw}}, {size}, {{page, size, 0, 0, rw}}, 0,
                    storage.bytes());
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        const auto start = base + page;
        Steps steps;

        // A realized middle leaves pristine stretches on both sides.
        realizeGuest(space, start + 9 * page, start + size - 10 * page - 1);
        REQUIRE(space.realizedRanges().size() == 1);
        REQUIRE(describes(counted(space, start), PageAccess::ImageCopy, 9 * page));
        const auto middle = counted(space, start + 9 * page);
        REQUIRE(describes(middle, PageAccess::ReadWrite, size - 19 * page));
        record(steps, middle);
        REQUIRE(
            describes(counted(space, start + size - 10 * page), PageAccess::ImageCopy, 10 * page));

        // A query inside the stretch reports its remaining suffix.
        const auto interior = counted(space, start + (pages / 2) * page + 0x123);
        REQUIRE(describes(interior, PageAccess::ReadWrite, size - (pages / 2 + 10) * page));
        record(steps, interior);

        // Completing the realization gives one homogeneous region of every page. Repeating
        // the query changes no record.
        realizeGuest(space, start, start + size - 1);
        REQUIRE(space.realizedRanges().size() == 1);
        const auto settled = records(space);

        for (int repeat = 0; repeat < 3; ++repeat) {
            const auto whole = counted(space, start);
            REQUIRE(describes(whole, PageAccess::ReadWrite, size));
            record(steps, whole);
        }

        REQUIRE(records(space) == settled);

        // A read-only run ends the private stretch, however far realization reaches.
        const auto id = space.allocations().front().id;
        const auto readOnly = start + (pages / 2) * page;
        space.prepareAssignment();
        space.assignPages(id, {readOnly, readOnly + page - 1}, committed(r));
        const auto before = counted(space, start);
        REQUIRE(describes(before, PageAccess::ReadWrite, (pages / 2) * page));
        record(steps, before);
        REQUIRE(describes(counted(space, readOnly), PageAccess::ReadOnly, page));
        const auto after = counted(space, readOnly + page);
        REQUIRE(describes(after, PageAccess::ReadWrite, size - (pages / 2 + 1) * page));
        record(steps, after);
        return steps;
    }

    // A realized omitted interval needs no backing, no view and no page walk. No probe can
    // stage it here, because a probe's first byte is lent, so it is published directly.
    Steps omittedStretch(uint64_t size) {
        constexpr uint64_t base = 0x300000000;
        Image image(base, page + size, {{page, static_cast<uint32_t>(size), rw}}, {}, {});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        REQUIRE(space.views().empty() && space.backings().empty());
        const auto start = base + page;
        REQUIRE(describes(counted(space, start), PageAccess::ImageCopy, size));
        Steps steps;

        StagedRealization omitted;
        space.stageOmitted(space.allocations().front().id, {start, start + size - 1}, omitted);
        publishStage(space, omitted);
        const auto published = counted(space, start);
        REQUIRE(describes(published, PageAccess::ReadWrite, size));
        record(steps, published);
        const auto suffix = counted(space, start + size / 2);
        REQUIRE(describes(suffix, PageAccess::ReadWrite, size / 2));
        record(steps, suffix);
        REQUIRE(space.views().empty() && space.backings().empty() &&
                space.realizedRanges().empty());
        return steps;
    }

    // One row lends only the first page of a long writable section. Realizing that page and
    // the omitted tail, first staged and then published, makes one private region.
    Steps materializedPrefix(uint64_t size) {
        constexpr uint64_t base = 0x400000000;
        Image image(base, page + size, {{page, static_cast<uint32_t>(size), rw}}, {page},
                    {{page, page, 0, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        const auto start = base + page, tail = start + page;
        const auto id = space.allocations().front().id;
        Steps steps;

        realizeGuest(space, start, tail - 1);
        const auto prefix = counted(space, start);
        REQUIRE(describes(prefix, PageAccess::ReadWrite, page));
        REQUIRE(describes(counted(space, tail), PageAccess::ImageCopy, size - page));

        // A probe from the lent page realizes the omitted tail. Pending, it is visible only to
        // the queries that carry it.
        const PendingRealization probe{{start, start + size - 1}, PendingRealization::Mode::Probe};
        const auto published = records(space);

        for (int repeat = 0; repeat < 2; ++repeat) {
            const auto pending = counted(space, start, &probe);
            REQUIRE(describes(pending, PageAccess::ReadWrite, size));
            record(steps, pending);
        }

        REQUIRE(records(space) == published);
        REQUIRE(describes(counted(space, start), PageAccess::ReadWrite, page));

        StagedRealization omitted;
        probe.stage(space, omitted);
        REQUIRE(omitted.backing.empty() && omitted.omitted.size() == 1 &&
                omitted.omitted[0].allocation == id && omitted.omitted[0].first == tail &&
                omitted.omitted[0].last == start + size - 1);
        publishStage(space, omitted);
        const auto whole = counted(space, start);
        REQUIRE(describes(whole, PageAccess::ReadWrite, size));
        record(steps, whole);
        const auto suffix = counted(space, start + size / 2);
        REQUIRE(describes(suffix, PageAccess::ReadWrite, size / 2));
        record(steps, suffix);
        REQUIRE(space.views().size() == 1 && space.backings().size() == 1 &&
                space.realizedRanges().size() == 1 && space.omittedRealizations().size() == 1);
        return steps;
    }

    // An execute-read section stays execute-read beside realized bytes, and it ends the private
    // stretch of the writable section before it. Its bytes are a backing of their own (MEM.G10).
    void checkExecuteBoundary() {
        constexpr uint64_t base = 0x70000000;
        Image image(base, 4 * page, {{page, 2 * page, rw}, {3 * page, page, rx}}, {2 * page, page},
                    {{page, 2 * page, 0, 0, rw}, {3 * page, page, 1, 0, rx}}, 0, {}, {1});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);

        realizeGuest(space, base + page, base + 3 * page - 1);
        const auto settled = records(space);
        const auto writable = counted(space, base + page);
        REQUIRE(describes(writable, PageAccess::ReadWrite, 2 * page) && writable.steps <= 2);
        REQUIRE(describes(counted(space, base + 3 * page), PageAccess::ExecuteRead, page));
        REQUIRE(records(space) == settled);
    }

    // Internal source ownership, not just view permissions or absence of writable aliases,
    // establishes the executable template contract. Rejection preserves a live mixed image.
    void checkExecutableBacking() {
        constexpr uint64_t base = 0x71000000;
        Image live(base, 2 * page, {{0, page, rx}, {page, page, rw}}, {page, page},
                   {{0, page, 0, 0, rx}, {page, page, 1, 0, rw}}, 0, {}, {0});
        Image candidate(base + 4 * page, page, {{0, page, rx}}, {page}, {{0, page, 0, 0, rx}});
        Image readonly(base + 6 * page, page, {{0, page, r}}, {page}, {{0, page, 0, 0, r}});
        AddressSpace space;
        REQUIRE(live.publish(space) == FORGE_RT_OK);
        writeAt(space, base + page);
        const auto before = records(space);
        const auto bytes = live.owned;

        const auto rejected = [&] {
            REQUIRE(candidate.publish(space) == FORGE_RT_INTERNAL_ERROR);
            REQUIRE(records(space) == before && live.owned == bytes && candidate.claims[0] == 0);
            REQUIRE(accessAt(space, base) == PageAccess::ExecuteRead);
            REQUIRE(accessAt(space, base + page) == PageAccess::ReadWrite);
        };

        rejected(); // Mutable template, with a writable claim and no published writable alias.
        candidate.rows[0].claim = nullptr;
        candidate.sources[0].claim = nullptr;
        rejected(); // Removing the claim cannot make the authoritative mutable source immutable.
        candidate.sources[0].kind = BackingKind::AnonymousPrivate;
        rejected();
        candidate.sources[0].owner = StorageOwner::Artifact;
        rejected(); // Artifact ownership alone does not describe an immutable image template.

        candidate.sources[0].kind = BackingKind::ImageTemplate;
        candidate.rows[0].claim = &candidate.claims[0];
        candidate.sources[0].claim = candidate.rows[0].claim;
        rejected(); // Immutable template metadata must agree with the row's null-claim contract.

        candidate.rows[0].claim = nullptr;
        candidate.sources[0].claim = nullptr;
        REQUIRE(candidate.publish(space) == FORGE_RT_OK); // Same descriptor is retryable.
        REQUIRE(accessAt(space, candidate.image.base) == PageAccess::ExecuteRead);

        // An ordinary read-only view of mutable storage remains supported and claimed.
        REQUIRE(readonly.publish(space) == FORGE_RT_OK && readonly.claims[0] != 0);
        REQUIRE(accessAt(space, readonly.image.base) == PageAccess::ReadOnly);
    }

    // Compiled guest code depends on executable bytes, so no writable view may alias them
    // (MEM.G10). Admission refuses before claiming or recording anything: within one descriptor
    // as a malformed request, and against a live view as a mapping conflict.
    void checkExecutableAliases() {
        constexpr uint64_t base = 0x70000000;

        {
            Image aliased(base, 4 * page, {{page, 2 * page, rw}, {3 * page, page, rx}},
                          {2 * page, page},
                          {{page, 2 * page, 0, 0, rw}, {3 * page, page, 1, 0, rx}}, 0, {}, {1});
            // Each row has a compatible backing description. Their native ranges nevertheless
            // overlap, so the independent alias check must still reject this malformed request.
            aliased.sources[1].bytes = aliased.storage[0].data() + page;
            aliased.rows[1].bytes = aliased.sources[1].bytes;
            AddressSpace space;
            REQUIRE(aliased.publish(space) == FORGE_RT_INVALID_ARGUMENT);
            REQUIRE(space.allocations().empty() && space.views().empty() &&
                    space.backings().empty() && space.pageRuns().empty());
            REQUIRE(std::ranges::all_of(aliased.claims, [](uint64_t claim) { return claim == 0; }));
        }

        // One native buffer: executable bytes, then natively adjacent writable bytes. Published
        // images must outlive the address space that borrows them.
        std::vector<uint8_t> storage(3 * page, 0xc3);
        const auto code = std::span(storage).first(2 * page);
        const auto data = std::span(storage).subspan(2 * page);
        Image executable(base, 2 * page, {{0, 2 * page, rx}}, {2 * page}, {{0, 2 * page, 0, 0, rx}},
                         0, code, {0});
        Image neighbour(base + 4 * page, page, {{0, page, rw}}, {page}, {{0, page, 0, 0, rw}}, 0,
                        data);
        AddressSpace space;
        REQUIRE(executable.publish(space) == FORGE_RT_OK);
        const auto settled = records(space);

        // Whole, partial and single-byte overlaps of the executable bytes conflict.
        for (const auto &[offset, size] : {std::pair{uint64_t{0}, 2 * page}, std::pair{page, page},
                                           std::pair{2 * page - 1, uint64_t{1}}}) {
            const auto alias = code.subspan(offset, size);
            Image writable(base + 4 * page, size, {{0, static_cast<uint32_t>(size), rw}}, {size},
                           {{0, size, 0, 0, rw}}, 0, alias);
            REQUIRE(writable.publish(space) == FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(records(space) == settled && space.allocations().size() == 1);
        }

        // Adjacent bytes that do not overlap the executable range remain ordinary data.
        REQUIRE(neighbour.publish(space) == FORGE_RT_OK);

        // A later executable row may not alias bytes that a live writable view lends.
        Image laterCode(base + 8 * page, page, {{0, page, rx}}, {page}, {{0, page, 0, 0, rx}}, 0,
                        data, {0});
        REQUIRE(laterCode.publish(space) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(space.allocations().size() == 2);
    }

    // Adjacent coverage from different records combines. Each step crosses one record.
    void checkCombinedCoverage() {
        constexpr uint64_t base = 0x50000000;
        // Two backings lend pages 0-3 and 4-7. Pages 8-10 alias backing 0 at a half-page
        // offset, page 11 has no row, and pages 12-13 alias its first two pages congruently.
        Image image(base, 14 * page, {{0, 14 * page, rw}}, {4 * page, 4 * page},
                    {{0, 4 * page, 0, 0, rw},
                     {4 * page, 4 * page, 1, 0, rw},
                     {8 * page, 3 * page, 0, page / 2, rw},
                     {12 * page, 2 * page, 0, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);

        // Pages 2-3 of backing 0 and pages 4-5 of backing 1 form one stretch across views.
        realizeGuest(space, base + 2 * page, base + 4 * page - 1);
        realizeGuest(space, base + 4 * page, base + 6 * page - 1);
        REQUIRE(describes(counted(space, base), PageAccess::ImageCopy, 2 * page));
        const auto adjacent = counted(space, base + 2 * page);
        REQUIRE(describes(adjacent, PageAccess::ReadWrite, 4 * page) && adjacent.steps <= 4);

        // A pristine page stops the stretch. A pending range that abuts a published one of the
        // same backing extends it only while it is pending.
        REQUIRE(describes(counted(space, base + 6 * page), PageAccess::ImageCopy, 3 * page));
        const PendingRealization pending{{base + 6 * page, base + 7 * page - 1}};
        const auto joined = counted(space, base + 2 * page, &pending);
        REQUIRE(describes(joined, PageAccess::ReadWrite, 5 * page) && joined.steps <= 5);
        REQUIRE(
            describes(counted(space, base + 7 * page, &pending), PageAccess::ImageCopy, 2 * page));
        REQUIRE(describes(counted(space, base + 2 * page), PageAccess::ReadWrite, 4 * page));

        // The half-page alias places backing bytes [half, 3 * page + half) on pages 8-10.
        // Realized bytes [2 * page, 4 * page) reach it from its page 9 through page 10.
        REQUIRE(describes(counted(space, base + 8 * page), PageAccess::ImageCopy, page));
        const auto shifted = counted(space, base + 9 * page);
        REQUIRE(describes(shifted, PageAccess::ReadWrite, 2 * page) && shifted.steps <= 3);

        // Pages 0-1 through both congruent views: realizing them joins pages 0-5, and the
        // alias pages 12-13 report the same realization.
        realizeGuest(space, base, base + 2 * page - 1);
        const auto full = counted(space, base);
        REQUIRE(describes(full, PageAccess::ReadWrite, 6 * page) && full.steps <= 4);
        REQUIRE(describes(counted(space, base + 12 * page), PageAccess::ReadWrite, 2 * page));
        REQUIRE(describes(counted(space, base + 8 * page), PageAccess::ReadWrite, 3 * page));
        REQUIRE(space.realizedRanges().size() == 2);
    }

    // A section the loader may write stays unsupported where it is pristine. Realization
    // resolves the uncertainty only for the pages it covers.
    void checkLoaderUncertainty() {
        constexpr uint64_t base = 0x60000000;
        Image image(base, 5 * page, {{page, 4 * page, rw | FORGE_RT_LOADER_MAY_WRITE}}, {4 * page},
                    {{page, 4 * page, 0, 0, rw}});
        AddressSpace space;
        REQUIRE(image.publish(space) == FORGE_RT_OK);
        REQUIRE(!counted(space, base + page).region);

        // A private prefix next to pristine uncertain pages has no supported extent.
        realizeGuest(space, base + page, base + 3 * page - 1);
        REQUIRE(!counted(space, base + page).region && !counted(space, base + 3 * page).region);

        realizeGuest(space, base + 3 * page, base + 5 * page - 1);
        const auto resolved = counted(space, base + page);
        REQUIRE(describes(resolved, PageAccess::ReadWrite, 4 * page) && resolved.steps <= 3);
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

// Linked only to the instrumented copy of the image query.
void forgeQueryPrivacyStep() noexcept { ++privacySteps; }

void forgeQueryReplayStep() noexcept { ++replaySteps; }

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
    checkScaling(realizedStretch);
    checkScaling(omittedStretch);
    checkScaling(materializedPrefix);
    checkExecuteBoundary();
    checkExecutableBacking();
    checkExecutableAliases();
    checkCombinedCoverage();
    checkLoaderUncertainty();
    checkRetirement();
    checkStack();
}
