#include "workloads.h"

#include "../research/json_line.h"
#include "../research/split_mix.h"
#include "candidates.h"

#include <algorithm>
#include <array>
#include <numeric>
#include <stdexcept>
#include <string>
#include <unordered_map>

namespace forge::research {
    namespace {
        constexpr uint64_t page = guestPage;
        constexpr uint64_t megabyte = UINT64_C(1) << 20U;
        constexpr uint64_t gigabyte = UINT64_C(1) << 30U;
        constexpr uint64_t base = UINT64_C(0x10000000);
        // No case may back more than this, so a run evaluates sparsity and never exhausts memory.
        constexpr uint64_t commitBudget = 256 * megabyte;
        constexpr uint64_t chaseHops = UINT64_C(1) << 16U;

        // Builds a workload and, beside it, the first qword every committed page should hold.
        // That small model is independent of every candidate. Sweeps and chases take their
        // expected results from it, so a timing run still checks what it read.
        class Plan {
          public:
            void phase(std::string_view name) { current = name; }

            void reserve(uint64_t address, uint64_t pages) {
                operations(0).ops.push_back({OpKind::Reserve, address, pages * page});
                reserved[address] = pages;
            }

            void commit(uint64_t address, uint64_t pages, uint32_t permissions = readWrite) {
                operations(pages).ops.push_back(
                    {OpKind::Commit, address, pages * page, permissions});

                for (uint64_t index = 0; index < pages; ++index) {
                    contents.try_emplace(address + index * page, 0);
                }

                peak = std::max<uint64_t>(peak, contents.size() * page);

                if (peak > commitBudget) {
                    throw std::logic_error("a workload exceeds the commit budget");
                }
            }

            void protect(uint64_t address, uint64_t pages, uint32_t permissions) {
                operations(pages).ops.push_back(
                    {OpKind::Protect, address, pages * page, permissions});
            }

            void decommit(uint64_t address, uint64_t pages) {
                operations(pages).ops.push_back({OpKind::Decommit, address, pages * page});

                for (uint64_t index = 0; index < pages; ++index) {
                    contents.erase(address + index * page);
                }
            }

            void release(uint64_t address) {
                operations(0).ops.push_back({OpKind::Release, address});

                for (uint64_t index = 0; index < reserved.at(address); ++index) {
                    contents.erase(address + index * page);
                }

                reserved.erase(address);
            }

            // First touch: one qword at the start of each page.
            void touch(uint64_t address, uint64_t pages) {
                Step &step = operations(pages);

                for (uint64_t index = 0; index < pages; ++index) {
                    const uint64_t target = address + index * page;
                    const uint64_t value = (target + ++generation) * 0x9e3779b97f4a7c15ULL;
                    step.ops.push_back({OpKind::Store, target, 0, 0, 8, value});
                    contents.at(target) = value;
                }
            }

            void sweep(std::vector<Range> ranges, uint64_t passes) {
                Step step;
                step.kind = Step::Kind::Sweep;
                step.phase = "sweep";
                step.passes = passes;

                for (const Range &range : ranges) {
                    for (uint64_t offset = 0; offset < range.size; offset += page) {
                        step.expected += contents.at(range.address + offset);
                    }

                    step.pages += range.size / page * passes;
                }

                step.expected *= passes;
                step.ranges = std::move(ranges);
                workload.steps.push_back(std::move(step));
            }

            // Link the pages into one cycle in the given order, then follow it.
            void chase(const std::vector<uint64_t> &order, uint64_t hops) {
                phase("touch");
                Step &links = operations(order.size());

                for (size_t index = 0; index < order.size(); ++index) {
                    const uint64_t next = order[(index + 1) % order.size()];
                    links.ops.push_back({OpKind::Store, order[index], 0, 0, 8, next});
                    contents.at(order[index]) = next;
                }

                Step step;
                step.kind = Step::Kind::Chase;
                step.phase = "chase";
                step.start = order.front();
                step.hops = hops;
                step.pages = hops;
                step.expected = order[hops % order.size()];
                workload.steps.push_back(std::move(step));
            }

            void checkpoint(std::string_view name) {
                Step step;
                step.kind = Step::Kind::Checkpoint;
                step.phase = name;
                workload.steps.push_back(std::move(step));
            }

            Workload take() {
                workload.peakCommittedBytes = peak;
                return std::move(workload);
            }

