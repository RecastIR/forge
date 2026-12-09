#pragma once

#include "../platform/host/memory.h"
#include "forge/process.h"
#include "forge/runtime.h"

#include <bit>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <span>
#include <vector>

namespace forge::runtime {
    struct ImagePageFacts;
    struct Thread;

    // The Windows x64 guest page. The guest architecture fixes it. It is never derived from the
    // host page size, which may differ.
    constexpr uint64_t guestPageSize = FORGE_RT_GUEST_PAGE_SIZE;
    constexpr uint64_t guestPageMask = guestPageSize - 1;
    static_assert(std::has_single_bit(guestPageSize));

    // The Windows x64 allocation granularity: every reservation starts at a multiple of it. It is
    // a guest policy value that core enforces as data, unrelated to the host page size.
    constexpr uint64_t guestAllocationGranularity = 65536;
    static_assert(std::has_single_bit(guestAllocationGranularity));

    // The inclusive Windows x64 user-mode envelope that a reservation must lie in. Registration
    // keeps its own descriptor admission, and placement search keeps its own ceiling.
    constexpr uint64_t guestUserFirst = 0x10000;
    constexpr uint64_t guestUserLast = UINT64_C(0x7ffffffeffff);

    // An inclusive range of guest VAs, or of backing-relative bytes where a record says so.
    struct PageInterval {
        uint64_t first, last;
    };

    // Names one allocation's guest extent and lifecycle within its address space. An identity
    // is never issued twice, including when a later allocation occupies the same guest VA.
    // Zero names no allocation. It is unrelated to thread and invocation tokens, to ownership
    // claims and to any backing.
    struct AllocationId {
        uint64_t value = 0;

        friend bool operator==(AllocationId, AllocationId) = default;
    };

    enum class AllocationKind : uint8_t {
        ManagedImage,
        ActiveStack,
        HeapBlock,
        ProcessParameters,
        CrtStreamStorage,
        ImportAddresses,
        ExternalStorage,
        // A sparse private anonymous reservation that core places, backs and releases itself.
        PrivateReservation,
    };

    // The party that keeps an allocation's descriptor and lent storage alive until release.
    enum class AllocationOwner : uint8_t {
        Host,         // An embedding host, through the public registration ABI.
        Occurrence,   // The managed process occurrence, including its Windows state.
        Heap,         // The instance's heap block table. Allocation policy stays with its caller.
        AddressSpace, // The address space itself, which owns the reservation's native mapping.
    };

    // The one lifecycle operation that removes an allocation. Retiring a quiescent address
    // space also removes every allocation that is still published.
    enum class ReleaseRule : uint8_t { Detach, Leave, HeapFree, Retirement, Release };

    // One entry of the allocation index. It covers the whole image, including holes, or one
    // active stack. Its views refer to no backing, one or several.
    // Thread references survive table rehash. An active thread cannot be destroyed.
    struct Allocation {
        uint64_t base;
        uint64_t size;
        const forge_rt_image *image;
        const Thread *stackOwner;
        // Immutable source facts of a managed image, borrowed from its lender. Mutable page state
        // and realization belong to the address space.
        const ImagePageFacts *facts = nullptr;
        // The address space assigns the identity at publication. The publishing call site
        // supplies the classification. A record built outside an address space has neither.
        AllocationId id{};
        AllocationKind kind = AllocationKind::ExternalStorage;
        AllocationOwner owner = AllocationOwner::Host;
        ReleaseRule release = ReleaseRule::Detach;
    };

    // Names one backing record within its address space: native storage that one publication
    // lends to guest views. An identity is never issued twice, including when the same storage
    // or guest VA is published again. Zero names no backing. It is unrelated to allocation
    // identities, thread and invocation tokens, ownership claims and native addresses.
    // What an identity corresponds to depends on the record's kind and owner. Two identities
    // establish distinct storage only where both records describe storage the runtime owns.
    // Records that borrow native ranges can lend identical or overlapping bytes, so distinct
    // identities are never, by themselves, evidence that two records do not alias.
    struct BackingId {
        uint64_t value = 0;

        friend bool operator==(BackingId, BackingId) = default;
    };

