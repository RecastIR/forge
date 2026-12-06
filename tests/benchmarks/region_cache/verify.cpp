#include "verify.h"

#include "../research/json_line.h"
#include "candidates.h"
#include "oracle.h"
#include "production.h"
#include "traces.h"

#include <array>
#include <cstring>
#include <deque>
#include <map>
#include <optional>
#include <stdexcept>
#include <string>

namespace forge::research {
    namespace {
        using Outcomes = std::vector<Outcome>;
        using Snapshot = std::map<uint64_t, std::vector<uint8_t>>;

        // One outcome per trace operation. Mapping operations record an empty outcome.
        struct RunResult {
            Outcomes outcomes;
            Snapshot snapshot;
        };

        // Research mappings over owned backing. Retired backing stays allocated until the run
        // ends, so a stale native pointer reads old, distinguishable bytes instead of freed
        // memory. Each allocation also has a scalar-width tail, so a defective cache that
        // admits an access past a region's end stays in bounds. Both keep negative controls
        // observable as mismatches rather than undefined behavior.
        struct OwnedSpace {
            AddressSpace space;
            std::deque<std::vector<uint8_t>> backing;

            void apply(const Op &op) {
                bool applied = false;

                if (op.kind == OpKind::Map) {
                    backing.push_back(fillBytes(op.value, op.size));
                    backing.back().resize(op.size + maxScalarWidth);
                    applied = space.map(op.address, op.size, op.permissions, backing.back().data());
                } else if (op.kind == OpKind::Protect) {
                    applied = space.protect(op.address, op.permissions);
                } else if (op.kind == OpKind::Unmap) {
                    applied = space.unmap(op.address);
                }

                if (!applied) {
                    throw std::logic_error("trace mapping operation was rejected");
                }
            }

            Snapshot snapshot() const {
                Snapshot bytes;

                for (const auto &region : space.regions()) {
                    bytes[region.guest].assign(region.native, region.native + region.size);
                }

                return bytes;
            }
        };

        bool isAccess(const Op &op) { return op.kind == OpKind::Load || op.kind == OpKind::Store; }

        size_t outcomeClass(const Outcome &outcome) {
            if (outcome.failure.status == Status::Unsupported) {
                return 4;
            }

            if (outcome.failure.status != Status::Fault) {
                return 0;
            }

            switch (outcome.failure.reason) {
            case FORGE_RT_FAULT_UNMAPPED:
                return 1;
            case FORGE_RT_FAULT_PERMISSION:
                return 2;
            default:
                return 3;
            }
        }

        RunResult runOracle(const Trace &trace) {
            Oracle oracle;
            RunResult result;

            for (const auto &op : trace.ops) {
                Outcome outcome{};

                if (op.kind == OpKind::Map) {
                    oracle.map(op.address, fillBytes(op.value, op.size), op.permissions);
                } else if (op.kind == OpKind::Protect) {
                    oracle.protect(op.address, op.permissions);
                } else if (op.kind == OpKind::Unmap) {
                    oracle.unmap(op.address);
                } else if (op.kind == OpKind::Load) {
                    outcome = oracle.load(op.address, op.width);
                } else {
                    outcome = oracle.store(op.address, op.width, op.value);
                }

                result.outcomes.push_back(outcome);
            }

            for (const auto &mapping : oracle.mappings()) {
                result.snapshot[mapping.guest] = mapping.bytes;
            }

            return result;
        }

        template <typename Candidate> Outcome perform(Candidate &candidate, const Op &op) {
            if (op.kind == OpKind::Load) {
                return loadScalar(candidate, op.address, op.width);
            }

            return storeScalar(candidate, op.address, op.width, op.value);
        }

        template <typename Make> RunResult runCandidate(const Trace &trace, Make make) {
            OwnedSpace owned;
            auto candidate = make(owned.space);
            RunResult result;

            for (const auto &op : trace.ops) {
                if (isAccess(op)) {
                    result.outcomes.push_back(perform(candidate, op));
                } else {
                    owned.apply(op);
                    result.outcomes.emplace_back();
                }
            }

            result.snapshot = owned.snapshot();
            return result;
        }

        std::optional<size_t> firstMismatch(const RunResult &expected, const RunResult &actual) {
            for (size_t i = 0; i < expected.outcomes.size(); ++i) {
                if (i >= actual.outcomes.size() || expected.outcomes[i] != actual.outcomes[i]) {
                    return i;
                }
            }

            return std::nullopt;
        }

