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

    void checkMalformed(const Step &step, const IntegerInstruction &form,
                        const InstructionOperands &operands, const MCRegisterInfo &regs) {
        for (unsigned mutation = 0; mutation < 10; ++mutation) {
            auto malformed = step;
            switch (mutation) {
            case 0:
                malformed.inst.clear();
                break;
            case 1:
                malformed.inst.erase(malformed.inst.begin() + 2);
                break;
            case 2:
                malformed.inst.addOperand(MCOperand::createImm(0));
                break;
            case 3:
                malformed.inst.getOperand(0) = MCOperand::createImm(0);
                break;
            case 4:
                malformed.inst.getOperand(1) = MCOperand::createReg(0);
                break;
            case 5:
                malformed.inst.getOperand(2) = MCOperand::createReg(0);
                break;
            case 6:
                malformed.inst.getOperand(2) = MCOperand::createImm(-1);
                break;
            case 7:
                malformed.inst.getOperand(2) = MCOperand::createImm(int64_t{0x100000000});
                break;
            case 8:
            case 9:
                for (unsigned reg = 1; reg < regs.getNumRegs(); ++reg) {
                    if (StringRef(regs.getName(reg)) == "RAX") {
                        malformed.inst.getOperand(mutation - 8) = MCOperand::createReg(reg);
                        break;
                    }
                }
                break;
            default:
                check(false, "unknown operand mutation");
            }

            bool rejected = false;
            try {
                operands.destination(malformed, form);
            } catch (const InspectionError &failure) {
                rejected = failure.kind == FailureCode::UnsupportedInstruction ||
                           failure.kind == FailureCode::UnsupportedRegister;
            }

            check(rejected, "malformed IMUL operands admitted");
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
        const auto form = integerInstruction("IMUL32rri");
        if (!form) {
            throw std::runtime_error("IMUL32rri is not classified");
        }

        check(form->op == Op::Imul && form->form == Form::RegisterImmediate && form->width == 32 &&
                  form->sourceWidth == 32,
              "wrong IMUL32rri classification");

        struct Case {
            StringRef bytes, destination, source;
            int64_t immediate;
        };

        const Case cases[] = {{StringRef("\x69\xc0\xf1\xff\x00\x00", 6), "EAX", "EAX", 65521},
                              {StringRef("\x69\xd2\xf1\xff\x00\x00", 6), "EDX", "EDX", 65521},
                              {StringRef("\x69\xc1\xff\xff\xff\xff", 6), "EAX", "ECX", 0xffffffff},
                              {StringRef("\x69\xc1\x00\x00\x00\x80", 6), "EAX", "ECX", 0x80000000},
                              {StringRef("\x45\x69\xca\xf1\xff\x00\x00", 7), "R9D", "R10D", 65521}};
        for (const auto &item : cases) {
            MCInst inst;
            uint64_t size = 0;
            check(decoder->getInstruction(inst, size, arrayRefFromStringRef(item.bytes), 0x1000,
                                          nulls()) == MCDisassembler::Success &&
                      size == item.bytes.size(),
                  "IMUL decoding failed");
            const auto name = instructions->getName(inst.getOpcode());
            check(name == "IMUL32rri" && inst.getNumOperands() == 3 && inst.getOperand(0).isReg() &&
                      inst.getOperand(1).isReg() && inst.getOperand(2).isImm(),
                  "IMUL operand layout changed");
            check(regs->getName(inst.getOperand(0).getReg()) == item.destination &&
                      regs->getName(inst.getOperand(1).getReg()) == item.source &&
                      inst.getOperand(2).getImm() == item.immediate,
                  "IMUL operand roles or immediate bits changed");
            const auto &descriptor = instructions->get(inst.getOpcode());
            check(descriptor.getNumDefs() == 1 && descriptor.getNumOperands() == 3 &&
                      descriptor.implicit_uses().empty() &&
                      descriptor.implicit_defs().size() == 1 &&
                      StringRef(regs->getName(descriptor.implicit_defs().front())) == "EFLAGS",
                  "IMUL implicit effects changed");
            Step step{0x1000, 0x1000 + static_cast<uint32_t>(size), inst, name, item.bytes};
            operands.validateIntegerOperands(step, *form);

            checkMalformed(step, *form, operands, *regs);
        }

        for (StringRef name : {"IMUL32rri8", "IMUL32rmi", "IMUL32rmi8", "IMUL16rri", "IMUL64rri32",
                               "IMUL32r", "MUL32r"}) {
            check(!integerInstruction(name), "neighboring multiply form admitted");
        }

        for (StringRef name : {"IMUL16rr", "IMUL32rr", "IMUL64rr", "IMUL64rm"}) {
            check(integerInstruction(name).has_value(), "existing multiply form removed");
        }
    }

    void checkProof(const fs::path &path) {
        AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        LLVMContext context;
        unsigned checked = 0;
        for (const auto &symbol : analysis.module().exports) {
            check(symbol.names.size() == 1, "unexpected IMUL export");
            const StringRef name(symbol.names.front());
            const bool success = name == "entry" || name == "alias" || name == "carry" ||
                                 name == "overflow" || name == "redefine" || name == "dependency";
            auto expected = FailureCode::UnsupportedInstruction;
            if (name == "immediate_word") {
                expected = FailureCode::UnsupportedPrefix;
            } else if (name.ends_with("source_unavailable")) {
                expected = FailureCode::UndefinedRegister;
            } else if (name.ends_with("flag")) {
                expected = FailureCode::UndefinedFlag;
            }

            try {
                auto module =
                    generateIR(analysis, {symbol.rva, EntryMode::WindowsX64I64Pair}, context);
                check(success, "unsupported IMUL sequence admitted");
                check(!verifyModule(*module, &errs()), "invalid IMUL LLVM IR");
                check(module->getFunction("llvm.smul.with.overflow.i32") != nullptr,
                      "IMUL did not reuse signed i32 overflow arithmetic");
            } catch (const InspectionError &failure) {
                if (success || failure.kind != expected) {
                    errs() << name << ": " << failureKind(failure.kind).code << ": "
                           << failure.what() << '\n';
                    check(false, "incorrect IMUL proof disposition");
                }
            }

            ++checked;
        }

        check(checked == 19, "incomplete IMUL proof fixture");
    }
} // namespace

int main(int argc, char **argv) try {
    check(argc == 2, "expected IMUL fixture path");
    checkDecode();
    checkProof(argv[1]);
} catch (const std::exception &error) {
    errs() << "IMUL contract: " << error.what() << '\n';
    return 1;
}
