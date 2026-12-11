#include "analysis/analysis.h"
#include "lift/asm_info.h"
#include "lift/lift.h"
#include "lift/operands.h"

#include "llvm/IR/Module.h"
#include "llvm/IR/Verifier.h"
#include "llvm/MC/MCContext.h"
#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"
#include "llvm/MC/MCSubtargetInfo.h"
#include "llvm/Support/TargetSelect.h"

using namespace forge;
using namespace forge::x86;
using namespace llvm;

namespace {
    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    void rejectMalformed(const Step &step, const IntegerInstruction &form,
                         const InstructionOperands &operands) {
        bool rejected = false;
        try {
            operands.validateIntegerOperands(step, form);
        } catch (const InspectionError &error) {
            rejected = error.kind == FailureCode::UnsupportedInstruction ||
                       error.kind == FailureCode::UnsupportedRegister;
        }
        check(rejected, "malformed memory operands admitted");
    }

    void checkMalformed(const Step &step, const IntegerInstruction &form,
                        const InstructionOperands &operands) {
        const unsigned count = step.inst.getNumOperands();
        for (unsigned index = 0; index < count; ++index) {
            auto bad = step;
            bad.inst.erase(bad.inst.begin() + index);
            rejectMalformed(bad, form, operands);
            bad = step;
            auto &operand = bad.inst.getOperand(index);
            operand = operand.isReg() ? MCOperand::createImm(0) : MCOperand::createReg(0);
            rejectMalformed(bad, form, operands);
        }
        auto bad = step;
        bad.inst.clear();
        rejectMalformed(bad, form, operands);
        bad = step;
        bad.inst.addOperand(MCOperand::createImm(0));
        rejectMalformed(bad, form, operands);

        const unsigned address = form.form == Form::Load ? 2U : 0U;
        bad = step;
        bad.inst.getOperand(address + 1) = MCOperand::createImm(3);
        rejectMalformed(bad, form, operands);
        bad = step;
        bad.inst.getOperand(address + 3) = MCOperand::createImm(0x100000000);
        rejectMalformed(bad, form, operands);
        bad = step;
        bad.inst.getOperand(address + 4) = step.inst.getOperand(address);
        rejectMalformed(bad, form, operands);

        if (form.form == Form::MemoryImmediate) {
            for (int64_t immediate :
                 {form.width == 64 ? int64_t{0x80000000} : int64_t{-1}, int64_t{0x100000000}}) {
                bad = step;
                bad.inst.getOperand(5) = MCOperand::createImm(immediate);
                rejectMalformed(bad, form, operands);
            }
        } else if (form.form == Form::Load) {
            bad = step;
            bad.inst.getOperand(1) = MCOperand::createReg(0);
            rejectMalformed(bad, form, operands);
        }
    }

