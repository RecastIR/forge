#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/process_image.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <memory>
#include <mutex>
#include <unistd.h>
#include <utility>
#include <vector>

// The address space befriends this type, and only this test defines it. It reaches identity
// exhaustion without a production operation that sets the counter.
namespace forge::runtime {
    struct AddressSpaceTestAccess {
        static void leaveIdentities(AddressSpace &space, uint64_t remaining) {
            space.lastIdentity = std::numeric_limits<uint64_t>::max() - remaining;
        }
    };
} // namespace forge::runtime

namespace {
    using namespace forge::runtime;

    void require(bool passed, const char *expression, int line) {
        if (!passed) {
            std::fprintf(stderr, "runtime_address_space.cpp:%d: %s\n", line, expression);
            std::abort();
        }
    }

#define REQUIRE(...) require((__VA_ARGS__), #__VA_ARGS__, __LINE__)

    constexpr auto readWrite = FORGE_RT_READ | FORGE_RT_WRITE;
    constexpr uint64_t extent = 0x100;

    using Instance = std::unique_ptr<forge_rt_instance, decltype(&forge_rt_destroy)>;

    Instance createInstance() {
        forge_rt_instance *instance = nullptr;
        REQUIRE(forge_rt_create(FORGE_RT_ABI_VERSION, &instance) == FORGE_RT_OK);
        return {instance, forge_rt_destroy};
    }

    forge_rt_thread_token createThread(forge_rt_instance *instance) {
        forge_rt_thread_token token = 0;
        REQUIRE(forge_rt_thread_create(instance, &token) == FORGE_RT_OK);
        return token;
    }

    // One writable row with its own claim word, as a host or an occurrence would lend it.
    struct WritableImage {
        explicit WritableImage(uint64_t base)
            : row{base, bytes.size(), bytes.data(), readWrite, &claim},
              image{base, extent, &row, 1} {}

        WritableImage(const WritableImage &) = delete;
        WritableImage &operator=(const WritableImage &) = delete;

        std::array<uint8_t, 16> bytes{};
        uint64_t claim = 0;
        forge_rt_image_region row;
        forge_rt_image image;
    };

    struct StackStorage {
        explicit StackStorage(uint64_t base)
            : stack{base, bytes.size(), bytes.data(), marks.data(), base + bytes.size() - 8} {}

        StackStorage(const StackStorage &) = delete;
        StackStorage &operator=(const StackStorage &) = delete;

        std::array<uint8_t, 64> bytes{}, marks{};
        forge_rt_stack stack;
    };

    forge_rt_image addressRange(uint64_t base) { return {base, extent, nullptr, 0}; }

    ImagePublication external(const forge_rt_image &image) {
        return {image, AllocationKind::ExternalStorage, AllocationOwner::Host, ReleaseRule::Detach};
    }

    bool sameRecord(const Allocation &left, const Allocation &right) {
        return left.base == right.base && left.size == right.size && left.image == right.image &&
               left.stackOwner == right.stackOwner && left.protections == right.protections &&
               left.id == right.id && left.kind == right.kind && left.owner == right.owner &&
               left.release == right.release;
    }

    std::vector<Allocation> copyRecords(const AddressSpace &space) {
        const auto view = space.allocations();
        return {view.begin(), view.end()};
    }

    bool unchanged(const std::vector<Allocation> &before, const AddressSpace &space) {
        return std::ranges::equal(before, space.allocations(), sameRecord);
    }

    std::vector<Allocation> snapshot(forge_rt_instance &instance) {
        const std::lock_guard lock(instance.mutex);
        return copyRecords(instance.addressSpace);
    }

    bool unchanged(const std::vector<Allocation> &before, forge_rt_instance &instance) {
        return std::ranges::equal(before, snapshot(instance), sameRecord);
    }

    bool issuedBefore(const std::vector<AllocationId> &issued, AllocationId id) {
        return std::ranges::find(issued, id) != issued.end();
    }

    // Identities in base order.
    std::vector<uint64_t> identities(const AddressSpace &space) {
        std::vector<uint64_t> values;

        for (const auto &allocation : space.allocations()) {
            values.push_back(allocation.id.value);
        }

        return values;
    }

