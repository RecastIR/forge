#include "lift/operands.h"

#include "llvm/ADT/StringSwitch.h"
#include "llvm/MC/MCRegisterInfo.h"

#include <string_view>

namespace forge::x86 {
    using namespace llvm;

    namespace {
        struct RegisterNames {
            StringLiteral wide, dword, word, lowByte, highByte;
        };

        // The first seven rows are the register-state ABI, in wire order.
        constexpr RegisterNames registerNames[] = {
            {"RAX", "EAX", "AX", "AL", "AH"},    {"RCX", "ECX", "CX", "CL", "CH"},
            {"RDX", "EDX", "DX", "DL", "DH"},    {"R8", "R8D", "R8W", "R8B", ""},
            {"R9", "R9D", "R9W", "R9B", ""},     {"R10", "R10D", "R10W", "R10B", ""},
            {"R11", "R11D", "R11W", "R11B", ""}, {"RSP", "ESP", "SP", "SPL", ""},
            {"RBP", "EBP", "BP", "BPL", ""},     {"RBX", "EBX", "BX", "BL", "BH"},
            {"RSI", "ESI", "SI", "SIL", ""},     {"RDI", "EDI", "DI", "DIL", ""},
            {"R12", "R12D", "R12W", "R12B", ""}, {"R13", "R13D", "R13W", "R13B", ""},
            {"R14", "R14D", "R14W", "R14B", ""}, {"R15", "R15D", "R15W", "R15B", ""}};
        static_assert(std::size(registerNames) == registerCount);
        static_assert(std::string_view(registerNames[rspIndex].wide) == "RSP");
        static_assert(std::string_view(registerNames[framePointer.index].wide) == "RBP");
        static_assert(std::string_view(registerNames[stringDestination.index].wide) == "RDI");
        static_assert(std::string_view(registerNames[repeatCount.index].wide) == "RCX");

        std::optional<RegisterView> modeledRegister(StringRef name, unsigned width) {
            for (unsigned index = 0; index < std::size(registerNames); ++index) {
                const auto &names = registerNames[index];

                if ((width == 64 && names.wide == name) || (width == 32 && names.dword == name) ||
                    (width == 16 && names.word == name) || (width == 8 && names.lowByte == name)) {
                    return RegisterView{index, width};
                }

                if (width == 8 && names.highByte == name) {
                    return RegisterView{index, width, 8};
                }
            }

            return {};
        }
    } // namespace

    StringRef registerName(unsigned index) { return registerNames[index].wide; }

    bool nonvolatile(unsigned index) { return index > rspIndex; }

    std::optional<StackOp> stackInstruction(StringRef opcode) {
        return StringSwitch<std::optional<StackOp>>(opcode)
            .Cases({"PUSH64r", "PUSH64rmr"}, StackOp::PushRegister)
            .Cases({"PUSH64i8", "PUSH64i32"}, StackOp::PushImmediate)
            .Cases({"POP64r", "POP64rmr"}, StackOp::Pop)
            .Case("LEAVE64", StackOp::Leave)
            .Default(std::nullopt);
    }

    std::optional<uint8_t> shiftCount(const Step &s, Form form) {
        if (form == Form::ShiftOne) {
            return 1U;
        }

        if (form == Form::ShiftImmediate) {
            return static_cast<uint8_t>(s.inst.getOperand(s.inst.getNumOperands() - 1).getImm());
        }

        return {};
    }

    RegisterView InstructionOperands::reg(const Step &s, const MCOperand &op,
                                          unsigned width) const {
        if (!op.isReg() || !op.getReg()) {
            s.reject(FailureCode::UnsupportedRegister, "expected a general-purpose register");
        }

        auto name = StringRef(regs.getName(op.getReg()));

        if (auto view = modeledRegister(name, width)) {
            return *view;
        }

        s.reject(FailureCode::UnsupportedRegister, "unsupported register " + name);
    }

    std::optional<int64_t> InstructionOperands::ripRva(const Step &s, unsigned first) const {
        const auto base = s.inst.getOperand(first).getReg();

        if (!base || StringRef(regs.getName(base)) != "RIP") {
            return {};
        }

        const auto displacement = s.inst.getOperand(first + 3).getImm();
        const auto signedOffset = llvm::SignExtend64<32>(static_cast<uint64_t>(displacement));
        return int64_t(s.next) + signedOffset;
    }

