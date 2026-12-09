#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

// An independent reference model of guest memory, for qualification only. It restates the
// documented rules of docs/guest-memory-architecture.md with per-byte state and linear scans.
// It shares only public constants with the runtime: no index, run, view resolution, projection,
// transaction or accounting code. Each allocation is bounded, so per-byte state stays small.
//
// Domain (documented with the qualification tests): one managed occurrence whose image has
// page-aligned base, size and section RVAs, sections with R or R|W attributes, rows inside
// sections or headers, and no execute, fixed-protection or loader-write section. The Windows
// state that registration publishes enters the model as observed records, because its layout
// is Win32 and CRT policy with its own tests. VirtualQuery and VirtualProtect classification is
// modeled only inside that domain.
namespace forge::test {
    inline constexpr uint64_t modelPage = 4096;
    inline constexpr uint64_t modelPageMask = modelPage - 1;
    inline constexpr uint64_t maximumModelAllocation = uint64_t{1} << 20U;

    enum class ModelCommitment : uint8_t { Unknown, Reserved, Committed };

    enum class ModelKind : uint8_t {
        Image,
        Parameters,
        Streams,
        Imports,
        Stack,
        Heap,
        Reservation,
    };

    struct ModelSection {
        uint32_t rva = 0, size = 0, attributes = 0;
    };

    struct ModelTemplate {
        uint64_t size = 0;
        bool immutable = false;
        std::vector<uint8_t> initial;
    };

    struct ModelRow {
        uint64_t rva = 0, size = 0;
        uint32_t backing = 0;
        uint64_t offset = 0;
        uint32_t permissions = 0;
    };

    // A managed image as its descriptor declares it, relative to its base.
    struct ModelImage {
        uint32_t version = 8;
        uint64_t size = 0;
        uint32_t sizeOfHeaders = 0;
        std::vector<ModelSection> sections;
        std::vector<ModelTemplate> templates;
        std::vector<ModelRow> rows;
    };

    struct ModelView {
        uint64_t start = 0, size = 0, backing = 0, offset = 0;
        uint32_t permissions = 0;

        bool operator==(const ModelView &) const = default;
    };

    struct ModelBacking {
        uint64_t id = 0, allocation = 0, size = 0;
        bool claimed = false;        // Writable storage that a claim word guards.
        bool tracksContents = false; // Image templates and heap blocks.
        std::vector<uint8_t> contents;
        std::vector<bool> realized;
    };

    struct ModelAllocation {
        uint64_t id = 0, base = 0, size = 0;
        ModelKind kind = ModelKind::Image;
        bool facts = false; // Source page facts, which only a version 6 or later image has.
        std::vector<ModelSection> sections;
        std::vector<ModelCommitment> commitment;
        std::vector<uint8_t> permissions;
        std::vector<bool> omitted; // Realized omitted pages, by page index.

        uint64_t last() const { return base + (size - 1); }

        bool contains(uint64_t address) const { return address >= base && address - base < size; }
    };

    // An access outcome: success, or the first failing byte, its reason and the access that
    // was checked.
    struct ModelAccess {
        bool admitted = true;
        uint64_t address = 0;
        uint32_t reason = 0;
        uint32_t access = 0;

        bool operator==(const ModelAccess &) const = default;
    };

    // A canonical run: one maximal stretch of equal state inside one allocation.
    struct ModelRun {
        uint64_t first = 0, last = 0, allocation = 0;
        uint8_t commitment = 0;
        uint32_t permissions = 0;

        bool operator==(const ModelRun &) const = default;
    };

    // A realized interval: backing-relative offsets, or the VAs of omitted pages.
    struct ModelInterval {
        uint64_t owner = 0, first = 0, last = 0;

        bool operator==(const ModelInterval &) const = default;
    };

    struct ModelRecords {
        std::vector<std::array<uint64_t, 4>> allocations; // Identity, base, size, kind.
        std::vector<std::array<uint64_t, 4>> backings;    // Identity, allocation, size, claimed.
        std::vector<ModelView> views;
        std::vector<ModelRun> runs;
        std::vector<ModelInterval> realized, omitted;
        uint64_t committed = 0;

        bool operator==(const ModelRecords &) const = default;
    };

    enum class ModelHeapResult : uint8_t { Allocated, Exhausted, IdentitiesExhausted };

