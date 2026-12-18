#include "lift/jump_table.h"

#include "llvm/Support/Endian.h"

#include <utility>

namespace forge::x86 {
    using namespace llvm;

    namespace {
        constexpr unsigned maxTableEntries = 1024;

        // Walk only contiguous instructions already decoded by CFG discovery.
        class Prefix {
          public:
            Prefix(const std::map<uint32_t, Step> &decoded, const Step &jump)
                : first(decoded.begin()), cursor(decoded.find(jump.rva)), jump(jump) {}

            const Step &take(StringRef failure) {
                if (cursor == first || std::prev(cursor)->second.next != cursor->first) {
                    jump.reject(FailureCode::UnsupportedControlFlow, failure);
                }

                return (--cursor)->second;
            }

            uint32_t tableAddress(const Step &lea, const InstructionOperands &ops) const;
            RelativeTable checkedBound(const Step &cmp, unsigned width, const Step &guard,
                                       const Step &load, uint32_t tableRva) const;
            RelativeTable registerBound(const Step &beforeBase, const InstructionOperands &operands,
                                        unsigned index, const Step &load, uint32_t tableRva);
            RelativeTable byteBound(const Step &extend, const InstructionOperands &ops,
                                    const Step &load);
            void checkFrameIndex(const Step &cmp, const Step &reload,
                                 const InstructionOperands &ops,
                                 JumpTableReader::ReachingLea reachingLea) const;

          private:
            std::map<uint32_t, Step>::const_iterator first, cursor;
            const Step &jump;
        };

        constexpr StringLiteral unknown =
            "unsupported control transfer: unrecognized relative jump-table dispatch";
        constexpr unsigned unsignedAbove = 7;

        bool above(const Step &guard) {
            return (guard.opcode == "JCC_1" || guard.opcode == "JCC_4") &&
                   guard.inst.getOperand(1).getImm() == unsignedAbove;
        }

        uint32_t Prefix::tableAddress(const Step &lea, const InstructionOperands &ops) const {
            const auto table = ops.ripRva(lea, 1);
            if (!table || *table < 0 || *table > UINT32_MAX) {
                jump.reject(FailureCode::UnsupportedControlFlow,
                            "unresolved relative jump-table base");
            }

            ops.decodeAddress(lea, 1, false);
            return static_cast<uint32_t>(*table);
        }

        RelativeTable Prefix::checkedBound(const Step &cmp, unsigned width, const Step &guard,
                                           const Step &load, uint32_t tableRva) const {
            const auto imm = cmp.inst.getOperand(cmp.inst.getNumOperands() - 1).getImm();
            const auto bound = static_cast<uint64_t>(imm) & maskTrailingOnes<uint64_t>(width);

            if (bound >= maxTableEntries) {
                jump.reject(FailureCode::UnsupportedControlFlow,
                            "relative table at " + hex(tableRva) + ": index bound " + Twine(bound) +
                                " exceeds recovery budget");
            }

            return {cmp.rva, guard.rva, load.rva, tableRva, static_cast<unsigned>(bound) + 1};
        }

        RelativeTable Prefix::registerBound(const Step &beforeBase,
                                            const InstructionOperands &operands, unsigned index,
                                            const Step &load, uint32_t tableRva) {
            const auto unbounded =
                "unproven jump-table index bounds for relative table at " + hex(tableRva);
            auto *guard = &beforeBase;
            unsigned width = 64;

            // A 32-bit CMP reads only the low half. A MOV on its in-range edge must
            // explicitly zero-extend that same value into the index used by the load.
            if (guard->opcode == "MOV32rr" || guard->opcode == "MOV32rr_REV") {
                if (operands.reg(*guard, guard->inst.getOperand(0), 32).index != index) {
                    jump.reject(FailureCode::UnsupportedControlFlow, unbounded);
                }

                index = operands.reg(*guard, guard->inst.getOperand(1), 32).index;
                width = 32;
                guard = &take(unbounded);
            }

            const auto &cmp = take(unbounded);
            const auto op = integerInstruction(cmp.opcode);

            if (!above(*guard) || !op || op->op != Op::Cmp || op->width != width ||
                (op->form != Form::Immediate && op->form != Form::Accumulator) ||
                operands.destination(cmp, *op).index != index) {
                jump.reject(FailureCode::UnsupportedControlFlow, unbounded);
            }

            return checkedBound(cmp, width, *guard, load, tableRva);
        }

