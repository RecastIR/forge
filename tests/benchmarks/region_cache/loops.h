#ifndef FORGE_TESTS_REGION_CACHE_LOOPS_H
#define FORGE_TESTS_REGION_CACHE_LOOPS_H

#include "access.h"

#include <cstddef>
#include <cstdint>
#include <cstring>

// Timed loops. Each instantiation is a separate noinline symbol so its optimized disassembly
// can be inspected. Loads feed a checksum or the next address, and stores write values the
// harness checks afterwards. Nothing is volatile, so the compiler optimizes each candidate's
// checks as it would in generated code.
namespace forge::research::loops {
    [[noreturn]] void accessFailed(uint64_t address);

    // A guest access lowers inline at its instruction, so the access helpers always inline.
    template <typename Candidate>
    [[gnu::always_inline]] inline uint64_t loadQword(Candidate &candidate, uint64_t address) {
        const auto *bytes = candidate.resolve(address, 8, readAccess);

        if (!bytes) [[unlikely]] {
            accessFailed(address);
        }

        uint64_t value = 0;
        std::memcpy(&value, bytes, sizeof(value));
        return value;
    }

    template <typename Candidate>
    [[gnu::always_inline]] inline void storeQword(Candidate &candidate, uint64_t address,
                                                  uint64_t value) {
        auto *bytes = candidate.resolve(address, 8, writeAccess);

        if (!bytes) [[unlikely]] {
            accessFailed(address);
        }

        std::memcpy(bytes, &value, sizeof(value));
    }

    template <typename Candidate>
    [[gnu::noinline]] uint64_t sequentialRead(Candidate &candidate, const uint64_t *bases,
                                              size_t regions, uint64_t regionSize, size_t passes) {
        uint64_t checksum = 0;

        for (size_t pass = 0; pass < passes; ++pass) {
            for (size_t region = 0; region < regions; ++region) {
                const uint64_t base = bases[region];

                for (uint64_t offset = 0; offset < regionSize; offset += 8) {
                    checksum += loadQword(candidate, base + offset);
                }
            }
        }

        return checksum;
    }

    template <typename Candidate>
    [[gnu::noinline]] void sequentialWrite(Candidate &candidate, const uint64_t *bases,
                                           size_t regions, uint64_t regionSize, size_t passes,
                                           uint64_t salt) {
        for (size_t pass = 0; pass < passes; ++pass) {
            for (size_t region = 0; region < regions; ++region) {
                const uint64_t base = bases[region];

                for (uint64_t offset = 0; offset < regionSize; offset += 8) {
                    storeQword(candidate, base + offset, (base + offset) ^ salt);
                }
            }
        }
    }

    // Each load supplies the next address, so accesses form one dependent chain.
    template <typename Candidate>
    [[gnu::noinline]] uint64_t chase(Candidate &candidate, uint64_t start, size_t steps) {
        uint64_t address = start;
        uint64_t checksum = 0;

        for (size_t step = 0; step < steps; ++step) {
            address = loadQword(candidate, address);
            checksum += address;
        }

        return checksum;
    }

    // Round-robin over the regions: consecutive accesses always change region.
    template <typename Candidate>
    [[gnu::noinline]] uint64_t alternating(Candidate &candidate, const uint64_t *bases,
                                           size_t regions, uint64_t regionSize, size_t accesses) {
        uint64_t checksum = 0;
        size_t region = 0;
        uint64_t offset = 0;

        for (size_t i = 0; i < accesses; ++i) {
            checksum += loadQword(candidate, bases[region] + offset);

            if (++region == regions) {
                region = 0;
                offset = offset + 8 == regionSize ? 0 : offset + 8;
            }
        }

        return checksum;
    }

    // One sequential pass over every region per batch, then one mapping change.
    template <typename Candidate, typename Mutate>
    [[gnu::noinline]] uint64_t mutationBatches(Candidate &candidate, const uint64_t *bases,
                                               size_t regions, uint64_t regionSize, size_t batches,
                                               Mutate &mutate) {
        uint64_t checksum = 0;

        for (size_t batch = 0; batch < batches; ++batch) {
            checksum += sequentialRead(candidate, bases, regions, regionSize, 1);
            mutate(batch % regions);
        }

        return checksum;
    }
} // namespace forge::research::loops

#endif
