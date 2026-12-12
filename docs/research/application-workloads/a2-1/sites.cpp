// Independent linear survey, never fed back into recovery or executable admission.
#include "lift/asm_info.h"
#include "lift/operands.h"
#include "target/configuration.h"

#include "llvm/MC/MCContext.h"
#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"
#include "llvm/MC/MCSubtargetInfo.h"
#include "llvm/Support/TargetSelect.h"

namespace {
    using namespace forge;
    using namespace llvm;

    StringRef classify(const x86::Step &step, const MCInstrDesc &desc,
                       const x86::InstructionOperands &operands) {
        if (desc.isBranch() || desc.isCall() || desc.isReturn()) {
            return "transfer";
        }
        if (x86::isNoop(step)) {
            return "nop";
        }
        if (x86::stackInstruction(step.opcode)) {
            return "stack";
        }
        try {
            if (const auto op = x86::integerInstruction(step.opcode)) {
                operands.validateIntegerOperands(step, *op);
                return "integer";
            }
            if (operands.resultRegister(step)) {
                return "register";
            }
        } catch (const InspectionError &error) {
            return failureKind(error.kind).code;
        }
        return "other";
    }

    void effects(const MCInstrDesc &desc, const MCRegisterInfo &regs) {
        outs() << (desc.mayLoad() ? 'R' : '-') << (desc.mayStore() ? 'W' : '-');
        for (auto reg : desc.implicit_uses()) {
            outs() << " +" << regs.getName(reg);
        }
        for (auto reg : desc.implicit_defs()) {
            outs() << " =" << regs.getName(reg);
        }
    }

    void scan(const MappedRange &range, const MCDisassembler &decoder, const MCInstrInfo &info,
              const MCRegisterInfo &regs, uint64_t base) {
        x86::InstructionOperands operands(regs, base);
        auto tail = range.bytes;
        while (!tail.empty()) {
            const auto rva =
                range.section.rva + static_cast<uint32_t>(range.bytes.size() - tail.size());
            MCInst inst;
            uint64_t size = 0;
            outs() << forge::hex(rva) << '\t';
            if (decoder.getInstruction(inst, size, arrayRefFromStringRef(tail), rva, nulls()) !=
                    MCDisassembler::Success ||
                !size || size > tail.size()) {
                outs() << "1\tunknown\tunknown\t?\n";
                tail = tail.drop_front();
                continue;
            }

            const auto &desc = info.get(inst.getOpcode());
            const auto name = info.getName(inst.getOpcode());
            const x86::Step step{rva, static_cast<uint32_t>(rva + size), std::move(inst), name,
                                 tail.take_front(size)};
            outs() << size << '\t' << name << '\t' << classify(step, desc, operands) << '\t';
            effects(desc, regs);
            outs() << '\n';
            tail = tail.drop_front(size);
        }
    }
} // namespace

void survey(const forge::ParsedImage &image) {
    const auto target = forge::resolveTarget(image, {});
    LLVMInitializeX86TargetInfo();
    LLVMInitializeX86TargetMC();
    LLVMInitializeX86Disassembler();
    const Triple triple("x86_64-pc-windows-msvc");
    std::string error;
    const auto *backend = TargetRegistry::lookupTarget(triple, error);
    if (!backend) {
        throw std::runtime_error(error);
    }

    const std::unique_ptr<MCRegisterInfo> regs(backend->createMCRegInfo(triple));
    const std::unique_ptr<MCInstrInfo> info(backend->createMCInstrInfo());
    const std::unique_ptr<MCSubtargetInfo> sub(
        backend->createMCSubtargetInfo(triple, "generic", ""));
    if (!regs || !info || !sub) {
        throw std::runtime_error("missing AMD64 metadata");
    }

    const MCTargetOptions options;
    const auto assembly = forge::x86::createAsmInfo(*backend, *regs, triple, options);
    if (!assembly) {
        throw std::runtime_error("missing assembly metadata");
    }

    MCContext context(triple, *assembly, *regs, *sub);
    const std::unique_ptr<MCDisassembler> decoder(backend->createMCDisassembler(*sub, context));
    if (!decoder) {
        throw std::runtime_error("missing decoder");
    }

    for (const auto &section : image.module().sections) {
        if (section.permissions[2] != 'x') {
            continue;
        }
        const auto range = image.mapRva(section.rva, section.initializedSize());
        if (!range) {
            throw std::runtime_error("unmapped executable bytes");
        }

        scan(*range, *decoder, *info, *regs, image.module().imageBase);
    }
}
