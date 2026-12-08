#include "instance.h"

#include <algorithm>

namespace forge::runtime {
    forge_rt_status allocateHeapBlock(forge_rt_instance &instance, size_t size,
                                      HeapBlock *&outBlock) {
        constexpr uint64_t alignment = 16;
        auto &addressSpace = instance.addressSpace;
        auto base = addressSpace.findVacant(size, alignment, instance.nextHeapAddress);

        if (!base) {
            base = addressSpace.findVacant(size, alignment);
        }

        // The block's only row lends every byte, so publication would commit the whole block.
        // A block that the commit ceiling cannot admit is refused like one without a vacant
        // range, before its storage is acquired.
        if (!base || !addressSpace.admitsCommitment(size)) {
            outBlock = nullptr;
            return FORGE_RT_OK;
        }

        const auto [entry, inserted] = instance.heap.try_emplace(base, base, size);

        if (!inserted) {
            return FORGE_RT_INTERNAL_ERROR;
        }

        // The block's bytes are one backing, lent whole through its only row.
        auto &block = entry->second;
        const auto storage =
            BackingSource::of(std::span(block.bytes), BackingKind::AnonymousPrivate,
                              StorageOwner::Heap, &block.claim);
        const RowPlacement placement{0, 0};

        // Publication prepares capacity and identities before claiming the bytes. A failure
        // or exception leaves every record untouched, so the unpublished block can be released.
        try {
            const auto status = addressSpace.publish({block.image,
                                                      AllocationKind::HeapBlock,
                                                      AllocationOwner::Heap,
                                                      ReleaseRule::HeapFree,
                                                      nullptr,
                                                      {{&storage, 1}, {&placement, 1}}});

            if (status != FORGE_RT_OK) {
                instance.heap.erase(entry);
                return status;
            }
        } catch (...) {
            instance.heap.erase(entry);
            throw;
        }

        instance.nextHeapAddress = (base + size + alignment - 1) & ~(alignment - 1);
        outBlock = &block;
        return FORGE_RT_OK;
    }

    forge_rt_status freeHeapBlock(forge_rt_instance &instance, uint64_t address,
                                  size_t &releasedSize) {
        const auto block = instance.heap.find(address);

        if (block == instance.heap.end()) {
            return FORGE_RT_INVALID_ARGUMENT;
        }

        // The allocation, its view and its backing record leave before the bytes are destroyed.
        if (!instance.addressSpace.release(block->second.image, ReleaseRule::HeapFree)) {
            return FORGE_RT_INTERNAL_ERROR;
        }

        releasedSize = block->second.bytes.size();
        instance.nextHeapAddress = std::min(instance.nextHeapAddress, address);
        instance.heap.erase(block);
        return FORGE_RT_OK;
    }
} // namespace forge::runtime
