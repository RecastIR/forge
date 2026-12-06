#include "timing.h"

#include "../research/json_line.h"
#include "address_space.h"
#include "candidates.h"
#include "loops.h"
#include "production.h"
#include "traces.h"

#include <array>
#include <chrono>
#include <cstring>
#include <functional>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace forge::research {
    namespace loops {
        void accessFailed(uint64_t address) {
            throw std::runtime_error("timed access failed at guest VA " + std::to_string(address));
        }
    } // namespace loops

    namespace {
        using Clock = std::chrono::steady_clock;
        constexpr uint64_t kib = 1024;
        constexpr uint64_t mib = 1024 * kib;
        constexpr uint64_t defaultAccesses = uint64_t{1} << 21U;
        constexpr uint64_t chaseNode = 64;
        constexpr uint32_t ladderBits = lookupBit | checkedBit | scopedBit | lockedBit;
        constexpr uint32_t cacheBits = lastRunBit | assoc4Bit | assoc8Bit | assoc16Bit;
        constexpr uint32_t allBits = nativeBit | productionBit | ladderBits | cacheBits;

        constexpr CaseSpec sequential(std::string_view id, bool write, uint32_t regions,
                                      uint64_t regionSize) {
            return {id,      Family::Sequential, write,   regions,        regionSize,
                    regions, Mutation::None,     allBits, defaultAccesses};
        }

        constexpr CaseSpec chase(std::string_view id, uint32_t regions, uint64_t regionSize,
                                 uint64_t accesses) {
            return {id,      Family::Chase,  false,   regions, regionSize,
                    regions, Mutation::None, allBits, accesses};
        }

        constexpr CaseSpec alternating(std::string_view id, uint32_t regions, uint32_t live,
                                       uint32_t candidates) {
            return {id,   Family::Alternating, false,      regions,        4 * kib,
                    live, Mutation::None,      candidates, defaultAccesses};
        }

        constexpr CaseSpec mutation(std::string_view id, Mutation kind, uint32_t candidates) {
            return {id, Family::Mutation, false, 8, 4 * kib, 8, kind, candidates, defaultAccesses};
        }

        constexpr std::array catalog{
            sequential("seq-read-r1-32k", false, 1, 32 * kib),
            sequential("seq-read-r8-32k", false, 8, 4 * kib),
            sequential("seq-read-r1-32m", false, 1, 32 * mib),
            sequential("seq-read-r8-32m", false, 8, 4 * mib),
            sequential("seq-write-r1-32k", true, 1, 32 * kib),
            sequential("seq-write-r8-32k", true, 8, 4 * kib),
            sequential("seq-write-r1-32m", true, 1, 32 * mib),
            sequential("seq-write-r8-32m", true, 8, 4 * mib),
            chase("chase-r1-32k", 1, 32 * kib, defaultAccesses),
            chase("chase-r4-32k", 4, 8 * kib, defaultAccesses),
            chase("chase-r16-32k", 16, 2 * kib, defaultAccesses),
            chase("chase-r64-32k", 64, 512, defaultAccesses),
            chase("chase-r1-32m", 1, 32 * mib, defaultAccesses / 2),
            chase("chase-r64-32m", 64, 512 * kib, defaultAccesses / 2),
            alternating("alt-r2", 2, 2, allBits),
            alternating("alt-r4", 4, 4, allBits),
            alternating("alt-r5", 5, 5, allBits),
            alternating("alt-r8", 8, 8, allBits),
            alternating("alt-r9", 9, 9, allBits),
            alternating("alt-r16", 16, 16, allBits),
            alternating("alt-r17", 17, 17, allBits),
            alternating("scale-l8", 2, 8, productionBit | ladderBits),
            alternating("scale-l64", 2, 64, productionBit | ladderBits),
            alternating("scale-l512", 2, 512, productionBit | ladderBits),
            mutation("mutate-replace-r8", Mutation::Replace,
                     productionBit | checkedBit | cacheBits),
            mutation("mutate-protect-r8", Mutation::Protect, checkedBit | cacheBits),
            CaseSpec{"image-write-32k", Family::ImageWrite, true, 1, imageWriteRowSize, 1,
                     Mutation::None, nativeBit | productionBit | checkedBit | lastRunBit,
                     defaultAccesses},
        };

        const char *familyName(Family family) {
            constexpr std::array names{"sequential", "chase", "alternating", "mutation",
                                       "image-write"};
            return names[static_cast<size_t>(family)];
        }

        const char *mutationName(Mutation mutation) {
            constexpr std::array names{"none", "replace", "protect"};
            return names[static_cast<size_t>(mutation)];
        }

        enum class Flavor : uint8_t { Guest, Native };

        uint64_t nativeAddress(const uint8_t *bytes) { return reinterpret_cast<uintptr_t>(bytes); }

        uint64_t qwordAt(const uint8_t *bytes) {
            uint64_t value = 0;
            std::memcpy(&value, bytes, sizeof(value));
            return value;
        }

        // The mapped working set, shared by every candidate in this process. Production
        // allocations supply the guest VAs and the native bytes. The research address space
        // maps the same VAs to the same bytes, so backing organization never differs.
        class Workload {
          public:
            Workload(const CaseSpec &spec, ManagedServices &services, AddressSpace &space)
                : spec(spec), services(services), space(space) {}

            void build();
            void prepare(Flavor flavor);
            uint64_t accessesPerSample() const;
            uint64_t run(auto &candidate, Flavor flavor, uint64_t salt,
                         const std::function<void(size_t)> &mutate);
            void check(Flavor flavor, uint64_t result, uint64_t salt) const;
            std::function<void(size_t)> researchMutation();
            std::function<void(size_t)> productionReplacement();

            const CaseSpec &spec;
            uint64_t setupNanoseconds = 0;

          private:
            const std::vector<uint64_t> &bases(Flavor flavor) const {
                return flavor == Flavor::Guest ? guest : native;
            }

            uint64_t qwordsPerRegion() const { return spec.regionSize / 8; }

            size_t passes() const;
            uint64_t nodeAddress(Flavor flavor, uint64_t node) const;
            void writeChain(Flavor flavor);
            void computeExpectations();
            void checkStores(Flavor flavor, uint64_t salt) const;

            ManagedServices &services;
            AddressSpace &space;
            std::vector<uint64_t> guest;
            std::vector<uint64_t> native;
            std::vector<uint8_t *> backing;
            std::vector<std::vector<uint8_t>> patterns;
            std::vector<uint32_t> successor;
            std::optional<Flavor> chainFlavor;
            bool spaceStale = false;
            uint64_t passSum = 0;
            uint64_t alternatingSum = 0;
            std::array<uint64_t, 2> chaseSum{};
        };

        void Workload::build() {
            const auto start = Clock::now();

            for (uint32_t r = 0; r < spec.regions; ++r) {
                const uint64_t address = spec.family == Family::ImageWrite
                                             ? imageWriteRow
                                             : services.allocate(spec.regionSize);
                guest.push_back(address);
                backing.push_back(services.native(address));
                native.push_back(nativeAddress(backing.back()));
                patterns.push_back(fillBytes(1000 + r, spec.regionSize));
                std::memcpy(backing.back(), patterns.back().data(), spec.regionSize);

                if (!space.map(address, spec.regionSize, readWrite, backing.back())) {
                    throw std::runtime_error("research mapping of a working region failed");
                }
            }

            for (uint32_t i = spec.regions; i < spec.live; ++i) {
                const uint64_t address = services.allocate(64);

                if (!space.map(address, 64, readWrite, services.native(address))) {
                    throw std::runtime_error("research mapping of a background region failed");
                }
            }

            if (spec.family == Family::Chase) {
                const uint64_t nodes = spec.regions * spec.regionSize / chaseNode;
                successor.resize(nodes);
                SplitMix random(nodes * 7919 + spec.regions);

                // Sattolo's algorithm yields one cycle through every node.
                for (uint64_t n = 0; n < nodes; ++n) {
                    successor[n] = static_cast<uint32_t>(n);
                }

                for (uint64_t n = nodes - 1; n > 0; --n) {
                    std::swap(successor[n], successor[random.below(n)]);
                }
            }

            computeExpectations();
            setupNanoseconds = static_cast<uint64_t>(
                std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count());
        }

        size_t Workload::passes() const {
            const uint64_t pass = spec.regions * qwordsPerRegion();

            if (pass == 0) {
                throw std::logic_error("a case needs at least one qword per pass");
            }

            return static_cast<size_t>(std::max<uint64_t>(1, spec.accesses / pass));
        }

        uint64_t Workload::accessesPerSample() const {
            if (spec.family == Family::Chase || spec.family == Family::Alternating) {
                return spec.accesses;
            }

            return passes() * spec.regions * qwordsPerRegion();
        }

        uint64_t Workload::nodeAddress(Flavor flavor, uint64_t node) const {
            return bases(flavor)[node % spec.regions] + (node / spec.regions) * chaseNode;
        }

        void Workload::writeChain(Flavor flavor) {
            for (uint64_t n = 0; n < successor.size(); ++n) {
                const uint64_t next = nodeAddress(flavor, successor[n]);
                const uint64_t offset = (n / spec.regions) * chaseNode;
                std::memcpy(backing[n % spec.regions] + offset, &next, sizeof(next));
            }

            chainFlavor = flavor;
        }

        void Workload::computeExpectations() {
            for (uint32_t r = 0; r < spec.regions; ++r) {
                for (uint64_t q = 0; q < qwordsPerRegion(); ++q) {
                    passSum += qwordAt(patterns[r].data() + 8 * q);
                }
            }

            size_t region = 0;
            uint64_t offset = 0;

            for (uint64_t i = 0; i < spec.accesses && spec.family == Family::Alternating; ++i) {
                alternatingSum += qwordAt(patterns[region].data() + offset);

                if (++region == spec.regions) {
                    region = 0;
                    offset = offset + 8 == spec.regionSize ? 0 : offset + 8;
                }
            }

            for (const auto flavor : {Flavor::Guest, Flavor::Native}) {
                uint64_t node = 0;

                for (uint64_t i = 0; i < spec.accesses && !successor.empty(); ++i) {
                    node = successor[node];
                    chaseSum[static_cast<size_t>(flavor)] += nodeAddress(flavor, node);
                }
            }
        }

        // Outside timing: install the chain for the candidate's address flavor, and remap the
        // research space after a production replacement moved native backing.
        void Workload::prepare(Flavor flavor) {
            if (spec.family == Family::Chase && chainFlavor != flavor) {
                writeChain(flavor);
            }

            if (spaceStale) {
                for (uint32_t r = 0; r < spec.regions; ++r) {
                    if (!space.unmap(guest[r]) ||
                        !space.map(guest[r], spec.regionSize, readWrite, backing[r])) {
                        throw std::runtime_error("research remapping failed");
                    }
                }

                spaceStale = false;
            }
        }

        uint64_t Workload::run(auto &candidate, Flavor flavor, uint64_t salt,
                               const std::function<void(size_t)> &mutate) {
            const auto *start = bases(flavor).data();
            const auto regions = static_cast<size_t>(spec.regions);

            switch (spec.family) {
            case Family::Sequential:
            case Family::ImageWrite:
                if (spec.write) {
                    loops::sequentialWrite(candidate, start, regions, spec.regionSize, passes(),
                                           salt);
                    return 0;
                }

                return loops::sequentialRead(candidate, start, regions, spec.regionSize, passes());
            case Family::Chase:
                return loops::chase(candidate, nodeAddress(flavor, 0),
                                    static_cast<size_t>(spec.accesses));
            case Family::Alternating:
                return loops::alternating(candidate, start, regions, spec.regionSize,
                                          static_cast<size_t>(spec.accesses));
            case Family::Mutation:
                return loops::mutationBatches(candidate, start, regions, spec.regionSize, passes(),
                                              mutate);
            }

            return 0;
        }

        void Workload::checkStores(Flavor flavor, uint64_t salt) const {
            for (uint32_t r = 0; r < spec.regions; ++r) {
                for (uint64_t offset = 0; offset < spec.regionSize; offset += 8) {
                    if (qwordAt(backing[r] + offset) != ((bases(flavor)[r] + offset) ^ salt)) {
                        throw std::runtime_error("timed stores did not reach the backing");
                    }
                }
            }
        }

        void Workload::check(Flavor flavor, uint64_t result, uint64_t salt) const {
            uint64_t expected = 0;

            if (spec.write) {
                checkStores(flavor, salt);
                return;
            }

            if (spec.family == Family::Chase) {
                expected = chaseSum[static_cast<size_t>(flavor)];
            } else if (spec.family == Family::Alternating) {
                expected = alternatingSum;
            } else {
                expected = passSum * passes();
            }

            if (result != expected) {
                throw std::runtime_error("timed checksum mismatch");
            }
        }

        std::function<void(size_t)> Workload::researchMutation() {
            if (spec.mutation == Mutation::Protect) {
                return [this](size_t r) {
                    if (!space.protect(guest[r], readAccess) ||
                        !space.protect(guest[r], readWrite)) {
                        throw std::runtime_error("research protection change failed");
                    }
                };
            }

            return [this](size_t r) {
                if (!space.unmap(guest[r]) ||
                    !space.map(guest[r], spec.regionSize, readWrite, backing[r])) {
                    throw std::runtime_error("research replacement failed");
                }

                std::memcpy(backing[r], patterns[r].data(), spec.regionSize);
            };
        }

        // Free and reallocate at the same VA, then restore the region's contents. The research
        // space is remapped to the new backing before any research candidate runs again.
        std::function<void(size_t)> Workload::productionReplacement() {
            return [this](size_t r) {
                services.release(guest[r]);

                if (services.allocate(spec.regionSize) != guest[r]) {
                    throw std::runtime_error("production replacement moved the guest VA");
                }

                backing[r] = services.native(guest[r]);
                native[r] = nativeAddress(backing[r]);
                std::memcpy(backing[r], patterns[r].data(), spec.regionSize);
                spaceStale = true;
            };
        }

        struct Runner {
            std::string_view name;
            std::function<double(uint64_t)> sample; // Nanoseconds per access.
            const CacheCounters *counters = nullptr;
        };

        template <typename Candidate>
        Runner makeRunner(std::string_view name, Candidate &candidate, Flavor flavor,
                          Workload &workload, const std::function<void(size_t)> &mutate) {
            auto sample = [&candidate, flavor, &workload, mutate](uint64_t salt) {
                workload.prepare(flavor);
                const auto start = Clock::now();
                const auto result = workload.run(candidate, flavor, salt, mutate);
                const auto elapsed = Clock::now() - start;
                workload.check(flavor, result, salt);
                const auto nanoseconds = std::chrono::duration<double, std::nano>(elapsed).count();
                return nanoseconds / static_cast<double>(workload.accessesPerSample());
            };

            return {name, sample};
        }

        // Every candidate instance for one process. Research candidates share one address
        // space, and each cache keeps its own derived state.
        struct CandidateSet {
            CandidateSet(forge_rt_execution &execution, const AddressSpace &space,
                         ExecutionScope &scope)
                : production(execution), lookup(space, scope), checked(space, scope),
                  scoped(space, scope), locked(space, scope), lastRun(space), assoc4(space),
                  assoc8(space), assoc16(space) {}

            NativeAccess native;
            ProductionAccess production;
            SortedResolver<Ladder::Lookup> lookup;
            SortedResolver<Ladder::Checked> checked;
            SortedResolver<Ladder::Scoped> scoped;
            SortedResolver<Ladder::Locked> locked;
            RegionCache<1> lastRun;
            RegionCache<4> assoc4;
            RegionCache<8> assoc8;
            RegionCache<16> assoc16;
        };

        std::vector<Runner> makeRunners(const CaseSpec &spec, CandidateSet &set,
                                        Workload &workload) {
            const auto research = workload.researchMutation();
            std::vector<Runner> runners;
            const auto add = [&](uint32_t bit, std::string_view name, auto &candidate,
                                 Flavor flavor, const std::function<void(size_t)> &mutate,
                                 const CacheCounters *counters) {
                if ((spec.candidates & bit) != 0) {
                    runners.push_back(makeRunner(name, candidate, flavor, workload, mutate));
                    runners.back().counters = counters;
                }
            };

            add(nativeBit, "native", set.native, Flavor::Native, research, nullptr);
            add(productionBit, "production", set.production, Flavor::Guest,
                workload.productionReplacement(), nullptr);
            add(lookupBit, "sorted-lookup", set.lookup, Flavor::Guest, research, nullptr);
            add(checkedBit, "sorted-checked", set.checked, Flavor::Guest, research, nullptr);
            add(scopedBit, "sorted-scoped", set.scoped, Flavor::Guest, research, nullptr);
            add(lockedBit, "sorted-locked", set.locked, Flavor::Guest, research, nullptr);
            add(lastRunBit, "last-run", set.lastRun, Flavor::Guest, research,
                &set.lastRun.counters);
            add(assoc4Bit, "assoc-4", set.assoc4, Flavor::Guest, research, &set.assoc4.counters);
            add(assoc8Bit, "assoc-8", set.assoc8, Flavor::Guest, research, &set.assoc8.counters);
            add(assoc16Bit, "assoc-16", set.assoc16, Flavor::Guest, research,
                &set.assoc16.counters);
            return runners;
        }

        void emitConfiguration(const CaseSpec &spec, const Workload &workload, uint32_t process,
                               uint32_t samples) {
            JsonLine()
                .string("type", "case")
                .string("case", spec.id)
                .string("family", familyName(spec.family))
                .flag("write", spec.write)
                .count("regions", spec.regions)
                .count("regionSize", spec.regionSize)
                .count("live", spec.live)
                .string("mutation", mutationName(spec.mutation))
                .count("process", process)
                .count("samples", samples)
                .count("accessesPerSample", workload.accessesPerSample())
                .count("setupNs", workload.setupNanoseconds)
                .flag("statsBuild", statsBuild)
                .emit();
        }

        // Time 4096 mapping changes alone, five times, outside any access loop.
        void emitMutationCost(const CaseSpec &spec, std::string_view name,
                              const std::function<void(size_t)> &mutate) {
            constexpr size_t changes = 4096;
            std::vector<double> samples;

            for (int repetition = 0; repetition < 5; ++repetition) {
                const auto start = Clock::now();

                for (size_t i = 0; i < changes; ++i) {
                    mutate(i % spec.regions);
                }

                const auto elapsed = std::chrono::duration<double, std::nano>(Clock::now() - start);
                samples.push_back(elapsed.count() / changes);
            }

            JsonLine()
                .string("type", "mutation-cost")
                .string("case", spec.id)
                .string("candidate", name)
                .array("samples", samples)
                .emit();
        }

        void timeRunners(const CaseSpec &spec, std::vector<Runner> &runners, uint32_t process,
                         uint32_t samples) {
            const size_t count = runners.size();
            std::vector<double> warmup(count);
            std::vector<std::vector<double>> times(count);
            std::vector<std::vector<double>> positions(count);

            for (size_t i = 0; i < count; ++i) {
                warmup[i] = runners[i].sample(1);
            }

            for (uint32_t s = 0; s < samples; ++s) {
                for (size_t slot = 0; slot < count; ++slot) {
                    // Rotate the order every sample and reverse it in odd processes.
                    const size_t rotated = (s + slot) % count;
                    const size_t index = process % 2 == 0 ? rotated : count - 1 - rotated;
                    times[index].push_back(runners[index].sample(2 + s));
                    positions[index].push_back(static_cast<double>(slot));
                }
            }

            for (size_t i = 0; i < count; ++i) {
                JsonLine()
                    .string("type", "samples")
                    .string("case", spec.id)
                    .string("candidate", runners[i].name)
                    .count("process", process)
                    .real("warmupNsPerAccess", warmup[i])
                    .array("nsPerAccess", times[i])
                    .array("orderPositions", positions[i])
                    .emit();
            }
        }

        template <typename Body> bool withWorkload(const CaseSpec &spec, Body body) {
            return runManaged([&](forge_rt_execution &execution) {
                       ManagedServices services(execution);
                       AddressSpace space;
                       ExecutionScope scope;
                       Workload workload(spec, services, space);
                       workload.build();
                       CandidateSet set(execution, space, scope);
                       auto runners = makeRunners(spec, set, workload);
                       body(workload, runners);
                       return 0;
                   }) == 0;
        }
    } // namespace

    std::span<const CaseSpec> caseCatalog() { return catalog; }

    const CaseSpec *findCase(std::string_view id) {
        for (const auto &spec : catalog) {
            if (spec.id == id) {
                return &spec;
            }
        }

        return nullptr;
    }

    void listCases() {
        for (const auto &spec : catalog) {
            JsonLine()
                .string("type", "case-definition")
                .string("case", spec.id)
                .string("family", familyName(spec.family))
                .flag("write", spec.write)
                .count("regions", spec.regions)
                .count("regionSize", spec.regionSize)
                .count("live", spec.live)
                .string("mutation", mutationName(spec.mutation))
                .count("candidates", spec.candidates)
                .count("accesses", spec.accesses)
                .emit();
        }
    }

    bool timeCase(const CaseSpec &spec, uint32_t process, uint32_t samples) {
        return withWorkload(spec, [&](Workload &workload, std::vector<Runner> &runners) {
            emitConfiguration(spec, workload, process, samples);
            timeRunners(spec, runners, process, samples);

            if (spec.family == Family::Mutation) {
                emitMutationCost(spec, "research", workload.researchMutation());

                if ((spec.candidates & productionBit) != 0) {
                    emitMutationCost(spec, "production", workload.productionReplacement());
                }
            }
        });
    }

    bool collectStats(const CaseSpec &spec) {
        return withWorkload(spec, [&](Workload &workload, std::vector<Runner> &runners) {
            emitConfiguration(spec, workload, 0, 1);

            for (auto &runner : runners) {
                runner.sample(1);
                JsonLine line;
                line.string("type", "stats")
                    .string("case", spec.id)
                    .string("candidate", runner.name)
                    .count("accesses", workload.accessesPerSample());

                if (runner.counters) {
                    line.count("hits", runner.counters->hits)
                        .count("misses", runner.counters->misses)
                        .count("filled", runner.counters->filled)
                        .count("faults", runner.counters->faults)
                        .count("unsupported", runner.counters->unsupported)
                        .count("flushes", runner.counters->flushes);
                }

                line.emit();
            }
        });
    }
} // namespace forge::research
