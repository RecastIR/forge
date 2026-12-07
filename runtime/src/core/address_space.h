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
    // active stack. Its rows keep describing any backing: none, one or several.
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
    };

    // The record borrows the thread. The caller stores the stack in that thread record under
    // the same lock, before any reader runs.
    struct StackPublication {
        const forge_rt_stack &stack;
        const Thread &thread;
        AllocationOwner owner;
    };

    // Stack publication requires a descriptor that passes this check.
    bool validStack(const forge_rt_stack &stack) noexcept;

    // The authoritative allocation index of one guest address space, and the only writer of
    // its records. The owning instance's mutex guards every member. An occurrence that is not
    // yet published, or is quiescent, may use it without that lock.
    class AddressSpace {
      public:
        AddressSpace() = default;
        AddressSpace(const AddressSpace &) = delete;
        AddressSpace &operator=(const AddressSpace &) = delete;

        // Sorted by base and disjoint. A mutation invalidates the view and what it yielded.
        std::span<const Allocation> allocations() const noexcept { return index; }

        // The live allocation that this descriptor published, or null. A mutation invalidates it.
        const Allocation *find(const forge_rt_image &image) const noexcept;

        // Select a vacant, aligned range at or above the hint. Zero denotes exhaustion.
        uint64_t findVacant(uint64_t size, uint64_t alignment,
                            uint64_t hint = 65536) const noexcept;

        // Prepare capacity so that publishing this many further allocations cannot allocate.
        void prepareCapacity(size_t additional);

        // Publish the image unless this descriptor is already attached. A repeated registration
        // keeps the recorded identity and classification. A failure, including an exception
        // from capacity preparation, leaves the index, the identities and every claim as they
        // were. Nothing can fail once the image's writable backing has been claimed.
        forge_rt_status publish(const ImagePublication &image);
        // Also publish the active stack. Both allocations are prepared before either appears.
        forge_rt_status publish(const ImagePublication &image, const StackPublication &stack);

        // Detach or free the allocation this descriptor published. A record made for another
        // operation stays in place. Removal never resets a claim and never allocates.
        bool release(const forge_rt_image &image, ReleaseRule rule) noexcept;
        // Remove the stack published for this thread's activation, before its storage expires.
        bool releaseStack(const Thread &thread) noexcept;
        // Remove every allocation of a quiescent address space while the descriptors, stacks,
        // claim words and bytes they borrow are still alive. Identities are not reissued.
        void retire() noexcept;

      private:
        // Defined only by the test that drives identity exhaustion.
        friend struct AddressSpaceTestAccess;

        forge_rt_status admit(const ImagePublication &image, const StackPublication *stack);
        forge_rt_status prepare(size_t additional);
        void insert(Allocation allocation) noexcept;

        std::vector<Allocation> index;
        uint64_t lastIdentity = 0;
    };
} // namespace forge::runtime
