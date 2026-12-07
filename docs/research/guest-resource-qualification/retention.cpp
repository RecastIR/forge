#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <memory>
#include <mutex>
#include <thread>

namespace {
    struct Object {
        int identity;
        std::atomic<int> &destructions;

        Object(int value, std::atomic<int> &count) : identity(value), destructions(count) {}

        ~Object() { ++destructions; }
    };

    struct Entry {
        std::shared_ptr<Object> object;
        bool mayWrite;
    };

    void record(const char *id, const char *name, bool passed, const char *facts) {
        std::printf("{\"id\":\"%s\",\"name\":\"%s\",\"passed\":%s,\"facts\":%s}\n", id, name,
                    passed ? "true" : "false", passed ? facts : "{}");
    }
} // namespace

int main() {
    std::atomic<int> oldDestructions{0};
    std::atomic<int> replacementDestructions{0};
    std::mutex mutex;
    std::condition_variable condition;
    Entry slot{std::make_shared<Object>(1, oldDestructions), false};
    bool retained = false;
    bool replaced = false;
    bool workerPassed = false;
    std::thread worker([&] {
        std::unique_lock lock(mutex);
        Entry operation = slot;
        retained = true;
        condition.notify_one();

        if (!condition.wait_for(lock, std::chrono::seconds(5), [&] { return replaced; })) {
            return;
        }

        workerPassed =
            operation.object->identity == 1 && !operation.mayWrite && oldDestructions.load() == 0;
    });

    bool synchronized = false;
    bool rawLookupReassociated = false;
    {
        std::unique_lock lock(mutex);
        synchronized = condition.wait_for(lock, std::chrono::seconds(5), [&] { return retained; });
        slot = Entry{std::make_shared<Object>(2, replacementDestructions), true};
        // This is a logical negative control, never a dereference of freed storage.
        rawLookupReassociated = slot.object->identity != 1;
        replaced = true;
        condition.notify_one();
    }

    worker.join();
    bool retentionPassed = synchronized && workerPassed && oldDestructions.load() == 1;
    record("IO-R15", "model-retained-reference", retentionPassed,
           "{\"retained_original_identity\":true,\"retained_original_authority\":true,"
           "\"destroyed_after_operation_release\":true}");
    record("IO-R15", "model-raw-id-negative-control", synchronized && rawLookupReassociated,
           "{\"unsafe_fresh_lookup_reassociated_with_replacement\":true,\"undefined_memory_"
           "access\":false}");
    slot.object.reset();

    std::atomic<int> unpublishedDestructions{0};
    {
        auto staged = std::make_unique<Object>(3, unpublishedDestructions);
        // Deterministically rejected publication: no entry receives ownership.
    }

    bool rollbackPassed =
        unpublishedDestructions.load() == 1 && replacementDestructions.load() == 1;
    record("IO-R14", "model-publication-rollback", rollbackPassed,
           "{\"unpublished_owner_destroyed_once\":true,\"replacement_destroyed_once\":true}");
    return retentionPassed && rawLookupReassociated && rollbackPassed ? 0 : 1;
}
