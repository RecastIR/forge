#include "measure.h"

#include "../research/json_line.h"
#include "guest_space.h"

#include <algorithm>
#include <chrono>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

namespace forge::research {
    namespace {
        using Clock = std::chrono::steady_clock;

        constexpr uint64_t megabyte = UINT64_C(1) << 20U;
        constexpr std::string_view teardownPhase = "teardown";
        constexpr uint64_t observationBase = UINT64_C(0x10000000);

        double nanosecondsSince(Clock::time_point start) {
            return std::chrono::duration<double, std::nano>(Clock::now() - start).count();
        }

        uint64_t sumQwords(const uint8_t *bytes, uint64_t size) {
            uint64_t sum = 0;

            for (uint64_t offset = 0; offset < size; offset += 8) {
                uint64_t value = 0;
                std::memcpy(&value, bytes + offset, sizeof(value));
                sum += value;
            }

            return sum;
        }

        // How a sequential pass over accessible ranges is cut into native spans.
        struct SpanStats {
            uint64_t ranges = 0;
            uint64_t spans = 0;
            uint64_t bytes = 0;
            uint64_t longest = 0;
        };

        // One candidate instance for one run. Members are destroyed in reverse order: the guest
        // space first, then the store it borrows, then the host shim the store borrows.
        struct Instance {
            explicit Instance(const CandidateSpec &candidate)
                : store(makeStore(candidate.name, host)),
                  space(std::make_unique<GuestSpace>(*store)) {}

            Host host;
            std::unique_ptr<BackingStore> store;
            std::unique_ptr<GuestSpace> space;
        };

        bool applyOperation(GuestSpace &space, const Op &op) {
            switch (op.kind) {
            case OpKind::Reserve:
                return space.reserve(op.address, op.size) == Status::Ok;
            case OpKind::Commit:
                return space.commit(op.address, op.size, op.permissions) == Status::Ok;
            case OpKind::Protect:
                return space.protect(op.address, op.size, op.permissions) == Status::Ok;
            case OpKind::Decommit:
                return space.decommit(op.address, op.size) == Status::Ok;
            case OpKind::Release:
                return space.release(op.address) == Status::Ok;
            case OpKind::Store:
                return space.store(op.address, op.width, op.value).status == Status::Ok;
            default:
                return false;
            }
        }

        double runOperations(GuestSpace &space, const Step &step) {
            bool succeeded = true;
            const Clock::time_point start = Clock::now();

            for (const Op &op : step.ops) {
                succeeded = applyOperation(space, op) && succeeded;
            }

            const double elapsed = nanosecondsSince(start);

            if (!succeeded) {
                throw std::runtime_error("a workload operation failed in phase " +
                                         std::string(step.phase));
            }

            return elapsed;
        }

        struct SweepTally {
            uint64_t sum = 0;
            uint64_t spans = 0;
            uint64_t longest = 0;
            bool resolved = true;
        };

        // Read one range through resolved spans, as far as it resolves.
        void sweepRange(const GuestSpace &space, const Range &range, SweepTally &tally) {
            uint64_t cursor = range.address;
            const uint64_t end = range.address + range.size;

            while (cursor < end) {
                const Resolution piece = space.resolve(cursor, readAccess);

                if (piece.outcome.status != Status::Ok) {
                    tally.resolved = false;
                    return;
                }

                const uint64_t size = std::min(piece.view.extent, end - cursor);
                tally.sum += sumQwords(piece.view.native, size);
                tally.longest = std::max(tally.longest, size);
                cursor += size;
                ++tally.spans;
            }
        }

        // Read every byte of the ranges through resolved spans. The checksum is verified after
        // the timed interval.
        double runSweep(const GuestSpace &space, const Step &step, SpanStats *stats) {
            if (step.passes == 0) {
                throw std::logic_error("a sweep needs at least one pass");
            }

            SweepTally tally;
            const Clock::time_point start = Clock::now();

            for (uint64_t pass = 0; pass < step.passes; ++pass) {
                for (const Range &range : step.ranges) {
                    sweepRange(space, range, tally);
                }
            }

            const double elapsed = nanosecondsSince(start);

            if (!tally.resolved || tally.sum != step.expected) {
                throw std::runtime_error("a sweep read the wrong bytes");
            }

            if (stats != nullptr) {
                stats->ranges = step.ranges.size();
                stats->spans = tally.spans / step.passes;
                stats->bytes = step.pages / step.passes * guestPage;
                stats->longest = tally.longest;
            }

            return elapsed;
        }