          private:
            // The operations step for the current phase, extended while the phase lasts.
            Step &operations(uint64_t pages) {
                const bool extend = !workload.steps.empty() &&
                                    workload.steps.back().kind == Step::Kind::Operations &&
                                    workload.steps.back().phase == current;

                if (!extend) {
                    workload.steps.emplace_back();
                    workload.steps.back().phase = current;
                }

                workload.steps.back().pages += pages;
                return workload.steps.back();
            }

            Workload workload;
            std::string_view current = "reserve";
            std::unordered_map<uint64_t, uint64_t> contents;
            std::unordered_map<uint64_t, uint64_t> reserved;
            uint64_t generation = 0;
            uint64_t peak = 0;
        };

        // Distinct page indexes below `limit`, in generation order.
        std::vector<uint64_t> scatteredPages(uint64_t seed, uint64_t count, uint64_t limit) {
            SplitMix random(seed);
            std::unordered_map<uint64_t, bool> taken;
            std::vector<uint64_t> chosen;

            while (chosen.size() < count) {
                const uint64_t index = random.below(limit);

                if (taken.try_emplace(index, true).second) {
                    chosen.push_back(index);
                }
            }

            return chosen;
        }

        std::vector<uint64_t> shuffled(uint64_t seed, std::vector<uint64_t> values) {
            SplitMix random(seed);

            for (size_t index = values.size(); index > 1; --index) {
                std::swap(values[index - 1], values[random.below(index)]);
            }

            return values;
        }