    std::optional<uint64_t> InstructionOperands::ripAddress(const Step &s, unsigned first) const {
        if (const auto rva = ripRva(s, first)) {
            return guestBase + static_cast<uint64_t>(*rva);
        }

        return {};
    }

    AddressOperand InstructionOperands::decodeAddress(const Step &s, unsigned first,
                                                      bool access) const {
        const auto &inst = s.inst;
        const auto &base = inst.getOperand(first);
        const auto scale = inst.getOperand(first + 1).getImm();
        const auto &index = inst.getOperand(first + 2);
        const auto displacement = inst.getOperand(first + 3).getImm();
        const auto segment = inst.getOperand(first + 4).getReg();
        const bool hasIndex = index.getReg() && StringRef(regs.getName(index.getReg())) != "RIZ";

        if (segment && StringRef(regs.getName(segment)) == "GS" && s.opcode == "MOV64rm" &&
            access && !base.getReg() && !hasIndex && scale == 1 && displacement == 0x30) {
            return {{}, {}, 0x30, 1, true};
        }

        if (segment || (scale != 1 && scale != 2 && scale != 4 && scale != 8)) {
            s.reject(FailureCode::UnsupportedInstruction, "unsupported segment or address scale");
        }

        if (auto rip = ripAddress(s, first)) {
            if (hasIndex || scale != 1) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "invalid indexed RIP-relative operand");
            }