        // Each load's address comes from the previous load.
        double runChase(const GuestSpace &space, const Step &step) {
            uint64_t address = step.start;
            bool loaded = true;
            const Clock::time_point start = Clock::now();

            for (uint64_t hop = 0; hop < step.hops; ++hop) {
                const Outcome outcome = space.load(address, 8);
                loaded = outcome.status == Status::Ok && loaded;
                address = outcome.value;
            }

            const double elapsed = nanosecondsSince(start);

            if (!loaded || address != step.expected) {
                throw std::runtime_error("a pointer chase ended at the wrong address");
            }

            return elapsed;
        }

        double runStep(GuestSpace &space, const Step &step, SpanStats *stats) {
            if (step.kind == Step::Kind::Sweep) {
                return runSweep(space, step, stats);
            }

            if (step.kind == Step::Kind::Chase) {
                return runChase(space, step);
            }

            return runOperations(space, step);
        }

        struct Phase {
            std::string_view name;
            uint64_t operations = 0;
            uint64_t pages = 0;
            double coldNanoseconds = 0;
            std::vector<double> nanoseconds;
        };

        // The phases of a workload in order of first appearance, with their totals.
        std::vector<Phase> phasesOf(const Workload &workload) {
            std::vector<Phase> phases;

            for (const Step &step : workload.steps) {
                if (step.kind == Step::Kind::Checkpoint) {
                    continue;
                }

                auto phase = std::find_if(phases.begin(), phases.end(), [&step](const Phase &item) {
                    return item.name == step.phase;
                });

                if (phase == phases.end()) {
                    Phase added;
                    added.name = step.phase;
                    phases.push_back(std::move(added));
                    phase = phases.end() - 1;
                }

                // A chase is counted in loads. A sweep is one operation over its pages.
                if (step.kind == Step::Kind::Operations) {
                    phase->operations += step.ops.size();
                } else if (step.kind == Step::Kind::Chase) {
                    phase->operations += step.hops;
                } else {
                    phase->operations += 1;
                }

                phase->pages += step.pages;
            }

            // Destroying the guest space and the store returns whatever a store kept after the
            // guest released everything, such as an idle arena.
            Phase teardown;
            teardown.name = teardownPhase;
            teardown.operations = 1;
            phases.push_back(std::move(teardown));
            return phases;
        }

        // One complete run on a fresh instance. Returns the time charged to each phase.
        std::vector<double> runOnce(const Workload &workload, const CandidateSpec &candidate,
                                    const std::vector<Phase> &phases) {
            std::vector<double> elapsed(phases.size(), 0.0);
            Instance instance(candidate);

            for (const Step &step : workload.steps) {
                if (step.kind == Step::Kind::Checkpoint) {
                    continue;
                }

                // phasesOf listed every phase of this workload, so the search succeeds.
                const auto phase =
                    std::find_if(phases.begin(), phases.end(),
                                 [&step](const Phase &item) { return item.name == step.phase; });
                elapsed[static_cast<size_t>(phase - phases.begin())] +=
                    runStep(*instance.space, step, nullptr);
            }

            const Clock::time_point start = Clock::now();
            instance.space.reset();
            instance.store.reset();
            elapsed.back() = nanosecondsSince(start);

            if (instance.host.live() != 0) {
                throw std::runtime_error("a timing run leaked native storage");
            }

            return elapsed;
        }

        // --- Observation -------------------------------------------------------------------

