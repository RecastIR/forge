#include "candidates.h"

#include "arena_store.h"
#include "chunk_store.h"

#include <array>
#include <stdexcept>
#include <string>

namespace forge::research {
    namespace {
        constexpr uint64_t arenaBytes = UINT64_C(1) << 20U;
        constexpr uint64_t largeChunkBytes = UINT64_C(64) << 10U;

        constexpr std::array<CandidateSpec, 8> catalog{{
            {"chunk-4k", "ordinary-chunks", "aligned_alloc, one 4 KiB guest page per chunk", false,
             false},
            {"chunk-host", "ordinary-chunks", "aligned_alloc, one host page per chunk", false,
             false},
            {"chunk-64k", "ordinary-chunks", "aligned_alloc, 64 KiB per chunk", false, false},
            {"arena-1m", "bounded-arenas", "aligned_alloc 1 MiB arenas, 4 KiB slots, first fit",
             false, false},
            {"vm-mmap", "native-vm",
             "anonymous private mmap per allocation, read-write, storage retained", false, false},
            {"vm-mmap-managed", "native-vm",
             "anonymous private mmap per allocation, PROT_NONE until used, MADV_FREE when idle",
             false, false},
            {"whole-calloc", "control", "calloc of the whole reservation", true, false},
            {"whole-vector", "control", "std::vector of the whole reservation, zero-filled", true,
             true},
        }};
    } // namespace

    std::span<const CandidateSpec> candidates() { return catalog; }

    const CandidateSpec *findCandidate(std::string_view name) {
        for (const CandidateSpec &spec : catalog) {
            if (spec.name == name) {
                return &spec;
            }
        }

        return nullptr;
    }

    std::unique_ptr<BackingStore> makeStore(std::string_view name, Host &host, StoreDefect defect) {
        const bool stale = defect == StoreDefect::SkipRecommitZero;
        const auto chunkDefect =
            stale ? ChunkStore::Defect::SkipRecommitZero : ChunkStore::Defect::None;
        const auto rangeDefect =
            stale ? RangeStore::Defect::SkipRecommitZero : RangeStore::Defect::None;
        const std::string label(name);

        if (name == "chunk-4k") {
            return std::make_unique<ChunkStore>(host, guestPage, label, chunkDefect);
        }

        if (name == "chunk-host") {
            return std::make_unique<ChunkStore>(host, host.pageSize(), label, chunkDefect);
        }

        if (name == "chunk-64k") {
            return std::make_unique<ChunkStore>(host, largeChunkBytes, label, chunkDefect);
        }

        if (name == "arena-1m" && !stale) {
            return std::make_unique<ArenaStore>(host, arenaBytes, label);
        }

        if (name == "vm-mmap") {
            return std::make_unique<RangeStore>(host, RangeKind::Mapped, Reclaim::Retain, label,
                                                rangeDefect);
        }

        if (name == "vm-mmap-managed") {
            return std::make_unique<RangeStore>(host, RangeKind::Managed, Reclaim::Free, label,
                                                rangeDefect);
        }

        if (name == "whole-calloc") {
            return std::make_unique<RangeStore>(host, RangeKind::Zeroed, Reclaim::Retain, label,
                                                rangeDefect);
        }

        if (name == "whole-vector") {
            return std::make_unique<RangeStore>(host, RangeKind::Vector, Reclaim::Retain, label,
                                                rangeDefect);
        }

        throw std::invalid_argument("unknown candidate or unsupported defect: " + label);
    }

    std::unique_ptr<RangeStore> makeMappedStore(Host &host, Reclaim reclaim) {
        return std::make_unique<RangeStore>(host, RangeKind::Mapped, reclaim,
                                            "vm-mmap/" + std::string(reclaimName(reclaim)));
    }
} // namespace forge::research
