// Independent bounded lifecycle model. No native API or Forge runtime is invoked.
// Each action is an atomic model transition; the schedules are not a C++ memory-
// ordering or fairness proof. Deliberate negative controls retain valid storage.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <variant>
#include <vector>

namespace {
    using Value = std::variant<int, bool, std::string>;

    struct Identity {
        unsigned slot;
        unsigned incarnation;
        bool operator==(const Identity &) const = default;
    };

    struct Transition {
        std::string world;
        std::string event;
        Identity operation;
        Identity resource;
        unsigned dataView;
        unsigned metadataView;
    };

    struct Record {
        std::string id;
        std::map<std::string, Value> facts;
        std::vector<std::string> trace;
        std::vector<Transition> transitions;
        std::vector<Record> schedules;
        bool bindEvents;

        explicit Record(std::string name, bool bound = false)
            : id(std::move(name)), bindEvents(bound) {}

        void increment(const std::string &name, int amount = 1) {
            auto [entry, inserted] = facts.try_emplace(name, 0);
            (void)inserted;
            std::get<int>(entry->second) += amount;
        }

        int count(const std::string &name) const { return std::get<int>(facts.at(name)); }

        // Capture identity at the transition, never reconstruct it from an
        // expected schedule or a completed world's outcome counters.
        void transition(std::string value, Identity operation = {}, Identity resource = {},
                        unsigned dataView = 0, unsigned metadataView = 0) {
            if (bindEvents) {
                transitions.push_back(
                    {id, std::move(value), operation, resource, dataView, metadataView});
            }
        }

        void event(std::string value, Identity operation = {}, Identity resource = {},
                   unsigned dataView = 0, unsigned metadataView = 0) {
            transition(value, operation, resource, dataView, metadataView);
            trace.push_back(std::move(value));
        }
    };