        void emitObservation(const CaseSpec &spec, const CandidateSpec &candidate,
                             std::string_view checkpoint, uint64_t index,
                             const Instance &instance) {
            const LogicalAccounting logical = instance.space->accounting();
            const Accounting store = instance.store->accounting();
            const Host::Counters &host = instance.host.counters();
            const TaskMemory task = taskMemory();
            const FaultCount faults = faultCount();
            const MallocUse heap = mallocUse();
            JsonLine()
                .string("type", "observation")
                .string("case", spec.id)
                .string("candidate", candidate.name)
                .string("checkpoint", checkpoint)
                .count("index", index)
                .count("guestReservedBytes", logical.reservedBytes)
                .count("guestCommittedBytes", logical.committedBytes)
                .count("allocations", logical.allocations)
                .count("stateRuns", logical.stateRuns)
                .count("logicalMetadataBytes", logical.metadataBytes)
                .count("storeUnits", store.units)
                .count("capacityBytes", store.capacityBytes)
                .count("storeVirtualBytes", store.virtualBytes)
                .count("backedBytes", store.backedBytes)
                .count("retainedBytes", store.retainedBytes)
                .count("storeMetadataBytes", store.metadataBytes)
                .count("hostAcquisitions", host.acquisitions)
                .count("hostReleases", host.releases)
                .count("hostProtects", host.protects)
                .count("hostAdvises", host.advises)
                .count("zeroedBytes", host.zeroedBytes)
                .flag("taskMemoryAvailable", task.available)
                .count("taskVirtualBytes", task.virtualSize)
                .count("taskResidentBytes", task.residentSize)
                .count("taskFootprintBytes", task.physicalFootprint)
                .flag("faultsAvailable", faults.available)
                .count("taskFaults", faults.faults)
                .flag("mallocAvailable", heap.available)
                .count("mallocInUseBytes", heap.inUse)
                .count("mallocAllocatedBytes", heap.allocated)
                .emit();
        }

        struct Peaks {
            uint64_t units = 0;
            uint64_t capacity = 0;
            uint64_t backed = 0;
            uint64_t retained = 0;
            uint64_t metadata = 0;
            uint64_t footprint = 0;
            bool footprintAvailable = true;

            void update(const Instance &instance) {
                const Accounting store = instance.store->accounting();
                const TaskMemory task = taskMemory();
                units = std::max(units, store.units);
                capacity = std::max(capacity, store.capacityBytes);
                backed = std::max(backed, store.backedBytes);
                retained = std::max(retained, store.retainedBytes);
                metadata = std::max(metadata, store.metadataBytes +
                                                  instance.space->accounting().metadataBytes);
                footprint = std::max(footprint, task.physicalFootprint);
                footprintAvailable = footprintAvailable && task.available;
            }
        };

        // --- Reclamation -------------------------------------------------------------------

        constexpr uint64_t reclaimPages = 64 * megabyte / guestPage;
        constexpr uint64_t reclaimPattern = UINT64_C(0xa5a5a5a5a5a5a5a5);

        void require(bool condition, const char *what) {
            if (!condition) {
                throw std::runtime_error(what);
            }
        }

        // What the first eight bytes of the decommitted guest pages hold.
        struct Contents {
            uint64_t stale = 0;
            uint64_t zero = 0;
            uint64_t other = 0;
            // Neighbors the interior scenario kept committed, and how many still hold their
            // pattern when read through the guest.
            uint64_t kept = 0;
            uint64_t keptIntact = 0;

            void add(uint64_t value) {
                stale += value == reclaimPattern ? 1 : 0;
                zero += value == 0 ? 1 : 0;
                other += value != reclaimPattern && value != 0 ? 1 : 0;
            }
        };

        // One reclamation observation: a 64 MiB committed range in a mapped store.
        class ReclaimRun {
          public:
            ReclaimRun(Reclaim mode, bool interior)
                : mode(mode), store(makeMappedStore(host, mode)), space(*store),
                  perHostPage(host.pageSize() / guestPage),
                  // With a 4 KiB host page no guest page shares a host page with another.
                  keepsOne(interior && perHostPage > 1) {
                // The observation reads retained storage on purpose.
                host.setPoisoning(false);
            }

            void reserve();
            void commitAll();
            void touchAll();
            void decommit();
            [[nodiscard]] Contents peekRetained() const;
            [[nodiscard]] Contents loadRecommitted() const;
            void release();
            void emit(std::string_view checkpoint, const Contents *contents) const;

          private:
            // The guest page of each host page that the interior scenario keeps committed.
            [[nodiscard]] bool kept(uint64_t index) const {
                return keepsOne && index % perHostPage == 0;
            }

            void addKept(uint64_t index, Contents &contents) const;
            [[nodiscard]] uint64_t accessiblePages() const;

            Reclaim mode;
            Host host;
            std::unique_ptr<RangeStore> store;
            GuestSpace space;
            uint64_t perHostPage;
            bool keepsOne;
            uint64_t backing = 0;
        };