    const Allocation &recordAt(const std::vector<Allocation> &records, uint64_t base) {
        const auto found = std::ranges::find(records, base, &Allocation::base);
        REQUIRE(found != records.end());
        return *found;
    }

    const Allocation *stackOf(const AddressSpace &space, const Thread &thread) {
        const auto records = space.allocations();
        const auto found = std::ranges::find(records, &thread, &Allocation::stackOwner);
        return found == records.end() ? nullptr : &*found;
    }

    bool classified(const Allocation &allocation, AllocationKind kind, AllocationOwner owner,
                    ReleaseRule release) {
        return allocation.id.value != 0 && allocation.kind == kind && allocation.owner == owner &&
               allocation.release == release;
    }

    bool distinctIdentities(const std::vector<Allocation> &records) {
        std::vector<uint64_t> values;
        values.reserve(records.size());

        for (const auto &allocation : records) {
            values.push_back(allocation.id.value);
        }

        std::ranges::sort(values);
        return std::ranges::adjacent_find(values) == values.end() &&
               (values.empty() || values.front() != 0);
    }

    void testHostClassification() {
        const auto instance = createInstance();
        const auto thread = createThread(instance.get());
        const auto registered = addressRange(0x1000);
        WritableImage entered(0x3000);
        StackStorage storage(0x5000);
        forge_rt_invocation_token invocation = 0;
        REQUIRE(forge_rt_register_image(instance.get(), &registered) == FORGE_RT_OK);
        REQUIRE(forge_rt_enter(instance.get(), thread, &entered.image, &storage.stack,
                               &invocation) == FORGE_RT_OK);

        const auto active = snapshot(*instance);
        REQUIRE(active.size() == 3 && distinctIdentities(active));

        // Registration and implicit registration through entry both lend host storage.
        const forge_rt_image *const images[]{&registered, &entered.image};

        for (const auto *image : images) {
            const auto &record = recordAt(active, image->base);
            REQUIRE(record.image == image && !record.stackOwner && !record.protections);
            REQUIRE(classified(record, AllocationKind::ExternalStorage, AllocationOwner::Host,
                               ReleaseRule::Detach));
        }

        const auto &stack = recordAt(active, storage.stack.base);
        REQUIRE(!stack.image && stack.stackOwner && stack.size == storage.stack.size);
        REQUIRE(classified(stack, AllocationKind::ActiveStack, AllocationOwner::Host,
                           ReleaseRule::Leave));

        // Leave removes the stack alone. Detach removes one image at a time.
        REQUIRE(forge_rt_leave(instance.get(), thread, invocation) == FORGE_RT_OK);
        const auto left = snapshot(*instance);
        REQUIRE(left.size() == 2);
        REQUIRE(sameRecord(left[0], recordAt(active, registered.base)) &&
                sameRecord(left[1], recordAt(active, entered.image.base)));

        REQUIRE(forge_rt_detach_image(instance.get(), &registered) == FORGE_RT_OK);
        const auto detached = snapshot(*instance);
        REQUIRE(detached.size() == 1 && sameRecord(detached[0], left[1]));
        REQUIRE(forge_rt_detach_image(instance.get(), &entered.image) == FORGE_RT_OK);
        REQUIRE(snapshot(*instance).empty());
    }

    void testIdentityStability() {
        constexpr uint64_t stride = 0x1000, middle = 64 * stride;
        const auto anchor = addressRange(middle);
        AddressSpace space;
        REQUIRE(space.publish(external(anchor)) == FORGE_RT_OK);
        const auto id = space.find(anchor)->id;
        REQUIRE(id.value != 0);

        // Insertions on both sides shift the anchor's record and grow the index repeatedly.
        std::array<forge_rt_image, 48> neighbors;
        std::vector<AllocationId> issued{id};

        for (size_t i = 0; i < neighbors.size(); ++i) {
            const auto distance = (i / 2 + 1) * stride;
            neighbors[i] = addressRange(i % 2 ? middle + distance : middle - distance);
            REQUIRE(space.publish(external(neighbors[i])) == FORGE_RT_OK);

            const auto *found = space.find(anchor);
            REQUIRE(found && found->id == id && found->image == &anchor);

            const auto added = space.find(neighbors[i])->id;
            REQUIRE(added.value != 0 && !issuedBefore(issued, added));
            issued.push_back(added);
        }

        REQUIRE(space.allocations().size() == neighbors.size() + 1);
        REQUIRE(std::ranges::is_sorted(space.allocations(), {}, &Allocation::base));

        for (size_t i = 0; i < neighbors.size(); ++i) {
            REQUIRE(space.find(neighbors[i])->id == issued[i + 1]);
        }
    }

