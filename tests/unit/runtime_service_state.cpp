#include "runtime_service_state.h"

#include "../../runtime/src/compat/process_state.h"
#include "../../runtime/src/core/instance.h"
#include "runtime_memory_replay.h"
#include <forge/runtime.h>

#include <algorithm>
#include <cinttypes>
#include <cstdio>
#include <cstring>
#include <mutex>

namespace forge::test {
    namespace {
        using forge::runtime::LegacyFile;

        constexpr uint64_t guestPage = 0x1000;
        // The CRT stream records occupy a lane at or above this VA, chosen per occurrence.
        constexpr uint64_t streamLane = uint64_t{1} << 44U;

        std::string hex(uint64_t value) {
            char text[32];
            std::snprintf(text, sizeof(text), "0x%" PRIx64, value);
            return text;
        }

        const ModelView *viewAt(const ModelRecords &records, uint64_t address) {
            for (const auto &view : records.views) {
                if (address >= view.start && address - view.start < view.size) {
                    return &view;
                }
            }

            return nullptr;
        }

        const std::array<uint64_t, 4> *allocationAt(const ModelRecords &records, uint64_t address) {
            for (const auto &allocation : records.allocations) {
                if (address >= allocation[1] && address - allocation[1] < allocation[2]) {
                    return &allocation;
                }
            }

            return nullptr;
        }

        // Mark backing-relative bytes realized, keeping maximal intervals in backing order.
        void realize(ModelRecords &records, uint64_t backing, uint64_t first, uint64_t last) {
            records.realized.push_back({backing, first, last});
            std::ranges::sort(records.realized, {}, [](const ModelInterval &interval) {
                return std::pair(interval.owner, interval.first);
            });
            std::vector<ModelInterval> merged;

            for (const auto &interval : records.realized) {
                auto *previous = merged.empty() ? nullptr : &merged.back();

                if (previous && previous->owner == interval.owner &&
                    interval.first <= previous->last + 1) {
                    previous->last = std::max(previous->last, interval.last);
                    continue;
                }

                merged.push_back(interval);
            }

            records.realized = std::move(merged);
        }

        // Both FILE pointers that can refer to the stream records lane.
        void relocateFile(std::vector<uint8_t> &bytes, size_t index, uint64_t base, uint64_t size) {
            for (const auto offset : {offsetof(LegacyFile, ptr), offsetof(LegacyFile, base)}) {
                const auto at = index * sizeof(LegacyFile) + offset;
                uint64_t pointer = 0;
                std::memcpy(&pointer, bytes.data() + at, sizeof(pointer));

                if (pointer - base < size) {
                    pointer -= base;
                    std::memcpy(bytes.data() + at, &pointer, sizeof(pointer));
                }
            }
        }

        template <typename Records>
        std::string firstRecord(const char *name, const Records &expected, const Records &actual) {
            const auto size = std::min(expected.size(), actual.size());
            size_t at = 0;

            while (at < size && expected[at] == actual[at]) {
                ++at;
            }

            return std::string(name) + " differ at entry " + std::to_string(at) + " of " +
                   std::to_string(expected.size()) + " expected, " + std::to_string(actual.size()) +
                   " actual";
        }
    } // namespace

    ServiceState captureState(forge_rt_execution *execution, uint64_t descriptorBytes) {
        auto *instance = execution->instance;
        ServiceState state;
        forge_rt_get_last_error(instance, execution->thread, &state.lastError);
        state.descriptorBytes = descriptorBytes;
        state.stackMarks.assign(execution->stackMarks, execution->stackMarks + FORGE_RT_STACK_SIZE);

        const std::lock_guard lock(instance->mutex);
        const auto &space = instance->addressSpace;
        state.records = observeRecords(space);

        for (const auto &backing : space.backings()) {
            state.contents.emplace(backing.id.value,
                                   std::vector(backing.bytes, backing.bytes + backing.size));
        }

        state.heapUsage = instance->windows->heapUsage;
        state.heapHint = instance->nextHeapAddress;

        for (const auto &[base, block] : instance->heap) {
            state.heapBlocks.push_back({base, block.bytes.size()});
        }

        const auto &windows = *instance->windows;

        for (const auto &[address, section] : windows.criticalSections) {
            state.criticalSections.push_back({address, section.owner, section.depth});
        }

        state.crtErrno = windows.crtErrno;

        const auto &thread = instance->threads.at(execution->thread);
        auto &unchanged = state.unchanged;
        unchanged = {thread.invocation,
                     thread.parent,
                     windows.topLevelExceptionFilter,
                     windows.mathErrorHandler,
                     windows.tls.allocated.count(),
                     windows.tls.primary.expansion != nullptr,
                     windows.termination.depth,
                     windows.termination.dispatched,
                     windows.termination.completed,
                     static_cast<uint64_t>(static_cast<uint32_t>(windows.appType.value)),
                     static_cast<uint64_t>(windows.appType.origin),
                     windows.streams->preserveAbortResult};
        unchanged.insert(unchanged.end(), windows.tls.primary.base.begin(),
                         windows.tls.primary.base.end());

        for (const auto &handler : windows.termination.entries) {
            unchanged.push_back(handler.site);
            unchanged.push_back(handler.target);
        }

        return state;
    }