    // What core knows about the storage behind a backing record.
    enum class BackingKind : uint8_t {
        // Runtime-owned private storage: a heap block, one Windows-state object or the managed
        // primary stack. The record covers the complete storage object.
        AnonymousPrivate,
        // One artifact backing template. A writable template is the occurrence's private
        // materialized copy, a distinct storage object. An immutable template is the native byte
        // range the artifact declares for it. Other immutable templates may declare identical or
        // overlapping ranges. Their records stay distinct and do not establish disjoint bytes.
        ImageTemplate,
        // Bytes lent through a legacy descriptor row or stack. The record covers only the lent
        // range. It establishes neither the complete storage object nor that its bytes are
        // distinct from those of another record.
        BorrowedExternal,
    };

    // The party that keeps a backing's storage alive. Core borrows the storage of every kind.
    enum class StorageOwner : uint8_t {
        Host,       // An embedding host, through the public registration ABI.
        Artifact,   // The linked artifact. Every occurrence of it shares these bytes.
        Occurrence, // The managed process occurrence, including its Windows state.
        Heap,       // The instance's heap block table.
        // The address space, which owns the native mapping of a private reservation and retires
        // it after the reservation's records. No other storage is owned by core.
        AddressSpace,
    };

    // One backing record. The address space publishes it with the allocation whose publication
    // lends it and retires it with that allocation, before the owner releases the storage.
    struct Backing {
        BackingId id;
        BackingKind kind;
        StorageOwner owner;
        // The canonical host byte view. Every view of this backing reaches its bytes here. The
        // canonical views of two records that borrow native ranges may overlap.
        const uint8_t *bytes;
        uint64_t size;
        // The alignment of bytes that the storage's type or allocation contract guarantees. An
        // observed address can be more aligned. Nothing relies on that.
        uint64_t alignment;
        // The owner's exclusive-ownership mark, or null. Several backings can share one mark,
        // so it never identifies a backing.
        uint64_t *claim;
        AllocationId allocation;
    };

    // A guest range placed on a backing-relative byte range, with its own permission ceiling.
    // Several views of one backing are aliases.
    struct View {
        uint64_t start;
        uint64_t size;
        BackingId backing;
        uint64_t offset;
        uint32_t permissions;
        // The backing's canonical start plus offset. Neither changes while the view is live,
        // and the view retires together with its backing.
        const uint8_t *bytes;
    };

    // The modulus of the long-term congruence goal between native and guest addresses.
    constexpr uint64_t congruenceModulus = 16;

    // Whether the backing's alignment contract makes this view's native bytes congruent to its
    // guest addresses. A canonical start alone does not make every view of a backing congruent.
    bool establishesCongruence(const Backing &backing, const View &view) noexcept;

    // One storage object that an internal owner lends through some of a descriptor's rows.
    // Publication rejects a source whose native start contradicts its declared alignment, as a
    // runtime defect, before anything is claimed or recorded. Executable rows additionally
    // require an ImageTemplate owned by Artifact with no writable claim. View permissions or
    // the absence of writable aliases cannot make occurrence-owned backing immutable.
    struct BackingSource {
        const void *bytes;
        uint64_t size;
        BackingKind kind;
        StorageOwner owner;
        uint64_t alignment;
        uint64_t *claim = nullptr;

        // A typed object or array, whose element type supplies the alignment contract.
        template <typename T, size_t Extent>
        static BackingSource of(std::span<T, Extent> storage, BackingKind kind, StorageOwner owner,
                                uint64_t *claim = nullptr) {
            return {storage.data(), storage.size_bytes(), kind, owner, alignof(T), claim};
        }
    };

    // The source of one descriptor row and the row's backing-relative offset in it.
    struct RowPlacement {
        size_t source;
        uint64_t offset;
    };

    // The storage behind each row of a descriptor that an internal owner publishes. A host's
    // descriptor has none: each of its rows lends one borrowed external range.
    struct BackingLayout {
        std::span<const BackingSource> sources;
        std::span<const RowPlacement> placements; // One per row, in row order.
    };

    // A guest range that placement must avoid before anything is published there. It is a
    // planning input: it has no identity and never enters an allocation index.
    struct PlannedRange {
        uint64_t base;
        uint64_t size;
    };

    // Select a vacant, aligned range among ordered, disjoint ranges. Zero denotes exhaustion.
    uint64_t findGuestAllocation(std::span<const PlannedRange> occupied, uint64_t size,
                                 uint64_t alignment, uint64_t hint = 65536) noexcept;

