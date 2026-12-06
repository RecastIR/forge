#ifndef FORGE_TESTS_BACKING_STORAGE_CHUNK_STORE_H
#define FORGE_TESTS_BACKING_STORAGE_CHUNK_STORE_H

#include "backing_store.h"
#include "host_memory.h"

#include <string>

namespace forge::research {
    // Candidate A: ordinary owned chunks. A chunk is one aligned allocation that covers the
    // guest addresses [k * chunkBytes, (k + 1) * chunkBytes) of one backing object. It is
    // acquired when the first guest page inside it is committed and freed when the last one
    // is decommitted. Which guest pages are live inside a chunk is the store's own record of
    // what it was asked to back. It never decides guest accessibility.
    class ChunkStore final : public BackingStore {
      public:
        // The defect keeps stale bytes on a recommit into a retained chunk. It exists only so
        // a negative control can show the conformance suite detects it.
        enum class Defect : uint8_t { None, SkipRecommitZero };

        ChunkStore(Host &host, uint64_t chunkBytes, std::string name, Defect defect = Defect::None);
        ~ChunkStore() override;

        std::string_view name() const override { return label; }

        uint64_t congruence() const override { return chunkBytes; }

        bool reserve(uint64_t backing, uint64_t firstPage, uint64_t pages) override;
        bool commit(uint64_t backing, std::span<const PageRun> runs) override;
        void decommit(uint64_t backing, std::span<const PageRun> runs) override;
        void release(uint64_t backing) noexcept override;
        Placement locate(uint64_t backing, uint64_t page) const noexcept override;
        Accounting accounting() const override;

      private:
        struct Chunk {
            uint64_t number; // Guest address / chunkBytes.
            uint8_t *base;   // Owned. Aligned to chunkBytes.
            uint32_t live;   // Guest pages of the chunk the store currently backs.
            uint32_t used;   // Guest pages that held contents since the chunk was acquired.
        };

        struct Unit {
            uint64_t backing;
            std::vector<Chunk> chunks; // Sorted by number.
        };

        static Chunk *find(Unit &unit, uint64_t number) noexcept;
        std::vector<uint64_t> missingChunks(Unit &unit, std::span<const PageRun> runs) const;
        void back(Unit &unit, uint64_t page) noexcept;
        void freeChunk(Chunk &chunk) noexcept;

        Host &host;
        uint64_t chunkBytes;
        uint64_t chunkPages;
        std::string label;
        Defect defect;
        UnitTable<Unit> units;
        uint64_t chunkCount = 0;
        uint64_t backedPages = 0;
        uint64_t retainedPages = 0;
    };
} // namespace forge::research

#endif