    ServiceState normalized(ServiceState state) {
        auto &records = state.records;
        // Invocation tokens are issued per occurrence.
        state.unchanged[0] = state.unchanged[1] = 0;

        for (auto &allocation : records.allocations) {
            const auto base = allocation[1], size = allocation[2];

            if (allocation[3] != static_cast<uint64_t>(ModelKind::Streams) || base < streamLane) {
                continue;
            }

            const auto inside = [&](uint64_t address) { return address - base < size; };

            // The FILE records are the backing that the lane's first view places.
            if (const auto *files = viewAt(records, base)) {
                auto &bytes = state.contents.at(files->backing);

                for (size_t index = 0; index < bytes.size() / sizeof(LegacyFile); ++index) {
                    relocateFile(bytes, index, base, size);
                }
            }

            for (auto &run : records.runs) {
                if (inside(run.first)) {
                    run.first -= base;
                    run.last -= base;
                }
            }

            for (auto &view : records.views) {
                if (inside(view.start)) {
                    view.start -= base;
                }
            }

            for (auto &pages : records.omitted) {
                if (inside(pages.first)) {
                    pages.first -= base;
                    pages.last -= base;
                }
            }

            allocation[1] = 0;
        }

        return state;
    }

    std::optional<std::vector<uint8_t>> load(const ServiceState &state, uint64_t address,
                                             uint64_t size) {
        std::vector<uint8_t> bytes(size);

        for (uint64_t i = 0; i < size; ++i) {
            const auto *view = viewAt(state.records, address + i);

            if (!view) {
                return {};
            }

            bytes[i] =
                state.contents.at(view->backing).at(view->offset + (address + i - view->start));
        }

        return bytes;
    }

    bool store(ServiceState &state, uint64_t address, std::span<const uint8_t> bytes) {
        auto &records = state.records;

        for (size_t i = 0; i < bytes.size(); ++i) {
            const auto byte = address + i;
            const auto *view = viewAt(records, byte);

            if (!view) {
                return false;
            }

            const auto offset = view->offset + (byte - view->start);
            state.contents.at(view->backing).at(offset) = bytes[i];

            const auto *allocation = allocationAt(records, byte);

            if (!allocation || (*allocation)[3] != static_cast<uint64_t>(ModelKind::Image)) {
                continue;
            }

            // A write realizes the whole page it touches, as far as the view places it.
            const auto viewLast = view->start + (view->size - 1);
            const auto first = std::max(byte & ~(guestPage - 1), view->start);
            const auto last = std::min(byte | (guestPage - 1), viewLast);
            realize(records, view->backing, view->offset + (first - view->start),
                    view->offset + (last - view->start));
        }

        return true;
    }

    uint64_t firstFit(const ModelRecords &records, uint64_t size, uint64_t alignment,
                      uint64_t hint) {
        const auto align = [&](uint64_t value) {
            return (value + alignment - 1) & ~(alignment - 1);
        };
        auto base = align(hint);

        for (;;) {
            const std::array<uint64_t, 4> *overlap = nullptr;

            for (const auto &allocation : records.allocations) {
                const auto last = allocation[1] + (allocation[2] - 1);

                if (allocation[1] <= base + (size - 1) && base <= last &&
                    (!overlap || allocation[1] < (*overlap)[1])) {
                    overlap = &allocation;
                }
            }

            if (!overlap) {
                return base;
            }

            base = align((*overlap)[1] + (*overlap)[2]);
        }
    }

