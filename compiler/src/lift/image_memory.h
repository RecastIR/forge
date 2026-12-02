#pragma once

#include "lift/cfg.h"
#include "lift/lift.h"
#include "pe/image.h"

#include "llvm/ADT/SmallVector.h"

#include <map>
#include <set>
#include <tuple>

namespace llvm {
    class Function;
    class IRBuilderBase;
    class Module;
} // namespace llvm

namespace forge::win64 {
    struct Argument;
    struct ServiceBinding;
} // namespace forge::win64

namespace forge::x86 {
    struct BoundedTableCall;
    struct Continuation;
    class RecoveredFunctionGroup;

    struct EmittedImage {
        llvm::Function *resolver;
        llvm::Function *descriptorAccessor;
    };

    // Each selected backing owns its relocated initialized bytes and accessible intervals.
    // A plan can emit into independent modules after releasing the recovered steps and image.
    class ImagePlan {
      public:
        uint64_t guestBase() const { return loadBase; }

        EmittedImage emit(llvm::Module &module, llvm::IRBuilderBase &entryIR, bool checked) const;
        // Publish the immutable process artifact and return its scalar image resolver, if any.
        // The entry thunk and resolver borrow process storage only while the process is running.
        llvm::Function *emitProcess(llvm::Function &entryThunk,
                                    const RecoveredFunctionGroup &group) const;

      private:
        friend class ImageMemory;

        struct Backing {
            RvaRange range;
            bool writable;
            bool executable;
            ImageBytes bytes;
            llvm::SmallVector<RvaRange, 1> intervals;
        };

        uint64_t loadBase = 0;
        uint32_t sizeOfImage = 0;
        uint32_t queryHeaderSize = 0;
        std::vector<Backing> backings;
        std::map<uint32_t, uint32_t> dataImports;
        std::map<uint32_t, const win64::ServiceBinding *> functionImports;
    };

    // Selection borrows the group's steps for diagnostics and the image for section and
    // relocation data. Finishing resolves the borrows into an independently owned plan.
    class ImageMemory {
      public:
        ImageMemory(const ParsedImage &image, uint64_t guestLoadBase, bool checkedMemory,
                    EntryMode mode);

        void checkStackMapping(const Step &step) const;
        void addressTaken(const Step &step, uint64_t va);
        void formattedInputs(const Step &step, llvm::ArrayRef<uint64_t> formats);
        bool selectDynamicServiceArgument(const Step &step, const win64::Argument &argument);
        void serviceArgument(const Step &step, uint64_t va, const win64::Argument &argument,
                             std::optional<uint64_t> size);

        bool containsImageAddress(uint64_t va) const {
            return va >= loadBase && va - loadBase < source.module().sizeOfImage;
        }

        void protectionTarget(const Step &step, uint64_t va, std::optional<uint64_t> size);
        void protectionOutput(const Step &step, uint64_t va, unsigned size);
        void boundedTable(const Step &step, const BoundedTableCall &table);
        void initializerTable(const Step &step, uint32_t first, uint32_t last);
        bool isDataImportPointer(uint64_t va) const;
        void fixedAccess(const Step &step, uint64_t va, unsigned width, bool write);
        void tableRead(const Step &step, const RelativeTable &table);
        void computedAccess(const Step &step, std::optional<uint64_t> va, unsigned width,
                            bool write);
        void continuationAccess(const Step &step, const Continuation &origin,
                                const RecoveredFunctionGroup &group, unsigned width, bool write);
        ImagePlan finish() &&;

      private:
        struct Span {
            const Section *section;
            RvaRange range;
            const Step *origin;
        };

        const ParsedImage &source;
        std::map<uint32_t, uint32_t> dataImports;
        std::map<uint32_t, const win64::ServiceBinding *> functionImports;
        std::optional<RelocationIndex> importRelocations;
        std::optional<std::vector<RvaRange>> importWrites;
        uint64_t loadBase;
        llvm::StringRef executableHeaders;
        const Step *serviceRead = nullptr;
        const Step *indirectRead = nullptr;
        const Step *indirectWrite = nullptr;
        bool overlapsStack;
        std::vector<Span> direct;
        std::map<uint32_t, Span> executable;
        std::set<std::tuple<uint32_t, uint64_t, unsigned, bool>> continuationAccesses;
        std::set<uint32_t> executableDataSlots;
        std::optional<ImageInitialization> initialization;

        enum class ExecutableSelection : uint8_t { AddressTakenSection, ContinuationBytes };

        const ImageInitialization &contents();

        enum class InputScan { Bytes, CString, LiteralFormat };

        struct InputExtent {
            uint64_t size;
            bool literal; // An immutable NUL ends a fully known, percent-free prefix.
        };

        std::optional<uint64_t> firstImmutableNul(RvaRange range, bool &literal);
        InputExtent contiguousInputExtent(uint64_t rva, uint64_t limit, InputScan scan);
        bool selectFunctionImport(uint64_t rva, unsigned width, bool write);
        void fixedImageAccess(const Step &step, RvaRange access, bool write);
        void selectServiceSections(const Step &step, uint64_t rva, uint64_t size, bool write);
        void selectComputed(const Step &step, uint64_t va, unsigned width, bool write,
                            ExecutableSelection executableSelection);
        void select(const Step &step, const Section &section, RvaRange access);
        static void addExecutableSpan(std::vector<Span> &spans, const Span &span);
        void addIndirectSpans(std::vector<Span> &spans) const;
        std::vector<Span> selectedSpans();
    };
} // namespace forge::x86
