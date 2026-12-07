// Independent candidate lifecycle model, not Forge code or a native API race test.
// The mutex and reservation policy illustrate one proof; they select no production lock.
// Table and Counters outlive every reservation/storage pin. Only the prescribed
// schedules call storage helpers with a live source. Counters simulate cleanup and
// model-storage destruction; no native handle, scheduler or fairness contract is tested.
#include <array>
#include <barrier>
#include <cstdio>
#include <memory>
#include <mutex>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

namespace {
    struct Event {
        const char *name;
        unsigned handles;
        unsigned acquisitions;
        bool retired;
    };

    struct Counters {
        std::mutex mutex;
        unsigned cleanups = 0;
        unsigned destructions = 0;
        std::vector<Event> events;

        void record(const char *name, unsigned handles, unsigned acquisitions, bool retired) {
            std::lock_guard lock(mutex);
            events.push_back({name, handles, acquisitions, retired});

            if (std::string_view(name) == "cleanup") {
                ++cleanups;
            } else if (std::string_view(name) == "destroy") {
                ++destructions;
            }
        }
    };

    struct Resource {
        Counters &counters;
        unsigned handles = 1;
        unsigned acquisitions = 0;
        bool retired = false;

        explicit Resource(Counters &value) : counters(value) { record("create"); }

        ~Resource() { record("destroy"); }

        void record(const char *name) const {
            counters.record(name, handles, acquisitions, retired);
        }
    };

    class Table;

    // This token owns one pending acquisition and a storage pin. A plain shared_ptr
    // owns storage only. Moving the token transfers its single settlement obligation.
    class Reservation {
      public:
        Reservation() = default;
        Reservation(const Reservation &) = delete;
        Reservation &operator=(const Reservation &) = delete;
        Reservation &operator=(Reservation &&) = delete;

        Reservation(Reservation &&other) noexcept
            : table(std::exchange(other.table, nullptr)), storage(std::move(other.storage)) {}

        ~Reservation();

        bool cancel();

      private:
        friend class Table;

        Reservation(Table &owner, std::shared_ptr<Resource> resource)
            : table(&owner), storage(std::move(resource)) {}

        Table *table = nullptr;
        std::shared_ptr<Resource> storage;
    };

    class Table {
      public:
        explicit Table(Counters &counters) { slots[0] = std::make_shared<Resource>(counters); }

        std::shared_ptr<Resource> retainStorage() {
            std::lock_guard lock(mutex);
            slots[0]->record("retain-storage");
            return slots[0];
        }

        std::weak_ptr<Resource> observe() {
            std::lock_guard lock(mutex);
            return slots[0];
        }

        Reservation reserve() {
            std::lock_guard lock(mutex);

            if (!admitting || !slots[0] || slots[0]->retired) {
                return {};
            }

            ++slots[0]->acquisitions;
            slots[0]->record("reserve");
            return Reservation(*this, slots[0]);
        }

        bool publish(Reservation &reservation, bool injectFailure = false) {
            std::lock_guard lock(mutex);

            if (reservation.table != this || !reservation.storage) {
                return false;
            }

            auto &resource = *reservation.storage;

            if (!admitting || resource.retired || slots[1] || injectFailure) {
                resource.record(!admitting ? "reject-target-retired" : "reject-publication");
                settle(reservation, "rollback");
                return false;
            }

            // Entry ownership is visible before the pending-acquisition count falls.
            slots[1] = reservation.storage;
            ++resource.handles;
            resource.record("publish");
            settle(reservation, "commit");
            return true;
        }

        bool cancel(Reservation &reservation) {
            std::lock_guard lock(mutex);

            if (reservation.table != this) {
                return false;
            }

            settle(reservation, "rollback");
            return true;
        }

        bool close(unsigned index) {
            std::lock_guard lock(mutex);

            if (index >= slots.size() || !slots[index]) {
                return false;
            }

            auto resource = std::move(slots[index]);
            --resource->handles;
            resource->record(index == 0 ? "close-source" : "close-target");
            cleanupIfEligible(*resource);
            return true;
        }

        void stopAdmission(const std::weak_ptr<Resource> &observer) {
            std::lock_guard lock(mutex);
            admitting = false;
            observer.lock()->record("stop-admission");
        }

        bool publishStorageOnly(const std::shared_ptr<Resource> &storage, bool negativeControl) {
            std::lock_guard lock(mutex);

            if (!negativeControl) {
                // Storage contains no acquisition token, even if ordinary use was
                // admitted earlier. It cannot create a new owning table entry.
                storage->record("reject-no-reservation");
                return false;
            }

            // Deliberately wrong but memory-safe: storage is alive, while semantic
            // cleanup has already happened. This exposes resurrection, not a UAF.
            slots[1] = storage;
            ++storage->handles;
            storage->record("unsafe-publish");
            return true;
        }

        bool cleanupDeferred(const std::weak_ptr<Resource> &observer) {
            std::lock_guard lock(mutex);
            auto resource = observer.lock();
            return resource && resource->handles == 0 && resource->acquisitions == 1 &&
                   !resource->retired;
        }

      private:
        static void cleanupIfEligible(Resource &resource) {
            if (resource.handles == 0 && resource.acquisitions == 0 && !resource.retired) {
                resource.retired = true;
                resource.record("cleanup");
            }
        }

        static void settle(Reservation &reservation, const char *event) {
            auto storage = std::move(reservation.storage);
            reservation.table = nullptr;
            --storage->acquisitions;
            storage->record(event);
            cleanupIfEligible(*storage);
        }

        std::mutex mutex;
        std::array<std::shared_ptr<Resource>, 2> slots;
        bool admitting = true;
    };