    enum class ModelReservation : uint8_t {
        Reserved,
        Invalid,  // A zero or partial-page size, or an unaligned or out-of-envelope base.
        Conflict, // An explicit range that overlaps a live allocation.
        Exhausted,
        IdentitiesExhausted,
    };

    // The expected effects and result class of a VirtualProtect call inside the domain.
    struct ModelProtection {
        enum class Result : uint8_t { Changed, Failed, Unsupported, OutputFault };
        Result result = Result::Unsupported;
        uint32_t error = 0;
        std::optional<uint32_t> stored; // The DWORD the output receives, if any.
    };

    // The expected effects and result class of a VirtualQuery call inside the domain.
    struct ModelQuery {
        enum class Result : uint8_t { Described, Failed, Unsupported, ResultFault };
        Result result = Result::Unsupported;
        uint32_t error = 0;
        ModelAccess fault;
        uint64_t regionBase = 0, allocationBase = 0;
        uint32_t state = 0, protection = 0;
        std::vector<uint8_t> bytes; // The 48 bytes a described query stores.
    };

    class MemoryModel {
      public:
        // The occurrence's image, published first. Fails when the ceiling refuses its charge.
        bool publishImage(uint64_t base, const ModelImage &image);
        // A Windows-state allocation that registration published, as observed.
        void observe(const ModelAllocation &allocation, const std::vector<ModelBacking> &backings,
                     const std::vector<ModelView> &views);
        void observeIdentities(uint64_t lastAllocation, uint64_t lastBacking);

        ModelAccess access(uint64_t address, uint64_t size, uint32_t access) const;
        ModelAccess write(uint64_t address, const std::vector<uint8_t> &bytes);
        // The bytes an admitted read returns, unless the model does not track one of them.
        std::optional<std::vector<uint8_t>> read(uint64_t address, uint64_t size) const;
        bool resolve(uint64_t address, uint64_t size, uint32_t access);

        ModelHeapResult allocateHeap(uint64_t size, uint64_t &address);
        bool freeHeap(uint64_t address);

        // A sparse private reservation, at the requested base or at the lowest vacant
        // allocation-granularity base of the user envelope. It charges nothing.
        ModelReservation reserve(std::optional<uint64_t> base, uint64_t size, uint64_t &address);
        bool release(uint64_t base);

        ModelProtection protect(uint64_t address, uint64_t size, uint32_t protection,
                                uint64_t output);
        ModelQuery query(uint64_t target, uint64_t output, uint64_t length);
        // Record the result bytes that a described query stored, which the model does not derive.
        void storeQueryResult(uint64_t output, const std::vector<uint8_t> &bytes);

        void limit(uint64_t ceiling) { commitLimit = ceiling; }

        void leaveIdentities(uint64_t remaining);
        void leaveBackingIdentities(uint64_t remaining);
        void retire();

        uint64_t committed() const;

        uint64_t ceiling() const { return commitLimit; }

        ModelRecords records() const;

        const std::vector<ModelBacking> &backingRecords() const { return backings; }

        const std::vector<ModelAllocation> &allocationRecords() const { return allocations; }

      private:
        const ModelAllocation *allocationAt(uint64_t address) const;
        ModelAllocation *allocationAt(uint64_t address);
        const ModelView *viewAt(uint64_t address) const;
        ModelBacking *backing(uint64_t id);
        const ModelBacking *backing(uint64_t id) const;
        bool committedWith(uint64_t address, uint32_t access) const;
        void realizeView(const ModelView &view, uint64_t first, uint64_t last);
        void realizeWrite(uint64_t first, uint64_t last);
        bool probePoint(uint64_t output, uint64_t point, bool &omitted,
                        const ModelView *&view) const;
        void realizeProbe(uint64_t output, uint64_t last);
        bool privatePage(const ModelAllocation &allocation, uint64_t page) const;
        bool unavailableOutput(uint64_t address) const;
        bool protectionEligible(const ModelAllocation &allocation, uint64_t first,
                                uint64_t last) const;
        uint64_t vacant(uint64_t size, uint64_t alignment, uint64_t hint) const;
        bool issueIdentity(uint64_t &id);
        bool issueBacking(uint64_t &id);

        std::vector<ModelAllocation> allocations;
        std::vector<ModelBacking> backings;
        std::vector<ModelView> views;
        uint64_t lastIdentity = 0, lastBacking = 0;
        uint64_t commitLimit = UINT64_MAX;
        uint64_t heapHint = 65536, heapUsage = 0;
    };

    std::string describe(const ModelRecords &records);
} // namespace forge::test