        // Only AL participated in CMP. LEA must preserve that byte and MOVZX
        // must discard every other bit before the scaled address is evaluated.
        RelativeTable Prefix::byteBound(const Step &extend, const InstructionOperands &ops,
                                        const Step &load) {
            const auto &lea = take(unknown);
            const auto &guard = take(unknown);
            const auto &cmp = take(unknown);
            const auto byte = ops.reg(extend, extend.inst.getOperand(1), 8);
            const auto &base = load.inst.getOperand(1);

            if (cmp.opcode != "CMP8i8" || !above(guard) || lea.opcode != "LEA64r" ||
                lea.inst.getOperand(0).getReg() != base.getReg() ||
                ops.reg(load, base, 64).index == rspIndex || byte.index != 0 || byte.offset != 0 ||
                ops.reg(extend, extend.inst.getOperand(0), 32).index != 0 ||
                ops.reg(load, load.inst.getOperand(3), 64).index != 0 ||
                load.inst.getOperand(0).getReg() != load.inst.getOperand(3).getReg()) {
                jump.reject(FailureCode::UnsupportedControlFlow, unknown);
            }

            return checkedBound(cmp, 8, guard, load, tableAddress(lea, ops));
        }

        // CMP bounds only the low dword. Its in-range edge must clear the upper
        // bits of the same register before the full-width address calculation.
        bool guardedSelfCopy(const Step &cmp, const Step &guard, const Step &copy,
                             const InstructionOperands &ops, unsigned index) {
            return cmp.opcode == "CMP32ri8" && above(guard) &&
                   (copy.opcode == "MOV32rr" || copy.opcode == "MOV32rr_REV") &&
                   ops.reg(cmp, cmp.inst.getOperand(0), 32).index == index &&
                   ops.reg(copy, copy.inst.getOperand(0), 32).index == index &&
                   ops.reg(copy, copy.inst.getOperand(1), 32).index == index;
        }

        RelativeTable heldTable(Prefix &prefix, const Step &jump, const Step &load,
                                const Step &copy, const InstructionOperands &ops,
                                JumpTableReader::ReachingLea reachingLea) {
            const auto &guard = prefix.take(unknown);
            const auto &cmp = prefix.take(unknown);
            const auto &base = load.inst.getOperand(1);
            const auto index = ops.reg(load, load.inst.getOperand(3), 64).index;

            if (!guardedSelfCopy(cmp, guard, copy, ops, index) ||
                load.inst.getOperand(0).getReg() != load.inst.getOperand(3).getReg() ||
                !nonvolatile(ops.reg(load, base, 64).index)) {
                jump.reject(FailureCode::UnsupportedControlFlow, unknown);
            }

            const auto *lea = reachingLea(cmp, base);
            if (!lea) {
                jump.reject(FailureCode::UnsupportedControlFlow,
                            "unproven reaching relative jump-table base");
            }

            return prefix.checkedBound(cmp, 32, guard, load, prefix.tableAddress(*lea, ops));
        }

        void Prefix::checkFrameIndex(const Step &cmp, const Step &reload,
                                     const InstructionOperands &ops,
                                     JumpTableReader::ReachingLea reachingLea) const {
            constexpr StringLiteral failure = "unproven frame-relative jump-table index";
            const auto slot = ops.decodeAddress(cmp, 0, true);
            const auto read = ops.decodeAddress(reload, 1, true);
            // Only JA intervenes. Neither the dword nor its address can change on
            // the fallthrough, and discovery excludes every alternate entry.
            if (!slot.base || slot.base->index != framePointer.index || slot.index || !read.base ||
                read.base->index != framePointer.index || read.index ||
                read.displacement != slot.displacement || read.scale != 1 || slot.scale != 1) {
                jump.reject(FailureCode::UnsupportedControlFlow, failure);
            }

            const auto *frame = reachingLea(cmp, cmp.inst.getOperand(0));
            if (!frame) {
                jump.reject(FailureCode::UnsupportedControlFlow, failure);
            }

            const auto origin = ops.decodeAddress(*frame, 1, false);
            const uint64_t depth = 0 - slot.displacement;
            if (!origin.base || origin.base->index != rspIndex || origin.index ||
                origin.scale != 1 || origin.displacement > INT32_MAX || depth < 4 ||
                depth > origin.displacement) {
                jump.reject(FailureCode::UnsupportedControlFlow, failure);
            }
        }