    Reservation::~Reservation() { cancel(); }

    bool Reservation::cancel() { return table != nullptr && table->cancel(*this); }

    struct Result {
        const char *id;
        const char *name;
        bool published = false;
        bool rejected = false;
        bool deferred = false;
        bool retainedAfterCleanup = false;
        bool unsafePublication = false;
        bool secondSettlementRejected = false;
    };

    bool record(const Result &result, const Counters &counters,
                const std::weak_ptr<Resource> &observer, bool expectedBehavior) {
        // All worker threads have joined and all owners were released before inspection.
        const bool expired = observer.expired();
        const bool passed =
            expectedBehavior && counters.cleanups == 1 && counters.destructions == 1 && expired;
        const auto boolean = [](bool value) { return value ? "true" : "false"; };
        std::printf("{\"id\":\"%s\",\"name\":\"%s\",\"passed\":%s,\"facts\":{"
                    "\"published\":%s,\"rejected\":%s,\"cleanup_deferred\":%s,"
                    "\"storage_alive_after_cleanup\":%s,\"unsafe_publication_observed\":%s,"
                    "\"second_settlement_rejected\":%s,\"cleanup_count\":%u,"
                    "\"destruction_count\":%u,\"weak_expired\":%s},\"trace\":[",
                    result.id, result.name, boolean(passed), boolean(result.published),
                    boolean(result.rejected), boolean(result.deferred),
                    boolean(result.retainedAfterCleanup), boolean(result.unsafePublication),
                    boolean(result.secondSettlementRejected), counters.cleanups,
                    counters.destructions, boolean(expired));

        for (std::size_t index = 0; index < counters.events.size(); ++index) {
            const auto &event = counters.events[index];
            std::printf("%s[\"%s\",%u,%u,%s]", index == 0 ? "" : ",", event.name, event.handles,
                        event.acquisitions, boolean(event.retired));
        }

        std::puts("]}");
        return passed;
    }

    bool publishBeforeClose(bool injectFailure) {
        Counters counters;
        Table table(counters);
        auto observer = table.observe();
        Result result{injectFailure ? "IO-L02" : "IO-L01",
                      injectFailure ? "lifecycle-failed-publication-source-live"
                                    : "lifecycle-duplicate-before-cleanup"};
        auto reservation = table.reserve();
        result.published = table.publish(reservation, injectFailure);
        result.rejected = !result.published;
        result.secondSettlementRejected = !reservation.cancel();
        table.close(0);

        if (result.published) {
            table.close(1);
        }

        return record(result, counters, observer,
                      result.published != injectFailure && result.secondSettlementRejected);
    }

    bool closeWhilePending(bool injectFailure, bool stopAdmission) {
        Counters counters;
        Table table(counters);
        auto observer = table.observe();
        Result result{"IO-L03", "lifecycle-close-during-admitted-duplicate"};

        if (stopAdmission) {
            result = {"IO-L08", "lifecycle-target-retirement-rejects-publication"};
        } else if (injectFailure) {
            result = {"IO-L04", "lifecycle-failed-publication-source-closed"};
        }

        std::barrier rendezvous(2);
        std::thread worker([&] {
            auto reservation = table.reserve();
            rendezvous.arrive_and_wait();
            rendezvous.arrive_and_wait();
            result.published = table.publish(reservation, injectFailure);
            result.rejected = !result.published;
            result.secondSettlementRejected = !reservation.cancel();
        });

        rendezvous.arrive_and_wait();

        if (stopAdmission) {
            table.stopAdmission(observer);
        }

        table.close(0);
        result.deferred = table.cleanupDeferred(observer);
        rendezvous.arrive_and_wait();
        worker.join();

        if (result.published) {
            table.close(1);
        }

        return record(result, counters, observer,
                      result.deferred && result.published == (!injectFailure && !stopAdmission) &&
                          result.secondSettlementRejected);
    }

    bool retainedStorage(bool negativeControl) {
        Counters counters;
        Table table(counters);
        auto observer = table.observe();
        Result result{negativeControl ? "IO-L06" : "IO-L05",
                      negativeControl ? "lifecycle-storage-only-negative-control"
                                      : "lifecycle-storage-without-authority"};
        auto storage = table.retainStorage();
        table.close(0);
        result.retainedAfterCleanup =
            !observer.expired() && counters.cleanups == 1 && counters.destructions == 0;
        result.published = table.publishStorageOnly(storage, negativeControl);
        result.rejected = !result.published;
        result.unsafePublication = result.published && storage->retired;

        if (result.published) {
            table.close(1);
        }

        storage.reset();
        return record(result, counters, observer,
                      result.retainedAfterCleanup && result.published == negativeControl &&
                          result.unsafePublication == negativeControl);
    }

    bool abandonReservation() {
        Counters counters;
        Table table(counters);
        auto observer = table.observe();
        Result result{"IO-L07", "lifecycle-abandoned-reservation"};
        {
            auto original = table.reserve();
            auto reservation = std::move(original);
            result.secondSettlementRejected = !original.cancel();
            table.close(0);
            result.deferred = table.cleanupDeferred(observer);
        }

        return record(result, counters, observer,
                      result.deferred && result.secondSettlementRejected);
    }
} // namespace

int main() {
    bool passed = publishBeforeClose(false);
    passed = publishBeforeClose(true) && passed;
    passed = closeWhilePending(false, false) && passed;
    passed = closeWhilePending(true, false) && passed;
    passed = retainedStorage(false) && passed;
    passed = retainedStorage(true) && passed;
    passed = abandonReservation() && passed;
    passed = closeWhilePending(false, true) && passed;
    return passed ? 0 : 1;
}