    void checkDecode() {
        LLVMInitializeX86TargetInfo();
        LLVMInitializeX86TargetMC();
        LLVMInitializeX86Disassembler();
        const Triple triple("x86_64-pc-windows-msvc");
        std::string error;
        const auto *target = TargetRegistry::lookupTarget(triple, error);
        check(target != nullptr, "X86 target unavailable");
        std::unique_ptr<MCRegisterInfo> regs(target->createMCRegInfo(triple));
        std::unique_ptr<MCInstrInfo> instructions(target->createMCInstrInfo());
        std::unique_ptr<MCSubtargetInfo> sub(target->createMCSubtargetInfo(triple, "generic", ""));
        const MCTargetOptions options;
        auto assembly = createAsmInfo(*target, *regs, triple, options);
        MCContext context(triple, *assembly, *regs, *sub);
        std::unique_ptr<MCDisassembler> decoder(target->createMCDisassembler(*sub, context));
        const InstructionOperands operands(*regs, 0x140000000);

        struct Case {
            StringRef bytes, opcode;
            Op operation;
            Form form;
            unsigned width;
            int64_t immediate = 0;
        };

        const Case cases[] = {
            {StringRef("\x81\x65\x10\xff\xff\x00\x00", 7), "AND32mi", Op::And,
             Form::MemoryImmediate, 32, 65535},
            {StringRef("\x81\x65\x10\xff\xff\xff\xff", 7), "AND32mi", Op::And,
             Form::MemoryImmediate, 32, 0xffffffff},
            {StringRef("\x39\x45\xfc", 3), "CMP32mr", Op::Cmp, Form::MemoryRegister, 32},
            {StringRef("\x45\x39\x4c\x92\x10", 5), "CMP32mr", Op::Cmp, Form::MemoryRegister, 32},
            {StringRef("\x81\x7d\x10\xf0\xff\x00\x00", 7), "CMP32mi", Op::Cmp,
             Form::MemoryImmediate, 32, 65520},
            {StringRef("\x81\x7d\xfc\xf0\xff\x00\x00", 7), "CMP32mi", Op::Cmp,
             Form::MemoryImmediate, 32, 65520},
            {StringRef("\x81\x7d\x10\x00\x00\x00\x80", 7), "CMP32mi", Op::Cmp,
             Form::MemoryImmediate, 32, 0x80000000},
            {StringRef("\x48\x81\x7d\x20\xaf\x15\x00\x00", 8), "CMP64mi32", Op::Cmp,
             Form::MemoryImmediate, 64, 5551},
            {StringRef("\x48\x81\x7d\x20\xff\xff\xff\xff", 8), "CMP64mi32", Op::Cmp,
             Form::MemoryImmediate, 64, -1},
            {StringRef("\x48\x81\x7d\x20\x00\x00\x00\x80", 8), "CMP64mi32", Op::Cmp,
             Form::MemoryImmediate, 64, INT32_MIN},
            {StringRef("\x0b\x45\x10", 3), "OR32rm", Op::Or, Form::Load, 32},
            {StringRef("\x45\x0b\x4c\x92\x10", 5), "OR32rm", Op::Or, Form::Load, 32}};
        for (const auto &item : cases) {
            MCInst inst;
            uint64_t size = 0;
            check(decoder->getInstruction(inst, size, arrayRefFromStringRef(item.bytes), 0x1000,
                                          nulls()) == MCDisassembler::Success &&
                      size == item.bytes.size(),
                  "memory form decoding failed");
            const auto opcode = instructions->getName(inst.getOpcode());
            const auto classified = integerInstruction(opcode);
            if (!classified) {
                throw std::runtime_error("memory form not classified");
            }
            const auto &form = *classified;
            check(opcode == item.opcode && form.op == item.operation && form.form == item.form &&
                      form.width == item.width && form.sourceWidth == item.width,
                  "memory form classification differs");
            Step step{0x1000, 0x1000 + static_cast<uint32_t>(size), inst, opcode, item.bytes};
            operands.validateIntegerOperands(step, form);
            const auto &descriptor = instructions->get(inst.getOpcode());
            check(inst.getNumOperands() == (item.form == Form::Load ? 7U : 6U) &&
                      descriptor.getNumDefs() == (item.form == Form::Load ? 1U : 0U) &&
                      descriptor.implicit_uses().empty() &&
                      descriptor.implicit_defs().size() == 1 &&
                      StringRef(regs->getName(descriptor.implicit_defs().front())) == "EFLAGS",
                  "memory form MC effects differ");
            check(memoryOperand(step, form) == (item.form == Form::Load ? 2U : 0U),
                  "memory operand position differs");
            if (item.form == Form::MemoryImmediate) {
                check(inst.getOperand(5).getImm() == item.immediate,
                      "decoded immediate representation differs");
            }
            checkMalformed(step, form, operands);
            if (item.form == Form::MemoryRegister || item.form == Form::Load) {
                auto bad = step;
                const unsigned source = item.form == Form::Load ? 0U : 5U;
                bad.inst.getOperand(source) = inst.getOperand(memoryOperand(step, form));
                rejectMalformed(bad, form, operands); // A valid address GPR has the wrong width.
            }
            if (item.form == Form::Load) {
                MCInst other;
                const StringRef encoded("\x0b\x55\x10", 3); // OR EDX, [RBP+16].
                check(decoder->getInstruction(other, size, arrayRefFromStringRef(encoded), 0x1000,
                                              nulls()) == MCDisassembler::Success,
                      "tied-register control decoding failed");
                auto bad = step;
                bad.inst.getOperand(1) = other.getOperand(0);
                rejectMalformed(bad, form, operands); // Both dword registers are valid but differ.
            }
        }
        for (StringRef name : {"AND32mi8", "AND16mi", "AND64mi32", "AND32mr", "CMP64mr", "CMP16mr",
                               "CMP8mi", "CMP64mi", "OR64rm", "OR16rm", "OR32mr"}) {
            check(!integerInstruction(name), "unsupported neighboring form admitted");
        }
        for (StringRef name : {"CMP16mi", "CMP32mi8", "CMP64mi8", "CMP32rm", "IMUL32rri"}) {
            check(integerInstruction(name).has_value(), "existing form removed");
        }
    }

    void checkProof(const fs::path &path) {
        AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        LLVMContext context;
        unsigned count = 0;
        for (const auto &symbol : analysis.module().exports) {
            check(symbol.names.size() == 1, "unexpected memory fixture export");
            const StringRef name(symbol.names.front());
            std::optional<FailureCode> expected;
            if (name.ends_with("auxiliary_flag")) {
                expected = FailureCode::UndefinedFlag;
            } else if (name.ends_with("unavailable")) {
                expected = FailureCode::UndefinedRegister;
            } else if (name == "immutable_destination") {
                expected = FailureCode::ImageMemory;
            } else if (name == "unsupported_address_size" || name == "unsupported_lock") {
                expected = FailureCode::UnsupportedPrefix;
            } else if (name.starts_with("unsupported_")) {
                expected = FailureCode::UnsupportedInstruction;
            }
            try {
                auto module =
                    generateIR(analysis, {symbol.rva, EntryMode::WindowsX64I64Pair}, context);
                check(!expected, "invalid memory sequence admitted");
                check(!verifyModule(*module, &errs()), "invalid memory operand IR");
            } catch (const InspectionError &failure) {
                if (!expected || failure.kind != *expected) {
                    errs() << name << ": " << failureKind(failure.kind).code << ": "
                           << failure.what() << '\n';
                    check(false, "incorrect memory proof disposition");
                }
            }
            ++count;
        }
        check(count == 24, "incomplete memory proof fixture");
    }
} // namespace

int main(int argc, char **argv) try {
    check(argc == 2, "expected memory operand fixture path");
    checkDecode();
    checkProof(argv[1]);
} catch (const std::exception &error) {
    errs() << "memory operand contract: " << error.what() << '\n';
    return 1;
}