        RelativeTable splitTable(Prefix &prefix, const Step &jump, const Step &add,
                                 const Step &second, const InstructionOperands &ops,
                                 JumpTableReader::ReachingLea reachingLea) {
            const auto &extend = prefix.take(unknown);
            const auto &load = prefix.take(unknown);
            const auto &first = prefix.take(unknown);
            const auto &scale = prefix.take(unknown);
            const auto &index = prefix.take(unknown);
            const auto &guard = prefix.take(unknown);
            const auto &cmp = prefix.take(unknown);

            const bool frame = cmp.opcode == "CMP32mi8" && above(guard) &&
                               index.opcode == "MOV32rm" &&
                               ops.reg(index, index.inst.getOperand(0), 32).index == 0;
            if (extend.opcode != "CDQE" || load.opcode != "MOV32rm" || first.opcode != "LEA64r" ||
                scale.opcode != "LEA64r" ||
                (!frame && !guardedSelfCopy(cmp, guard, index, ops, 0))) {
                jump.reject(FailureCode::UnsupportedControlFlow, unknown);
            }

            // CDQE fixes the accumulator role. The first LEA overwrites the index
            // only after scaling, and the second reuses the now-dead offset register.
            const auto target = jump.inst.getOperand(0).getReg();
            const auto offset = scale.inst.getOperand(0).getReg();
            const auto scaled = ops.decodeAddress(scale, 1, false);
            const auto address = ops.decodeAddress(load, 1, true);
            if (ops.reg(jump, jump.inst.getOperand(0), 64).index != 0 ||
                ops.reg(load, load.inst.getOperand(0), 32).index != 0 || offset == target ||
                ops.reg(scale, scale.inst.getOperand(0), 64).index == rspIndex || scaled.base ||
                !scaled.index || scaled.index->index != 0 || scaled.scale != 4 ||
                scaled.displacement || first.inst.getOperand(0).getReg() != target ||
                load.inst.getOperand(1).getReg() != offset ||
                load.inst.getOperand(3).getReg() != target || address.scale != 1 ||
                address.displacement || second.inst.getOperand(0).getReg() != offset ||
                add.inst.getOperand(2).getReg() != offset) {
                jump.reject(FailureCode::UnsupportedControlFlow, unknown);
            }

            const auto table = prefix.tableAddress(first, ops);
            if (table != prefix.tableAddress(second, ops)) {
                jump.reject(FailureCode::UnsupportedControlFlow,
                            "relative jump-table bases differ");
            }

            if (frame) {
                prefix.checkFrameIndex(cmp, index, ops, reachingLea);
            }

            return prefix.checkedBound(cmp, 32, guard, load, table);
        }
    } // namespace

    std::string RelativeTable::describe() const {
        return "signed 4-byte relative table at RVA " + hex(tableRva) + " indices 0.." +
               std::to_string(count - 1);
    }

    void RelativeTable::rejectEntry(const Step &jump, unsigned index, FailureCode kind,
                                    const Twine &reason, std::optional<int64_t> target) const {
        jump.reject(kind, describe() + ", entry " + Twine(index) + ": " + reason, target);
    }

    const ImageInitialization &JumpTableReader::layout(const Step &jump, StringRef description) {
        if (!initialization) {
            try {
                initialization = image.imageInitialization();
            } catch (const InspectionError &error) {
                jump.reject(error.kind, description + ": " + error.what());
            }
        }

        return *initialization;
    }

    void JumpTableReader::checkLiveIndex(const Step &jump, uint32_t rva) {
        constexpr StringLiteral failure = "unproven live jump-table index";
        // A managed occurrence owns private backing, including zero-fill. Only
        // JA runs between the checked reads. No byte or mapping can change here.
        const RvaRange field{rva, uint64_t(rva) + 4};
        const auto *section = image.sectionAtRva(rva);
        if (!section || !section->writableData() || section->shared || section->noncached ||
            field.end > uint64_t(section->rva) + section->virtualSize ||
            field.end > image.module().sizeOfImage || image.overlapsDirectory(field)) {
            jump.reject(FailureCode::UnsupportedControlFlow, failure);
        }

        const auto &init = layout(jump, failure);
        try {
            init.validateRelocations(field);
        } catch (const InspectionError &error) {
            jump.reject(error.kind, failure + ": " + error.what());
        }

        if (!init.exclusionsIn(field).empty() || !init.relocationsIn(field).empty()) {
            jump.reject(FailureCode::UnsupportedControlFlow, failure);
        }
    }