        void describe(JsonLine &line, std::string_view prefix, const Outcome &outcome) {
            line.count(std::string(prefix) + "Status",
                       static_cast<uint64_t>(outcome.failure.status))
                .count(std::string(prefix) + "Address", outcome.failure.address)
                .count(std::string(prefix) + "Reason", outcome.failure.reason)
                .count(std::string(prefix) + "Value", outcome.value);
        }

        // Report one comparison. A negative control passes when it is detected.
        bool report(const Trace &trace, std::string_view candidate, const RunResult &expected,
                    const RunResult &actual, bool negativeControl = false) {
            const auto mismatch = firstMismatch(expected, actual);
            const bool bytesMatch = expected.snapshot == actual.snapshot;
            const bool equivalent = !mismatch && bytesMatch;
            const bool passed = negativeControl ? !equivalent : equivalent;
            // The expected outcome mix shows which paths a passing comparison exercised.
            std::array<uint64_t, 5> mix{}; // ok, unmapped, permission, overflow, unsupported

            for (size_t i = 0; i < trace.ops.size(); ++i) {
                if (isAccess(trace.ops[i])) {
                    ++mix[outcomeClass(expected.outcomes[i])];
                }
            }

            JsonLine line;
            line.string("type", "verify")
                .string("trace", trace.name)
                .count("seed", trace.seed)
                .string("candidate", candidate)
                .string("expectation", negativeControl ? "detect-defect" : "equivalent")
                .count("operations", trace.ops.size())
                .count("accesses", mix[0] + mix[1] + mix[2] + mix[3] + mix[4])
                .count("expectedOk", mix[0])
                .count("expectedUnmapped", mix[1])
                .count("expectedPermission", mix[2])
                .count("expectedOverflow", mix[3])
                .count("expectedUnsupported", mix[4])
                .flag("bytesMatch", bytesMatch)
                .string("result", passed ? "passed" : "failed");

            if (mismatch) {
                const auto &op = trace.ops[*mismatch];
                line.count("mismatchIndex", *mismatch)
                    .count("mismatchAddress", op.address)
                    .count("mismatchWidth", op.width);
                describe(line, "expected", expected.outcomes[*mismatch]);
                describe(line, "actual", actual.outcomes[*mismatch]);
            }

            line.emit();
            return passed;
        }

        ExecutionScope &emulatedScope() {
            static ExecutionScope scope;
            return scope;
        }

        // Every semantic research candidate, constructed over a supplied address space.
        template <typename Visit> void forEachCandidate(Visit &&visit) {
            visit("sorted-checked", [](const AddressSpace &space) {
                return SortedResolver<Ladder::Checked>(space, emulatedScope());
            });
            visit("sorted-scoped", [](const AddressSpace &space) {
                return SortedResolver<Ladder::Scoped>(space, emulatedScope());
            });
            visit("sorted-locked", [](const AddressSpace &space) {
                return SortedResolver<Ladder::Locked>(space, emulatedScope());
            });
            visit("last-run", [](const AddressSpace &space) { return RegionCache<1>(space); });
            visit("assoc-4", [](const AddressSpace &space) { return RegionCache<4>(space); });
            visit("assoc-8", [](const AddressSpace &space) { return RegionCache<8>(space); });
            visit("assoc-16", [](const AddressSpace &space) { return RegionCache<16>(space); });
        }

        bool verifyCandidates(const Trace &trace, const RunResult &expected) {
            bool passed = true;

            forEachCandidate([&](std::string_view name, auto make) {
                passed &= report(trace, name, expected, runCandidate(trace, make));
            });

            return passed;
        }

        // A rebased trace must produce the same outcomes, with relocatable fault addresses
        // moved by delta, and the same final bytes at the moved addresses.
        bool verifyRebased(const Trace &base, const RunResult &original, const Trace &moved,
                           const RunResult &rebased, uint64_t delta) {
            RunResult shifted{original.outcomes, {}};

            for (size_t i = 0; i < shifted.outcomes.size(); ++i) {
                auto &failure = shifted.outcomes[i].failure;

                if (failure.status == Status::Fault && !base.ops[i].absolute) {
                    failure.address += delta;
                }
            }

            for (const auto &[guest, bytes] : original.snapshot) {
                shifted.snapshot[guest + delta] = bytes;
            }

            return report(moved, "oracle-rebased", shifted, rebased);
        }

