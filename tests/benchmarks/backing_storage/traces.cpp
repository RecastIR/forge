#include "traces.h"

#include "../research/split_mix.h"

#include <algorithm>
#include <array>

namespace forge::research {
    namespace {
        constexpr uint64_t page = guestPage;

        // Appends operations at page offsets from one guest base.
        class Script {
          public:
            Script(std::string name, uint64_t base) : base(base) { trace.name = std::move(name); }

            uint64_t at(uint64_t pageIndex, uint64_t offset = 0) const {
                return base + pageIndex * page + offset;
            }

            void reserve(uint64_t pageIndex, uint64_t pages) {
                trace.ops.push_back({OpKind::Reserve, at(pageIndex), pages * page});
            }

            void commit(uint64_t pageIndex, uint64_t pages, uint32_t permissions = readWrite) {
                trace.ops.push_back({OpKind::Commit, at(pageIndex), pages * page, permissions});
            }

            void protect(uint64_t pageIndex, uint64_t pages, uint32_t permissions) {
                trace.ops.push_back({OpKind::Protect, at(pageIndex), pages * page, permissions});
            }

            void decommit(uint64_t pageIndex, uint64_t pages) {
                trace.ops.push_back({OpKind::Decommit, at(pageIndex), pages * page});
            }

            void release(uint64_t pageIndex) {
                trace.ops.push_back({OpKind::Release, at(pageIndex)});
            }

            void load(uint64_t address, uint32_t width = 8) {
                trace.ops.push_back({OpKind::Load, address, 0, 0, width});
            }

            void store(uint64_t address, uint64_t value, uint32_t width = 8) {
                trace.ops.push_back({OpKind::Store, address, 0, 0, width, value});
            }

            void span(uint64_t pageIndex, uint64_t pages, uint32_t access = readAccess) {
                trace.ops.push_back({OpKind::Span, at(pageIndex), pages * page, access});
            }

            void written(uint64_t pageIndex) {
                trace.ops.push_back({OpKind::Written, at(pageIndex)});
            }

            void capture(uint32_t slot, uint64_t pageIndex) {
                trace.ops.push_back({OpKind::Capture, at(pageIndex), 0, 0, 0, 0, slot});
            }

            void slotOp(OpKind kind, uint32_t slot) {
                trace.ops.push_back({kind, 0, 0, 0, 0, 0, slot});
            }

            // Distinct values at the start, middle and end of each page.
            void fill(uint64_t pageIndex, uint64_t pages, uint64_t tag) {
                for (uint64_t index = pageIndex; index < pageIndex + pages; ++index) {
                    const uint64_t value = tag * 0x9e3779b97f4a7c15ULL + index;
                    store(at(index), value);
                    store(at(index, 2048), ~value, 4);
                    store(at(index, page - 8), value ^ 0x5a5a5a5a5a5a5a5aULL);
                }
            }

            // Loads and stores at both edges of each page, including scalars that cross into the
            // next page, then the written flag.
            void probe(uint64_t pageIndex, uint64_t pages) {
                for (uint64_t index = pageIndex; index < pageIndex + pages; ++index) {
                    load(at(index));
                    load(at(index, page - 8));
                    load(at(index, page - 3), 8);
                    load(at(index, page - 1), 1);
                    store(at(index, 16), 0x1122334455667788ULL + index, 2);
                    store(at(index, page - 2), 0xa1b2c3d4ULL + index, 4);
                    written(index);
                }
            }

            Trace take() { return std::move(trace); }

          private:
            uint64_t base;
            Trace trace;
        };

        Trace untouchedReservation(uint64_t base, uint64_t largeBytes) {
            Script script("untouched-reservation", base);
            const uint64_t pages = largeBytes / page;
            script.reserve(0, pages);
            script.span(0, 256);
            script.load(script.at(0));
            script.load(script.at(pages / 2, 100), 4);
            script.load(script.at(pages - 1, page - 8));
            script.load(script.at(pages));
            script.store(script.at(1), 1, 4);
            script.written(0);
            script.capture(1, 0);
            script.slotOp(OpKind::Validate, 1);
            script.release(0);
            script.load(script.at(0));
            return script.take();
        }

