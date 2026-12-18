#pragma once

#include "lift/call_inputs.h"
#include "lift/cell_admission.h"

namespace llvm {
    class MCDisassembler;
}

namespace forge::x86 {
    // All callers in an attempt come from one growing discovery. The counts are
    // sufficient to detect a new origin after the ordinary CFGs have been partitioned.
    struct LocalCall {
        uint32_t caller, producer, target;
        std::map<uint32_t, size_t> origins = {};
        // A guarded initial target records no origins. No prefix was walked for it.
        CellAdmission basis = CellAdmission::PrefixProof;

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

    // Returns the first place where the image names a validated cell in a way that can
    // change it or expose its address, or nothing when the scan finds none. The result
    // depends on the image and the cell, never on what recovery has decoded. It covers
    // every relocation and every executable byte at every instruction alignment. Finding
    // nothing does not make the cell constant: it stays writable, and a store through a
    // pointer computed from something else can still replace its contents.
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