        bool verifyResearchTraces() {
            constexpr uint64_t lowBase = 0x20000;
            constexpr uint64_t highBase = UINT64_C(0x7ffe00000000);
            constexpr uint64_t topBase = UINT64_MAX - 0xfffff;
            std::vector<Trace> traces{boundaryTrace(lowBase), invalidationTrace(lowBase)};

            for (const auto seed : {uint64_t{1}, uint64_t{2}, uint64_t{3}}) {
                traces.push_back(randomTrace(seed, lowBase, 100000));
            }

            bool passed = true;

            for (const auto &trace : traces) {
                const auto expected = runOracle(trace);
                passed &= verifyCandidates(trace, expected);

                for (const auto &[delta, suffix] : {std::pair{highBase - lowBase, "@high"},
                                                    std::pair{topBase - lowBase, "@top"}}) {
                    const auto moved = rebase(trace, delta, suffix);
                    const auto rebased = runOracle(moved);
                    passed &= verifyRebased(trace, expected, moved, rebased, delta);
                    passed &= verifyCandidates(moved, rebased);
                }
            }

            return passed;
        }

        // Each control removes one required hit check. The suite must notice every one.
        bool verifyNegativeControls() {
            const std::vector<Trace> traces{boundaryTrace(0x20000), invalidationTrace(0x20000)};
            bool passed = true;

            const auto check = [&](std::string_view name, auto make) {
                bool detected = false;

                for (const auto &trace : traces) {
                    const auto expected = runOracle(trace);
                    const auto actual = runCandidate(trace, make);
                    detected |=
                        firstMismatch(expected, actual) || expected.snapshot != actual.snapshot;
                }

                JsonLine()
                    .string("type", "negative-control")
                    .string("candidate", name)
                    .string("result", detected ? "detected" : "missed")
                    .emit();
                passed &= detected;
            };

            check("last-run-ignores-revision", [](const AddressSpace &space) {
                return RegionCache<1, Defect::IgnoreRevision>(space);
            });
            check("last-run-ignores-width", [](const AddressSpace &space) {
                return RegionCache<1, Defect::IgnoreWidth>(space);
            });
            check("last-run-ignores-permission", [](const AddressSpace &space) {
                return RegionCache<1, Defect::IgnorePermission>(space);
            });
            return passed;
        }

        // Executes production mapping changes and accesses immediately and records them with
        // their concrete guest addresses, so the same trace can replay on the other models.
        class ProductionRecorder {
          public:
            ProductionRecorder(forge_rt_execution &execution, Trace &trace, RunResult &result)
                : services(execution), production(execution), trace(trace), result(result) {}

            uint64_t mapHeap(uint64_t size) {
                const uint64_t guest = services.allocate(size);
                fill(guest, size, readWrite);
                return guest;
            }

            void mapRow(uint64_t row) { fill(row, guestPage, readWrite); }

            void unmapHeap(uint64_t guest) {
                services.release(guest);
                live.erase(guest);
                record(unmapOp(guest), {});
            }

            // Removal and reallocation of the same size. The CRT heap reuses the lowest
            // vacant fitting address, which the scenario arranges to be the same VA.
            void replaceHeap(uint64_t guest) {
                const uint64_t size = live.at(guest);
                unmapHeap(guest);

                if (mapHeap(size) != guest) {
                    throw std::runtime_error("replacement did not reuse the guest VA");
                }
            }

            void protectRow(uint64_t row, uint32_t permissions) {
                services.protect(row, guestPage, permissions == readWrite);
                record(protectOp(row, permissions), {});
            }

            void access(const Op &op) { record(op, perform(production, op)); }

            void finish() {
                for (const auto &[guest, size] : live) {
                    result.snapshot[guest] = services.read(guest, size);
                }
            }

          private:
            void fill(uint64_t guest, uint64_t size, uint32_t permissions) {
                services.write(guest, fillBytes(nextTag, size));
                live[guest] = size;
                record(mapOp(guest, size, permissions, nextTag++), {});
            }

            void record(const Op &op, Outcome outcome) {
                trace.ops.push_back(op);
                result.outcomes.push_back(outcome);
            }

            ManagedServices services;
            ProductionAccess production;
            Trace &trace;
            RunResult &result;
            std::map<uint64_t, uint64_t> live;
            uint64_t nextTag = 100;
        };

        struct HeapLayout {
            uint64_t a, b, c;
        };