    std::string adoptAllocation(ServiceState &expected, const ServiceState &actual,
                                const AllocationShape &shape) {
        auto &records = expected.records;
        const auto &observed = actual.records;

        if (observed.allocations.size() != records.allocations.size() + 1) {
            return "expected exactly one new allocation";
        }

        const auto found = std::ranges::find_if(observed.allocations, [&](const auto &allocation) {
            return std::ranges::find(records.allocations, allocation) == records.allocations.end();
        });

        if (found == observed.allocations.end()) {
            return "the allocations changed beyond one addition";
        }

        const auto &allocation = *found;
        const auto id = allocation[0];

        if (allocation[1] != shape.base || allocation[2] != shape.size ||
            allocation[3] != static_cast<uint64_t>(shape.kind)) {
            return "new allocation " + hex(allocation[1]) + "+" + hex(allocation[2]) + " kind " +
                   std::to_string(allocation[3]) + ", expected " + hex(shape.base) + "+" +
                   hex(shape.size) + " kind " + std::to_string(static_cast<int>(shape.kind));
        }

        const auto newer = std::ranges::all_of(
            records.allocations, [&](const auto &existing) { return existing[0] < id; });
        const auto backing =
            std::ranges::find(observed.backings, id, [](const auto &record) { return record[1]; });
        const bool oneBacking = backing != observed.backings.end() &&
                                std::ranges::count(observed.backings, id, [](const auto &record) {
                                    return record[1];
                                }) == 1;

        if (!newer || !oneBacking) {
            return "the new allocation needs a newer identity and exactly one backing";
        }

        const std::array<uint64_t, 4> lent{(*backing)[0], id, shape.size, shape.claimed ? 1U : 0U};
        const auto backingNewer = std::ranges::all_of(
            records.backings, [&](const auto &existing) { return existing[0] < lent[0]; });
        const ModelView view{shape.base, shape.size, lent[0], 0, shape.viewPermissions};
        const ModelRun run{shape.base, shape.base + (shape.size - 1), id,
                           static_cast<uint8_t>(ModelCommitment::Committed), shape.runPermissions};

        if (*backing != lent || !backingNewer ||
            std::ranges::find(observed.views, view) == observed.views.end() ||
            std::ranges::find(observed.runs, run) == observed.runs.end()) {
            return "the new allocation's backing, view or run differs from its shape";
        }

        records.allocations.push_back(allocation);
        std::ranges::sort(records.allocations, {}, [](const auto &entry) { return entry[1]; });
        records.backings.push_back(lent);
        records.views.push_back(view);
        std::ranges::sort(records.views, {}, &ModelView::start);
        records.runs.push_back(run);
        std::ranges::sort(records.runs, {}, &ModelRun::first);
        records.committed += shape.size;
        expected.contents.emplace(lent[0], std::vector<uint8_t>(shape.size));

        return {};
    }

    std::string describeDifference(const ServiceState &expected, const ServiceState &actual) {
        const auto &left = expected.records, &right = actual.records;

        if (left.allocations != right.allocations) {
            return firstRecord("allocations", left.allocations, right.allocations);
        }

        if (left.backings != right.backings) {
            return firstRecord("backings", left.backings, right.backings);
        }

        if (left.views != right.views) {
            return firstRecord("views", left.views, right.views);
        }

        if (left.runs != right.runs) {
            return firstRecord("page-state runs", left.runs, right.runs);
        }

        if (left.realized != right.realized || left.omitted != right.omitted) {
            return "realization differs\nexpected:\n" + describe(left) + "actual:\n" +
                   describe(right);
        }

        if (left.committed != right.committed) {
            return "commitment " + std::to_string(left.committed) + " expected, " +
                   std::to_string(right.committed) + " actual";
        }

        for (const auto &[id, bytes] : expected.contents) {
            const auto found = actual.contents.find(id);

            if (found == actual.contents.end() || found->second.size() != bytes.size()) {
                return "backing " + std::to_string(id) + " differs in size";
            }

            const auto [at, other] = std::ranges::mismatch(bytes, found->second);

            if (at != bytes.end()) {
                const auto offset = static_cast<size_t>(at - bytes.begin());
                return "backing " + std::to_string(id) + " byte " + hex(offset) + ": " + hex(*at) +
                       " expected, " + hex(*other) + " actual";
            }
        }

        const std::pair<const char *, bool> fields[]{
            {"stack marks", expected.stackMarks == actual.stackMarks},
            {"heap usage", expected.heapUsage == actual.heapUsage},
            {"heap placement hint", expected.heapHint == actual.heapHint},
            {"heap blocks", expected.heapBlocks == actual.heapBlocks},
            {"critical sections", expected.criticalSections == actual.criticalSections},
            {"errno", expected.crtErrno == actual.crtErrno},
            {"last error", expected.lastError == actual.lastError},
            {"thread and process state", expected.unchanged == actual.unchanged},
            {"descriptor output", expected.descriptorBytes == actual.descriptorBytes},
        };

        for (const auto &[name, same] : fields) {
            if (!same) {
                return std::string(name) + " differ";
            }
        }

        return expected == actual ? "" : "the states differ";
    }
} // namespace forge::test