        void ReclaimRun::reserve() {
            require(space.reserve(observationBase, UINT64_C(1) << 30U) == Status::Ok,
                    "reserve failed");
        }

        void ReclaimRun::commitAll() {
            require(space.commit(observationBase, reclaimPages * guestPage, readWrite) ==
                        Status::Ok,
                    "commit failed");
            backing = space.resolve(observationBase, readAccess).view.backing;
        }

        void ReclaimRun::touchAll() {
            for (uint64_t index = 0; index < reclaimPages; ++index) {
                const uint64_t address = observationBase + index * guestPage;
                require(space.store(address, 8, reclaimPattern).status == Status::Ok,
                        "touch failed");
            }
        }

        // Full: decommit everything. Interior: keep the first guest page of every host page.
        void ReclaimRun::decommit() {
            const uint64_t keep = keepsOne ? 1 : 0;

            for (uint64_t index = 0; index < reclaimPages; index += perHostPage) {
                const uint64_t address = observationBase + (index + keep) * guestPage;
                require(space.decommit(address, (perHostPage - keep) * guestPage) == Status::Ok,
                        "decommit failed");
            }
        }

        // Look at the retained native bytes directly. This is not a guest access.
        Contents ReclaimRun::peekRetained() const {
            Contents contents;

            for (uint64_t index = 0; index < reclaimPages; ++index) {
                if (kept(index)) {
                    addKept(index, contents);
                    continue;
                }

                uint64_t value = 0;
                std::memcpy(&value, store->peek(backing, pageOf(observationBase) + index), 8);
                contents.add(value);
            }

            return contents;
        }

        // A kept neighbor shares its host page with decommitted pages. It must stay
        // accessible and keep its contents whatever the host was told about that page.
        void ReclaimRun::addKept(uint64_t index, Contents &contents) const {
            const Outcome value = space.load(observationBase + index * guestPage, 8);
            ++contents.kept;
            contents.keptIntact += value.status == Status::Ok && value.value == reclaimPattern;
        }

        Contents ReclaimRun::loadRecommitted() const {
            Contents contents;

            for (uint64_t index = 0; index < reclaimPages; ++index) {
                if (kept(index)) {
                    addKept(index, contents);
                    continue;
                }

                const Outcome value = space.load(observationBase + index * guestPage, 8);
                require(value.status == Status::Ok, "recommitted page is inaccessible");
                contents.add(value.value);
            }

            return contents;
        }

        void ReclaimRun::release() {
            require(space.release(observationBase) == Status::Ok, "release failed");
        }

        uint64_t ReclaimRun::accessiblePages() const {
            uint64_t accessible = 0;

            for (uint64_t index = 0; index < reclaimPages; ++index) {
                const uint64_t address = observationBase + index * guestPage;
                accessible +=
                    space.resolve(address, readAccess).outcome.status == Status::Ok ? 1 : 0;
            }

            return accessible;
        }

        void ReclaimRun::emit(std::string_view checkpoint, const Contents *contents) const {
            const TaskMemory task = taskMemory();
            const Accounting accounting = store->accounting();
            const uint8_t *bytes = store->peek(backing, pageOf(observationBase));
            const Residency resident =
                bytes == nullptr ? Residency{}
                                 : residency(bytes, reclaimPages * guestPage, host.pageSize());
            JsonLine line;
            line.string("type", "reclaim")
                .string("mode", reclaimName(mode))
                .string("scenario", keepsOne ? "interior" : "full")
                .string("checkpoint", checkpoint)
                .count("accessibleGuestPages", accessiblePages())
                .count("backedBytes", accounting.backedBytes)
                .count("retainedBytes", accounting.retainedBytes)
                .count("storeVirtualBytes", accounting.virtualBytes)
                .count("hostAdvises", host.counters().advises)
                .flag("residencyAvailable", resident.available)
                .count("residentHostPages", resident.residentHostPages)
                .count("rangeHostPages", reclaimPages * guestPage / host.pageSize())
                .flag("taskMemoryAvailable", task.available)
                .count("taskVirtualBytes", task.virtualSize)
                .count("taskResidentBytes", task.residentSize)
                .count("taskFootprintBytes", task.physicalFootprint);

            if (contents != nullptr) {
                line.count("staleGuestPages", contents->stale)
                    .count("zeroGuestPages", contents->zero)
                    .count("otherGuestPages", contents->other)
                    .count("keptGuestPages", contents->kept)
                    .count("keptGuestPagesIntact", contents->keptIntact);
            }

            line.emit();
        }
    } // namespace