        // A and B abut. A freed spacer leaves a gap before C, and C's 40 bytes leave unmapped
        // alignment padding after it. The fence below A is modeled but never targeted, so
        // accesses before A observe known bytes.
        HeapLayout buildProductionLayout(ProductionRecorder &recorder) {
            recorder.mapHeap(64);
            const auto a = recorder.mapHeap(64);
            const auto b = recorder.mapHeap(48);
            const auto spacer = recorder.mapHeap(32);
            const auto c = recorder.mapHeap(40);
            recorder.unmapHeap(spacer);
            recorder.mapRow(imageRow0);
            recorder.mapRow(imageRow1);

            if (b != a + 64 || spacer != b + 48 || c != spacer + 32) {
                throw std::runtime_error("unexpected production heap layout");
            }

            return {a, b, c};
        }

        void scriptedProductionAccesses(ProductionRecorder &recorder, const HeapLayout &heap) {
            std::vector<Op> ops;

            for (const auto &[guest, size] :
                 {std::pair{heap.a, uint64_t{64}}, std::pair{heap.b, uint64_t{48}},
                  std::pair{heap.c, uint64_t{40}}, std::pair{imageRow0, guestPage},
                  std::pair{imageRow1, guestPage}}) {
                appendEdgeProbes(ops, guest, size);
            }

            appendOverflowProbes(ops);

            for (const auto &op : ops) {
                recorder.access(op);
            }

            // Narrowing through VirtualProtect, then widening again.
            recorder.protectRow(imageRow1, readAccess);
            recorder.access(storeOp(imageRow1 + 8, 8, 1));
            recorder.access(storeOp(imageRow1 - 4, 8, 2));
            recorder.access(loadOp(imageRow1 + 8, 8));
            recorder.protectRow(imageRow1, readWrite);
            recorder.access(storeOp(imageRow1 + 8, 8, 3));
            recorder.replaceHeap(heap.a);
            recorder.access(loadOp(heap.a + 8, 8));
        }

        void randomProductionAccesses(ProductionRecorder &recorder, const HeapLayout &heap,
                                      uint64_t seed) {
            constexpr size_t accesses = 20000;
            constexpr size_t mutationInterval = 500;
            SplitMix random(seed);
            const std::vector<LiveRange> ranges{{heap.a, 64},
                                                {heap.b, 48},
                                                {heap.c, 40},
                                                {imageRow0, guestPage},
                                                {imageRow1, guestPage}};
            bool rowWritable = true;

            for (size_t i = 0; i < accesses; ++i) {
                if (i % mutationInterval == mutationInterval - 1) {
                    // Replacing C would merge the spacer gap, so the allocator could move it.
                    if (random.below(2) == 0) {
                        recorder.replaceHeap(ranges[random.below(2)].guest);
                    } else {
                        rowWritable = !rowWritable;
                        recorder.protectRow(imageRow1, rowWritable ? readWrite : readAccess);
                    }
                }

                recorder.access(randomAccess(random, ranges));
            }

            if (!rowWritable) {
                recorder.protectRow(imageRow1, readWrite);
            }
        }

        bool verifyProduction(uint64_t seed) {
            Trace trace{"production", seed, {}};
            RunResult production;
            const auto status = runManaged([&](forge_rt_execution &execution) {
                ProductionRecorder recorder(execution, trace, production);
                const auto heap = buildProductionLayout(recorder);
                scriptedProductionAccesses(recorder, heap);
                randomProductionAccesses(recorder, heap, seed);
                recorder.finish();
                return 0;
            });

            if (status != 0) {
                JsonLine()
                    .string("type", "verify")
                    .string("trace", "production")
                    .string("result", "failed")
                    .emit();
                return false;
            }

            const auto expected = runOracle(trace);
            bool passed = report(trace, "production", expected, production);
            passed &= verifyCandidates(trace, expected);
            return passed;
        }

        // Fixed regions for the counter scenarios: A and B abut, the others stand apart.
        constexpr uint64_t counterBase = 0x100000;
        constexpr std::array<uint64_t, 5> counterRegions{counterBase, counterBase + 0x1000,
                                                         counterBase + 0x3000, counterBase + 0x5000,
                                                         counterBase + 0x7000};

        template <typename Cache> void load(Cache &cache, uint64_t address, uint32_t width = 8) {
            loadScalar(cache, address, width);
        }

        void mapCounterRegions(OwnedSpace &owned) {
            for (size_t i = 0; i < counterRegions.size(); ++i) {
                owned.apply(mapOp(counterRegions[i], 0x1000, readWrite, 500 + i));
            }
        }