        Trace sparseCommit(uint64_t base) {
            Script script("sparse-commit", base);
            constexpr uint64_t pages = (UINT64_C(1) << 30U) / page;
            constexpr std::array<uint64_t, 6> chosen{0, 5, 1000, 65535, 131071, pages - 1};
            script.reserve(0, pages);

            for (const uint64_t index : chosen) {
                script.commit(index, 1);
                script.fill(index, 1, index + 1);
            }

            for (const uint64_t index : chosen) {
                script.probe(index, 1);
                script.span(index, 4);
                script.load(script.at(index + 1));
                script.store(script.at(index + 1), 7);

                if (index != 0) {
                    script.load(script.at(index - 1, page - 4), 8);
                    script.span(index - 1, 4);
                }
            }

            script.release(0);
            return script.take();
        }

        Trace initialZero(uint64_t base) {
            Script script("initial-zero", base);
            script.reserve(0, 1024);
            script.commit(0, 16);
            script.commit(64, 3, readAccess);
            script.span(0, 16);
            script.span(64, 3);
            script.span(8, 64, writeAccess);

            for (uint64_t index = 0; index < 16; ++index) {
                script.load(script.at(index, index * 8));
                script.written(index);
            }

            script.load(script.at(66, page - 8));
            script.store(script.at(64), 1);
            script.release(0);
            return script.take();
        }

        Trace duplicateCommit(uint64_t base) {
            Script script("duplicate-commit", base);
            script.reserve(0, 256);
            script.commit(0, 8);
            script.fill(0, 8, 3);
            script.commit(0, 8);
            script.probe(0, 8);
            script.commit(4, 8);
            script.span(0, 12);
            script.probe(4, 8);
            // Recommit with a narrower permission keeps contents and changes access.
            script.capture(1, 0);
            script.commit(0, 2, readAccess);
            script.slotOp(OpKind::Validate, 1);
            script.load(script.at(0));
            script.store(script.at(0), 9);
            script.span(0, 12, writeAccess);
            script.span(0, 12);
            script.written(0);
            script.release(0);
            return script.take();
        }

        void decommitInterior(Script &script) {
            script.reserve(0, 256);
            script.commit(0, 16);
            script.fill(0, 16, 5);
            script.decommit(5, 1);
            script.decommit(9, 2);
            script.span(0, 16);
            script.span(6, 16);
            script.probe(4, 3);
            script.probe(8, 4);
            script.written(5);
            script.store(script.at(5), 1);
            script.decommit(5, 1);
        }

        Trace partialDecommit(uint64_t base) {
            Script script("partial-decommit", base);
            decommitInterior(script);
            script.release(0);
            return script.take();
        }

        Trace recommitZero(uint64_t base) {
            Script script("recommit-zero", base);
            decommitInterior(script);
            script.commit(5, 1);
            script.commit(9, 2, readAccess);
            script.span(0, 16);
            script.written(5);
            script.written(9);
            script.load(script.at(5));
            script.load(script.at(5, page - 8));
            script.load(script.at(10, 2048), 4);
            script.store(script.at(9), 1);
            script.probe(4, 3);
            // Several cycles on the same page: old contents never return.
            for (uint64_t round = 0; round < 3; ++round) {
                script.fill(5, 1, 40 + round);
                script.decommit(5, 1);
                script.load(script.at(5));
                script.commit(5, 1);
                script.span(5, 1);
                script.written(5);
            }

            script.release(0);
            return script.take();
        }

        Trace allocationReplacement(uint64_t base) {
            Script script("allocation-replacement", base);
            script.reserve(0, 16);
            script.commit(0, 4);
            script.fill(0, 4, 7);
            script.capture(1, 0);
            script.slotOp(OpKind::Validate, 1);
            script.release(0);
            script.slotOp(OpKind::Validate, 1);
            script.reserve(0, 32);
            script.slotOp(OpKind::Validate, 1);
            script.commit(0, 4);
            script.slotOp(OpKind::Validate, 1);
            script.load(script.at(0));
            script.written(0);
            script.capture(2, 0);
            script.slotOp(OpKind::Validate, 2);
            script.protect(0, 1, readAccess);
            script.slotOp(OpKind::Validate, 2);
            script.capture(3, 1);
            script.decommit(2, 1);
            script.slotOp(OpKind::Validate, 3);
            script.capture(4, 1);
            // Committing other pages adds access and invalidates nothing.
            script.commit(8, 2);
            script.slotOp(OpKind::Validate, 4);
            script.release(0);
            script.slotOp(OpKind::Validate, 4);
            return script.take();
        }

