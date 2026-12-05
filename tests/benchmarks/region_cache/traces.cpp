#include "traces.h"

#include <array>

namespace forge::research {
    namespace {
        constexpr std::array<uint32_t, 4> widths{1, 2, 4, 8};

        struct Slot {
            uint64_t guest;
            uint64_t capacity; // The original extent. Replacements never grow beyond it.
            uint64_t size;
            bool live;
        };

        uint32_t randomPermissions(SplitMix &random) {
            constexpr std::array<uint32_t, 16> choices{
                readWrite,  readWrite,  readWrite,  readWrite,  readWrite,  readWrite,
                readWrite,  readWrite,  readAccess, readAccess, readAccess, readAccess,
                readAccess, readAccess, readWrite,  0};
            return choices[random.below(choices.size())];
        }

        void mutate(Trace &trace, SplitMix &random, Slot &slot, uint64_t &tag) {
            const auto choice = random.below(4);

            if (choice == 0 && slot.live) {
                trace.ops.push_back(protectOp(slot.guest, randomPermissions(random)));
            } else if (choice == 3 && slot.live) {
                trace.ops.push_back(protectOp(slot.guest, readWrite));
            } else if (choice == 1 && slot.live) {
                trace.ops.push_back(unmapOp(slot.guest));
                slot.live = false;
            } else {
                // Replacement at the same VA, or remapping a removed slot, with new contents.
                if (slot.live) {
                    trace.ops.push_back(unmapOp(slot.guest));
                }

                slot.size = 1 + random.below(slot.capacity);
                slot.live = true;
                trace.ops.push_back(mapOp(slot.guest, slot.size, randomPermissions(random), tag++));
            }
        }
    } // namespace

    uint64_t SplitMix::next() {
        state += 0x9e3779b97f4a7c15ULL;
        uint64_t mixed = state;
        mixed = (mixed ^ (mixed >> 30U)) * 0xbf58476d1ce4e5b9ULL;
        mixed = (mixed ^ (mixed >> 27U)) * 0x94d049bb133111ebULL;
        return mixed ^ (mixed >> 31U);
    }

    std::vector<uint8_t> fillBytes(uint64_t tag, uint64_t size) {
        std::vector<uint8_t> bytes(size);
        SplitMix random(tag * 0x2545f4914f6cdd1dULL);

        for (auto &byte : bytes) {
            byte = static_cast<uint8_t>(random.next());
        }

        return bytes;
    }

    void appendEdgeProbes(std::vector<Op> &ops, uint64_t guest, uint64_t size) {
        const uint64_t end = guest + size;

        for (const auto width : widths) {
            const uint64_t value = 0x0102030405060708ULL * width;
            ops.push_back(loadOp(guest, width));
            ops.push_back(loadOp(guest - 1, width));

            if (size >= width) {
                ops.push_back(loadOp(end - width, width));
                ops.push_back(storeOp(end - width, width, value));
            }

            ops.push_back(loadOp(end - width + 1, width));
            ops.push_back(storeOp(end - width + 1, width, ~value));
            ops.push_back(storeOp(guest, width, value ^ 0xffU));
        }
    }

    void appendOverflowProbes(std::vector<Op> &ops) {
        ops.push_back(absoluteOp(loadOp(UINT64_MAX - 7, 8)));
        ops.push_back(absoluteOp(loadOp(UINT64_MAX - 6, 8)));
        ops.push_back(absoluteOp(loadOp(UINT64_MAX, 1)));
        ops.push_back(absoluteOp(loadOp(UINT64_MAX, 2)));
        ops.push_back(absoluteOp(storeOp(UINT64_MAX - 3, 8, 1)));
    }

    Trace boundaryTrace(uint64_t base) {
        Trace trace{"boundary", 0, {}};
        constexpr std::array<LiveRange, 5> regions{
            {{0, 256}, {256, 256}, {768, 128}, {896, 128}, {1040, 13}}};
        constexpr std::array<uint32_t, 5> permissions{readWrite, readWrite, readAccess, readWrite,
                                                      readWrite};

        for (size_t i = 0; i < regions.size(); ++i) {
            trace.ops.push_back(
                mapOp(base + regions[i].guest, regions[i].size, permissions[i], 1 + i));
        }

        for (const auto &region : regions) {
            appendEdgeProbes(trace.ops, base + region.guest, region.size);
        }

        // Abutting writable regions: a fully accessible crossing is unsupported and must not
        // store any byte. A crossing into a gap or a read-only neighbor faults precisely.
        trace.ops.push_back(storeOp(base + 252, 8, 0xdeadbeefcafef00dULL));
        trace.ops.push_back(loadOp(base + 508, 8));
        trace.ops.push_back(loadOp(base + 600, 4));
        trace.ops.push_back(storeOp(base + 892, 8, 7));
        trace.ops.push_back(storeOp(base + 1020, 8, 7));
        trace.ops.push_back(loadOp(base + 1020, 8));
        appendOverflowProbes(trace.ops);
        return trace;
    }

