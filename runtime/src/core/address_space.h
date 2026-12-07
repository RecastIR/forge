#pragma once

#include "forge/runtime.h"

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace forge::runtime {
    struct PageProtections;
    struct Thread;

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
    };

    // The party that keeps an allocation's descriptor and lent storage alive until release.
    enum class AllocationOwner : uint8_t {
        Host,       // An embedding host, through the public registration ABI.
        Occurrence, // The managed process occurrence, including its Windows state.
        Heap,       // The instance's heap block table. Allocation policy stays with its caller.
    };

    // The one lifecycle operation that removes an allocation. Retiring a quiescent address
    // space also removes every allocation that is still published.
    enum class ReleaseRule : uint8_t { Detach, Leave, HeapFree, Retirement };

    // One entry of the allocation index. It covers the whole image, including holes, or one
    // active stack. Its views refer to no backing, one or several.
    // Thread references survive table rehash. An active thread cannot be destroyed.
    struct Allocation {
        uint64_t base;
        uint64_t size;
        const forge_rt_image *image;
        const Thread *stackOwner;
        PageProtections *protections = nullptr;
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
    // runtime defect, before anything is claimed or recorded.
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
        // Page state of a managed image. Its authority stays with the lender.
        PageProtections *protections = nullptr;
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
    };

    // Stack publication requires a descriptor that passes this check.
    bool validStack(const forge_rt_stack &stack) noexcept;

    // The authoritative allocation index, backing records and views of one guest address space,
    // and the only writer of each. The owning instance's mutex guards every member. An occurrence
    // that is not yet published, or is quiescent, may use it without that lock.
    class AddressSpace {
      public:
        AddressSpace() = default;
        AddressSpace(const AddressSpace &) = delete;
        AddressSpace &operator=(const AddressSpace &) = delete;

        // Sorted by base and disjoint. A mutation invalidates the view and what it yielded.
        std::span<const Allocation> allocations() const noexcept { return index; }

        // Sorted by start and disjoint. Each lies inside one allocation. A mutation invalidates
        // the view and what it yielded.
        std::span<const View> views() const noexcept { return viewRecords; }

        // The views inside this live allocation's extent.
        std::span<const View> views(const Allocation &allocation) const noexcept;

        // Sorted by identity. A mutation invalidates the view and what it yielded.
        std::span<const Backing> backings() const noexcept { return backingRecords; }

        // The live record with this identity, or null. A mutation invalidates it.
        const Backing *backing(BackingId id) const noexcept;

        // The live allocation that this descriptor published, or null. A mutation invalidates it.
        const Allocation *find(const forge_rt_image &image) const noexcept;

        // Select a vacant, aligned range at or above the hint. Zero denotes exhaustion.
        uint64_t findVacant(uint64_t size, uint64_t alignment,
                            uint64_t hint = 65536) const noexcept;

        // Prepare capacity so that publishing these further records cannot allocate.
        void prepareCapacity(PublicationSize additional);

        // Publish the image unless this descriptor is already attached. A repeated registration
        // keeps the recorded identities and classification. A failure, including an exception
        // from capacity preparation, leaves the records, the identities and every claim as they
        // were. Nothing can fail once the image's writable backing has been claimed.
        forge_rt_status publish(const ImagePublication &image);
        // Also publish the active stack. Both allocations are prepared before either appears.
        forge_rt_status publish(const ImagePublication &image, const StackPublication &stack);

        // Detach or free the allocation this descriptor published. A record made for another
        // operation stays in place. Removal never resets a claim and never allocates.
        bool release(const forge_rt_image &image, ReleaseRule rule) noexcept;
        // Remove the stack published for this thread's activation, before its storage expires.
        bool releaseStack(const Thread &thread) noexcept;
        // Remove every record of a quiescent address space while the descriptors, stacks, claim
        // words and bytes they borrow are still alive. Identities are not reissued.
        void retire() noexcept;

      private:
        // Defined only by the test that drives identity exhaustion.
        friend struct AddressSpaceTestAccess;

        forge_rt_status admit(const ImagePublication &image, const StackPublication *stack);
        forge_rt_status prepare(PublicationSize additional);
        AllocationId insert(Allocation allocation) noexcept;
        BackingId insertBacking(const BackingSource &source, AllocationId allocation) noexcept;
        void publishImage(const ImagePublication &image) noexcept;
        void publishStack(const StackPublication &stack) noexcept;
        void remove(std::vector<Allocation>::const_iterator allocation) noexcept;

        std::vector<Allocation> index;
        std::vector<Backing> backingRecords;
        std::vector<View> viewRecords;
        uint64_t lastIdentity = 0;
        uint64_t lastBacking = 0;
    };
} // namespace forge::runtime