        Workload sparseEmpty() {
            Plan plan;
            plan.reserve(base, 8 * gigabyte / page);
            plan.checkpoint("reserved");
            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload sparseClustered() {
            Plan plan;
            const uint64_t start = base + 3 * gigabyte;
            plan.reserve(base, 8 * gigabyte / page);
            plan.checkpoint("reserved");
            plan.phase("commit");

            for (uint64_t index = 0; index < 1024; index += 16) {
                plan.commit(start + index * page, 16);
            }

            plan.checkpoint("committed");
            plan.phase("touch");
            plan.touch(start, 1024);
            plan.checkpoint("touched");
            plan.sweep({{start, 1024 * page}}, 8);
            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload scattered(bool chase) {
            Plan plan;
            const uint64_t pages = 8 * gigabyte / page;
            const std::vector<uint64_t> chosen = scatteredPages(42, 1024, pages);
            std::vector<Range> ranges;
            std::vector<uint64_t> order;
            plan.reserve(base, pages);
            plan.checkpoint("reserved");
            plan.phase("commit");

            for (const uint64_t index : chosen) {
                plan.commit(base + index * page, 1);
                ranges.push_back({base + index * page, page});
                order.push_back(base + index * page);
            }

            plan.checkpoint("committed");

            if (chase) {
                plan.chase(order, chaseHops);
            } else {
                plan.phase("touch");

                for (const uint64_t address : order) {
                    plan.touch(address, 1);
                }

                plan.checkpoint("touched");
                plan.sweep(ranges, 8);
            }

            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload sparseScattered() { return scattered(false); }

        Workload chaseScattered() { return scattered(true); }

        Workload sparseMany() {
            Plan plan;
            constexpr uint64_t count = 64;
            constexpr uint64_t stride = 256 * megabyte;
            std::vector<Range> ranges;

            for (uint64_t index = 0; index < count; ++index) {
                plan.reserve(base + index * stride, 128 * megabyte / page);
            }

            plan.checkpoint("reserved");
            plan.phase("commit");

            for (uint64_t index = 0; index < count; ++index) {
                plan.commit(base + index * stride, 16);
                ranges.push_back({base + index * stride, 16 * page});
            }

            plan.checkpoint("committed");
            plan.phase("touch");

            for (const Range &range : ranges) {
                plan.touch(range.address, 16);
            }

            plan.checkpoint("touched");
            plan.sweep(ranges, 8);
            plan.phase("release");

            for (uint64_t index = 0; index < count; ++index) {
                plan.release(base + index * stride);
            }

            plan.checkpoint("released");
            return plan.take();
        }

        // Commit `total` pages in ascending steps of `stride`, touching each batch of 64 pages
        // right after it is committed.
        Workload incremental(uint64_t stride) {
            Plan plan;
            constexpr uint64_t total = 4096;
            plan.reserve(base, total);
            plan.checkpoint("reserved");

            for (uint64_t batch = 0; batch < total; batch += 64) {
                plan.phase("commit");

                for (uint64_t index = batch; index < batch + 64; index += stride) {
                    plan.commit(base + index * page, stride);
                }

                plan.phase("touch");
                plan.touch(base + batch * page, 64);
            }

            plan.checkpoint("touched");
            plan.sweep({{base, total * page}}, 4);
            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload incrementalSingle() { return incremental(1); }

        Workload incrementalGroups() { return incremental(16); }

        Workload dense(uint64_t pages, uint64_t passes) {
            Plan plan;
            plan.reserve(base, pages);
            plan.checkpoint("reserved");
            plan.phase("commit");
            plan.commit(base, pages);
            plan.checkpoint("committed");
            plan.phase("touch");
            plan.touch(base, pages);
            plan.checkpoint("touched");
            plan.sweep({{base, pages * page}}, passes);
            plan.phase("decommit");
            plan.decommit(base, pages);
            plan.checkpoint("decommitted");
            plan.phase("recommit");
            plan.commit(base, pages);
            plan.checkpoint("recommitted");
            plan.phase("retouch");
            plan.touch(base, pages);
            plan.checkpoint("retouched");
            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload denseMedium() { return dense(4096, 4); }

        Workload denseLarge() { return dense(32768, 1); }

        Workload denseMany() {
            Plan plan;
            constexpr uint64_t count = 64;
            constexpr uint64_t pages = 64;
            constexpr uint64_t stride = megabyte;
            std::vector<Range> ranges;

            for (uint64_t index = 0; index < count; ++index) {
                plan.reserve(base + index * stride, pages);
                ranges.push_back({base + index * stride, pages * page});
            }

            plan.checkpoint("reserved");
            plan.phase("commit");

            for (const Range &range : ranges) {
                plan.commit(range.address, pages);
            }

            plan.checkpoint("committed");
            plan.phase("touch");

            for (const Range &range : ranges) {
                plan.touch(range.address, pages);
            }

            plan.checkpoint("touched");
            plan.sweep(ranges, 4);
            plan.phase("release");

            for (const Range &range : ranges) {
                plan.release(range.address);
            }

            plan.checkpoint("released");
            return plan.take();
        }

        // Sixteen 1 MiB stacks, each committed downward from its top in 4-page groups that are
        // touched as soon as they are committed.
        Workload stackGrowth() {
            Plan plan;
            constexpr uint64_t stacks = 16;
            constexpr uint64_t pages = 256;
            constexpr uint64_t stride = 2 * megabyte;
            std::vector<Range> ranges;

            for (uint64_t index = 0; index < stacks; ++index) {
                plan.reserve(base + index * stride, pages);
                ranges.push_back({base + index * stride, pages * page});
            }

            plan.checkpoint("reserved");

            for (const Range &stack : ranges) {
                for (uint64_t group = pages; group != 0; group -= 4) {
                    const uint64_t address = stack.address + (group - 4) * page;
                    plan.phase("commit");
                    plan.commit(address, 4);
                    plan.phase("touch");
                    plan.touch(address, 4);
                }
            }

            plan.checkpoint("touched");
            plan.sweep(ranges, 4);
            plan.phase("release");

            for (const Range &stack : ranges) {
                plan.release(stack.address);
            }

            plan.checkpoint("released");
            return plan.take();
        }

        // Decommit and recommit `run` pages out of every `period`, leaving live neighbors.
        Workload recommit(uint64_t run, uint64_t period) {
            Plan plan;
            constexpr uint64_t pages = 1024;
            plan.reserve(base, pages);
            plan.phase("commit");
            plan.commit(base, pages);
            plan.phase("touch");
            plan.touch(base, pages);
            plan.checkpoint("touched");
            plan.phase("decommit");

            for (uint64_t index = 1; index < pages; index += period) {
                plan.decommit(base + index * page, run);
            }

            plan.checkpoint("decommitted");
            plan.phase("recommit");

            for (uint64_t index = 1; index < pages; index += period) {
                plan.commit(base + index * page, run);
            }

            plan.checkpoint("recommitted");
            plan.phase("retouch");

            for (uint64_t index = 1; index < pages; index += period) {
                plan.touch(base + index * page, run);
            }

            plan.checkpoint("retouched");
            plan.sweep({{base, pages * page}}, 4);
            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload recommitSingle() { return recommit(1, 4); }

        Workload recommitRuns() { return recommit(8, 32); }

        // Allocations of 1 to 64 pages come and go on a lattice of 48 slots with seeded sizes
        // and lifetimes. Each new allocation is committed and touched whole.
        Workload churn() {
            Plan plan;
            SplitMix random(7);
            constexpr uint64_t stride = 4 * megabyte;
            std::array<uint64_t, 48> live{};

            for (size_t step = 0; step < 2048; ++step) {
                const size_t slot = random.below(live.size());
                const uint64_t address = base + slot * stride;

                if (step == 1024) {
                    plan.checkpoint("midway");
                }

                if (live[slot] != 0) {
                    plan.phase("release");
                    plan.release(address);
                    live[slot] = 0;
                    continue;
                }

                live[slot] = UINT64_C(1) << random.below(7);
                plan.phase("reserve");
                plan.reserve(address, live[slot]);
                plan.phase("commit");
                plan.commit(address, live[slot]);
                plan.phase("touch");
                plan.touch(address, live[slot]);
            }

            plan.checkpoint("churned");
            plan.phase("release");

            for (size_t slot = 0; slot < live.size(); ++slot) {
                if (live[slot] != 0) {
                    plan.release(base + slot * stride);
                }
            }

            plan.checkpoint("released");
            return plan.take();
        }

        // Punch seeded holes into a dense allocation, then fill a second allocation with runs
        // of mixed sizes that must fit around whatever storage the holes left.
        Workload fragmentation() {
            Plan plan;
            constexpr uint64_t pages = 4096;
            constexpr std::array<uint64_t, 4> sizes{1, 4, 16, 64};
            const uint64_t second = base + 64 * megabyte;
            const std::vector<uint64_t> holes = shuffled(11, scatteredPages(9, pages / 2, pages));
            plan.reserve(base, pages);
            plan.reserve(second, pages);
            plan.phase("commit");
            plan.commit(base, pages);
            plan.phase("touch");
            plan.touch(base, pages);
            plan.checkpoint("touched");
            plan.phase("decommit");

            for (const uint64_t index : holes) {
                plan.decommit(base + index * page, 1);
            }

            plan.checkpoint("fragmented");
            plan.phase("recommit");
            uint64_t filled = 0;

            for (size_t index = 0; filled < pages / 2; ++index) {
                const uint64_t count = std::min(sizes[index % sizes.size()], pages / 2 - filled);
                plan.commit(second + filled * page, count);
                filled += count;
            }

            plan.checkpoint("refilled");
            plan.phase("retouch");
            plan.touch(second, filled);
            plan.sweep({{second, filled * page}}, 4);
            plan.phase("release");
            plan.release(base);
            plan.release(second);
            plan.checkpoint("released");
            return plan.take();
        }

        // Every group of four guest pages holds a writable, a reserved, a read-only and a
        // writable page, so on a 16 KiB host each host page mixes all three states.
        Workload mixedState() {
            Plan plan;
            constexpr uint64_t pages = 4096;
            std::vector<Range> readable;
            plan.reserve(base, pages);
            plan.phase("commit");

            for (uint64_t group = 0; group < pages; group += 4) {
                plan.commit(base + group * page, 1);
                plan.commit(base + (group + 2) * page, 2);
                readable.push_back({base + group * page, page});
                readable.push_back({base + (group + 2) * page, 2 * page});
            }

            plan.phase("touch");

            for (const Range &range : readable) {
                plan.touch(range.address, range.size / page);
            }

            plan.phase("protect");

            for (uint64_t group = 0; group < pages; group += 4) {
                plan.protect(base + (group + 2) * page, 1, readAccess);
            }

            plan.checkpoint("mixed");
            plan.sweep(readable, 4);
            plan.phase("protect");

            for (uint64_t group = 0; group < pages; group += 4) {
                plan.protect(base + (group + 3) * page, 1, readAccess);
                plan.protect(base + (group + 3) * page, 1, readWrite);
            }

            plan.phase("release");
            plan.release(base);
            plan.checkpoint("released");
            return plan.take();
        }

        Workload chaseDense() {
            Plan plan;
            constexpr uint64_t pages = 1024;
            std::vector<uint64_t> order(pages);
            plan.reserve(base, pages);
            plan.phase("commit");
            plan.commit(base, pages);
            std::iota(order.begin(), order.end(), 0);

            for (uint64_t &index : order) {
                index = base + index * page;
            }

            plan.chase(shuffled(5, order), chaseHops);
            plan.phase("release");
            plan.release(base);
            return plan.take();
        }

        constexpr std::array<CaseSpec, 17> catalog{{
            {"sparse-empty-8g", "sparse-reservation", "one 8 GiB reservation, nothing committed",
             8 * gigabyte, sparseEmpty},
            {"sparse-clustered-8g", "sparse-reservation",
             "one 8 GiB reservation, 4 MiB committed in one cluster", 8 * gigabyte,
             sparseClustered},
            {"sparse-scattered-8g", "sparse-reservation",
             "one 8 GiB reservation, 1024 single pages committed at seeded offsets", 8 * gigabyte,
             sparseScattered},
            {"sparse-many-64x128m", "sparse-reservation",
             "64 reservations of 128 MiB, 64 KiB committed in each", 8 * gigabyte, sparseMany},
            {"incremental-1p", "incremental-commitment",
             "16 MiB committed one page at a time, touched every 64 pages", 16 * megabyte,
             incrementalSingle},
            {"incremental-16p", "incremental-commitment",
             "16 MiB committed 16 pages at a time, touched every 64 pages", 16 * megabyte,
             incrementalGroups},
            {"dense-16m", "dense-commitment", "16 MiB committed, decommitted and recommitted whole",
             16 * megabyte, denseMedium},
            {"dense-128m", "dense-commitment",
             "128 MiB committed, decommitted and recommitted whole", 128 * megabyte, denseLarge},
            {"dense-64x256k", "dense-commitment", "64 fully committed allocations of 256 KiB",
             16 * megabyte, denseMany},
            {"stack-down-16x1m", "stack-like-growth",
             "16 reservations of 1 MiB committed downward in 16 KiB groups", 16 * megabyte,
             stackGrowth},
            {"recommit-single", "decommit-recommit",
             "every fourth page of 4 MiB decommitted and recommitted", 4 * megabyte,
             recommitSingle},
            {"recommit-runs", "decommit-recommit",
             "8 of every 32 pages of 4 MiB decommitted and recommitted", 4 * megabyte,
             recommitRuns},
            {"churn-mixed", "allocation-churn",
             "2048 seeded reserve or release steps over 48 slots, 1 to 64 pages each",
             12 * megabyte, churn},
            {"fragment-holes", "fragmentation",
             "half of 16 MiB decommitted page by page, then 8 MiB committed in mixed run sizes",
             32 * megabyte, fragmentation},
            {"mixed-state", "mixed-page-state",
             "16 MiB as repeating writable, reserved, read-only, writable pages", 16 * megabyte,
             mixedState},
            {"chase-dense", "access", "65536 dependent loads over 1024 pages of one 4 MiB run",
             4 * megabyte, chaseDense},
            {"chase-scattered-8g", "access",
             "65536 dependent loads over 1024 pages scattered in 8 GiB", 8 * gigabyte,
             chaseScattered},
        }};
    } // namespace

    std::span<const CaseSpec> cases() { return catalog; }

    const CaseSpec *findCase(std::string_view id) {
        for (const CaseSpec &spec : catalog) {
            if (spec.id == id) {
                return &spec;
            }
        }

        return nullptr;
    }

    bool runsCase(const CaseSpec &spec, bool eager) {
        return !eager || spec.reservedBytes <= 512 * megabyte;
    }

    void listCases() {
        for (const CaseSpec &spec : catalog) {
            const Workload workload = spec.build();
            std::string names;

            for (const CandidateSpec &candidate : candidates()) {
                if (runsCase(spec, candidate.eager)) {
                    names += names.empty() ? "" : ",";
                    names += candidate.name;
                }
            }

            JsonLine()
                .string("type", "case-definition")
                .string("case", spec.id)
                .string("family", spec.family)
                .string("shape", spec.shape)
                .count("reservedBytes", spec.reservedBytes)
                .count("peakCommittedBytes", workload.peakCommittedBytes)
                .count("steps", workload.steps.size())
                .string("candidates", names)
                .emit();
        }

        for (const CandidateSpec &candidate : candidates()) {
            JsonLine()
                .string("type", "candidate-definition")
                .string("candidate", candidate.name)
                .string("family", candidate.family)
                .string("mechanism", candidate.mechanism)
                .flag("control", candidate.control)
                .emit();
        }
    }
} // namespace forge::research
