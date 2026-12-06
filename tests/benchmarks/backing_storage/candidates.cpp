#include "candidates.h"

#include "arena_store.h"
#include "chunk_store.h"

#include <array>
#include <optional>
#include <stdexcept>
#include <string>

namespace forge::research {
    namespace {
        constexpr uint64_t arenaBytes = UINT64_C(1) << 20U;
        constexpr uint64_t largeChunkBytes = UINT64_C(64) << 10U;

        constexpr std::array<CandidateSpec, 8> catalog{{
            {"chunk-4k", "ordinary-chunks", "aligned_alloc, one 4 KiB guest page per chunk", false,
             false, true},
            {"chunk-host", "ordinary-chunks", "aligned_alloc, one host page per chunk", false,
             false, true},
            {"chunk-64k", "ordinary-chunks", "aligned_alloc, 64 KiB per chunk", false, false, true},
            {"arena-1m", "bounded-arenas", "aligned_alloc 1 MiB arenas, 4 KiB slots, first fit",
             false, false, true},
            {"vm-mmap", "native-vm",
             "anonymous private mmap per allocation, read-write, storage retained", false, false,
             false},
            {"vm-mmap-managed", "native-vm",
             "anonymous private mmap per allocation, PROT_NONE until used, MADV_FREE when idle",
             false, false, true},
            {"whole-calloc", "control", "calloc of the whole reservation", true, false, false},
            {"whole-vector", "control", "std::vector of the whole reservation, zero-filled", true,
             true, false},
        }};

        constexpr std::array<std::string_view, 5> variants{{
            "vm-mmap+madv-free",
            "vm-mmap+madv-free-reusable",
            "vm-mmap+madv-dontneed",
            "vm-mmap-managed+madv-free-reusable",
            "vm-mmap-managed+madv-dontneed",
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

    std::span<const std::string_view> reclaimVariants() { return variants; }

    std::unique_ptr<BackingStore> makeStore(std::string_view name, Host &host, StoreDefect defect) {
        const bool stale = defect == StoreDefect::SkipRecommitZero;
        const bool advises = defect == StoreDefect::AdviseSharedHostPage;
        const auto chunkDefect =
            stale ? ChunkStore::Defect::SkipRecommitZero : ChunkStore::Defect::None;
        auto rangeDefect = RangeStore::Defect::None;

        if (stale) {
            rangeDefect = RangeStore::Defect::SkipRecommitZero;
        } else if (advises) {
            rangeDefect = RangeStore::Defect::AdviseSharedHostPage;
        }

        const std::string label(name);

        // A reclaim variant is a mapped candidate with another advice mode.
        const size_t plus = name.find('+');
        const std::string_view base = name.substr(0, plus);
        std::optional<Reclaim> mode;

        if (plus != std::string_view::npos) {
            mode = reclaimNamed(name.substr(plus + 1));

            if (!mode || (base != "vm-mmap" && base != "vm-mmap-managed")) {
                throw std::invalid_argument("unknown reclaim variant: " + label);
            }
        }

        if (advises && base != "vm-mmap") {
            throw std::invalid_argument("unsupported defect for " + label);
        }

        if (base == "chunk-4k" && !advises) {
            return std::make_unique<ChunkStore>(host, guestPage, label, chunkDefect);
        }

        if (base == "chunk-host" && !advises) {
            return std::make_unique<ChunkStore>(host, host.pageSize(), label, chunkDefect);
        }

        if (base == "chunk-64k" && !advises) {
            return std::make_unique<ChunkStore>(host, largeChunkBytes, label, chunkDefect);
        }

        if (base == "arena-1m" && defect == StoreDefect::None) {
            return std::make_unique<ArenaStore>(host, arenaBytes, label);
        }

        if (base == "vm-mmap") {
            return std::make_unique<RangeStore>(host, RangeKind::Mapped,
                                                mode.value_or(Reclaim::Retain), label, rangeDefect);
        }

        if (base == "vm-mmap-managed") {
            return std::make_unique<RangeStore>(host, RangeKind::Managed,
                                                mode.value_or(Reclaim::Free), label, rangeDefect);
        }

        if (base == "whole-calloc") {
            return std::make_unique<RangeStore>(host, RangeKind::Zeroed, Reclaim::Retain, label,
                                                rangeDefect);
        }

        if (base == "whole-vector") {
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