    void timeCase(const CaseSpec &spec, const CandidateSpec &candidate, uint32_t process,
                  uint32_t samples) {
        const Workload workload = spec.build();
        std::vector<Phase> phases = phasesOf(workload);
        const std::vector<double> cold = runOnce(workload, candidate, phases);

        for (size_t index = 0; index < phases.size(); ++index) {
            phases[index].coldNanoseconds = cold[index];
        }

        for (uint32_t sample = 0; sample < samples; ++sample) {
            const std::vector<double> elapsed = runOnce(workload, candidate, phases);

            for (size_t index = 0; index < phases.size(); ++index) {
                phases[index].nanoseconds.push_back(elapsed[index]);
            }
        }

        JsonLine()
            .string("type", "case")
            .string("case", spec.id)
            .string("candidate", candidate.name)
            .count("process", process)
            .count("samples", samples)
            .count("peakCommittedBytes", workload.peakCommittedBytes)
            .emit();

        for (const Phase &phase : phases) {
            JsonLine()
                .string("type", "samples")
                .string("case", spec.id)
                .string("candidate", candidate.name)
                .count("process", process)
                .string("phase", phase.name)
                .count("operations", phase.operations)
                .count("pages", phase.pages)
                .real("coldNanoseconds", phase.coldNanoseconds)
                .array("nanoseconds", phase.nanoseconds)
                .emit();
        }
    }

    void observeCase(const CaseSpec &spec, const CandidateSpec &candidate) {
        const Workload workload = spec.build();
        Instance instance(candidate);
        Peaks peaks;
        uint64_t index = 0;
        emitObservation(spec, candidate, "start", index++, instance);

        for (const Step &step : workload.steps) {
            if (step.kind == Step::Kind::Checkpoint) {
                emitObservation(spec, candidate, step.phase, index++, instance);
                continue;
            }

            SpanStats stats;
            runStep(*instance.space, step, &stats);
            peaks.update(instance);

            if (step.kind == Step::Kind::Sweep) {
                JsonLine()
                    .string("type", "spans")
                    .string("case", spec.id)
                    .string("candidate", candidate.name)
                    .count("ranges", stats.ranges)
                    .count("spans", stats.spans)
                    .count("bytes", stats.bytes)
                    .count("longestSpanBytes", stats.longest)
                    .count("backingBoundaries", stats.spans - stats.ranges)
                    .emit();
            }
        }

        JsonLine()
            .string("type", "peaks")
            .string("case", spec.id)
            .string("candidate", candidate.name)
            .count("peakStoreUnits", peaks.units)
            .count("peakCapacityBytes", peaks.capacity)
            .count("peakBackedBytes", peaks.backed)
            .count("peakRetainedBytes", peaks.retained)
            .count("peakMetadataBytes", peaks.metadata)
            .flag("footprintAvailable", peaks.footprintAvailable)
            .count("peakTaskFootprintBytes", peaks.footprint)
            .emit();
    }

    void observeReclamation(Reclaim mode, bool interior) {
        ReclaimRun run(mode, interior);
        run.reserve();
        run.commitAll();
        run.emit("committed", nullptr);
        run.touchAll();
        run.emit("touched", nullptr);
        run.decommit();
        run.emit("decommitted", nullptr);

        // Reclamation that follows advice may be deferred, so look again after a pause.
        std::this_thread::sleep_for(std::chrono::seconds(2));
        run.emit("decommitted-2s", nullptr);

        const Contents retained = run.peekRetained();
        run.emit("peeked", &retained);
        require(retained.keptIntact == retained.kept, "a committed neighbor lost its contents");

        // Recommit. Whatever the host kept, the guest must read zeros.
        run.commitAll();
        const Contents recommitted = run.loadRecommitted();
        run.emit("recommitted", &recommitted);
        require(recommitted.stale == 0 && recommitted.other == 0,
                "a recommitted page did not read as zero");
        require(recommitted.keptIntact == recommitted.kept,
                "a committed neighbor lost its contents");

        run.release();
        run.emit("released", nullptr);
    }
} // namespace forge::research