        Trace backingReuse(uint64_t base) {
            Script script("backing-reuse", base);
            script.reserve(0, 16);
            script.commit(0, 16);
            script.fill(0, 16, 11);
            script.release(0);
            // A different allocation takes over whatever storage was returned.
            script.reserve(256, 16);
            script.commit(256, 16);
            script.span(256, 16);

            for (uint64_t index = 256; index < 272; ++index) {
                script.written(index);
            }

            for (uint64_t round = 0; round < 3; ++round) {
                script.fill(256, 16, 20 + round);
                script.decommit(256, 16);
                script.commit(256, 16);
                script.span(256, 16);
                script.written(256 + round);
            }

            // The first guest range again, as a new allocation.
            script.reserve(0, 16);
            script.commit(0, 16);
            script.span(0, 16);
            script.written(3);
            script.release(0);
            script.release(256);
            return script.take();
        }

        Trace fragmentedBacking(uint64_t base) {
            Script script("fragmented-backing", base);
            script.reserve(0, 64);
            script.reserve(256, 64);

            // Alternate single-page commits, so guest-adjacent pages of one allocation need
            // not be adjacent in storage.
            for (uint64_t index = 0; index < 8; ++index) {
                script.commit(index, 1);
                script.fill(index, 1, 100 + index);
                script.commit(256 + index, 1);
                script.fill(256 + index, 1, 200 + index);
            }

            script.span(0, 8);
            script.span(256, 8);
            script.span(3, 8, writeAccess);
            script.load(script.at(0, page - 4), 8);
            script.load(script.at(258, page - 1), 2);
            script.store(script.at(4, page - 2), 0xfeedfacecafebeefULL);
            script.load(script.at(4, page - 8));
            script.load(script.at(5));
            script.decommit(2, 2);
            script.commit(16, 4);
            script.fill(16, 4, 300);
            script.span(0, 8);
            script.commit(2, 2);
            script.span(0, 8);
            script.span(16, 4);
            script.span(256, 8);
            script.release(0);
            script.span(256, 8);
            script.release(256);
            return script.take();
        }

        Trace borrowRetirement(uint64_t base) {
            Script script("borrow-retirement", base);
            script.reserve(0, 16);
            script.commit(0, 4);
            script.fill(0, 4, 13);
            script.capture(1, 0);
            script.slotOp(OpKind::Borrow, 1);
            script.slotOp(OpKind::ReadBorrow, 1);
            script.store(script.at(0), 0x1111111111111111ULL);
            script.slotOp(OpKind::ReadBorrow, 1);
            // Release ends guest access at once. The borrower keeps the old bytes.
            script.release(0);
            script.load(script.at(0));
            script.slotOp(OpKind::Validate, 1);
            script.slotOp(OpKind::ReadBorrow, 1);
            // The same guest range as a new allocation must not reuse the borrowed storage.
            script.reserve(0, 16);
            script.commit(0, 4);
            script.load(script.at(0));
            script.store(script.at(0), 0x2222222222222222ULL);
            script.slotOp(OpKind::ReadBorrow, 1);
            script.slotOp(OpKind::EndBorrow, 1);
            script.slotOp(OpKind::ReadBorrow, 1);
            script.load(script.at(0));
            // Decommit under a borrow: access ends, storage waits, recommit is refused.
            script.store(script.at(1), 0x3333333333333333ULL);
            script.capture(2, 1);
            script.slotOp(OpKind::Borrow, 2);
            script.slotOp(OpKind::Borrow, 2);
            script.decommit(1, 1);
            script.load(script.at(1));
            script.slotOp(OpKind::ReadBorrow, 2);
            script.commit(1, 1);
            script.commit(8, 1);
            script.slotOp(OpKind::EndBorrow, 2);
            script.slotOp(OpKind::EndBorrow, 2);
            script.commit(1, 1);
            script.load(script.at(1));
            script.commit(8, 1);
            script.span(0, 4);
            script.release(0);
            return script.take();
        }

