#include "allocation_injection.h"

#include <algorithm>
#include <atomic>
#include <cstdlib>
#include <new>

namespace forge::test {
    namespace {
        // Recording must not allocate through the functions it observes, so it uses a fixed
        // table. A transaction that attempts more allocations than this aborts the test.
        constexpr std::size_t recordCapacity = std::size_t{1} << 16U;

        struct Recording {
            AllocationRecord *records = nullptr;
            std::size_t count = 0;
            bool paused = false;
        };

        thread_local RejectionHook hook = nullptr;
        thread_local bool rejectAll = false;
        thread_local uint64_t failing = 0; // Remaining attempts until the failure, or zero.
        thread_local uint64_t attempts = 0;
        thread_local Recording recording;
        std::atomic<uint64_t> live{0};

        bool rejects(std::size_t size) {
            ++attempts;
            bool failed = rejectAll || (hook && hook(size));

            if (failing != 0) {
                --failing;

                if (failing == 0) {
                    failed = true;
                }
            }

            if (recording.records && !recording.paused) {
                if (recording.count == recordCapacity) {
                    std::abort();
                }

                recording.records[recording.count++] = {attempts, nullptr, size, false};
            }

            return failed;
        }

        void note(void *block) {
            if (recording.records && !recording.paused) {
                recording.records[recording.count - 1].block = block;
            }

            live.fetch_add(1, std::memory_order_relaxed);
        }

        void *acquire(std::size_t size, std::size_t alignment) {
            if (rejects(size)) {
                throw std::bad_alloc();
            }

            const std::size_t bytes = size == 0 ? 1 : size;
            void *block = nullptr;

            if (alignment <= alignof(std::max_align_t)) {
                block = std::malloc(bytes);
            } else if (posix_memalign(&block, alignment, bytes) != 0) {
                block = nullptr;
            }

            if (!block) {
                throw std::bad_alloc();
            }

            note(block);
            return block;
        }

        void *acquireOrNull(std::size_t size, std::size_t alignment) noexcept {
            try {
                return acquire(size, alignment);
            } catch (const std::bad_alloc &) {
                return nullptr;
            }
        }

        void release(void *block) noexcept {
            if (!block) {
                return;
            }

            if (recording.records) {
                for (auto i = recording.count; i-- > 0;) {
                    auto &record = recording.records[i];

                    if (record.block == block && !record.released) {
                        record.released = true;
                        break;
                    }
                }
            }

            live.fetch_sub(1, std::memory_order_relaxed);
            std::free(block);
        }
    } // namespace

    void setRejectionHook(RejectionHook replacement) noexcept { hook = replacement; }

    void rejectAllocations(bool rejected) noexcept { rejectAll = rejected; }

    void failAllocation(uint64_t ordinal) noexcept { failing = ordinal; }

    bool injectionPending() noexcept { return failing != 0; }

    void resetAllocationCount() noexcept { attempts = 0; }

    uint64_t allocationCount() noexcept { return attempts; }

    void startRecording() noexcept {
        if (!recording.records) {
            recording.records = static_cast<AllocationRecord *>(
                std::calloc(recordCapacity, sizeof(AllocationRecord)));

            if (!recording.records) {
                std::abort();
            }
        }

        recording.count = 0;
        recording.paused = false;
    }

    void pauseRecording() noexcept { recording.paused = true; }

    std::vector<AllocationRecord> recordedAllocations() {
        if (!recording.records) {
            return {};
        }

        return {recording.records, recording.records + recording.count};
    }

    std::vector<AllocationRecord> stopRecording() {
        auto *records = recording.records;
        const auto count = recording.count;
        recording = {};
        std::vector<AllocationRecord> copy(records, records + count);
        std::free(records);
        return copy;
    }

    uint64_t liveAllocations() noexcept { return live.load(std::memory_order_relaxed); }
} // namespace forge::test

// Every replaced form allocates with malloc or posix_memalign and releases with free, so each
// pairing the standard allows stays matched.
void *operator new(std::size_t size) { return forge::test::acquire(size, 0); }

void *operator new[](std::size_t size) { return forge::test::acquire(size, 0); }

void *operator new(std::size_t size, const std::nothrow_t &) noexcept {
    return forge::test::acquireOrNull(size, 0);
}

void *operator new[](std::size_t size, const std::nothrow_t &) noexcept {
    return forge::test::acquireOrNull(size, 0);
}

void *operator new(std::size_t size, std::align_val_t alignment) {
    return forge::test::acquire(size, static_cast<std::size_t>(alignment));
}

void *operator new[](std::size_t size, std::align_val_t alignment) {
    return forge::test::acquire(size, static_cast<std::size_t>(alignment));
}

void *operator new(std::size_t size, std::align_val_t alignment, const std::nothrow_t &) noexcept {
    return forge::test::acquireOrNull(size, static_cast<std::size_t>(alignment));
}

void *operator new[](std::size_t size, std::align_val_t alignment,
                     const std::nothrow_t &) noexcept {
    return forge::test::acquireOrNull(size, static_cast<std::size_t>(alignment));
}

void operator delete(void *block) noexcept { forge::test::release(block); }

void operator delete[](void *block) noexcept { forge::test::release(block); }

void operator delete(void *block, std::size_t) noexcept { forge::test::release(block); }

void operator delete[](void *block, std::size_t) noexcept { forge::test::release(block); }

void operator delete(void *block, const std::nothrow_t &) noexcept { forge::test::release(block); }

void operator delete[](void *block, const std::nothrow_t &) noexcept {
    forge::test::release(block);
}

void operator delete(void *block, std::align_val_t) noexcept { forge::test::release(block); }

void operator delete[](void *block, std::align_val_t) noexcept { forge::test::release(block); }

void operator delete(void *block, std::size_t, std::align_val_t) noexcept {
    forge::test::release(block);
}

void operator delete[](void *block, std::size_t, std::align_val_t) noexcept {
    forge::test::release(block);
}

void operator delete(void *block, std::align_val_t, const std::nothrow_t &) noexcept {
    forge::test::release(block);
}

void operator delete[](void *block, std::align_val_t, const std::nothrow_t &) noexcept {
    forge::test::release(block);
}