    void testIdempotentRegistration() {
        const auto first = addressRange(0x1000), second = addressRange(0x3000);
        AddressSpace repeated, control;
        REQUIRE(repeated.publish(external(first)) == FORGE_RT_OK);
        const auto id = repeated.find(first)->id;
        const auto before = copyRecords(repeated);

        REQUIRE(repeated.publish(external(first)) == FORGE_RT_OK);
        REQUIRE(repeated.publish(external(first)) == FORGE_RT_OK);
        REQUIRE(unchanged(before, repeated) && repeated.find(first)->id == id);

        // The repeats consumed no identity: the next allocation matches a space without them.
        REQUIRE(repeated.publish(external(second)) == FORGE_RT_OK);
        REQUIRE(control.publish(external(first)) == FORGE_RT_OK);
        REQUIRE(control.publish(external(second)) == FORGE_RT_OK);
        REQUIRE(repeated.find(second)->id != id);
        REQUIRE(identities(repeated) == identities(control));
    }

    void testRemovalAndReuse() {
        const auto image = addressRange(0x1000);
        StackStorage storage(0x5000);
        Thread thread;
        const StackPublication activation{storage.stack, thread, AllocationOwner::Host};
        AddressSpace space;
        REQUIRE(space.publish(external(image), activation) == FORGE_RT_OK);
        thread.stack = storage.stack;
        std::vector<AllocationId> issued{space.find(image)->id, stackOf(space, thread)->id};
        REQUIRE(issued[0] != issued[1]);

        // Re-entry keeps the attached image's identity. The stack at the same VA gets another.
        REQUIRE(space.releaseStack(thread) && !stackOf(space, thread));
        REQUIRE(space.publish(external(image), activation) == FORGE_RT_OK);
        REQUIRE(space.find(image)->id == issued[0]);
        const auto reentered = stackOf(space, thread)->id;
        REQUIRE(reentered.value != 0 && !issuedBefore(issued, reentered));
        issued.push_back(reentered);

        // A claim-free descriptor registered again at its VA is a new allocation.
        REQUIRE(space.releaseStack(thread));
        REQUIRE(space.release(image, ReleaseRule::Detach));
        REQUIRE(space.allocations().empty() && !space.find(image));
        REQUIRE(space.publish(external(image)) == FORGE_RT_OK);
        const auto registered = space.find(image)->id;
        REQUIRE(registered.value != 0 && !issuedBefore(issued, registered));
        issued.push_back(registered);

        // Retirement ends the records, not the identity sequence.
        space.retire();
        REQUIRE(space.allocations().empty() && !space.find(image));
        REQUIRE(space.publish(external(image)) == FORGE_RT_OK);
        const auto afterRetirement = space.find(image)->id;
        REQUIRE(afterRetirement.value != 0 && !issuedBefore(issued, afterRetirement));
    }

    void testReleaseRules() {
        const auto host = addressRange(0x1000), block = addressRange(0x2000);
        const auto managed = addressRange(0x3000);
        StackStorage storage(0x5000);
        Thread thread, other;
        AddressSpace space;
        REQUIRE(space.publish(external(host), {storage.stack, thread, AllocationOwner::Host}) ==
                FORGE_RT_OK);
        thread.stack = other.stack = storage.stack;
        REQUIRE(space.publish({block, AllocationKind::HeapBlock, AllocationOwner::Heap,
                               ReleaseRule::HeapFree}) == FORGE_RT_OK);
        REQUIRE(space.publish({managed, AllocationKind::ManagedImage, AllocationOwner::Occurrence,
                               ReleaseRule::Retirement}) == FORGE_RT_OK);
        const auto before = copyRecords(space);

        // Each allocation leaves only through the operation recorded for it.
        REQUIRE(!space.release(host, ReleaseRule::HeapFree));
        REQUIRE(!space.release(block, ReleaseRule::Detach));

        for (const auto rule : {ReleaseRule::Detach, ReleaseRule::Leave, ReleaseRule::HeapFree,
                                ReleaseRule::Retirement}) {
            REQUIRE(!space.release(managed, rule));
        }

        // An equal descriptor is another lender. Another thread does not own this stack.
        const auto twin = host;
        REQUIRE(!space.find(twin) && !space.release(twin, ReleaseRule::Detach));
        REQUIRE(!space.releaseStack(other));
        REQUIRE(unchanged(before, space));

        REQUIRE(space.release(block, ReleaseRule::HeapFree) && !space.find(block));
        REQUIRE(space.releaseStack(thread) && !stackOf(space, thread));
        REQUIRE(space.release(host, ReleaseRule::Detach) && !space.find(host));
        REQUIRE(space.allocations().size() == 1 &&
                sameRecord(space.allocations().front(), recordAt(before, managed.base)));
    }