    // Publication borrows the stable descriptor, its rows, bytes and claim words.
    struct ImagePublication {
        const forge_rt_image &image;
        AllocationKind kind;
        AllocationOwner owner;
        ReleaseRule release;
        // Immutable source facts of a managed image. They establish its initial page state and
        // stay borrowed for the queries that need source geometry.
        const ImagePageFacts *facts = nullptr;
        // Required when an internal owner publishes rows. Empty for a host's descriptor.
        BackingLayout layout{};
    };

    // The record borrows the thread. The caller stores the stack in that thread record under
    // the same lock, before any reader runs. A host lends its stack bytes as a borrowed external
    // range. An occurrence lends the private bytes of its execution context.
    struct StackPublication {
        const forge_rt_stack &stack;
        const Thread &thread;
        AllocationOwner owner;
    };

    // The records that one publication adds.
    struct PublicationSize {
        size_t allocations = 0;
        size_t backings = 0;
        size_t views = 0;
        size_t runs = 0;
    };

    // Whether a source establishes the Windows storage state of guest bytes.
    enum class Commitment : uint8_t {
        Unknown,   // No source establishes it. No view may lend these bytes.
        Reserved,  // Address space without committed storage, such as measured header padding.
        Committed, // Committed storage, whether or not Forge materialized its bytes.
    };

    // Where no source establishes a page protection, the logical state adds no restriction and
    // each view's permission ceiling alone governs access.
    constexpr uint32_t unrestrictedPermissions = FORGE_RT_READ | FORGE_RT_WRITE | FORGE_RT_EXECUTE;

    // The logical state of guest bytes. Effective access is the intersection of these
    // permissions with the permission ceiling of the view that lends a byte.
    struct PageState {
        Commitment commitment = Commitment::Unknown;
        uint32_t permissions = 0;

        friend bool operator==(PageState, PageState) = default;
    };

    // One maximal run of uniform logical state, in inclusive guest VAs of one allocation. The runs
    // of an allocation partition its extent exactly. Boundaries are byte-exact: state never
    // extends beyond the allocation, also where it shares a guest page with another allocation.
    struct PageRun {
        uint64_t first, last;
        AllocationId allocation;
        PageState state;
    };

    // Backing-relative bytes that an applicable write or write probe realized. Realization is
    // logical private-image state: the effect was admitted, whether or not any native byte
    // changed or a machine store completed. It is not modified contents, dirty tracking,
    // physical copy-on-write, commitment or residency, and it grants no access. Inclusive
    // offsets into one backing.
    struct RealizedRange {
        BackingId backing;
        uint64_t first, last;
    };

    // Committed image pages without backing that a write probe realized, in the same logical
    // sense. Inclusive, page-aligned guest VAs inside one allocation. They lend no bytes and
    // grant no access.
    struct OmittedRealization {
        AllocationId allocation;
        uint64_t first, last;
    };

    // Realization that a write or write probe stages before publication. It names records by
    // identity and borrows none, so it stays valid across unrelated address-space mutations.
    struct StagedRealization {
        std::vector<RealizedRange> backing;
        std::vector<OmittedRealization> omitted;

        bool empty() const noexcept { return backing.empty() && omitted.empty(); }

        void clear() noexcept;
        // Staging allocates. It precedes every observable effect of the operation.
        void append(const StagedRealization &other);
        bool covers(BackingId id, PageInterval bytes) const noexcept;
    };

    // The backing-relative bytes that this view places on the guest pages that bytes touch: what
    // a write or probe of those bytes, which lie in the view, realizes through it.
    PageInterval realizedPlacement(const View &view, PageInterval bytes) noexcept;

    // A private anonymous reservation that the caller has already normalized: the caller applies
    // Windows rounding and flag rules, and core enforces the invariants. A size is a nonzero
    // multiple of the guest page. An explicit base is a multiple of the allocation granularity.
    // Without one, core selects the lowest vacant granule inside the user envelope.
    struct ReservationRequest {
        std::optional<uint64_t> base;
        uint64_t size;
    };

    // Stack publication requires a descriptor that passes this check.
    bool validStack(const forge_rt_stack &stack) noexcept;

    // The authoritative allocation index, backing records, views, logical page state and
    // realization of one guest address space, and the only writer of each. The owning instance's
    // mutex guards every member. An occurrence that is not yet published, or is quiescent, may use
    // it without that lock.
    class AddressSpace {
      public:
        AddressSpace() = default;
        AddressSpace(const AddressSpace &) = delete;
        AddressSpace &operator=(const AddressSpace &) = delete;
        // An owner retires the address space explicitly to report a native failure. This only
        // returns mappings that are still owned.
        ~AddressSpace();

