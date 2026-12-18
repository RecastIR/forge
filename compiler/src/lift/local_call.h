#pragma once

#include "lift/call_inputs.h"

namespace llvm {
    class MCDisassembler;
}

namespace forge::x86 {
    // All callers in an attempt come from one growing discovery. The counts are
    // sufficient to detect a new origin after the ordinary CFGs have been partitioned.
    struct LocalCall {
        uint32_t caller, producer, target;
        std::map<uint32_t, size_t> origins = {};
        // The image only reads the cell. No prefix proof or origin applies, and the
        // live target check alone excludes a value stored through a computed pointer.
        bool loadOnly = false;

        std::optional<uint32_t> changedOrigin(const CallInputAnalysis &inputs) const;
    };

    std::optional<uint32_t> adjacentPointerLoad(const RecordedCFG &cfg, const Step &call);

    uint32_t localPointerTarget(const Step &call, const ParsedImage &image,
                                const ImageInitialization &init,
                                llvm::ArrayRef<RvaRange> functions);

    // A place where the image can change a cell or expose its address.
    struct CellReference {
        enum class Form : uint8_t {
            MutableCode,
            Store,
            UnknownWrite,
            AddressFormation,
            AddressLiteral,
            UnownedReference,
            RelocatedPointer,
            UnsupportedRelocation,
            ConflictingRelocations,
        };

        uint32_t rva;
        Form form;

        std::string describe() const;
    };

    // Returns the first reference to a validated cell, or nothing when the image only
    // loads it. The result depends on the image and the cell, never on what recovery has
    // decoded. It covers every relocation and every executable byte at every instruction
    // alignment. A store through a pointer computed from something else remains possible.
    std::optional<CellReference> findCellReference(const ParsedImage &image,
                                                   const ImageInitialization &init, uint32_t cell,
                                                   const llvm::MCDisassembler &dis,
                                                   const llvm::MCInstrInfo &instructions,
                                                   const InstructionOperands &operands);

    // Only immutable staged bodies, excluding failed bodies and deferred errors
    // at the requested instruction. Other arms can still have deferred failures.
    using CallerCFG = llvm::function_ref<const RecordedCFG *(CallLocation)>;
    void proveLocalCall(LocalCall &candidate, const Step &call, const Module &module,
                        const CallInputAnalysis &inputs, CallerCFG graph,
                        const llvm::MCInstrInfo &instructions, const InstructionOperands &operands);
} // namespace forge::x86
