#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/process_image.h"
#include "../support/address_space_test_access.h"
#include <forge/msvcrt_process.h>
#include <forge/process.h>
#include <forge/service_signature.h>

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <iterator>
#include <limits>
#include <memory>
#include <mutex>
#include <unistd.h>
#include <utility>
#include <vector>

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
               left.stackOwner == right.stackOwner && left.facts == right.facts &&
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

    bool sameBacking(const Backing &left, const Backing &right) {
        return left.id == right.id && left.kind == right.kind && left.owner == right.owner &&
               left.bytes == right.bytes && left.size == right.size &&
               left.alignment == right.alignment && left.claim == right.claim &&
               left.allocation == right.allocation;
    }

    bool sameView(const View &left, const View &right) {
        return left.start == right.start && left.size == right.size &&
               left.backing == right.backing && left.offset == right.offset &&
               left.permissions == right.permissions && left.bytes == right.bytes;
    }

    // Every record of an address space.
    struct Records {
        std::vector<Allocation> allocations;
        std::vector<Backing> backings;
        std::vector<View> views;
    };

    Records copyAll(const AddressSpace &space) {
        const auto backings = space.backings();
        const auto views = space.views();
        return {
            copyRecords(space), {backings.begin(), backings.end()}, {views.begin(), views.end()}};
    }

    bool unchanged(const Records &before, const AddressSpace &space) {
        return unchanged(before.allocations, space) &&
               std::ranges::equal(before.backings, space.backings(), sameBacking) &&
               std::ranges::equal(before.views, space.views(), sameView);
    }

    std::vector<uint64_t> backingIdentities(const AddressSpace &space) {
        std::vector<uint64_t> values;

        for (const auto &backing : space.backings()) {
            values.push_back(backing.id.value);
        }

        return values;
    }

    // Views are ordered and disjoint, and backing records ascend by identity.
    bool ordered(const AddressSpace &space) {
        const auto overlapping = [](const View &left, const View &right) {
            return right.start - left.start < left.size;
        };
        const auto descending = [](const Backing &left, const Backing &right) {
            return left.id.value >= right.id.value;
        };
        return std::ranges::is_sorted(space.views(), {}, &View::start) &&
               std::ranges::adjacent_find(space.views(), overlapping) == space.views().end() &&
               std::ranges::adjacent_find(space.backings(), descending) == space.backings().end();
    }

    // The view that starts at this guest address.
    const View &viewAt(const AddressSpace &space, uint64_t start) {
        const auto views = space.views();
        const auto found = std::ranges::find(views, start, &View::start);
        REQUIRE(found != views.end());
        return *found;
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
            REQUIRE(record.image == image && !record.stackOwner && !record.facts);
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
        REQUIRE(space.retire() == FORGE_RT_OK);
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
        REQUIRE(space.retire() == FORGE_RT_OK);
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

    void testBorrowedRows() {
        // A host lends two rows of one array and a third over the first row's bytes again.
        std::array<uint8_t, 16> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region rows[]{
            {0x1000, 8, bytes.data(), FORGE_RT_READ, nullptr},
            {0x1008, 8, bytes.data() + 8, readWrite, &claim},
            {0x1010, 8, bytes.data(), FORGE_RT_READ, nullptr},
        };
        const forge_rt_image image{0x1000, extent, rows, std::size(rows)};
        AddressSpace space;
        REQUIRE(space.publish(external(image)) == FORGE_RT_OK);
        const auto &allocation = *space.find(image);
        const auto views = space.views(allocation);
        REQUIRE(views.size() == std::size(rows) && space.backings().size() == std::size(rows));
        REQUIRE(claim != 0 && ordered(space));

        // Each row is a record of exactly its lent range. Equal pointers establish nothing.
        for (size_t i = 0; i < views.size(); ++i) {
            const auto &row = rows[i];
            const auto &view = views[i];
            const auto *backing = space.backing(view.backing);
            REQUIRE(backing && backing->kind == BackingKind::BorrowedExternal &&
                    backing->owner == StorageOwner::Host && backing->allocation == allocation.id);
            REQUIRE(backing->bytes == row.bytes && backing->size == row.size &&
                    backing->alignment == 1 && backing->claim == row.claim);
            REQUIRE(view.start == row.start && view.size == row.size && view.offset == 0 &&
                    view.permissions == row.permissions && view.bytes == row.bytes);
            REQUIRE(!establishesCongruence(*backing, view));
        }

        REQUIRE(views[0].backing != views[2].backing);
    }

    void testBackingStability() {
        constexpr uint64_t stride = 0x1000, middle = 64 * stride;
        WritableImage anchor(middle);
        AddressSpace space;
        REQUIRE(space.publish(external(anchor.image)) == FORGE_RT_OK);
        const auto anchored = space.views(*space.find(anchor.image));
        REQUIRE(anchored.size() == 1);
        const auto view = anchored.front();
        std::vector<std::unique_ptr<WritableImage>> neighbors;
        std::vector<uint64_t> issued{view.backing.value};

        // Insertions on both sides shift the anchor's view and grow every record vector.
        for (size_t i = 0; i < 48; ++i) {
            const auto distance = (i / 2 + 1) * stride;
            const auto base = i % 2 ? middle + distance : middle - distance;
            const auto &neighbor = *neighbors.emplace_back(std::make_unique<WritableImage>(base));
            REQUIRE(space.publish(external(neighbor.image)) == FORGE_RT_OK);

            const auto views = space.views(*space.find(anchor.image));
            const auto *backing = space.backing(view.backing);
            REQUIRE(views.size() == 1 && sameView(views.front(), view));
            REQUIRE(backing && backing->bytes == anchor.bytes.data() &&
                    backing->claim == &anchor.claim);

            const auto added = viewAt(space, base).backing.value;
            REQUIRE(added != 0 && std::ranges::find(issued, added) == issued.end());
            issued.push_back(added);
        }

        REQUIRE(space.views().size() == issued.size() && space.backings().size() == issued.size());
        REQUIRE(ordered(space));
    }

    void testBackingReplacement() {
        std::array<uint8_t, 16> bytes{};
        const forge_rt_image_region row{0x1000, bytes.size(), bytes.data(), FORGE_RT_READ, nullptr};
        const forge_rt_image image{0x1000, extent, &row, 1};
        StackStorage storage(0x5000);
        Thread thread;
        const StackPublication activation{storage.stack, thread, AllocationOwner::Host};
        AddressSpace space;
        std::vector<uint64_t> issued;

        // The backing behind the view at this address must be one never issued before.
        const auto fresh = [&](uint64_t start) {
            const auto id = viewAt(space, start).backing;
            REQUIRE(id.value != 0 && std::ranges::find(issued, id.value) == issued.end());
            issued.push_back(id.value);
            return id;
        };

        REQUIRE(space.publish(external(image), activation) == FORGE_RT_OK);
        thread.stack = storage.stack;
        const auto lent = fresh(row.start);
        const auto stack = fresh(storage.stack.base);
        const auto *record = space.backing(stack);
        REQUIRE(record && record->kind == BackingKind::BorrowedExternal &&
                record->owner == StorageOwner::Host && !record->claim);
        REQUIRE(record->bytes == storage.bytes.data() && record->size == storage.bytes.size());

        // Leave retires the stack's view and backing. Re-entry lends the same bytes anew.
        REQUIRE(space.releaseStack(thread));
        REQUIRE(!space.backing(stack) && space.views().size() == 1 && space.backing(lent));
        REQUIRE(space.publish(external(image), activation) == FORGE_RT_OK);
        REQUIRE(viewAt(space, row.start).backing == lent);
        fresh(storage.stack.base);

        // Detach retires the image's records. The same descriptor registered again is new.
        REQUIRE(space.releaseStack(thread) && space.release(image, ReleaseRule::Detach));
        REQUIRE(space.views().empty() && space.backings().empty() && !space.backing(lent));
        REQUIRE(space.publish(external(image)) == FORGE_RT_OK);
        fresh(row.start);

        // Retirement ends the records, not the identity sequence.
        REQUIRE(space.retire() == FORGE_RT_OK);
        REQUIRE(space.views().empty() && space.backings().empty());
        REQUIRE(space.publish(external(image)) == FORGE_RT_OK);
        fresh(row.start);
    }

    void testIdempotentBackings() {
        WritableImage image(0x1000);
        StackStorage storage(0x5000);
        Thread thread;
        AddressSpace space;
        REQUIRE(space.publish(external(image.image)) == FORGE_RT_OK);
        const auto before = copyAll(space);
        const auto held = image.claim;
        REQUIRE(before.backings.size() == 1 && before.views.size() == 1);

        // A repeated registration adds no record and consumes no backing identity.
        REQUIRE(space.publish(external(image.image)) == FORGE_RT_OK);
        REQUIRE(space.publish(external(image.image)) == FORGE_RT_OK);
        REQUIRE(unchanged(before, space) && image.claim == held);

        // Entry of the attached image adds the stack's backing and view alone.
        REQUIRE(space.publish(external(image.image),
                              {storage.stack, thread, AllocationOwner::Host}) == FORGE_RT_OK);
        thread.stack = storage.stack;
        const auto backings = space.backings();
        REQUIRE(backings.size() == 2 && sameBacking(backings[0], before.backings[0]));
        REQUIRE(backings[1].id.value == backings[0].id.value + 1 && image.claim == held);
        REQUIRE(sameView(viewAt(space, image.row.start), before.views[0]));
    }

    // Storage whose type contract guarantees the congruence modulus.
    struct alignas(congruenceModulus) AlignedStorage {
        std::array<uint8_t, 32> bytes;
    };

    BackingSource privateSource(const AlignedStorage &storage, uint64_t *claim) {
        return BackingSource::of(std::span(storage.bytes), BackingKind::AnonymousPrivate,
                                 StorageOwner::Occurrence, claim);
    }

    // An internal owner's descriptor: two rows over one object, the second a read-only alias two
    // bytes in, and a third row eight bytes into another object.
    struct InternalImage {
        InternalImage()
            : rows{{{0x2000, 8, first.bytes.data(), readWrite, &claim},
                    {0x2008, 4, first.bytes.data() + 2, FORGE_RT_READ, &claim},
                    {0x2010, 8, second.bytes.data() + 8, FORGE_RT_READ, nullptr}}},
              image{0x2000, extent, rows.data(), rows.size()} {}

        InternalImage(const InternalImage &) = delete;
        InternalImage &operator=(const InternalImage &) = delete;

        forge_rt_status publish(AddressSpace &space, BackingLayout layout) const {
            return space.publish({image, AllocationKind::ProcessParameters,
                                  AllocationOwner::Occurrence, ReleaseRule::Retirement, nullptr,
                                  layout});
        }

        AlignedStorage first{}, second{}, unviewed{};
        uint64_t claim = 0;
        std::array<forge_rt_image_region, 3> rows;
        forge_rt_image image;
    };

    void testInternalLayouts() {
        InternalImage internal;
        const BackingSource sources[]{privateSource(internal.first, &internal.claim),
                                      privateSource(internal.second, nullptr),
                                      privateSource(internal.unviewed, nullptr)};
        const RowPlacement placements[]{{0, 0}, {0, 2}, {1, 8}};
        AddressSpace space;
        const auto before = copyAll(space);

        // An inconsistent layout is a runtime defect. It changes nothing and claims nothing.
        const auto rejected = [&](std::span<const BackingSource> layoutSources,
                                  std::span<const RowPlacement> layoutPlacements) {
            REQUIRE(internal.publish(space, {layoutSources, layoutPlacements}) ==
                    FORGE_RT_INTERNAL_ERROR);
            REQUIRE(unchanged(before, space) && internal.claim == 0);
        };

        rejected({}, {}); // Rows of an internal owner need a layout.
        internal.rows[0].permissions = FORGE_RT_READ | FORGE_RT_EXECUTE;
        rejected({}, {}); // An executable claim does not turn an internal defect into host input.
        internal.rows[0].permissions = readWrite;
        rejected(sources, std::span(placements).first(2));
        const RowPlacement outside[]{{0, 0}, {0, 2}, {3, 8}};
        const RowPlacement wrapping[]{{0, 0}, {0, UINT64_MAX - 1}, {1, 8}};
        const RowPlacement overrunning[]{{0, 0}, {0, 2}, {1, 28}};
        const RowPlacement misplaced[]{{0, 0}, {0, 3}, {1, 8}};

        for (const auto placement : {std::span(outside), std::span(wrapping),
                                     std::span(overrunning), std::span(misplaced)}) {
            rejected(sources, placement);
        }

        // Each row must carry the claim word of its source, and each source must be valid.
        auto broken = std::to_array(sources);
        broken[0].claim = nullptr;
        rejected(broken, placements);

        for (const auto invalid : {0, 1, 2}) {
            broken = std::to_array(sources);
            auto &source = broken[2];
            source.bytes = invalid == 0 ? nullptr : source.bytes;
            source.size = invalid == 1 ? 0 : source.size;
            source.alignment = invalid == 2 ? 3 : source.alignment;
            rejected(broken, placements);
        }

        // Every source is one record, viewed or not, in source order. Aliases share theirs.
        REQUIRE(internal.publish(space, {sources, placements}) == FORGE_RT_OK);
        REQUIRE(space.find(internal.image)->id.value == 1 && internal.claim != 0);
        REQUIRE((backingIdentities(space) == std::vector<uint64_t>{1, 2, 3}));
        const auto views = space.views();
        REQUIRE(views.size() == 3 && views[0].backing == views[1].backing);
        REQUIRE(views[1].offset == 2 && views[1].bytes == internal.rows[1].bytes);
        REQUIRE(views[2].backing.value == 2 && views[2].offset == 8);

        for (size_t i = 0; i < std::size(sources); ++i) {
            const auto &backing = space.backings()[i];
            REQUIRE(backing.bytes == sources[i].bytes && backing.size == 32 &&
                    backing.alignment == 1 && backing.claim == sources[i].claim);
            REQUIRE(backing.kind == BackingKind::AnonymousPrivate &&
                    backing.owner == StorageOwner::Occurrence);
        }
    }

    void testCongruence() {
        AlignedStorage storage{};
        const forge_rt_image_region rows[]{
            {0x3000, 8, storage.bytes.data(), FORGE_RT_READ, nullptr},
            {0x3010, 4, storage.bytes.data() + 2, FORGE_RT_READ, nullptr},
            {0x3028, 4, storage.bytes.data() + 8, FORGE_RT_READ, nullptr},
        };
        const forge_rt_image image{0x3000, extent, rows, std::size(rows)};
        const RowPlacement placements[]{{0, 0}, {0, 2}, {0, 8}};

        // The same bytes, lent once as an aligned object and once as untyped octets.
        const auto aligned = BackingSource::of(
            std::span(&storage, 1), BackingKind::AnonymousPrivate, StorageOwner::Occurrence);
        const auto octets = BackingSource::of(
            std::span(storage.bytes), BackingKind::AnonymousPrivate, StorageOwner::Occurrence);
        REQUIRE(aligned.alignment == congruenceModulus && octets.alignment == 1);

        for (const auto &source : {aligned, octets}) {
            AddressSpace space;
            REQUIRE(space.publish({image,
                                   AllocationKind::ProcessParameters,
                                   AllocationOwner::Occurrence,
                                   ReleaseRule::Retirement,
                                   nullptr,
                                   {{&source, 1}, placements}}) == FORGE_RT_OK);
            const auto &backing = space.backings().front();
            const auto views = space.views();
            REQUIRE(backing.alignment == source.alignment && views.size() == 3);

            // A guaranteed canonical start makes a view congruent only at a matching offset.
            const bool guaranteed = source.alignment == congruenceModulus;
            REQUIRE(establishesCongruence(backing, views[0]) == guaranteed);
            REQUIRE(!establishesCongruence(backing, views[1]));
            REQUIRE(establishesCongruence(backing, views[2]) == guaranteed);
        }
    }

    uint64_t nativePhase(const void *bytes) {
        return reinterpret_cast<uintptr_t>(bytes) % congruenceModulus;
    }

    // One writable row at a 16-byte-aligned guest start, lent by an internal owner from one
    // source. The source and the row's backing-relative offset vary per case.
    struct DeclaredImage {
        DeclaredImage(const uint8_t *start, uint64_t offset)
            : row{0x4000, 8, start, readWrite, &claim}, image{0x4000, extent, &row, 1},
              placement{0, offset} {}

        DeclaredImage(const DeclaredImage &) = delete;
        DeclaredImage &operator=(const DeclaredImage &) = delete;

        forge_rt_status publish(AddressSpace &space, const BackingSource &source) const {
            return space.publish({image,
                                  AllocationKind::ProcessParameters,
                                  AllocationOwner::Occurrence,
                                  ReleaseRule::Retirement,
                                  nullptr,
                                  {{&source, 1}, {&placement, 1}}});
        }

        uint64_t claim = 0;
        forge_rt_image_region row;
        forge_rt_image image;
        RowPlacement placement;
    };

    void testDeclaredAlignment() {
        AlignedStorage storage{};
        const auto *aligned = storage.bytes.data();
        const auto *shifted = aligned + 1;
        REQUIRE(nativePhase(aligned) == 0 && nativePhase(shifted) == 1);
        const auto source = [](const uint8_t *start, uint64_t alignment, uint64_t *claim) {
            return BackingSource{.bytes = start,
                                 .size = 31,
                                 .kind = BackingKind::AnonymousPrivate,
                                 .owner = StorageOwner::Occurrence,
                                 .alignment = alignment,
                                 .claim = claim};
        };

        WritableImage neighbor(0x1000);
        AddressSpace space;
        REQUIRE(space.publish(external(neighbor.image)) == FORGE_RT_OK);
        const auto before = copyAll(space);
        const auto held = neighbor.claim;

        // Each layout is otherwise consistent: the row lends exactly the source's bytes at its
        // offset, with the source's claim word. Only the declared alignment is wrong.
        const auto rejected = [&](DeclaredImage &declared, const BackingSource &candidate) {
            REQUIRE(declared.publish(space, candidate) == FORGE_RT_INTERNAL_ERROR);
            REQUIRE(unchanged(before, space) && !space.find(declared.image));
            REQUIRE(declared.claim == 0 && neighbor.claim == held);
        };

        // The native start has phase 1 modulo 16, the guest view starts on a multiple of 16 and
        // its offset is zero. Accepting a 16-byte declaration would make the view congruent by
        // contract. A smaller power of two is contradicted the same way.
        DeclaredImage contradicted(shifted, 0);

        for (const auto alignment : std::to_array<uint64_t>({2, 8, 16})) {
            rejected(contradicted, source(shifted, alignment, &contradicted.claim));
        }

        // A declaration that is not a power of two is invalid at any start.
        DeclaredImage satisfied(shifted, 1);

        for (const auto alignment : std::to_array<uint64_t>({0, 3, 24})) {
            rejected(contradicted, source(shifted, alignment, &contradicted.claim));
            rejected(satisfied, source(aligned, alignment, &satisfied.claim));
        }

        // A satisfied 16-byte declaration is recorded as declared. The offset puts the view out
        // of phase, so the record still establishes no congruence for it.
        REQUIRE(satisfied.publish(space, source(aligned, congruenceModulus, &satisfied.claim)) ==
                FORGE_RT_OK);
        const auto &view = viewAt(space, satisfied.row.start);
        const auto *record = space.backing(view.backing);
        REQUIRE(satisfied.claim != 0 && record && record->bytes == aligned);
        REQUIRE(record->alignment == congruenceModulus && view.offset == 1 &&
                view.bytes == shifted && !establishesCongruence(*record, view));

        // The rejections consumed neither an allocation nor a backing identity.
        WritableImage controlNeighbor(0x1000);
        DeclaredImage controlImage(shifted, 1);
        AddressSpace control;
        REQUIRE(control.publish(external(controlNeighbor.image)) == FORGE_RT_OK);
        REQUIRE(controlImage.publish(control, source(aligned, congruenceModulus,
                                                     &controlImage.claim)) == FORGE_RT_OK);
        REQUIRE(identities(space) == identities(control));
        REQUIRE(backingIdentities(space) == backingIdentities(control));

        // Untyped storage may be more aligned than its contract. Its observed start neither
        // fails validation nor raises the recorded guarantee.
        DeclaredImage octets(aligned, 0);
        const auto bytes =
            BackingSource::of(std::span(storage.bytes), BackingKind::AnonymousPrivate,
                              StorageOwner::Occurrence, &octets.claim);
        AddressSpace untyped;
        REQUIRE(bytes.alignment == 1 && octets.publish(untyped, bytes) == FORGE_RT_OK);
        const auto &octetBacking = untyped.backings().front();
        REQUIRE(octetBacking.alignment == 1 && octetBacking.bytes == aligned &&
                !establishesCongruence(octetBacking, untyped.views().front()));
    }

    void testBackingExhaustion() {
        const auto attached = addressRange(0x1000), rowless = addressRange(0x7000);
        std::array<uint8_t, 16> bytes{};
        uint64_t claim = 0;
        const forge_rt_image_region pair[]{{0x3000, 8, bytes.data(), readWrite, &claim},
                                           {0x3008, 8, bytes.data() + 8, readWrite, &claim}};
        const forge_rt_image twoRows{0x3000, extent, pair, std::size(pair)};
        WritableImage single(0x9000);
        StackStorage storage(0x5000);
        Thread thread;
        const StackPublication activation{storage.stack, thread, AllocationOwner::Host};
        AddressSpace space, control;
        REQUIRE(space.publish(external(attached)) == FORGE_RT_OK);
        const auto before = copyAll(space);

        // One backing identity cannot admit two borrowed rows. None is left for a stack.
        AddressSpaceTestAccess::leaveBackingIdentities(space, 1);
        REQUIRE(space.publish(external(twoRows)) == FORGE_RT_RESOURCE_EXHAUSTED);
        AddressSpaceTestAccess::leaveBackingIdentities(space, 0);
        REQUIRE(space.publish(external(attached), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(claim == 0 && unchanged(before, space) && !stackOf(space, thread));

        // A range that lends no bytes needs none. No rejection consumed an allocation identity.
        REQUIRE(space.publish(external(rowless)) == FORGE_RT_OK);
        REQUIRE(control.publish(external(attached)) == FORGE_RT_OK);
        REQUIRE(control.publish(external(rowless)) == FORGE_RT_OK);
        REQUIRE(identities(space) == identities(control));

        // The last identity is issued once. The sequence then ends without wrapping.
        AddressSpaceTestAccess::leaveBackingIdentities(space, 1);
        REQUIRE(space.publish(external(single.image)) == FORGE_RT_OK);
        REQUIRE(viewAt(space, single.row.start).backing.value == UINT64_MAX && single.claim != 0);
        const auto full = copyAll(space);
        REQUIRE(space.publish(external(attached), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(unchanged(full, space));

        // Neither removal nor retirement returns a backing identity.
        REQUIRE(space.release(single.image, ReleaseRule::Detach));
        REQUIRE(space.publish(external(attached), activation) == FORGE_RT_RESOURCE_EXHAUSTED);
        REQUIRE(space.retire() == FORGE_RT_OK);
        REQUIRE(space.publish(external(twoRows)) == FORGE_RT_RESOURCE_EXHAUSTED && claim == 0);
        REQUIRE(space.allocations().empty() && space.backings().empty());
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
        std::vector<uint64_t> backings;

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
        REQUIRE(imports.image->count == 0 && !imports.image->regions &&
                imports.size == std::size(forge::win64::services) * 16);
        REQUIRE(classified(imports, AllocationKind::ImportAddresses, occurrence,
                           ReleaseRule::Retirement));

        const auto &stack = only(records, AllocationKind::ActiveStack);
        REQUIRE(stack.base == FORGE_RT_STACK_BASE && stack.size == FORGE_RT_STACK_SIZE);
        REQUIRE(!stack.image && stack.stackOwner);
        REQUIRE(classified(stack, AllocationKind::ActiveStack, occurrence, ReleaseRule::Leave));
    }

    // Each template is one backing. Every row keeps its template's bytes and offset.
    void checkTemplateBackings(const AddressSpace &space, const forge_rt_execution &execution) {
        const auto allocations = space.allocations();
        const auto &image =
            *std::ranges::find(allocations, AllocationKind::ManagedImage, &Allocation::kind);
        const auto views = space.views(image);
        REQUIRE(views.size() == std::size(managedRows));
        REQUIRE(std::ranges::count(space.backings(), image.id, &Backing::allocation) ==
                std::ssize(managedBackings));

        for (size_t i = 0; i < views.size(); ++i) {
            const auto &row = execution.regions[i];
            const auto &source = managedBackings[managedRows[i].backing];
            const auto &view = views[i];
            const auto *backing = space.backing(view.backing);
            const auto owner =
                source.immutableBytes ? StorageOwner::Artifact : StorageOwner::Occurrence;
            REQUIRE(backing && backing->kind == BackingKind::ImageTemplate &&
                    backing->owner == owner && backing->allocation == image.id);
            REQUIRE(backing->size == source.size && backing->claim == row.claim);
            REQUIRE(!source.immutableBytes || backing->bytes == source.immutableBytes);
            REQUIRE(view.start == row.start && view.offset == managedRows[i].offset &&
                    view.bytes == row.bytes && view.permissions == row.permissions);
            REQUIRE(!establishesCongruence(*backing, view));
        }
    }

    // Each Windows-state object is its own backing. A shared claim word identifies none of them.
    void checkParameterBackings(const AddressSpace &space, const WindowsProcessState &windows) {
        const auto *parameters = space.find(windows.mapping);
        REQUIRE(parameters != nullptr);
        const auto views = space.views(*parameters);
        REQUIRE(views.size() == windows.mapping.count);
        std::vector<uint64_t> tib;

        for (const auto &view : views) {
            const auto *backing = space.backing(view.backing);
            REQUIRE(backing && backing->kind == BackingKind::AnonymousPrivate &&
                    backing->owner == StorageOwner::Occurrence &&
                    backing->allocation == parameters->id);
            REQUIRE(backing->bytes == view.bytes && backing->size == view.size && view.offset == 0);

            if (backing->claim == &windows.parameters.tibClaim) {
                tib.push_back(backing->id.value);
            }
        }

        // The stack bounds, the self pointer and errno.
        REQUIRE(tib.size() == 3 && std::ranges::adjacent_find(tib) == tib.end());
        const auto *cell = space.backing(views[WindowsProcessState::errnoRow].backing);
        REQUIRE(cell->bytes == reinterpret_cast<const uint8_t *>(&windows.crtErrno) &&
                cell->size == 4 && cell->alignment == alignof(int32_t));
        const auto &stack = viewAt(space, FORGE_RT_STACK_BASE);
        REQUIRE(stack.backing != cell->id);
        REQUIRE(parameters->base + parameters->size <= FORGE_RT_STACK_BASE ||
                parameters->base >= FORGE_RT_STACK_BASE + FORGE_RT_STACK_SIZE);
    }

    // The primary stack lends the private bytes of the execution context.
    void checkStackBacking(const AddressSpace &space, const forge_rt_execution &execution) {
        const auto &view = viewAt(space, FORGE_RT_STACK_BASE);
        const auto *backing = space.backing(view.backing);
        REQUIRE(backing && backing->kind == BackingKind::AnonymousPrivate &&
                backing->owner == StorageOwner::Occurrence && !backing->claim);
        REQUIRE(backing->bytes == execution.stackBytes && backing->size == FORGE_RT_STACK_SIZE &&
                backing->alignment == 1);
        REQUIRE(view.size == FORGE_RT_STACK_SIZE && view.offset == 0 &&
                view.permissions == readWrite && view.bytes == execution.stackBytes);
    }

    void checkPreparedBackings(const forge_rt_execution &execution) {
        auto &instance = *execution.instance;
        const std::lock_guard lock(instance.mutex);
        const auto &space = instance.addressSpace;
        checkTemplateBackings(space, execution);
        checkParameterBackings(space, *instance.windows);
        checkStackBacking(space, execution);

        // The service address range lends no bytes.
        const auto allocations = space.allocations();
        const auto imports =
            std::ranges::find(allocations, AllocationKind::ImportAddresses, &Allocation::kind);
        REQUIRE(imports != allocations.end() && space.views(*imports).empty());
        REQUIRE(std::ranges::find(space.backings(), imports->id, &Backing::allocation) ==
                space.backings().end());
        REQUIRE(ordered(space));
    }

    // The block's bytes are one backing of the heap. Return it.
    Backing heapBacking(forge_rt_instance &instance, uint64_t address, AllocationId block) {
        const std::lock_guard lock(instance.mutex);
        const auto &space = instance.addressSpace;
        const auto &entry = instance.heap.at(address);
        const auto *backing = space.backing(viewAt(space, address).backing);
        REQUIRE(backing && backing->kind == BackingKind::AnonymousPrivate &&
                backing->owner == StorageOwner::Heap && backing->allocation == block);
        REQUIRE(backing->bytes == entry.bytes.data() && backing->claim == &entry.claim);
        return *backing;
    }

    bool live(forge_rt_instance &instance, BackingId id) {
        const std::lock_guard lock(instance.mutex);
        return instance.addressSpace.backing(id) != nullptr;
    }

    void observeManagedAllocations(forge_rt_execution *execution) {
        auto *instance = execution->instance;
        const auto thread = execution->thread;
        checkPreparedAllocations(*execution);
        checkPreparedBackings(*execution);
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
        const auto lent = heapBacking(*instance, address, block.id);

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
        REQUIRE(unchanged(prepared, *instance) && instance->heap.empty() &&
                !live(*instance, lent.id));
        uint64_t reused = 0;
        REQUIRE(forge_rt_msvcrt_malloc(instance, thread, size, &reused) == FORGE_RT_OK);
        REQUIRE(reused == address);
        const auto reallocated = snapshot(*instance);
        const auto fresh = only(reallocated, AllocationKind::HeapBlock).id;
        REQUIRE(fresh != block.id && distinctIdentities(reallocated));
        REQUIRE(heapBacking(*instance, reused, fresh).id.value > lent.id.value);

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

        {
            const std::lock_guard lock(instance->mutex);
            observed.backings = backingIdentities(instance->addressSpace);
        }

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
        REQUIRE(first.issued.size() == 7 && !first.backings.empty() && first == second);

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
        REQUIRE(image.reservePrimaryStackSlot() == FORGE_RT_OK);
        const auto &space = image.instance.addressSpace;
        const auto imports = image.functionAddresses;
        const std::array claims{image.backings[0].claim, image.backings[1].claim};
        REQUIRE(space.allocations().size() == 2 && claims[0] != 0 && claims[1] != 0);
        REQUIRE(space.find(image.functionAddresses)->kind == AllocationKind::ImportAddresses);
        const auto backings = space.backings();
        REQUIRE(backings.size() == std::size(managedBackings) &&
                space.views().size() == std::size(managedRows));
        REQUIRE(backings[0].claim == &image.backings[0].claim &&
                backings[1].bytes == image.backings[1].bytes.data() &&
                backings[2].bytes == literal);

        // Rollback and close empty the index while the occurrence still owns every
        // descriptor, stack and claim word that the records borrowed.
        REQUIRE(image.retire() == FORGE_RT_OK);
        REQUIRE(space.allocations().empty() && !space.find(image.functionAddresses));
        REQUIRE(space.backings().empty() && space.views().empty());
        REQUIRE(image.backings[0].claim == claims[0] && image.backings[1].claim == claims[1]);
        REQUIRE(image.functionAddresses.base == imports.base &&
                image.functionAddresses.size == imports.size);
        REQUIRE(image.execution.stack.bytes == image.execution.bytes.data());
    }

    // The alias fixture of runtime_process.cpp: a writable four-byte template viewed at the base
    // and, read-only and two bytes in, at base + 8, then one immutable byte at base + 9.
    constexpr uint64_t aliasBase = 0x2100;
    constexpr uint8_t aliasInitial = 37;
    constexpr forge_rt_fragment aliasFragment{2, 1, &aliasInitial};
    constexpr forge_rt_backing aliasBackings[]{{4, nullptr, &aliasFragment, 1},
                                               {1, &aliasInitial, nullptr, 0}};
    constexpr forge_rt_region_template aliasRows[]{
        {aliasBase, 4, 0, 0, readWrite},
        {aliasBase + 8, 1, 0, 2, FORGE_RT_READ},
        {aliasBase + 9, 1, 1, 0, FORGE_RT_READ},
    };

    forge_rt_artifact aliasArtifact(void (*entry)(forge_rt_execution *)) {
        return {FORGE_RT_ARTIFACT_VERSION,
                aliasBase,
                16,
                14,
                15,
                aliasBackings,
                std::size(aliasBackings),
                aliasRows,
                std::size(aliasRows),
                nullptr,
                0,
                entry};
    }

    // The alias shares the writable backing and its claim. No view is congruent by contract.
    const Backing &checkAliasViews(const AddressSpace &space, const forge_rt_image_region *rows) {
        const auto &first = viewAt(space, aliasBase);
        const auto &alias = viewAt(space, aliasBase + 8);
        const auto *writable = space.backing(first.backing);
        const auto *immutable = space.backing(viewAt(space, aliasBase + 9).backing);
        REQUIRE(writable && immutable && immutable->allocation == writable->allocation);
        REQUIRE(std::ranges::count(space.backings(), writable->allocation, &Backing::allocation) ==
                2);
        REQUIRE(alias.backing == writable->id && first.offset == 0 && alias.offset == 2);
        REQUIRE(alias.permissions == FORGE_RT_READ && alias.bytes == writable->bytes + 2);
        REQUIRE(writable->owner == StorageOwner::Occurrence && writable->size == 4 &&
                writable->claim && *writable->claim != 0);
        REQUIRE(immutable->owner == StorageOwner::Artifact && immutable->bytes == &aliasInitial &&
                !immutable->claim);

        for (size_t i = 0; i < std::size(aliasRows); ++i) {
            const auto &view = viewAt(space, aliasRows[i].start);
            REQUIRE(view.bytes == rows[i].bytes && view.size == rows[i].size);
            REQUIRE(!establishesCongruence(*space.backing(view.backing), view));
        }

        return *writable;
    }

    void resolveAliases(forge_rt_execution *execution) {
        auto &instance = *execution->instance;
        const uint8_t *writable = nullptr;

        {
            const std::lock_guard lock(instance.mutex);
            writable = checkAliasViews(instance.addressSpace, execution->regions).bytes;
        }

        // Both guest names of the aliased byte resolve to its one canonical native byte.
        const auto resolve = [&](uint64_t address, uint32_t size) {
            return forge_rt_resolve_process_scalar(execution, address, size, FORGE_RT_READ);
        };
        REQUIRE(resolve(aliasBase, 4) == writable && writable[2] == aliasInitial);
        REQUIRE(resolve(aliasBase + 2, 1) == writable + 2 &&
                resolve(aliasBase + 8, 1) == writable + 2);
        REQUIRE(resolve(aliasBase + 9, 1) == &aliasInitial);
        returnToHost(execution);
    }

    void testAliasViews() {
        const auto resolving = aliasArtifact(resolveAliases);
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &resolving) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_RETURNED && result.value == 42);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);

        // Two live occurrences repeat the identities and share the immutable bytes. Each has
        // its own writable storage and claim.
        const auto artifact = aliasArtifact(returnToHost);
        ProcessImage first(artifact), second(artifact);
        REQUIRE(first.prepare() == FORGE_RT_OK && second.prepare() == FORGE_RT_OK);
        const auto &left = first.instance.addressSpace, &right = second.instance.addressSpace;
        const auto &ours = checkAliasViews(left, first.execution.view.regions);
        const auto &theirs = checkAliasViews(right, second.execution.view.regions);
        REQUIRE(backingIdentities(left) == backingIdentities(right));
        REQUIRE(ours.bytes != theirs.bytes && *ours.claim != *theirs.claim);
        REQUIRE(left.backings()[1].bytes == right.backings()[1].bytes);

        // A host cannot lend the alias row of a live occurrence.
        const auto contender = createInstance();
        const forge_rt_image borrowed{aliasBase, 16, first.execution.view.regions + 1, 1};
        REQUIRE(forge_rt_register_image(contender.get(), &borrowed) == FORGE_RT_MAPPING_CONFLICT);
        REQUIRE(first.retire() == FORGE_RT_OK);
        REQUIRE(second.retire() == FORGE_RT_OK);
    }

    // Three immutable templates borrow ranges of one artifact array: the first two lend the
    // identical bytes [0, 8), the third the partially overlapping bytes [4, 12). Each is viewed
    // read-only once. The third row starts two bytes into its template.
    constexpr uint64_t overlapBase = 0x2200;
    constexpr std::array<uint8_t, 12> overlapBytes{0x10, 0x11, 0x12, 0x13, 0x14, 0x15,
                                                   0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b};
    constexpr forge_rt_backing overlapBackings[]{{8, overlapBytes.data(), nullptr, 0},
                                                 {8, overlapBytes.data(), nullptr, 0},
                                                 {8, overlapBytes.data() + 4, nullptr, 0}};
    constexpr forge_rt_region_template overlapRows[]{
        {overlapBase, 8, 0, 0, FORGE_RT_READ},
        {overlapBase + 0x10, 8, 1, 0, FORGE_RT_READ},
        {overlapBase + 0x20, 6, 2, 2, FORGE_RT_READ},
    };
    // Every guest name of overlapBytes[6]: one through each template.
    constexpr uint64_t sharedByteNames[]{overlapBase + 6, overlapBase + 0x16, overlapBase + 0x20};

    forge_rt_artifact overlapArtifact(void (*entry)(forge_rt_execution *)) {
        return {FORGE_RT_ARTIFACT_VERSION,
                overlapBase,
                0x40,
                0x30,
                0x30,
                overlapBackings,
                std::size(overlapBackings),
                overlapRows,
                std::size(overlapRows),
                nullptr,
                0,
                entry};
    }

    // Each template keeps its own record over exactly its declared range. Distinct identities
    // over shared bytes are expected: nothing deduplicates, merges, copies or claims them.
    void checkOverlapRecords(const AddressSpace &space) {
        const auto *first = space.backing(viewAt(space, overlapBase).backing);
        REQUIRE(first != nullptr);
        std::vector<Backing> backings;
        std::ranges::copy_if(
            space.backings(), std::back_inserter(backings),
            [&](const Backing &record) { return record.allocation == first->allocation; });
        REQUIRE(backings.size() == std::size(overlapBackings));

        for (size_t i = 0; i < backings.size(); ++i) {
            const auto &backing = backings[i];
            const auto &declared = overlapBackings[i];
            REQUIRE(backing.bytes == declared.immutableBytes && backing.size == declared.size);
            REQUIRE(backing.kind == BackingKind::ImageTemplate &&
                    backing.owner == StorageOwner::Artifact && backing.alignment == 1 &&
                    !backing.claim);
            REQUIRE(i == 0 || backing.id.value == backings[i - 1].id.value + 1);
        }

        REQUIRE(backings[0].bytes == backings[1].bytes &&
                backings[2].bytes == backings[0].bytes + 4);

        for (size_t i = 0; i < std::size(overlapRows); ++i) {
            const auto &row = overlapRows[i];
            const auto &view = viewAt(space, row.start);
            REQUIRE(view.backing == backings[row.backing].id && view.offset == row.offset);
            REQUIRE(view.size == row.size && view.permissions == FORGE_RT_READ);
            REQUIRE(view.bytes == backings[row.backing].bytes + row.offset);
        }
    }

    void resolveOverlaps(forge_rt_execution *execution) {
        {
            const std::lock_guard lock(execution->instance->mutex);
            checkOverlapRecords(execution->instance->addressSpace);
        }

        const auto resolve = [&](uint64_t address, uint32_t size, uint32_t access) {
            return forge_rt_resolve_process_scalar(execution, address, size, access);
        };

        // Each guest name of one artifact byte reaches that same native byte.
        for (const auto address : sharedByteNames) {
            REQUIRE(resolve(address, 1, FORGE_RT_READ) == &overlapBytes[6]);
        }

        REQUIRE(resolve(overlapBase, 8, FORGE_RT_READ) == overlapBytes.data());
        REQUIRE(resolve(overlapBase + 0x10, 8, FORGE_RT_READ) == overlapBytes.data());
        REQUIRE(resolve(overlapBase + 0x22, 4, FORGE_RT_READ) == overlapBytes.data() + 8);

        // Each view keeps its read-only ceiling. The refused write publishes its fault.
        REQUIRE(!resolve(overlapBase + 0x20, 1, FORGE_RT_WRITE));
    }

    void testOverlappingImmutableTemplates() {
        const auto snapshot = overlapBytes;
        const auto resolving = overlapArtifact(resolveOverlaps);
        forge_rt_process *process = nullptr;
        REQUIRE(forge_rt_process_create(FORGE_RT_ABI_VERSION, &process) == FORGE_RT_OK);
        REQUIRE(forge_rt_process_register(process, &resolving) == FORGE_RT_OK);
        forge_rt_process_result result{};
        REQUIRE(forge_rt_process_run(process, nullptr, &result) == FORGE_RT_OK);
        REQUIRE(result.kind == FORGE_RT_EXECUTION_FAULT && result.status == FORGE_RT_GUEST_FAULT &&
                result.fault == FORGE_RT_FAULT_MEMORY);
        REQUIRE(result.memory.address == overlapBase + 0x20 &&
                result.memory.access == FORGE_RT_WRITE &&
                result.memory.reason == FORGE_RT_FAULT_PERMISSION);
        REQUIRE(forge_rt_process_destroy(process) == FORGE_RT_OK);

        // Preparation materializes no copy of an immutable template. Retirement removes the
        // records and leaves the borrowed artifact bytes in place and unchanged.
        const auto artifact = overlapArtifact(returnToHost);
        ProcessImage image(artifact);
        REQUIRE(image.prepare() == FORGE_RT_OK);
        checkOverlapRecords(image.instance.addressSpace);
        REQUIRE(std::ranges::all_of(image.backings, [](const WritableBacking &backing) {
            return backing.bytes.empty() && backing.claim == 0;
        }));
        REQUIRE(image.retire() == FORGE_RT_OK);
        const auto &space = image.instance.addressSpace;
        REQUIRE(space.allocations().empty() && space.backings().empty() && space.views().empty());
        REQUIRE(overlapBytes == snapshot);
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
    testBorrowedRows();
    testBackingStability();
    testBackingReplacement();
    testIdempotentBackings();
    testInternalLayouts();
    testCongruence();
    testDeclaredAlignment();
    testBackingExhaustion();
    testManagedAllocations();
    testOccurrenceRetirement();
    testAliasViews();
    testOverlappingImmutableTemplates();
}