    void require(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    struct Resource {
        Record &record;
        Identity identity;
        bool admitting = true;
        unsigned handles = 1;
        unsigned operations = 0;

        Resource(Record &owner, unsigned generation) : record(owner), identity{7, generation} {
            record.event("resource-create:" + std::to_string(generation), {}, identity);
        }

        ~Resource() {
            record.increment("resource_destructions");
            record.increment("destruction_violations", handles != 0 || operations != 0 ? 1 : 0);
            record.event("resource-destroy:" + std::to_string(identity.incarnation), {}, identity);
        }
    };

    struct Backing {
        Record &record;
        int value = 0;

        explicit Backing(Record &owner, int initial = 0) : record(owner), value(initial) {}

        ~Backing() { record.increment("backing_destructions"); }
    };

    struct View {
        std::shared_ptr<Backing> backing;
        unsigned incarnation = 1;
        bool writable = true;
    };

    struct NativeBuffer {
        Record &record;
        Identity operation;
        int value = 0;

        NativeBuffer(Record &owner, Identity identity) : record(owner), operation(identity) {}

        ~NativeBuffer() {
            record.increment("native_buffer_destructions");
            record.event("native-buffer-destroy", operation);
        }
    };

    enum class Phase { Prepared, Admitted, Submitted, Terminal };
    enum class Publication { Pending, Published, Rejected };
    enum class Outcome { Success, Failed, Cancelled };

    struct Operation {
        Record &record;
        Identity identity;
        Identity admittedResource{};
        Phase phase = Phase::Prepared;
        Publication publication = Publication::Pending;
        bool cancellationRequested = false;
        bool cancellationAccepted = false;
        bool nativeCleanupSettled = false;
        unsigned notificationBudget;
        unsigned notificationOutstanding = 0;
        unsigned notificationCreated = 0;
        std::shared_ptr<Resource> resource;
        std::shared_ptr<Backing> dataBacking;
        std::shared_ptr<Backing> metadataBacking;
        unsigned dataIncarnation = 0;
        unsigned metadataIncarnation = 0;
        std::unique_ptr<NativeBuffer> nativeBuffer;
        Outcome outcome = Outcome::Success;
        unsigned transferred = 0;
        int payload = 0;

        Operation(Record &owner, unsigned generation, unsigned notifications)
            : record(owner), identity{19, generation}, notificationBudget(notifications),
              nativeBuffer(std::make_unique<NativeBuffer>(owner, identity)) {}

        // These immutable admission identities label observations. They grant
        // neither storage ownership nor access after the corresponding pin clears.
        void event(std::string value) {
            record.event(std::move(value), identity, admittedResource, dataIncarnation,
                         metadataIncarnation);
        }

        void action(char value) {
            record.transition(std::string("action:") + value, identity, admittedResource,
                              dataIncarnation, metadataIncarnation);
        }

        ~Operation() {
            record.increment("operation_destructions");
            event("operation-destroy");
        }
    };

    // World owns the simulated authorities. The operation holds pins and tickets,
    // not a second resource registry or address space. Resource has no back-reference
    // to Operation, and no cleanup path requires a guest notification to execute.
    class World {
      public:
        explicit World(std::string id, bool bindEvents = false)
            : record(std::move(id), bindEvents), handle(std::make_shared<Resource>(record, 1)),
              data{std::make_shared<Backing>(record)}, metadata{std::make_shared<Backing>(record)},
              originalResource(handle), originalData(data.backing),
              originalMetadata(metadata.backing) {
            for (const auto *name : {"prepared",
                                     "admitted",
                                     "admission_rejections",
                                     "native_terminals",
                                     "native_cleanups",
                                     "settlements",
                                     "publications",
                                     "publication_rejections",
                                     "cancel_requests",
                                     "cancel_accepted",
                                     "committed_effects",
                                     "notifications_created",
                                     "notifications_delivered",
                                     "notifications_suppressed",
                                     "guest_executions",
                                     "duplicate_completions_ignored",
                                     "late_completions_ignored",
                                     "stale_completions_ignored",
                                     "retirement_rejections",
                                     "semantic_cleanups",
                                     "resource_destructions",
                                     "backing_destructions",
                                     "native_buffer_destructions",
                                     "operation_destructions",
                                     "destruction_violations",
                                     "unsafe_publications",
                                     "unsafe_admissions"}) {
                record.facts.emplace(name, 0);
            }
        }

        Identity prepare(unsigned notifications = 1) {
            require(!operation, "overlapping operation slot preparation");
            operation = std::make_unique<Operation>(record, ++operationGeneration, notifications);
            record.increment("prepared");
            operation->event("prepare:" + std::to_string(operationGeneration));
            return operation->identity;
        }

        bool admit(const std::shared_ptr<Resource> &storageOnly = {}, bool unsafe = false) {
            require(operation && operation->phase == Phase::Prepared, "admission phase");
            auto candidate = storageOnly ? storageOnly : handle;
            const bool authorized = processAdmitting && candidate && candidate->admitting &&
                                    candidate->handles != 0 && data.writable && metadata.writable;

            if (!authorized && !unsafe) {
                record.increment("admission_rejections");
                operation->event("admission-rejected");
                operation->nativeBuffer.reset();
                record.increment("settlements");
                operation->event("preparation-abort");
                operation.reset();
                return false;
            }

            require(candidate != nullptr, "negative control must retain live storage");

            if (!authorized) {
                record.increment("unsafe_admissions");
                operation->event("unsafe-storage-admission");
            }

            // This single model transition represents lookup and admission under
            // one ordering with close. A post-lookup generation check is insufficient.
            operation->resource = candidate;
            operation->admittedResource = candidate->identity;
            ++candidate->operations;
            operation->dataBacking = data.backing;
            operation->metadataBacking = metadata.backing;
            operation->dataIncarnation = data.incarnation;
            operation->metadataIncarnation = metadata.incarnation;
            operation->phase = Phase::Admitted;
            record.increment("admitted");
            operation->event("admit-resource:" + std::to_string(candidate->identity.incarnation));
            return true;
        }

        void submit(bool immediate = false) {
            require(operation && operation->phase == Phase::Admitted, "submission phase");
            operation->phase = Phase::Submitted;
            operation->event(immediate ? "submit-immediate" : "submit-pending");
        }

        Identity begin(unsigned notifications = 1, bool immediate = false) {
            const auto identity = prepare(notifications);
            require(admit(), "fixture operation unexpectedly rejected");
            submit(immediate);

            if (!immediate) {
                operation->event("guest-call-return");
            }

            return identity;
        }

        void cancel(bool backendAccepts = true) {
            require(operation && operation->phase != Phase::Prepared, "cancellation phase");
            operation->action('C');
            operation->cancellationRequested = true;
            record.increment("cancel_requests");
            const bool accepted = operation->phase == Phase::Submitted && backendAccepts;
            operation->cancellationAccepted |= accepted;

            if (accepted) {
                record.increment("cancel_accepted");
            }

            operation->event(accepted ? "cancel-accepted" : "cancel-not-accepted");
        }

        void nativeComplete(Identity identity, Outcome outcome = Outcome::Success,
                            unsigned transferred = 4) {
            if (!operation) {
                record.increment("late_completions_ignored");
                record.event("ignore-retired-completion");
                return;
            }

            if (!(identity == operation->identity)) {
                record.increment("stale_completions_ignored");
                record.event("ignore-other-incarnation");
                return;
            }

            if (operation->phase == Phase::Terminal) {
                record.increment("duplicate_completions_ignored");
                record.event("ignore-duplicate-completion");
                return;
            }

            operation->action('T');
            require(operation->phase == Phase::Submitted, "native completion before submission");
            operation->phase = Phase::Terminal;
            operation->outcome = outcome;
            operation->transferred = transferred;
            operation->nativeBuffer->value = transferred != 0 ? 41 : 0;
            operation->payload = operation->nativeBuffer->value;
            record.increment("native_terminals");
            record.increment("committed_effects", static_cast<int>(transferred));
            std::string_view name = "cancelled";

            if (outcome == Outcome::Success) {
                name = "success";
            } else if (outcome == Outcome::Failed) {
                name = "failed";
            }

            operation->event(std::string("native-") + std::string(name) + ":" +
                             std::to_string(transferred));
        }

        void cleanupNative() {
            require(operation && operation->phase == Phase::Terminal, "cleanup before terminal");
            require(!operation->nativeCleanupSettled, "duplicate native cleanup");
            operation->nativeCleanupSettled = true;
            record.increment("native_cleanups");
            operation->event("native-cleanup");
            require(operation->resource->operations != 0, "lost native operation ownership");
            --operation->resource->operations;
            operation->resource.reset();
            operation->nativeBuffer.reset();
        }

        void publish(bool unsafe = false) {
            require(operation && operation->phase == Phase::Terminal,
                    "publication before terminal");
            operation->action('P');
            require(operation->publication == Publication::Pending, "duplicate publication");
            const bool dataValid = data.backing == operation->dataBacking &&
                                   data.incarnation == operation->dataIncarnation && data.writable;
            const bool metadataValid = metadata.backing == operation->metadataBacking &&
                                       metadata.incarnation == operation->metadataIncarnation &&
                                       metadata.writable;
            const bool authorized = processAdmitting && dataValid && metadataValid;

            if (!authorized && !unsafe) {
                operation->publication = Publication::Rejected;
                record.increment("publication_rejections");
                operation->event("publication-rejected");
            } else {
                require(data.backing && metadata.backing,
                        "negative publication needs live storage");

                if (!authorized) {
                    record.increment("unsafe_publications");
                    operation->event("unsafe-address-publication");
                }

                operation->publication = Publication::Published;

                if (operation->transferred != 0) {
                    data.backing->value = operation->payload;
                }

                metadata.backing->value = static_cast<int>(operation->transferred);
                record.increment("publications");
                operation->event("publish-result");
            }

            operation->dataBacking.reset();
            operation->metadataBacking.reset();
        }

        void createNotifications() {
            require(operation && operation->phase == Phase::Terminal, "notification phase");
            require(operation->publication != Publication::Pending,
                    "notification before publication");
            require(operation->notificationCreated == 0, "duplicate notification creation");
            operation->notificationCreated = operation->notificationBudget;
            operation->notificationOutstanding = operation->notificationBudget;

            for (unsigned index = 0; index < operation->notificationBudget; ++index) {
                record.increment("notifications_created");
                operation->event("notification-create");
            }
        }

        void deliverNotifications() {
            require(operation != nullptr, "delivery needs operation obligation");
            operation->action('D');

            while (operation->notificationOutstanding != 0) {
                --operation->notificationOutstanding;
                const bool allowed = processAdmitting && originAdmitting &&
                                     operation->publication == Publication::Published;

                if (allowed) {
                    record.increment("notifications_delivered");
                    record.increment("guest_executions");
                    operation->event("notification-deliver");
                } else {
                    record.increment("notifications_suppressed");
                    operation->event("notification-suppress");
                }
            }
        }

        bool retire() {
            const bool settled = operation && operation->phase == Phase::Terminal &&
                                 operation->nativeCleanupSettled &&
                                 operation->publication != Publication::Pending &&
                                 operation->notificationCreated == operation->notificationBudget &&
                                 operation->notificationOutstanding == 0;

            if (!settled) {
                record.increment("retirement_rejections");
                record.event("retirement-rejected");
                return false;
            }

            record.increment("settlements");
            operation->event("operation-retire");
            operation.reset();
            return true;
        }

        void complete(Identity identity, Outcome outcome = Outcome::Success,
                      unsigned transferred = 4) {
            nativeComplete(identity, outcome, transferred);
            cleanupNative();
            publish();
            createNotifications();
            deliverNotifications();
            require(retire(), "completed operation did not retire");
        }

        void closeHandle() {
            if (!handle) {
                return;
            }

            require(handle->handles == 1, "model handle count");
            handle->handles = 0;
            handle->admitting = false;
            record.increment("semantic_cleanups");
            record.event("handle-close:" + std::to_string(handle->identity.incarnation), {},
                         handle->identity);
            handle.reset();
        }

        void reuseHandle() {
            require(!handle, "reuse requires removed handle");
            handle = std::make_shared<Resource>(record, ++resourceGeneration);
            record.event("handle-reuse");
        }

        void remapData() {
            data.backing = std::make_shared<Backing>(record, 99);
            ++data.incarnation;
            record.event("data-remap");
        }

        void remapMetadata() {
            metadata.backing = std::make_shared<Backing>(record, 88);
            ++metadata.incarnation;
            record.event("metadata-remap");
        }

        void revokeData() {
            data.writable = false;
            record.event("data-protection-revoke");
        }

        void retireOrigin() {
            originAdmitting = false;
            record.event("origin-retire");
        }

        void retireProcess() {
            if (operation) {
                operation->action('X');
            }

            processAdmitting = false;
            originAdmitting = false;
            record.event("process-retire");
            closeHandle();
        }

        bool retainsOriginalResource() const {
            return operation && operation->resource &&
                   operation->resource->identity == Identity{7, 1};
        }

        bool nativeStateRetained() const {
            return operation && operation->nativeBuffer && operation->resource;
        }

        std::shared_ptr<Resource> retainStorage() const { return handle; }

        Record finish() {
            require(!operation, "unretired operation at model boundary");
            closeHandle();
            record.facts["data_value"] = data.backing->value;
            record.facts["metadata_value"] = metadata.backing->value;
            data.backing.reset();
            metadata.backing.reset();
            record.facts["original_resource_expired"] = originalResource.expired();
            record.facts["original_data_expired"] = originalData.expired();
            record.facts["original_metadata_expired"] = originalMetadata.expired();
            return std::move(record);
        }

        Record record;

      private:
        std::shared_ptr<Resource> handle;
        View data;
        View metadata;
        std::unique_ptr<Operation> operation;
        std::weak_ptr<Resource> originalResource;
        std::weak_ptr<Backing> originalData;
        std::weak_ptr<Backing> originalMetadata;
        unsigned operationGeneration = 0;
        unsigned resourceGeneration = 1;
        bool processAdmitting = true;
        bool originAdmitting = true;
    };

    void printFacts(const Record &record) {
        std::printf("{");
        bool first = true;

        for (const auto &[name, value] : record.facts) {
            std::printf("%s\"%s\":", first ? "" : ",", name.c_str());
            first = false;

            if (const auto *number = std::get_if<int>(&value)) {
                std::printf("%d", *number);
            } else if (const auto *boolean = std::get_if<bool>(&value)) {
                std::printf("%s", *boolean ? "true" : "false");
            } else {
                std::printf("\"%s\"", std::get<std::string>(value).c_str());
            }
        }

        std::printf("}");
    }

    void printSchedule(const Record &record) {
        std::printf("{\"id\":\"%s\",\"facts\":", record.id.c_str());
        printFacts(record);
        std::printf(",\"trace\":[");
        bool first = true;

        for (const auto &entry : record.transitions) {
            std::printf("%s{\"world\":\"%s\",\"event\":\"%s\",\"operation\":[%u,%u],"
                        "\"resource\":[%u,%u],\"data_view\":%u,\"metadata_view\":%u}",
                        first ? "" : ",", entry.world.c_str(), entry.event.c_str(),
                        entry.operation.slot, entry.operation.incarnation, entry.resource.slot,
                        entry.resource.incarnation, entry.dataView, entry.metadataView);
            first = false;
        }

        std::printf("]}");
    }

    void print(const Record &record) {
        std::printf("{\"id\":\"%s\",\"facts\":", record.id.c_str());
        printFacts(record);
        std::printf(",\"trace\":[");
        bool first = true;

        for (const auto &event : record.trace) {
            std::printf("%s\"%s\"", first ? "" : ",", event.c_str());
            first = false;
        }

        std::printf("]");

        if (!record.schedules.empty()) {
            std::printf(",\"evidence_contract\":\"bounded-lifecycle-traces-v2\",\"schedules\":[");
            first = true;

            for (const auto &schedule : record.schedules) {
                std::printf("%s", first ? "" : ",");
                printSchedule(schedule);
                first = false;
            }

            std::printf("]");
        }

        std::printf("}\n");
    }

    void basicScenarios() {
        World pending("IO-M01");
        pending.complete(pending.begin());
        print(pending.finish());

        World immediate("IO-M02");
        const auto immediateId = immediate.begin(1, true);
        immediate.nativeComplete(immediateId);
        immediate.cleanupNative();
        immediate.publish();
        immediate.createNotifications();
        immediate.record.event("guest-call-return");
        immediate.deliverNotifications();
        require(immediate.retire(), "immediate retirement");
        print(immediate.finish());

        World cancelled("IO-M03");
        const auto cancelledId = cancelled.begin();
        cancelled.cancel();
        cancelled.record.facts["retained_after_cancel"] = cancelled.nativeStateRetained();
        require(!cancelled.retire(), "cancellation incorrectly reclaimed pending state");
        cancelled.complete(cancelledId, Outcome::Cancelled, 0);
        print(cancelled.finish());

        World completionWins("IO-M04");
        const auto racedId = completionWins.begin();
        completionWins.cancel();
        completionWins.complete(racedId);
        print(completionWins.finish());

        World lateCancel("IO-M05");
        const auto completedId = lateCancel.begin();
        lateCancel.nativeComplete(completedId);
        lateCancel.cancel();
        lateCancel.cleanupNative();
        lateCancel.publish();
        lateCancel.createNotifications();
        lateCancel.deliverNotifications();
        require(lateCancel.retire(), "late cancellation retirement");
        print(lateCancel.finish());
    }

    void identityScenarios() {
        World reusedHandle("IO-M06");
        const auto originalId = reusedHandle.begin();
        reusedHandle.closeHandle();
        reusedHandle.reuseHandle();
        reusedHandle.record.facts["bound_to_original_resource"] =
            reusedHandle.retainsOriginalResource();
        reusedHandle.complete(originalId);
        print(reusedHandle.finish());

        World reusedData("IO-M07");
        const auto dataId = reusedData.begin();
        reusedData.remapData();
        reusedData.complete(dataId);
        print(reusedData.finish());

        World reusedMetadata("IO-M08");
        const auto metadataId = reusedMetadata.begin();
        reusedMetadata.remapMetadata();
        reusedMetadata.complete(metadataId);
        print(reusedMetadata.finish());

        World revoked("IO-M09");
        const auto revokedId = revoked.begin();
        revoked.revokeData();
        revoked.complete(revokedId);
        print(revoked.finish());
    }

    void retirementScenarios() {
        World origin("IO-M10");
        const auto originId = origin.begin();
        origin.retireOrigin();
        origin.complete(originId);
        print(origin.finish());

        World process("IO-M11");
        const auto processId = process.begin();
        process.retireProcess();
        process.cancel(false);
        process.record.facts["isolated_native_state_retained"] = process.nativeStateRetained();
        require(!process.retire(), "noncancellable state retired early");
        process.complete(processId);
        process.prepare();
        require(!process.admit(), "retired process admitted new operation");
        print(process.finish());

        World duplicate("IO-M12");
        const auto duplicateId = duplicate.begin();
        duplicate.nativeComplete(duplicateId);
        duplicate.nativeComplete(duplicateId);
        duplicate.cleanupNative();
        duplicate.publish();
        duplicate.createNotifications();
        require(!duplicate.retire(), "notification obligations retired early");
        duplicate.deliverNotifications();
        require(duplicate.retire(), "duplicate completion retirement");
        duplicate.nativeComplete(duplicateId);
        require(!duplicate.retire(), "terminal ownership settled twice");
        print(duplicate.finish());

        World reusedOperation("IO-M13");
        const auto oldId = reusedOperation.begin();
        reusedOperation.complete(oldId);
        const auto newId = reusedOperation.begin();
        reusedOperation.nativeComplete(oldId);
        reusedOperation.record.facts["operation_incarnation_changed"] = !(oldId == newId);
        reusedOperation.complete(newId);
        print(reusedOperation.finish());
    }

    void policyScenarios() {
        World rejected("IO-M14");
        rejected.retireProcess();
        rejected.prepare();
        require(!rejected.admit(), "rejected operation submitted");
        print(rejected.finish());

        World noNotification("IO-M15");
        noNotification.complete(noNotification.begin(0));
        print(noNotification.finish());

        // Synthetic policy: two obligations for one terminal operation. This
        // establishes no Windows route or Linux multishot API behavior.
        World multipleNotifications("IO-M16");
        multipleNotifications.complete(multipleNotifications.begin(2));
        print(multipleNotifications.finish());

        World partialFailure("IO-M17");
        const auto partialId = partialFailure.begin();
        partialFailure.cancel();
        partialFailure.complete(partialId, Outcome::Failed, 2);
        print(partialFailure.finish());
    }

    void negativeControls() {
        World address("IO-M18");
        const auto addressId = address.begin();
        address.remapData();
        address.nativeComplete(addressId);
        address.cleanupNative();
        address.publish(true);
        address.createNotifications();
        address.deliverNotifications();
        require(address.retire(), "negative control cleanup");
        print(address.finish());

        World denied("IO-M19");
        auto pin = denied.retainStorage();
        denied.closeHandle();
        denied.prepare();
        require(!denied.admit(pin), "storage pin incorrectly admitted operation");
        pin.reset();
        print(denied.finish());

        World admitted("IO-M20");
        auto unsafePin = admitted.retainStorage();
        admitted.closeHandle();
        const auto id = admitted.prepare();
        require(admitted.admit(unsafePin, true), "negative control admission");
        admitted.submit();
        admitted.record.event("guest-call-return");
        admitted.complete(id);
        unsafePin.reset();
        print(admitted.finish());
    }

    void boundedSchedules() {
        Record aggregate("IO-M21");
        std::array<char, 5> actions{'C', 'D', 'P', 'T', 'X'};

        for (const auto *name :
             {"schedules", "publications", "publication_rejections", "notifications_delivered",
              "notifications_suppressed", "cancel_accepted", "native_cleanups", "settlements",
              "committed_effects", "resource_destructions", "destruction_violations"}) {
            aggregate.facts.emplace(name, 0);
        }

        do {
            const auto terminal = std::find(actions.begin(), actions.end(), 'T');
            const auto publication = std::find(actions.begin(), actions.end(), 'P');
            const auto delivery = std::find(actions.begin(), actions.end(), 'D');

            if (!(terminal < publication && publication < delivery)) {
                continue;
            }

            const std::string scheduleId(actions.begin(), actions.end());
            World world(scheduleId, true);
            const auto id = world.begin();

            for (const auto action : actions) {
                switch (action) {
                case 'C':
                    world.cancel();
                    break;
                case 'T':
                    world.nativeComplete(id);
                    world.cleanupNative();
                    break;
                case 'P':
                    world.publish();
                    world.createNotifications();
                    break;
                case 'D':
                    world.deliverNotifications();
                    break;
                case 'X':
                    world.retireProcess();
                    break;
                default:
                    throw std::runtime_error("unknown schedule action");
                }
            }

            require(world.retire(), "bounded schedule retirement");
            auto observed = world.finish();
            aggregate.increment("schedules");

            // Preserve the original outcome summary and the actual transitions.
            // Neither source substitutes for the other's independent validation.
            std::string schedule = scheduleId;

            for (const auto *name :
                 {"publications", "publication_rejections", "notifications_delivered",
                  "notifications_suppressed", "cancel_accepted", "native_terminals",
                  "native_cleanups", "settlements", "resource_destructions",
                  "destruction_violations", "committed_effects"}) {
                schedule += std::string(";") + name + "=" + std::to_string(observed.count(name));
            }

            aggregate.event(std::move(schedule));

            for (const auto *name :
                 {"publications", "publication_rejections", "notifications_delivered",
                  "notifications_suppressed", "cancel_accepted", "native_cleanups", "settlements",
                  "committed_effects", "resource_destructions", "destruction_violations"}) {
                aggregate.increment(name, observed.count(name));
            }

            aggregate.schedules.push_back(std::move(observed));
        } while (std::next_permutation(actions.begin(), actions.end()));

        print(aggregate);
    }
} // namespace

int main() {
    try {
        basicScenarios();
        identityScenarios();
        retirementScenarios();
        policyScenarios();
        negativeControls();
        boundedSchedules();
    } catch (const std::exception &error) {
        std::fprintf(stderr, "lifecycle model failed: %s\n", error.what());
        return 1;
    }

    return 0;
}