    RelativeTable JumpTableReader::recognize(const std::map<uint32_t, Step> &decoded,
                                             const Step &jump, ReachingLea reachingLea) {
        Prefix prefix(decoded, jump);
        const auto &add = prefix.take(unknown);
        const auto &load = prefix.take(unknown);
        const auto target = jump.inst.getOperand(0).getReg();

        if ((add.opcode != "ADD64rr" && add.opcode != "ADD64rr_REV") ||
            add.inst.getOperand(0).getReg() != target ||
            add.inst.getOperand(1).getReg() != target) {
            jump.reject(FailureCode::UnsupportedControlFlow, unknown);
        }

        if (load.opcode == "LEA64r") {
            return splitTable(prefix, jump, add, load, operands, reachingLea);
        }

        if (load.opcode != "MOVSX64rm32") {
            jump.reject(FailureCode::UnsupportedControlFlow, unknown);
        }

        const auto base = load.inst.getOperand(1).getReg();
        const auto &address = operands.decodeAddress(load, 1, true);

        if (base == target || add.inst.getOperand(2).getReg() != base ||
            load.inst.getOperand(0).getReg() != target || !address.base || !address.index ||
            load.inst.getOperand(3).getReg() == base || address.scale != 4 ||
            address.displacement != 0) {
            jump.reject(FailureCode::UnsupportedControlFlow, unknown);
        }

        const auto &lea = prefix.take(unknown);
        if (lea.opcode == "MOVZX32rr8") {
            return prefix.byteBound(lea, operands, load);
        }

        if (lea.opcode != "LEA64r") {
            return heldTable(prefix, jump, load, lea, operands, reachingLea);
        }

        if (lea.inst.getOperand(0).getReg() != base) {
            jump.reject(FailureCode::UnsupportedControlFlow, unknown);
        }

        const auto table = prefix.tableAddress(lea, operands);
        const auto unbounded =
            "unproven jump-table index bounds for relative table at " + hex(table);
        const auto &beforeBase = prefix.take(unbounded);
        if (beforeBase.opcode != "MOV32rm" || !managedEntry) {
            return prefix.registerBound(beforeBase, operands, address.index->index, load, table);
        }

        const auto &guard = prefix.take(unbounded);
        const auto &cmp = prefix.take(unbounded);
        if (cmp.opcode != "CMP32mi8" || !above(guard) || address.base->index == rspIndex ||
            address.index->index != 0 || load.inst.getOperand(3).getReg() != target ||
            operands.reg(beforeBase, beforeBase.inst.getOperand(0), 32).index != 0) {
            jump.reject(FailureCode::UnsupportedControlFlow, unbounded);
        }

        const auto slot = operands.ripRva(cmp, 0);
        if (!slot || !std::in_range<uint32_t>(*slot) || operands.ripRva(beforeBase, 1) != slot) {
            jump.reject(FailureCode::UnsupportedControlFlow, "unproven live jump-table index");
        }

        operands.decodeAddress(cmp, 0, true);
        operands.decodeAddress(beforeBase, 1, true);
        checkLiveIndex(jump, static_cast<uint32_t>(*slot));
        return prefix.checkedBound(cmp, 32, guard, load, table);
    }

    SmallVector<uint32_t, 2> JumpTableReader::targets(const Step &jump, RelativeTable table,
                                                      RvaRange function) {
        const auto description = table.describe();
        const auto *section = image.sectionAtRva(table.tableRva);

        if (!section || !section->immutable() || section->permissions[2] == 'x') {
            jump.reject(FailureCode::UnsupportedControlFlow,
                        description + " requires stable, read-only image data");
        }

        if (image.advertisesDynamicRelocations()) {
            jump.reject(FailureCode::UnsupportedControlFlow,
                        description + ": dynamic relocation write ranges are unknown");
        }

        const auto &init = layout(jump, description);
        const auto *codeSection = image.sectionAtRva(function.begin);

        if (!codeSection || !codeSection->immutable() || !init.exclusionsIn(function).empty()) {
            jump.reject(FailureCode::UnsupportedControlFlow,
                        description + ": dispatch function bytes are not stable");
        }

        SmallVector<uint32_t, 2> targets;
        targets.reserve(table.count);

        for (unsigned i = 0; i < table.count; ++i) {
            const uint64_t entry = uint64_t(table.tableRva) + 4ULL * i;
            const RvaRange field{entry, entry + 4};
            auto mapped = image.mapRva(entry, 4);

            if (!mapped || &mapped->section != section) {
                table.rejectEntry(jump, i, FailureCode::UnsupportedControlFlow,
                                  "unmapped or truncated table entry");
            }

            try {
                init.validateRelocations(field);
            } catch (const InspectionError &error) {
                table.rejectEntry(jump, i, error.kind, error.what());
            }

            if (!init.exclusionsIn(field).empty() || !init.relocationsIn(field).empty()) {
                table.rejectEntry(jump, i, FailureCode::UnsupportedControlFlow,
                                  "loader-written or relocated table entry");
            }

            const auto offset = SignExtend64<32>(support::endian::read32le(mapped->bytes.data()));
            const int64_t dest = int64_t(table.tableRva) + offset;
            const auto rva = static_cast<uint64_t>(dest);
            const auto *code = image.sectionAtRva(rva);

            if (!code || code->permissions[2] != 'x' || !image.mapRva(rva, 1)) {
                table.rejectEntry(jump, i, FailureCode::InvalidBranchTarget,
                                  "destination outside executable image", dest);
            }

            if (rva < function.begin || rva >= function.end) {
                table.rejectEntry(jump, i, FailureCode::UnsupportedControlFlow,
                                  "destination outside validated function", dest);
            }

            targets.push_back(static_cast<uint32_t>(dest));
        }

        return targets;
    }
} // namespace forge::x86