        Trace rejectedRequests(uint64_t base) {
            Script script("rejected-requests", base);
            script.reserve(0, 16);
            script.reserve(16, 16);
            script.commit(2, 4);
            script.fill(2, 4, 17);
            script.reserve(8, 16); // Overlaps both allocations.
            script.reserve(15, 1); // Inside the first.
            script.commit(12, 8);  // Spans two allocations.
            script.commit(40, 1);  // Outside every allocation.
            script.commit(2, 1, 0);
            script.commit(2, 1, writeAccess);
            script.protect(0, 4, readAccess); // Includes reserved pages.
            script.protect(2, 4, writeAccess);
            script.decommit(12, 8);
            script.decommit(40, 1);
            script.release(2);
            script.release(40);
            script.commit(2, 0);
            script.decommit(2, 0);
            script.reserve(64, 0);
            Trace trace = script.take();
            // Unaligned addresses and sizes.
            trace.ops.push_back({OpKind::Reserve, base + 100 * page + 1, page});
            trace.ops.push_back({OpKind::Commit, base + 2 * page, page + 1, readWrite});
            trace.ops.push_back({OpKind::Decommit, base + 2 * page + 8, page});
            trace.ops.push_back({OpKind::Protect, base + 2 * page, 100, readAccess});
            trace.ops.push_back({OpKind::Release, base + 1});
            trace.ops.push_back({OpKind::Reserve, guestLimit - page, 2 * page});
            // Nothing above changed any state.
            trace.ops.push_back({OpKind::Span, base, 32 * page, readAccess});
            trace.ops.push_back({OpKind::Span, base + 2 * page, 32 * page, writeAccess});
            trace.ops.push_back({OpKind::Load, base + 2 * page, 0, 0, 8});
            trace.ops.push_back({OpKind::Load, base + 5 * page + page - 8, 0, 0, 8});
            trace.ops.push_back({OpKind::Release, base});
            trace.ops.push_back({OpKind::Release, base + 16 * page});
            return trace;
        }

        struct Slot {
            uint64_t firstPage;
            uint64_t pages = 0; // Zero while the slot holds no allocation.
        };

        Op randomAccess(SplitMix &random, uint64_t base, const Slot &slot) {
            constexpr std::array<uint32_t, 4> widths{1, 2, 4, 8};
            constexpr std::array<uint64_t, 8> offsets{0,        1,        2040,     page - 8,
                                                      page - 7, page - 4, page - 2, page - 1};
            const uint64_t extent = slot.pages == 0 ? 64 : slot.pages + 2;
            const uint64_t address = base + (slot.firstPage + random.below(extent)) * page +
                                     offsets[random.below(offsets.size())];
            const uint32_t width = widths[random.below(widths.size())];

            if (random.below(2) == 0) {
                return {OpKind::Load, address, 0, 0, width};
            }

            return {OpKind::Store, address, 0, 0, width, random.next()};
        }

        Op randomMutation(SplitMix &random, uint64_t base, Slot &slot) {
            constexpr std::array<uint32_t, 5> permissions{readWrite, readWrite, readWrite,
                                                          readAccess, 0};
            const uint64_t choice = random.below(100);

            if (slot.pages == 0) {
                slot.pages = UINT64_C(16) << random.below(5);
                return {OpKind::Reserve, base + slot.firstPage * page, slot.pages * page};
            }

            if (choice < 6) {
                slot.pages = 0;
                return {OpKind::Release, base + slot.firstPage * page};
            }

            const uint64_t first = random.below(slot.pages);
            const uint64_t count = 1 + random.below(std::min<uint64_t>(16, slot.pages - first));
            const uint64_t address = base + (slot.firstPage + first) * page;

            if (choice < 55) {
                const uint32_t permission = random.below(5) == 0 ? readAccess : readWrite;
                return {OpKind::Commit, address, count * page, permission};
            }

            if (choice < 80) {
                return {OpKind::Decommit, address, count * page};
            }

            return {OpKind::Protect, address, count * page,
                    permissions[random.below(permissions.size())]};
        }
    } // namespace