    void testIdentityScope() {
        struct Observed {
            std::vector<uint64_t> issued;
            uint64_t claim;
        };

        // The same operations in a fresh address space, with fresh storage each time.
        const auto run = [] {
            WritableImage image(0x1000);
            const auto range = addressRange(0x3000);
            StackStorage storage(0x5000);
            Thread thread;
            AddressSpace space;
            Observed observed{};
            REQUIRE(space.publish(external(image.image),
                                  {storage.stack, thread, AllocationOwner::Host}) == FORGE_RT_OK);
            thread.stack = storage.stack;
            observed.issued = identities(space);
            REQUIRE(space.releaseStack(thread));
            REQUIRE(space.publish(external(range)) == FORGE_RT_OK);
            observed.issued.push_back(space.find(range)->id.value);
            observed.claim = image.claim;
            return observed;
        };

        const auto first = run();

        // Threads and claims draw on the process-wide token counter. Identities do not.
        const auto instance = createInstance();
        createThread(instance.get());
        createThread(instance.get());
        const auto second = run();
        REQUIRE(first.claim != 0 && second.claim != 0 && first.claim != second.claim);
        REQUIRE(first.issued == second.issued && first.issued.size() == 3);
    }

    void testRejectedPublication() {
        WritableImage live(0x1000);
        AddressSpace space;
        REQUIRE(space.publish(external(live.image)) == FORGE_RT_OK);
        const auto occurrence = live.claim;
        REQUIRE(occurrence != 0);
        const auto before = copyRecords(space);
        std::array<uint8_t, 16> bytes{};
        uint64_t pending = 0, foreign = 77;

        const forge_rt_image_region unclaimed{0x3000, 16, bytes.data(), readWrite, nullptr};
        const forge_rt_image invalid{0x3000, extent, &unclaimed, 1};
        REQUIRE(space.publish(external(invalid)) == FORGE_RT_INVALID_ARGUMENT);

        const forge_rt_image_region tail{0x10f0, 16, bytes.data(), readWrite, &pending};
        const forge_rt_image overlapping{0x10f0, extent, &tail, 1};
        REQUIRE(space.publish(external(overlapping)) == FORGE_RT_MAPPING_CONFLICT);

        // Another occurrence holds one of the two claim words. Neither is taken.
        const forge_rt_image_region contended[]{
            {0x3000, 8, bytes.data(), readWrite, &pending},
            {0x3008, 8, bytes.data() + 8, readWrite, &foreign},
        };
        const forge_rt_image claimed{0x3000, extent, contended, std::size(contended)};
        REQUIRE(space.publish(external(claimed)) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(pending == 0 && foreign == 77);

        // Combined admission: a valid image with a colliding stack publishes neither.
        const forge_rt_image_region fresh{0x3000, 16, bytes.data(), readWrite, &pending};
        const forge_rt_image admitted{0x3000, extent, &fresh, 1};
        StackStorage onLive(0x1080), onAdmitted(0x3040), clear(0x5000);
        Thread thread;

        for (const auto *storage : {&onLive, &onAdmitted}) {
            const auto status =
                space.publish(external(admitted), {storage->stack, thread, AllocationOwner::Host});
            REQUIRE(status == FORGE_RT_MAPPING_CONFLICT);
            REQUIRE(pending == 0 && !space.find(admitted) && !stackOf(space, thread));
        }

        REQUIRE(unchanged(before, space) && live.claim == occurrence);

        // No rejection consumed an identity: the retry matches a space that saw none.
        REQUIRE(space.publish(external(admitted), {clear.stack, thread, AllocationOwner::Host}) ==
                FORGE_RT_OK);
        REQUIRE(pending != 0 && space.allocations().size() == 3);

        const auto first = addressRange(0x1000), second = addressRange(0x3000);
        Thread controlThread;
        AddressSpace control;
        REQUIRE(control.publish(external(first)) == FORGE_RT_OK);
        REQUIRE(control.publish(external(second), {clear.stack, controlThread,
                                                   AllocationOwner::Host}) == FORGE_RT_OK);
        REQUIRE(identities(space) == identities(control));
    }

    void testIdentityExhaustion() {
        const auto attached = addressRange(0x1000), next = addressRange(0x7000);
        WritableImage writable(0x3000);
        StackStorage storage(0x5000);
        Thread thread;
        const StackPublication activation{storage.stack, thread, AllocationOwner::Host};
        AddressSpace space;
        REQUIRE(space.publish(external(attached)) == FORGE_RT_OK);
        const auto before = copyRecords(space);

        // No identity is left. Nothing is published and the backing stays unclaimed.
        AddressSpaceTestAccess::leaveIdentities(space, 0);
        REQUIRE(space.publish(external(writable.image)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(space.publish(external(attached), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(writable.claim == 0 && unchanged(before, space));

        // A repeated live registration needs none.
        REQUIRE(space.publish(external(attached)) == FORGE_RT_OK && unchanged(before, space));

        // One identity cannot admit an image together with its stack.
        AddressSpaceTestAccess::leaveIdentities(space, 1);
        REQUIRE(space.publish(external(writable.image), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(writable.claim == 0 && unchanged(before, space));

        // The image alone takes the last identity. The sequence then ends without wrapping.
        REQUIRE(space.publish(external(writable.image)) == FORGE_RT_OK);
        const auto last = space.find(writable.image)->id;
        const auto held = writable.claim;
        REQUIRE(last.value == std::numeric_limits<uint64_t>::max() && held != 0);
        REQUIRE(space.find(attached)->id == before.front().id);
        const auto full = copyRecords(space);
        REQUIRE(space.publish(external(next)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(space.publish(external(attached), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(unchanged(full, space) && !space.find(next) && !stackOf(space, thread));

        // Neither removal nor retirement returns an identity or resets the claim.
        REQUIRE(space.release(writable.image, ReleaseRule::Detach));
        REQUIRE(space.publish(external(next)) == FORGE_RT_RESOURCE_EXHAUSTED);
        space.retire();
        REQUIRE(space.publish(external(next)) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(space.allocations().empty() && writable.claim == held);
    }

    void testExhaustedAdmission() {
        const auto instance = createInstance();
        const auto thread = createThread(instance.get());
        WritableImage image(0x1000);
        StackStorage storage(0x5000);

        {
            const std::lock_guard lock(instance->mutex);
            AddressSpaceTestAccess::leaveIdentities(instance->addressSpace, 1);
        }

        // Entry reports exhaustion before it claims, publishes or activates the thread.
        forge_rt_invocation_token invocation = 91, current = 92;
        REQUIRE(forge_rt_enter(instance.get(), thread, &image.image, &storage.stack, &invocation) ==
                FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(invocation == 91 && image.claim == 0 && snapshot(*instance).empty());
        REQUIRE(forge_rt_current_invocation(instance.get(), thread, &current) ==
                    FORGE_RT_INVALID_INVOCATION &&
                current == 92);

        REQUIRE(forge_rt_enter(instance.get(), thread, &image.image, nullptr, &invocation) ==
                FORGE_RT_OK);
        REQUIRE(snapshot(*instance).size() == 1 && image.claim != 0);
        REQUIRE(forge_rt_leave(instance.get(), thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_enter(instance.get(), thread, &image.image, &storage.stack, &invocation) ==
                FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(snapshot(*instance).size() == 1);
        REQUIRE(forge_rt_detach_image(instance.get(), &image.image) == FORGE_RT_OK);
    }

    void testLifecyclePreserved() {
        const auto instance = createInstance();
        const auto thread = createThread(instance.get());
        WritableImage image(0x1000);
        StackStorage storage(0x5000);
        forge_rt_invocation_token invocation = 0;
        REQUIRE(forge_rt_enter(instance.get(), thread, &image.image, &storage.stack, &invocation) ==
                FORGE_RT_OK);
        const auto held = image.claim;
        const auto executing = snapshot(*instance);
        REQUIRE(held != 0 && executing.size() == 2);

        // An executing image stays attached, with its identity and its stack.
        REQUIRE(forge_rt_detach_image(instance.get(), &image.image) == FORGE_RT_BUSY);
        REQUIRE(forge_rt_register_image(instance.get(), &image.image) == FORGE_RT_OK);
        REQUIRE(unchanged(executing, *instance));

        REQUIRE(forge_rt_leave(instance.get(), thread, invocation) == FORGE_RT_OK);
        REQUIRE(forge_rt_detach_image(instance.get(), &image.image) == FORGE_RT_OK);
        REQUIRE(snapshot(*instance).empty());

        // The claim outlives the allocation, so the written backing cannot be published again.
        REQUIRE(image.claim == held);
        REQUIRE(forge_rt_register_image(instance.get(), &image.image) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(forge_rt_detach_image(instance.get(), &image.image) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(snapshot(*instance).empty() && image.claim == held);
    }

    constexpr uint64_t managedBase = 0x400000;
    constexpr uint8_t literal[4]{'t', 'e', 's', 't'};
    constexpr forge_rt_backing managedBackings[]{
        {8, nullptr, nullptr, 0}, {16, nullptr, nullptr, 0}, {4, literal, nullptr, 0}};
    constexpr forge_rt_region_template managedRows[]{
        {managedBase, 8, 0, 0, FORGE_RT_READ},
        {managedBase + 0x20, 16, 1, 0, readWrite},
        {managedBase + 0x40, 4, 2, 0, FORGE_RT_READ},
    };

    struct ManagedObservation {
        std::vector<std::pair<AllocationKind, uint64_t>> issued;
        std::vector<uint64_t> heapAddresses;

        bool operator==(const ManagedObservation &) const = default;
    };

    ManagedObservation *managedObservation = nullptr;

    void returnToHost(forge_rt_execution *execution) {
        execution->result = {FORGE_RT_RETURNED, FORGE_RT_OK, 42, {}, 0};
    }

    const Allocation &only(const std::vector<Allocation> &records, AllocationKind kind) {
        const auto matches = [&](const auto &record) { return record.kind == kind; };
        REQUIRE(std::ranges::count_if(records, matches) == 1);
        return *std::ranges::find_if(records, matches);
    }

    void checkPreparedAllocations(const forge_rt_execution &execution) {
        auto &instance = *execution.instance;
        const auto &windows = *instance.windows;
        const auto records = snapshot(instance);
        REQUIRE(records.size() == 5 && distinctIdentities(records));
        constexpr auto occurrence = AllocationOwner::Occurrence;

        // Three rows over three backings are one allocation.
        const auto &image = only(records, AllocationKind::ManagedImage);
        REQUIRE(image.base == managedBase && image.size == extent && !image.stackOwner);
        REQUIRE(image.image->regions == execution.regions && image.image->count == 3);
        REQUIRE(
            classified(image, AllocationKind::ManagedImage, occurrence, ReleaseRule::Retirement));

        const auto &parameters = only(records, AllocationKind::ProcessParameters);
        REQUIRE(parameters.image == &windows.mapping);
        REQUIRE(classified(parameters, AllocationKind::ProcessParameters, occurrence,
                           ReleaseRule::Retirement));

        const auto &files = only(records, AllocationKind::CrtStreamStorage);
        REQUIRE(files.image == &windows.streams->mapping);
        REQUIRE(classified(files, AllocationKind::CrtStreamStorage, occurrence,
                           ReleaseRule::Retirement));

        // The service address range reserves guest addresses and lends no bytes.
        const auto &imports = only(records, AllocationKind::ImportAddresses);
        REQUIRE(imports.image->count == 0 && !imports.image->regions && imports.size != 0);
        REQUIRE(classified(imports, AllocationKind::ImportAddresses, occurrence,
                           ReleaseRule::Retirement));

        const auto &stack = only(records, AllocationKind::ActiveStack);
        REQUIRE(stack.base == FORGE_RT_STACK_BASE && stack.size == FORGE_RT_STACK_SIZE);
        REQUIRE(!stack.image && stack.stackOwner);
        REQUIRE(classified(stack, AllocationKind::ActiveStack, occurrence, ReleaseRule::Leave));
    }

    void observeManagedAllocations(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        checkPreparedAllocations(*execution);
        const auto prepared = snapshot(*instance);

        constexpr uint64_t size = 24;
        uint64_t address = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, size, &address) == FORGE_RT_OK && address);
        const auto allocated = snapshot(*instance);
        const auto &block = only(allocated, AllocationKind::HeapBlock);
        REQUIRE(block.base == address && block.image == &instance->heap.at(address).image);
        REQUIRE(block.image->count == 1 && allocated.size() == prepared.size() + 1);
        REQUIRE(classified(block, AllocationKind::HeapBlock, AllocationOwner::Heap,
                           ReleaseRule::HeapFree));
        REQUIRE(distinctIdentities(allocated));

        // Detach is not how a block or an occurrence allocation leaves the index.
        const auto &image = only(allocated, AllocationKind::ManagedImage);

        {
            const std::lock_guard lock(instance->mutex);
            auto &space = instance->addressSpace;
            REQUIRE(!space.release(*block.image, ReleaseRule::Detach));
            REQUIRE(!space.release(*image.image, ReleaseRule::Detach));
            REQUIRE(!space.release(*image.image, ReleaseRule::HeapFree));
        }

        REQUIRE(unchanged(allocated, *instance));

        // Free removes only the block. The same VA then names a new allocation.
        REQUIRE(forge_rt_msvcrt_free(instance, thread, address) == FORGE_RT_OK);
        REQUIRE(unchanged(prepared, *instance) && instance->heap.empty());
        uint64_t reused = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, size, &reused) == FORGE_RT_OK);
        REQUIRE(reused == address);
        const auto reallocated = snapshot(*instance);
        const auto fresh = only(reallocated, AllocationKind::HeapBlock).id;
        REQUIRE(fresh != block.id && distinctIdentities(reallocated));

        // A later stream buffer is stream storage of the same occurrence.
        uint64_t files = 0, written = 0;
        forge_rt_memory_fault fault{};
        REQUIRE(forge_rt_msvcrt_iob_func(instance, thread, &files) == FORGE_RT_OK);
        REQUIRE(forge_rt_msvcrt_fwrite(instance, thread, managedBase + 0x40, 1, 1, files + 96,
                                       &written, &fault) == FORGE_RT_OK &&
                written == 1);
        const auto buffered = snapshot(*instance);
        const auto *buffer = &instance->windows->streams->buffers[2]->mapping;
        const auto &storage = recordAt(buffered, buffer->base);
        REQUIRE(buffered.size() == reallocated.size() + 1 && storage.image == buffer);
        REQUIRE(classified(storage, AllocationKind::CrtStreamStorage, AllocationOwner::Occurrence,
                           ReleaseRule::Retirement));
        REQUIRE(distinctIdentities(buffered));
        REQUIRE(std::ranges::find(buffered, block.id, &Allocation::id) == buffered.end());

        auto &observed = *managedObservation;

        for (const auto &record : buffered) {
            observed.issued.emplace_back(record.kind, record.id.value);
        }

        std::ranges::sort(observed.issued, {}, &std::pair<AllocationKind, uint64_t>::second);
        observed.heapAddresses = {address, reused};
        returnToHost(execution);
    }

    void exhaustHeapIdentities(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        const auto &windows = *instance->windows;
        const auto before = snapshot(*instance);
        const auto hint = instance->nextHeapAddress;
        const auto usage = windows.heapUsage;

        {
            const std::lock_guard lock(instance->mutex);
            AddressSpaceTestAccess::leaveIdentities(instance->addressSpace, 0);
        }

        // No identity is left for the block. Its storage is released and placement is kept.
        uint64_t address = 91;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, 24, &address) ==
                FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(address == 91 && instance->heap.empty() && instance->nextHeapAddress == hint);
        REQUIRE(windows.heapUsage == usage && unchanged(before, *instance));
        returnToHost(execution);
    }

    // The standard streams are captured at registration. Keep the test's own output clean.
    class RedirectedOutput {
      public:
        RedirectedOutput() : file(std::tmpfile()), savedOut(dup(1)), savedError(dup(2)) {
            REQUIRE(file && savedOut >= 0 && savedError >= 0);
            REQUIRE(dup2(fileno(file), 1) == 1 && dup2(fileno(file), 2) == 2);
        }

        RedirectedOutput(const RedirectedOutput &) = delete;
        RedirectedOutput &operator=(const RedirectedOutput &) = delete;

        ~RedirectedOutput() {
            REQUIRE(dup2(savedOut, 1) == 1 && close(savedOut) == 0);
            REQUIRE(dup2(savedError, 2) == 2 && close(savedError) == 0);
            REQUIRE(std::fclose(file) == 0);
        }

      private:
        std::FILE *file;
        int savedOut, savedError;
    };

    void runManaged(void (*entry)(forge_rt_execution *)) {
        constexpr forge_rt_import imports[]{{"msvcrt.dll", "fwrite"}};
        const forge_rt_function_import binding{0, {"kernel32.dll", "GetLastError"}};
        const forge_rt_function_import_artifact artifact{
            {{{FORGE_RT_FUNCTION_IMPORT_ARTIFACT_VERSION, managedBase, extent, 8, 8,
               managedBackings, std::size(managedBackings), managedRows, std::size(managedRows),
               imports, std::size(imports), entry},
              "allocations.exe"},
             nullptr,
             0},
            &binding,
            1};
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);

        {
            const RedirectedOutput redirected;
            REQUIRE(forge_rt_process_register(process, &artifact.crt.named.artifact) ==
                    FORGE_RT_OK);
        }

        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);
    }

    void testManagedAllocations() {
        ManagedObservation first, second;
        managedObservation = &first;
        runManaged(observeManagedAllocations);

        // A second occurrence repeats the sequence after unrelated tokens were issued.
        const auto instance = createInstance();
        createThread(instance.get());
        managedObservation = &second;
        runManaged(observeManagedAllocations);
        managedObservation = nullptr;
        REQUIRE(first.issued.size() == 7 && first == second);

        runManaged(exhaustHeapIdentities);
    }

    void testOccurrenceRetirement() {
        const forge_rt_artifact artifact{FORGE_RT_ARTIFACT_VERSION,
                                         managedBase,
                                         extent,
                                         8,
                                         8,
                                         managedBackings,
                                         std::size(managedBackings),
                                         managedRows,
                                         std::size(managedRows),
                                         nullptr,
                                         0,
                                         returnToHost};
        ProcessImage image(artifact);
        REQUIRE(image.prepare() == FORGE_RT_OK);
        REQUIRE(image.reserveImportAddresses(4096, 16) == FORGE_RT_OK);
        image.reservePrimaryStackSlot();
        const auto &space = image.instance.addressSpace;
        const auto imports = image.functionAddresses;
        const std::array claims{image.backings[0].claim, image.backings[1].claim};
        REQUIRE(space.allocations().size() == 2 && claims[0] != 0 && claims[1] != 0);
        REQUIRE(space.find(image.functionAddresses)->kind == AllocationKind::ImportAddresses);

        // Rollback and close empty the index while the occurrence still owns every
        // descriptor, stack and claim word that the records borrowed.
        image.retire();
        REQUIRE(space.allocations().empty() && !space.find(image.functionAddresses));
        REQUIRE(image.backings[0].claim == claims[0] && image.backings[1].claim == claims[1]);
        REQUIRE(image.functionAddresses.base == imports.base &&
                image.functionAddresses.size == imports.size);
        REQUIRE(image.execution.stack.bytes == image.execution.bytes.data());
    }
} // namespace

void testRuntimeAddressSpace() {
    testHostClassification();
    testIdentityStability();
    testIdempotentRegistration();
    testRemovalAndReuse();
    testReleaseRules();
    testIdentityScope();
    testRejectedPublication();
    testIdentityExhaustion();
    testExhaustedAdmission();
    testLifecyclePreserved();
    testManagedAllocations();
    testOccurrenceRetirement();
}