        // The caller owns the space and the cache, which borrows it, and reads the counters.
        template <typename Cache> void counterScript(OwnedSpace &owned, Cache &cache, int script) {
            const auto a = counterRegions[0];
            const auto b = counterRegions[1];

            if (script == 0) {
                load(cache, a);
                load(cache, a + 8);
                load(cache, a + 16);
            } else if (script == 1) {
                for (int i = 0; i < 4; ++i) {
                    load(cache, a);
                    load(cache, counterRegions[2]);
                }
            } else if (script == 2) {
                for (int round = 0; round < 2; ++round) {
                    for (const auto region : counterRegions) {
                        load(cache, region);
                    }
                }
            } else if (script == 3) {
                load(cache, a);
                load(cache, a + 8);
                owned.apply(protectOp(a, readAccess));
                load(cache, a);
                storeScalar(cache, a, 8, 1);
                load(cache, a);
                load(cache, b + 8);
                owned.apply(unmapOp(b));
                owned.apply(mapOp(b, 0x1000, readWrite, 900));
                const auto replaced = loadScalar(cache, b, 8);
                const auto fresh = fillBytes(900, 8);
                uint64_t expected = 0;
                std::memcpy(&expected, fresh.data(), 8);

                if (replaced.value != expected) {
                    throw std::runtime_error("replacement returned stale bytes");
                }
            } else {
                load(cache, a + 0xffc);
                load(cache, a + 0xffc);
                load(cache, a);
                load(cache, a + 0xffc, 4);
            }
        }

        struct CounterExpectation {
            const char *script;
            CacheCounters lastRun;
            CacheCounters assoc4;
        };

        // Expected {hits, misses, filled, faults, unsupported, flushes}.
        constexpr std::array<CounterExpectation, 5> counterExpectations{{
            {"locality", {2, 1, 1, 0, 0, 0}, {2, 1, 1, 0, 0, 0}},
            {"alternate-two", {0, 8, 8, 0, 0, 0}, {6, 2, 2, 0, 0, 0}},
            {"cycle-five", {0, 10, 10, 0, 0, 0}, {0, 10, 10, 0, 0, 0}},
            {"invalidation", {2, 5, 4, 1, 0, 2}, {2, 5, 4, 1, 0, 2}},
            {"crossing", {1, 3, 1, 0, 2, 0}, {1, 3, 1, 0, 2, 0}},
        }};

        void describeCounters(JsonLine &line, std::string_view prefix, const CacheCounters &c) {
            const std::string p(prefix);
            line.count(p + "Hits", c.hits)
                .count(p + "Misses", c.misses)
                .count(p + "Filled", c.filled)
                .count(p + "Faults", c.faults)
                .count(p + "Unsupported", c.unsupported)
                .count(p + "Flushes", c.flushes);
        }

        template <typename Cache>
        bool checkCounters(const char *candidate, int script, const CacheCounters &expected) {
            OwnedSpace owned;
            mapCounterRegions(owned);
            Cache cache(owned.space);
            counterScript(owned, cache, script);
            const auto actual = cache.counters;
            JsonLine line;
            line.string("type", "counters")
                .string("script", counterExpectations[static_cast<size_t>(script)].script)
                .string("candidate", candidate)
                .string("result", actual == expected ? "passed" : "failed");
            describeCounters(line, "expected", expected);
            describeCounters(line, "actual", actual);
            line.emit();
            return actual == expected;
        }
    } // namespace

    bool runVerification() {
        bool passed = verifyResearchTraces();
        passed &= verifyNegativeControls();

        for (const auto seed : {uint64_t{11}, uint64_t{12}}) {
            passed &= verifyProduction(seed);
        }

        return passed;
    }

    bool runCounterScenarios() {
        if (!statsBuild) {
            JsonLine()
                .string("type", "counters")
                .string("result", "not run")
                .string("reason", "counters are compiled only into the statistics build")
                .emit();
            return true;
        }

        bool passed = true;

        for (size_t i = 0; i < counterExpectations.size(); ++i) {
            const auto script = static_cast<int>(i);
            passed &=
                checkCounters<RegionCache<1>>("last-run", script, counterExpectations[i].lastRun);
            passed &=
                checkCounters<RegionCache<4>>("assoc-4", script, counterExpectations[i].assoc4);
        }

        return passed;
    }
} // namespace forge::research