            return {{}, {}, *rip, 1};
        }

        if (access && !base.getReg() && !hasIndex) {
            s.reject(FailureCode::UnsupportedInstruction, "absolute memory operand");
        }

        AddressOperand operand{
            {}, {}, static_cast<uint64_t>(displacement), static_cast<uint64_t>(scale)};

        if (base.getReg()) {
            operand.base = reg(s, base, 64);
        }

        if (hasIndex) {
            operand.index = reg(s, index, 64);
        }

        return operand;
    }

    void InstructionOperands::validateIntegerOperands(const Step &s,
                                                      const IntegerInstruction &op) const {
        const unsigned count = s.inst.getNumOperands();
        const bool immediateMemory =
            s.opcode == "AND32mi" || s.opcode == "CMP32mi" || s.opcode == "CMP64mi32";
        const bool registerMemory = s.opcode == "CMP32mr";
        const bool memorySource = s.opcode == "OR32rm";
        if (immediateMemory || registerMemory || memorySource) {
            const unsigned address = memorySource ? 2U : 0U;
            const auto &inst = s.inst;
            if (count != (memorySource ? 7U : 6U) || !inst.getOperand(address).isReg() ||
                !inst.getOperand(address + 1).isImm() || !inst.getOperand(address + 2).isReg() ||
                !inst.getOperand(address + 3).isImm() || !inst.getOperand(address + 4).isReg() ||
                !llvm::isInt<32>(inst.getOperand(address + 3).getImm())) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "expected the exact scalar memory operand layout");
            }

            if (immediateMemory) {
                const auto &immediate = inst.getOperand(5);
                // LLVM exposes dword imm32 as unsigned bits, but sign-extends qword imm32.
                if (!immediate.isImm() ||
                    (op.width == 64 ? !llvm::isInt<32>(immediate.getImm())
                                    : !llvm::isUInt<32>(immediate.getImm()))) {
                    s.reject(FailureCode::UnsupportedInstruction,
                             "expected the decoded imm32 representation");
                }
            } else if (registerMemory) {
                reg(s, inst.getOperand(5), 32);
            } else {
                reg(s, inst.getOperand(0), 32);
                reg(s, inst.getOperand(1), 32);
                if (inst.getOperand(0).getReg() != inst.getOperand(1).getReg()) {
                    s.reject(FailureCode::UnsupportedInstruction,
                             "expected matching output and tied input registers");
                }
            }

            decodeAddress(s, address, true);
            return;
        }

        if (op.form == Form::RegisterImmediate) {
            // LLVM decodes imm32 as an unsigned bit pattern, not a signed MC immediate.
            if (count != 3 || !s.inst.getOperand(2).isImm() || s.inst.getOperand(2).getImm() < 0 ||
                static_cast<uint64_t>(s.inst.getOperand(2).getImm()) > UINT32_MAX) {
                s.reject(FailureCode::UnsupportedInstruction,
                         "expected two dword registers and a decoded imm32");
            }

            reg(s, s.inst.getOperand(0), 32);
            reg(s, s.inst.getOperand(1), 32);
            return;
        }

        const unsigned address = hasMemoryOperand(op.form) ? memoryOperand(s, op) : count;

        for (unsigned i = 0; i < count; ++i) {
            if (i == address) {
                decodeAddress(s, i, true);
                i += 4; // The address tuple occupies five MC operands.
            } else if (s.inst.getOperand(i).isReg()) {
                reg(s, s.inst.getOperand(i), i == 0 ? op.width : op.sourceWidth);
            }
        }
    }

    RegisterView InstructionOperands::destination(const Step &s,
                                                  const IntegerInstruction &instruction) const {
        if (instruction.form == Form::RegisterImmediate) {
            validateIntegerOperands(s, instruction);
        }

        if (instruction.form == Form::Accumulator) {
            return {0, instruction.width};
        }

        return reg(s, s.inst.getOperand(0), instruction.width);
    }

    std::optional<RegisterView> InstructionOperands::resultRegister(const Step &s) const {
        if (s.opcode == "CWDE" || s.opcode == "CDQE") {
            return RegisterView{0, s.opcode == "CWDE" ? 32U : 64U};
        }

        if (s.opcode == "LAHF") {
            return RegisterView{0, 8, 8};
        }

        unsigned width = 0;

        if (s.opcode == "LEA64r" || s.opcode == "CMOV64rr") {
            width = 64;
        } else if (s.opcode == "LEA64_32r" || s.opcode == "CMOV32rr") {
            width = 32;
        } else if (s.opcode == "CMOV16rr") {
            width = 16;
        } else if (s.opcode == "SETCCr") {
            width = 8;
        } else {
            return {};
        }

        return reg(s, s.inst.getOperand(0), width);
    }

    RegisterCallEvidence InstructionOperands::leaCallTarget(const Step &call,
                                                            const Step *previous) const {
        if (!previous || previous->opcode != "LEA64r" ||
            previous->inst.getOperand(0).getReg() != call.inst.getOperand(0).getReg()) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "unsupported register call: expected a same-block RIP-relative LEA to the "
                        "target register or a guarded read-only pointer chain");
        }

        const auto target = ripRva(*previous, 1);
        if (!target) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "unsupported register call: target LEA is not RIP-relative");
        }

        const StringRef name = regs.getName(call.inst.getOperand(0).getReg());
        if (!modeledRegister(name, 64)) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "unsupported register call through unmodeled register " + name, target);
        }

        decodeAddress(*previous, 1, false);
        return {*target, previous->rva};
    }

    bool memoryDestination(Form form) {
        return form == Form::MemoryImmediate || form == Form::MemoryRegister ||
               form == Form::MemoryUnary || form == Form::Store;
    }

    unsigned memoryOperand(const Step &s, const IntegerInstruction &instruction) {
        // In register-destination arithmetic, the output and tied input precede the tuple.
        return memoryDestination(instruction.form) ? 0 : s.inst.getNumOperands() - 5;
    }

    bool hasMemoryOperand(Form form) { return memoryDestination(form) || form == Form::Load; }

    bool writesRegister(const IntegerInstruction &op) {
        return !memoryDestination(op.form) && op.op != Op::Cmp && op.op != Op::Test;
    }

    bool operandsCancel(const Step &s, const IntegerInstruction &instruction) {
        const auto op = instruction.op;
        const auto &last = s.inst.getOperand(s.inst.getNumOperands() - 1);
        return instruction.form == Form::Pair &&
               (op == Op::Xor || op == Op::Sub || op == Op::Cmp || op == Op::Sbb) &&
               s.inst.getOperand(0).getReg() == last.getReg();
    }
} // namespace forge::x86