    Trace mixedPageGroup(uint64_t base) {
        Script script("mixed-page-group", base);
        constexpr uint64_t group = 16;
        script.reserve(0, 64);

        // Page i takes one of four states by i % 4: writable, read-only, no access, reserved.
        for (uint64_t index = 0; index < group; ++index) {
            if (index % 4 == 3) {
                continue;
            }

            script.commit(index, 1);
            script.fill(index, 1, 500 + index);

            if (index % 4 != 0) {
                script.protect(index, 1, index % 4 == 1 ? readAccess : 0);
            }
        }

        const auto probeAll = [&script]() {
            for (uint64_t index = 0; index < group; ++index) {
                script.load(script.at(index));
                script.load(script.at(index, page - 8));
                script.load(script.at(index, page - 4), 8);
                script.store(script.at(index, 64), 0xc0ffee00ULL + index, 4);
                script.span(index, group);
                script.span(index, group, writeAccess);
                script.written(index);
            }
        };

        probeAll();
        // Decommit interior pages while their neighbors in the same host page stay live.
        script.capture(1, 0);
        script.decommit(4, 1);
        script.decommit(1, 1);
        script.slotOp(OpKind::Validate, 1);
        probeAll();
        // Recommit them with other permissions. They read as zero and are unwritten.
        script.commit(1, 1);
        script.commit(4, 1, readAccess);
        probeAll();
        // A no-access page kept its contents all along.
        script.protect(2, 1, readWrite);
        script.protect(6, 1, readAccess);
        probeAll();
        // Empty a whole host page and one whole chunk, then bring one page back.
        script.decommit(0, 4);
        probeAll();
        script.commit(0, 1);
        script.commit(3, 1);
        probeAll();
        script.decommit(0, group);
        script.span(0, group);
        script.commit(7, 2);
        probeAll();
        script.release(0);
        return script.take();
    }

    std::vector<Trace> scriptedTraces(uint64_t base, uint64_t largeBytes) {
        std::vector<Trace> traces;
        traces.push_back(untouchedReservation(base, largeBytes));
        traces.push_back(sparseCommit(base));
        traces.push_back(initialZero(base));
        traces.push_back(duplicateCommit(base));
        traces.push_back(partialDecommit(base));
        traces.push_back(recommitZero(base));
        traces.push_back(mixedPageGroup(base));
        traces.push_back(allocationReplacement(base));
        traces.push_back(backingReuse(base));
        traces.push_back(fragmentedBacking(base));
        traces.push_back(borrowRetirement(base));
        traces.push_back(rejectedRequests(base));
        return traces;
    }

    Trace randomTrace(uint64_t seed, uint64_t base, size_t steps) {
        SplitMix random(seed);
        Trace trace;
        trace.name = "random";
        trace.seed = seed;
        // Twelve slots on a 2 MiB lattice. Allocations of 16 to 256 pages never touch.
        std::array<Slot, 12> slots{};

        for (size_t index = 0; index < slots.size(); ++index) {
            slots[index].firstPage = index * 512;
        }

        for (size_t step = 0; step < steps; ++step) {
            Slot &slot = slots[random.below(slots.size())];
            const uint64_t choice = random.below(100);
            const uint64_t address =
                base + (slot.firstPage + random.below(slot.pages == 0 ? 8 : slot.pages)) * page;
            const auto view = static_cast<uint32_t>(random.below(4));

            if (choice < 24) {
                trace.ops.push_back(randomMutation(random, base, slot));
            } else if (choice < 30) {
                const uint32_t access = random.below(3) == 0 ? writeAccess : readAccess;
                trace.ops.push_back({OpKind::Span, address, 16 * page, access});
            } else if (choice < 33) {
                trace.ops.push_back({OpKind::Written, address});
            } else if (choice < 36) {
                trace.ops.push_back({OpKind::Capture, address, 0, 0, 0, 0, view});
            } else if (choice < 40) {
                trace.ops.push_back({OpKind::Validate, 0, 0, 0, 0, 0, view});
            } else {
                trace.ops.push_back(randomAccess(random, base, slot));
            }
        }

        for (const Slot &slot : slots) {
            if (slot.pages != 0) {
                trace.ops.push_back({OpKind::Release, base + slot.firstPage * page});
            }
        }

        return trace;
    }

    Trace rebase(const Trace &trace, uint64_t delta, const std::string &suffix) {
        Trace moved = trace;
        moved.name += suffix;

        for (Op &op : moved.ops) {
            const bool slotOnly = op.kind == OpKind::Validate || op.kind == OpKind::Borrow ||
                                  op.kind == OpKind::ReadBorrow || op.kind == OpKind::EndBorrow;

            if (!slotOnly) {
                op.address += delta;
            }
        }

        return moved;
    }

    std::string_view opName(OpKind kind) {
        constexpr std::array<std::string_view, 14> names{
            "reserve", "commit",  "protect", "decommit", "release", "load",        "store",
            "span",    "written", "capture", "validate", "borrow",  "read-borrow", "end-borrow"};
        return names[static_cast<size_t>(kind)];
    }
} // namespace forge::research