        // Sorted by base and disjoint. A mutation invalidates the view and what it yielded.
        std::span<const Allocation> allocations() const noexcept { return index; }

        // Sorted by start and disjoint. Each lies inside one allocation. A mutation invalidates
        // the view and what it yielded.
        std::span<const View> views() const noexcept { return viewRecords; }

        // The views inside this live allocation's extent.
        std::span<const View> views(const Allocation &allocation) const noexcept;

        // Sorted by identity. A mutation invalidates the view and what it yielded.
        std::span<const Backing> backings() const noexcept { return backingRecords; }

        // Sorted by first VA and disjoint. The runs of each allocation are contiguous and cover
        // it exactly. Adjacent runs of one allocation differ in state. A mutation invalidates
        // the view and what it yielded.
        std::span<const PageRun> pageRuns() const noexcept { return runRecords; }

        // The allocation containing this guest VA, or null. A mutation invalidates it.
        const Allocation *allocationAt(uint64_t address) const noexcept;

        // The run containing this guest VA, or null. A mutation invalidates it.
        const PageRun *pageRun(uint64_t address) const noexcept;

        // The first byte of [first, last] whose logical state does not admit this access, or
        // none. A byte outside every allocation never admits access.
        std::optional<uint64_t> deniedAccess(PageInterval bytes, uint32_t access) const noexcept;

        // Sorted by backing identity, then offset. Disjoint and coalesced within one backing.
        std::span<const RealizedRange> realizedRanges() const noexcept { return realized; }

        // Sorted by first VA, disjoint and coalesced within one allocation.
        std::span<const OmittedRealization> omittedRealizations() const noexcept { return omitted; }

        // The first realized byte of this backing-relative range, if any.
        std::optional<uint64_t> firstRealized(BackingId id, PageInterval bytes) const noexcept;
        // The first realized omitted page of this allocation in this page range, if any.
        std::optional<uint64_t> firstOmitted(AllocationId id, PageInterval pages) const noexcept;
        // The last byte of the realized range of this backing that overlaps bytes, if any. Ranges
        // are disjoint, so it is the one that ends last.
        std::optional<uint64_t> realizedReach(BackingId id, PageInterval bytes) const noexcept;
        // The last VA of the realized omitted range of this allocation that overlaps pages.
        std::optional<uint64_t> omittedReach(AllocationId id, PageInterval pages) const noexcept;

        // Stage realization of the guest pages that bytes [first, last] of this writable view
        // touch: the part of each such page that the view places on its backing. Other views of
        // the page and other backings are unaffected. Already realized bytes are not staged.
        void stageRealization(const View &view, PageInterval bytes, StagedRealization &stage) const;
        // Stage these committed pages of an allocation, which have no backing to realize.
        void stageOmitted(AllocationId id, PageInterval pages, StagedRealization &stage) const;
        // Prepare capacity so that publishing this much staged realization cannot allocate.
        void prepareRealization(size_t ranges, size_t omittedPages);
        // Publish staged realization within prepared capacity. Entries naming a retired backing
        // or allocation are skipped. Realization never changes page state or grants access.
        void publishRealization(const StagedRealization &stage) noexcept;

        // Prepare capacity so that one page-state assignment cannot allocate.
        void prepareAssignment();
        // Give whole guest pages of one live allocation a single state, within prepared capacity.
        void assignPages(AllocationId id, PageInterval pages, PageState state) noexcept;

        // The live record with this identity, or null. A mutation invalidates it.
        const Backing *backing(BackingId id) const noexcept;

        // The live allocation that this descriptor published, or null. A mutation invalidates it.
        const Allocation *find(const forge_rt_image &image) const noexcept;

        // The commitment account: the committed guest bytes of every live allocation, which is
        // the sum of the bytes of its committed runs. Reserved and unknown bytes, realization,
        // views and backings never charge it.
        uint64_t committed() const noexcept { return committedBytes; }

        // The ceiling that publication enforces. The maximum leaves the account unenforced,
        // although it never exceeds the representable range.
        uint64_t commitLimit() const noexcept { return ceiling; }