    Trace invalidationTrace(uint64_t base) {
        Trace trace{"invalidation", 0, {}};
        const uint64_t a = base;
        const uint64_t b = base + 4096;
        const uint64_t c = base + 16384;
        trace.ops = {
            mapOp(a, 4096, readWrite, 10), mapOp(b, 4096, readWrite, 11),
            mapOp(c, 256, readWrite, 12),
            // Warm a writable entry, then narrow, revoke and widen it.
            loadOp(a, 8), loadOp(a + 8, 8), storeOp(a + 16, 8, 0x1111), protectOp(a, readAccess),
            storeOp(a + 16, 8, 0x2222), loadOp(a + 16, 8), protectOp(a, 0), loadOp(a, 8),
            protectOp(a, readWrite), storeOp(a, 8, 0x3333), loadOp(a, 8),
            // Removal and replacement with distinguishable contents at the same VA.
            loadOp(b + 8, 8), unmapOp(b), loadOp(b + 8, 8), storeOp(b, 4, 1),
            mapOp(b, 4096, readWrite, 13), loadOp(b + 8, 8),
            // A shrinking replacement must not admit the old tail.
            loadOp(c + 200, 8), unmapOp(c), mapOp(c, 128, readWrite, 14), loadOp(c + 200, 8),
            loadOp(c + 120, 8), loadOp(c + 121, 8), loadOp(a + 4092, 8),
            // A replacement with narrower permissions.
            storeOp(a + 32, 8, 0x4444), unmapOp(a), mapOp(a, 4096, readAccess, 15),
            storeOp(a + 32, 8, 0x5555), loadOp(a + 32, 8)};
        return trace;
    }

    Trace randomTrace(uint64_t seed, uint64_t base, size_t accesses) {
        constexpr size_t slotCount = 24;
        constexpr size_t mutationInterval = 256;
        Trace trace{"random", seed, {}};
        SplitMix random(seed);
        uint64_t tag = (seed << 24U) + 1;
        std::vector<Slot> slots;
        uint64_t cursor = base;

        for (size_t i = 0; i < slotCount; ++i) {
            cursor += random.below(2) == 0 ? 0 : 8 * (1 + random.below(32));
            const uint64_t size = 1 + random.below(4096);
            slots.push_back({cursor, size, size, true});
            trace.ops.push_back(mapOp(cursor, size, randomPermissions(random), tag++));
            cursor += size;
        }

        std::vector<LiveRange> ranges(slots.size());

        for (size_t i = 0; i < accesses; ++i) {
            if (i % mutationInterval == mutationInterval - 1) {
                mutate(trace, random, slots[random.below(slots.size())], tag);
            }

            for (size_t s = 0; s < slots.size(); ++s) {
                ranges[s] = {slots[s].guest, slots[s].live ? slots[s].size : slots[s].capacity};
            }

            trace.ops.push_back(randomAccess(random, ranges));
        }

        return trace;
    }

    Trace rebase(const Trace &trace, uint64_t delta, const std::string &suffix) {
        Trace moved{trace.name + suffix, trace.seed, trace.ops};

        for (auto &op : moved.ops) {
            if (!op.absolute) {
                op.address += delta;
            }
        }

        return moved;
    }

    Op randomAccess(SplitMix &random, const std::vector<LiveRange> &ranges) {
        const auto &range = ranges[random.below(ranges.size())];
        const auto position = random.below(10);
        const auto jitter = random.below(17);
        uint64_t address = range.guest + random.below(range.size);

        // Half of the accesses straddle the end, a fifth straddle the start.
        if (position < 5) {
            address = range.guest + range.size + jitter - 8;
        } else if (position < 7) {
            address = range.guest + jitter - 8;
        }

        const uint32_t width = widths[random.below(widths.size())];

        if (random.below(2) == 0) {
            return loadOp(address, width);
        }

        return storeOp(address, width, random.next());
    }
} // namespace forge::research
