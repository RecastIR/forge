#include "chunk_store.h"

#include <algorithm>
#include <bit>

namespace forge::research {
    ChunkStore::ChunkStore(Host &host, uint64_t chunkBytes, std::string name, Defect defect)
        : host(host), chunkBytes(chunkBytes), chunkPages(chunkBytes / guestPage),
          label(std::move(name)), defect(defect) {
        const bool valid =
            std::has_single_bit(chunkBytes) && chunkBytes >= guestPage && chunkPages <= 32;

        if (!valid) {
            throw std::invalid_argument("chunk size must be a power of two of 1 to 32 pages");
        }
    }

    ChunkStore::~ChunkStore() {
        for (Unit &unit : units.all()) {
            for (Chunk &chunk : unit.chunks) {
                freeChunk(chunk);
            }
        }
    }

    ChunkStore::Chunk *ChunkStore::find(Unit &unit, uint64_t number) noexcept {
        const auto chunk =
            std::lower_bound(unit.chunks.begin(), unit.chunks.end(), number,
                             [](const Chunk &item, uint64_t value) { return item.number < value; });
        return chunk != unit.chunks.end() && chunk->number == number ? &*chunk : nullptr;
    }

    void ChunkStore::freeChunk(Chunk &chunk) noexcept {
        host.revive(chunk.base, chunkBytes);
        host.release(chunk.base);
        retainedPages -= static_cast<uint64_t>(std::popcount(chunk.used & ~chunk.live));
        backedPages -= static_cast<uint64_t>(std::popcount(chunk.live));
        --chunkCount;
    }

    bool ChunkStore::reserve(uint64_t backing, uint64_t, uint64_t) {
        units.add(Unit{backing, {}});
        return true;
    }

    // Runs are sorted, so the chunk numbers they touch never decrease.
    std::vector<uint64_t> ChunkStore::missingChunks(Unit &unit,
                                                    std::span<const PageRun> runs) const {
        std::vector<uint64_t> missing;

        for (const PageRun &run : runs) {
            const uint64_t lastNumber = (run.first + run.count - 1) / chunkPages;

            for (uint64_t number = run.first / chunkPages; number <= lastNumber; ++number) {
                const bool listed = !missing.empty() && missing.back() == number;

                if (!listed && find(unit, number) == nullptr) {
                    missing.push_back(number);
                }
            }
        }

        return missing;
    }

    void ChunkStore::back(Unit &unit, uint64_t page) noexcept {
        Chunk &chunk = *find(unit, page / chunkPages);
        const uint32_t bit = UINT32_C(1) << (page % chunkPages);
        uint8_t *bytes = chunk.base + (page % chunkPages) * guestPage;
        const bool recommit = (chunk.used & bit) != 0;
        host.revive(bytes, guestPage);

        if (recommit) {
            --retainedPages;
        }

        if (!recommit || defect != Defect::SkipRecommitZero) {
            host.zero(bytes, guestPage);
        }

        chunk.live |= bit;
        chunk.used |= bit;
        ++backedPages;
    }

    bool ChunkStore::commit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);
        const std::vector<uint64_t> missing = missingChunks(unit, runs);
        std::vector<Chunk> staged;
        staged.reserve(missing.size());
        reserveExtra(unit.chunks, missing.size());

        // Stage every missing chunk before anything is published. Nothing above this point
        // changed the store, and a failed acquisition returns what was staged.
        for (const uint64_t number : missing) {
            uint8_t *base = host.allocateAligned(chunkBytes, chunkBytes);

            if (base == nullptr) {
                for (const Chunk &chunk : staged) {
                    host.release(chunk.base);
                }

                return false;
            }

            staged.push_back(Chunk{number, base, 0, 0});
        }

        // Publish. The capacity is reserved, so nothing below can fail.
        for (const Chunk &chunk : staged) {
            const auto position = std::lower_bound(
                unit.chunks.begin(), unit.chunks.end(), chunk.number,
                [](const Chunk &item, uint64_t value) { return item.number < value; });
            unit.chunks.insert(position, chunk);
            host.retire(chunk.base, chunkBytes);
            ++chunkCount;
        }

        for (const PageRun &run : runs) {
            for (uint64_t page = run.first; page < run.first + run.count; ++page) {
                back(unit, page);
            }
        }

        return true;
    }

    void ChunkStore::decommit(uint64_t backing, std::span<const PageRun> runs) {
        Unit &unit = units.require(backing);

        for (const PageRun &run : runs) {
            for (uint64_t page = run.first; page < run.first + run.count; ++page) {
                Chunk &chunk = *find(unit, page / chunkPages);
                chunk.live &= ~(UINT32_C(1) << (page % chunkPages));
                host.retire(chunk.base + (page % chunkPages) * guestPage, guestPage);
                --backedPages;
                ++retainedPages;
            }
        }

        // Free the chunks this call emptied. Only a chunk that a run touches can be one.
        const auto byNumber = [](const Chunk &item, uint64_t value) { return item.number < value; };

        for (const PageRun &run : runs) {
            const uint64_t endNumber = (run.first + run.count - 1) / chunkPages + 1;
            const auto first = std::lower_bound(unit.chunks.begin(), unit.chunks.end(),
                                                run.first / chunkPages, byNumber);
            const auto last = std::lower_bound(first, unit.chunks.end(), endNumber, byNumber);
            const auto empty = std::remove_if(first, last, [this](Chunk &chunk) {
                if (chunk.live != 0) {
                    return false;
                }

                freeChunk(chunk);
                return true;
            });
            unit.chunks.erase(empty, last);
        }
    }

    void ChunkStore::release(uint64_t backing) noexcept {
        Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return;
        }

        for (Chunk &chunk : unit->chunks) {
            freeChunk(chunk);
        }

        units.erase(backing);
    }

    Placement ChunkStore::locate(uint64_t backing, uint64_t page) const noexcept {
        const Unit *unit = units.find(backing);

        if (unit == nullptr) {
            return {};
        }

        const Chunk *chunk = find(const_cast<Unit &>(*unit), page / chunkPages);

        if (chunk == nullptr) {
            return {};
        }

        const uint64_t index = page % chunkPages;
        return {chunk->base + index * guestPage, chunkPages - index};
    }

    Accounting ChunkStore::accounting() const {
        Accounting result;
        result.units = chunkCount;
        result.capacityBytes = chunkCount * chunkBytes;
        result.virtualBytes = result.capacityBytes;
        result.backedBytes = backedPages * guestPage;
        result.retainedBytes = retainedPages * guestPage;
        result.claimedBytes = result.backedBytes;
        result.metadataBytes = units.metadataBytes();

        for (const Unit &unit : units.all()) {
            result.metadataBytes += unit.chunks.capacity() * sizeof(Chunk);
        }

        return result;
    }
} // namespace forge::research