        // Whether committing this many further bytes keeps the account within the ceiling.
        bool admitsCommitment(uint64_t bytes) const noexcept;
        // Set the ceiling of an address space that holds no allocation.
        void setCommitLimit(uint64_t limit) noexcept;

        // Select a vacant, aligned range at or above the hint. Zero denotes exhaustion.
        uint64_t findVacant(uint64_t size, uint64_t alignment,
                            uint64_t hint = 65536) const noexcept;

        // Prepare capacity so that publishing these further records cannot allocate.
        void prepareCapacity(PublicationSize additional);

        // Publish the image unless this descriptor is already attached. A repeated registration
        // keeps the recorded identities and classification. A failure, including an exception
        // from capacity preparation, leaves the records, the identities and every claim as they
        // were. A publication whose committed bytes the ceiling cannot admit is refused before
        // any preparation. Nothing can fail once the image's writable backing has been claimed.
        forge_rt_status publish(const ImagePublication &image);
        // Also publish the active stack. Both allocations are prepared before either appears.
        forge_rt_status publish(const ImagePublication &image, const StackPublication &stack);

        // Reserve a private anonymous range whose every page starts reserved and inaccessible. It
        // charges no commitment. Records are prepared before one anonymous host mapping covering
        // the reservation is acquired, and nothing is published unless both succeed. Invalid
        // geometry, a conflicting explicit base, no vacant range, an unusable host page size,
        // record or identity exhaustion and a refused mapping each leave every record, identity,
        // account and owned mapping unchanged. Record growth may throw, as for publish.
        forge_rt_status reserve(const ReservationRequest &request, uint64_t &outBase);
        // Release the whole reservation that starts at base. The records leave before the
        // mapping is returned to the host. If the host refuses the mapping, the reservation stays
        // released, its range is abandoned and never reused, and the result is an internal error.
        forge_rt_status releaseReservation(uint64_t base) noexcept;

        // The host bytes of every native mapping that the address space owns, padding included.
        // It is derived from the owners, not a guest quantity and not resident memory.
        uint64_t mappedExtent() const noexcept;

        // Detach or free the allocation this descriptor published. A record made for another
        // operation stays in place. Removal never resets a claim and never allocates.
        bool release(const forge_rt_image &image, ReleaseRule rule) noexcept;
        // Remove the stack published for this thread's activation, before its storage expires.
        bool releaseStack(const Thread &thread) noexcept;
        // Remove every record of a quiescent address space while the descriptors, stacks, claim
        // words and bytes they borrow are still alive, then return every owned native mapping.
        // Identities are not reissued. A mapping the host refuses to unmap is abandoned and the
        // result is an internal error. A repeated call finds nothing left to retire.
        [[nodiscard]] forge_rt_status retire() noexcept;

      private:
        // Defined once, in tests/support/address_space_test_access.h, for identity exhaustion,
        // test ceilings and the run capacity that failure injection depends on.
        friend struct AddressSpaceTestAccess;

        forge_rt_status admit(const ImagePublication &image, const StackPublication *stack);
        forge_rt_status prepare(PublicationSize additional);
        AllocationId insert(Allocation allocation) noexcept;
        BackingId insertBacking(const BackingSource &source, AllocationId allocation) noexcept;
        void publishImage(const ImagePublication &image) noexcept;
        void publishStack(const StackPublication &stack) noexcept;
        void insertRealized(RealizedRange range) noexcept;
        void insertOmitted(OmittedRealization pages) noexcept;
        void remove(std::vector<Allocation>::const_iterator allocation) noexcept;
        void publishReservation(uint64_t base, uint64_t size, uint64_t alignment,
                                host::AnonymousMapping &&mapping) noexcept;

        // The owner of one reservation's mapping, named by its backing identity.
        struct OwnedMapping {
            BackingId backing;
            host::AnonymousMapping mapping;
        };

        std::vector<Allocation> index;
        std::vector<Backing> backingRecords;
        std::vector<View> viewRecords;
        std::vector<PageRun> runRecords;
        std::vector<RealizedRange> realized;
        std::vector<OmittedRealization> omitted;
        // Sorted by backing identity. Each entry's backing record names its canonical bytes.
        std::vector<OwnedMapping> mappings;
        uint64_t lastIdentity = 0;
        uint64_t lastBacking = 0;
        uint64_t committedBytes = 0;
        uint64_t ceiling = std::numeric_limits<uint64_t>::max();
    };
} // namespace forge::runtime
