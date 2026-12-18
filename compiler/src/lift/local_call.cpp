#include "lift/local_call.h"
#include "lift/frame_store.h"

#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/raw_ostream.h"

#include <algorithm>
#include <array>
#include <utility>

namespace forge::x86 {
    std::optional<uint32_t> adjacentPointerLoad(const RecordedCFG &cfg, const Step &call) {
        // The reaching-slot proof already checked the decoded RIP operand. An IAT
        // may have several agreeing definitions. A local call needs this one MOV.
        std::optional<uint32_t> producer;
        const auto matches = [&](const Step &step) {
            if (step.next != call.rva || step.opcode != "MOV64rm" ||
                step.inst.getOperand(0).getReg() != call.inst.getOperand(0).getReg()) {
                return false;
            }

            producer = step.rva;
            return true;
        };

        if (call.rva == cfg.steps().begin()->first || !cfg.predecessors(call.rva, matches)) {
            return {};
        }

        return producer;
    }

    uint32_t localPointerTarget(const Step &call, const ParsedImage &image,
                                const ImageInitialization &init,
                                llvm::ArrayRef<RvaRange> functions) {
        const auto cell = call.requireRegisterLoad().slot;
        const RvaRange field{cell, uint64_t(cell) + 8};
        const auto mapped = image.mapRva(cell, 8);
        if (!mapped || !mapped->section.writableData() || mapped->section.shared ||
            mapped->section.noncached || cell % 8 || field.end > image.module().sizeOfImage ||
            image.overlapsDirectory(field) || !rangesIn(functions, field).empty()) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "invalid private writable pointer cell at " + hex(cell));
        }

        init.validateRelocations(field);
        if (!init.exclusionsIn(field).empty()) {
            call.reject(FailureCode::UnsupportedControlFlow,
                        "excluded writable pointer cell at " + hex(cell));
        }

        return relocatedPointerRva(call, image.module(), init, cell, image.initialQword(cell));
    }

    std::string CellReference::describe() const {
        const auto name = [&]() -> llvm::StringRef {
            switch (form) {
            case Form::MutableCode:
                return "writable or discardable code";
            case Form::Store:
                return "store";
            case Form::UnknownWrite:
                return "write of unknown extent";
            case Form::AddressFormation:
                return "address formation";
            case Form::AddressLiteral:
                return "address literal";
            case Form::UnownedReference:
                return "reference outside a decoded instruction";
            case Form::RelocatedPointer:
                return "relocated pointer";
            case Form::UnsupportedRelocation:
                return "relocation of an unsupported type";
            case Form::ConflictingRelocations:
                return "conflicting relocations";
            }

            llvm_unreachable("unknown cell reference form");
        };

        return (name() + " at " + hex(rva)).str();
    }

    namespace {
        // Finds what the bytes of one executable section can do to an aligned qword.
        struct CellScan {
            using Form = CellReference::Form;

            const llvm::MCDisassembler &dis;
            const llvm::MCInstrInfo &instructions;
            const InstructionOperands &operands;
            const int64_t cell;
            const uint64_t preferredAddress;

            static constexpr uint64_t maxInstructionBytes = 15;
            // The widest register store. A processor state save is wider, so one that
            // starts further below the cell is not examined.
            static constexpr int64_t maxStoreBytes = 64;
            // An immediate of one of these sizes can follow a 32-bit displacement.
            static constexpr std::array<unsigned, 4> immediateBytes = {0, 1, 2, 4};

            bool inside(int64_t target) const { return target >= cell && target < cell + 8; }

            bool reaches(int64_t target) const {
                return target > cell - maxStoreBytes && target < cell + 8;
            }

            // An address-size prefix keeps the low half of the address, so every target
            // is judged by it. The two differ only in an image that spans more than 2 GiB.
            static int64_t truncated(int64_t target) { return static_cast<uint32_t>(target); }

            // The PE loader zero-fills a section beyond its file-backed bytes.
            static std::array<uint8_t, 16> bytesAt(llvm::StringRef code, uint64_t at) {
                std::array<uint8_t, 16> bytes{};
                const auto raw = code.substr(at, bytes.size());
                std::copy(raw.begin(), raw.end(), bytes.begin());
                return bytes;
            }

            std::optional<Step> decode(llvm::StringRef code, uint64_t rva, uint64_t start,
                                       uint64_t size) const {
                const auto bytes = bytesAt(code, start);
                llvm::MCInst inst;
                uint64_t decoded = 0;
                const auto status = dis.getInstruction(
                    inst, decoded, llvm::ArrayRef(bytes).take_front(maxInstructionBytes), rva,
                    llvm::nulls());
                if (status != llvm::MCDisassembler::Success || decoded != size) {
                    return {};
                }

                const auto opcode = instructions.getName(inst.getOpcode());
                return Step{static_cast<uint32_t>(rva), static_cast<uint32_t>(rva + size),
                            std::move(inst), opcode, code.substr(start, size)};
            }

            // MC lists a memory operand as base, scale, index, displacement and segment.
            std::optional<int64_t> ripTarget(const Step &step) const {
                const auto &inst = step.inst;
                for (unsigned first = 0; first + 4 < inst.getNumOperands(); ++first) {
                    if (!inst.getOperand(first).isReg() || !inst.getOperand(first + 3).isImm()) {
                        continue;
                    }

                    if (const auto target = operands.ripRva(step, first)) {
                        return target;
                    }
                }

                return {};
            }

            // What an instruction can do to the cell through an operand at this address.
            std::optional<Form> exposure(const Step &step, int64_t target) const {
                if (!reaches(target)) {
                    return {};
                }

                if (step.opcode.starts_with("LEA")) {
                    if (inside(target)) {
                        return Form::AddressFormation;
                    }

                    return {};
                }

                // A call or jump through memory reads its operand. The return address
                // goes to the checked guest stack.
                const auto &desc = instructions.get(step.inst.getOpcode());
                if (desc.isCall() || desc.isBranch()) {
                    return {};
                }

                const auto op = integerInstruction(step.opcode);
                if (!op || !memoryDestination(op->form) || op->op == Op::Cmp ||
                    op->op == Op::Test) {
                    if (desc.mayStore() || desc.hasUnmodeledSideEffects() ||
                        step.isAtomicExchange()) {
                        return Form::UnknownWrite;
                    }

                    return {};
                }

                if (target + op->width / 8 > cell) {
                    return Form::Store;
                }

                return {};
            }

            // A value equal to the cell's RVA or address. Which decoding executes cannot
            // be read from the image, so such a value is never excused. An instruction
            // widens a 32-bit address by zero or by sign extension.
            bool literal(const std::array<uint8_t, 16> &bytes, bool qword) const {
                const uint64_t low = llvm::support::endian::read32le(bytes.data());
                const auto extended = static_cast<uint64_t>(llvm::SignExtend64<32>(low));
                if (low - static_cast<uint64_t>(cell) < 8 || low - preferredAddress < 8 ||
                    extended - preferredAddress < 8) {
                    return true;
                }

                return qword &&
                       llvm::support::endian::read64le(bytes.data()) - preferredAddress < 8;
            }

            // Four bytes read as a displacement from the address that follows them.
            struct Window {
                uint64_t field; // Offset of the bytes in the section.
                int64_t after;  // What they name when no immediate follows.
            };

            struct Owners {
                bool any = false;
                std::optional<CellReference> exposing;
            };

            // Every instruction that decodes with the window as its RIP-relative
            // displacement, followed by this many immediate bytes, owns it. An opcode
            // and a ModRM byte precede the window.
            Owners owners(llvm::StringRef code, const Section &section, Window window,
                          unsigned immediate) const {
                const int64_t target = window.after + immediate;
                Owners result;
                const uint64_t end = window.field + 4 + immediate;
                if (end > section.virtualSize) {
                    return result;
                }

                uint64_t start = end > maxInstructionBytes ? end - maxInstructionBytes : 0;
                for (; start + 2 <= window.field; ++start) {
                    const auto step = decode(code, section.rva + start, start, end - start);
                    if (!step || ripTarget(*step) != target) {
                        continue;
                    }

                    result.any = true;
                    if (const auto form = exposure(*step, truncated(target))) {
                        result.exposing = CellReference{step->rva, *form};
                        return result;
                    }
                }

                return result;
            }

            // Judges the window at this offset as a RIP-relative displacement.
            std::optional<CellReference> displacement(llvm::StringRef code, const Section &section,
                                                      uint64_t field, uint32_t low) const {
                const int64_t after = int64_t(section.rva) + static_cast<int64_t>(field) + 4 +
                                      llvm::SignExtend64<32>(low);
                bool near = false, names = false;
                for (const auto immediate : immediateBytes) {
                    const auto target = truncated(after + immediate);
                    near |= reaches(target);
                    names |= inside(target);
                }

                if (!near) {
                    return {};
                }

                // An owner with a longer immediate can explain a window that would name
                // the cell with a shorter one, so every length is searched.
                bool owned = false;
                for (const auto immediate : immediateBytes) {
                    const auto found = owners(code, section, {field, after}, immediate);
                    if (found.exposing) {
                        return found.exposing;
                    }

                    owned |= found.any;
                }

                if (!owned && names) {
                    return CellReference{static_cast<uint32_t>(section.rva + field),
                                         Form::UnownedReference};
                }

                return {};
            }

            std::optional<CellReference> scanWindows(llvm::StringRef code, const Section &section,
                                                     uint64_t begin, uint64_t end) const {
                for (uint64_t field = begin; field < end; ++field) {
                    const auto bytes = bytesAt(code, field);
                    if (literal(bytes, field + 8 <= section.virtualSize)) {
                        return CellReference{static_cast<uint32_t>(section.rva + field),
                                             Form::AddressLiteral};
                    }

                    const auto low = llvm::support::endian::read32le(bytes.data());
                    if (const auto found = displacement(code, section, field, low)) {
                        return found;
                    }
                }

                return {};
            }

            // Examines every four-byte window of the section's virtual extent, at every
            // instruction alignment.
            std::optional<CellReference> scan(llvm::StringRef code, const Section &section) const {
                const uint64_t windows = section.virtualSize < 4 ? 0 : section.virtualSize - 3;
                const uint64_t backed = std::min<uint64_t>(code.size(), windows);
                if (const auto found = scanWindows(code, section, 0, backed)) {
                    return found;
                }

                // Past the file-backed bytes every window is zero. It is no literal, and as
                // a displacement it names the address that follows it. Only the windows
                // from 71 bytes below the cell to three bytes into it can reach the cell.
                const auto limit = static_cast<int64_t>(windows);
                const int64_t base = section.rva;
                const auto first = std::clamp(cell - maxStoreBytes - 7 - base,
                                              static_cast<int64_t>(backed), limit);
                const auto last = std::clamp(cell + 4 - base, first, limit);
                return scanWindows(code, section, static_cast<uint64_t>(first),
                                   static_cast<uint64_t>(last));
            }
        };
    } // namespace

    std::optional<CellReference> findCellReference(const ParsedImage &image,
                                                   const ImageInitialization &init, uint32_t cell,
                                                   const llvm::MCDisassembler &dis,
                                                   const llvm::MCInstrInfo &instructions,
                                                   const InstructionOperands &operands) {
        using Form = CellReference::Form;
        const auto &module = image.module();

        // Fixups that overlap have no single resolved value to inspect.
        if (!init.conflicts.empty()) {
            return CellReference{static_cast<uint32_t>(init.conflicts.front().begin),
                                 Form::ConflictingRelocations};
        }

        for (const auto *fixup : init.fields) {
            if (fixup->type != llvm::COFF::IMAGE_REL_BASED_DIR64) {
                return CellReference{fixup->rva, Form::UnsupportedRelocation};
            }

            if (image.initialQword(fixup->rva) - module.imageBase - cell < 8) {
                return CellReference{fixup->rva, Form::RelocatedPointer};
            }
        }

        const CellScan scan{dis, instructions, operands, cell, module.imageBase + cell};
        for (const auto &section : module.sections) {
            if (section.permissions[2] != 'x' || !section.virtualSize) {
                continue;
            }

            // The bytes examined must be the bytes that execute.
            if (!section.immutable()) {
                return CellReference{section.rva, Form::MutableCode};
            }

            const RvaRange extent{section.rva, uint64_t(section.rva) + section.virtualSize};
            if (const auto found = scan.scan(image.initializedBytes(extent), section)) {
                return found;
            }
        }

        return {};
    }

    namespace {
        struct Prefix {
            LocalCall &candidate;
            const Module &module;
            const CallInputAnalysis &inputs;
            CallerCFG graph;
            const llvm::MCInstrInfo &instructions;
            const InstructionOperands &operands;

            const RvaRange field;
            FrameStores frames{inputs, graph, instructions, operands};

            // A checked frame store only settles this write. The walk must
            // still visit its predecessors and prove each returning call's effects.
            std::optional<llvm::StringRef> interference(uint32_t function, const Step &step) {
                const auto &desc = instructions.get(step.inst.getOpcode());
                if (desc.isCall()) {
                    if (!inputs.preservesImage(step.rva)) {
                        return "unproved returning call effects";
                    }

                    return {};
                }

                if (stackInstruction(step.opcode)) {
                    return {};
                }

                const auto op = integerInstruction(step.opcode);
                if (!op || !memoryDestination(op->form) || op->op == Op::Cmp) {
                    if (desc.mayStore() || desc.hasUnmodeledSideEffects() ||
                        step.isAtomicExchange() || step.isRepeatedQwordStore()) {
                        return "unknown write extent";
                    }

                    return {};
                }

                const auto slot = operands.ripRva(step, 0);
                if (!slot && op->form == Form::Store && step.inst.getOperand(0).getReg()) {
                    return frames.check(function, step, op->width / 8);
                }

                if (!slot || !std::in_range<uint32_t>(*slot)) {
                    return "unknown store destination";
                }

                operands.decodeAddress(step, 0, true);
                const uint64_t begin = static_cast<uint32_t>(*slot);
                const uint64_t end = begin + op->width / 8;
                if (end > module.sizeOfImage) {
                    return "store outside the image";
                }

                if (begin < field.end && field.begin < end) {
                    return "overlapping write";
                }

                return {};
            }

            // The initial load is a position. Only traversed predecessors consume edges.
            std::set<std::pair<uint32_t, uint32_t>> seen = {{candidate.caller, candidate.producer}};
            std::vector<CallLocation> work = {{candidate.caller, candidate.producer}};
            unsigned edges = 0;

            [[noreturn]] void reject(llvm::StringRef why, uint32_t at) const {
                throw InspectionError("cannot prove writable pointer cell " + hex(field.begin) +
                                          " from load " + hex(candidate.producer) + ": " +
                                          why.str() + " at " + hex(at),
                                      FailureCode::UnsupportedControlFlow);
            }

            void enqueue(uint32_t function, uint32_t pc) {
                if (++edges > CallInputAnalysis::maxEvidenceEdges) {
                    reject("predecessor edge budget exhausted", pc);
                }

                if (!seen.emplace(function, pc).second) {
                    return;
                }

                constexpr unsigned maxPositions = 256;
                if (seen.size() > maxPositions) {
                    reject("predecessor position budget exhausted", pc);
                }

                work.push_back({function, pc});
            }

            void enter(uint32_t function) {
                const auto *origins = inputs.origins(function);
                if (!origins) {
                    reject("independent or unknown caller", function);
                }

                if (function == module.entryPoint && module.tls &&
                    !module.tls->callbackVas.empty()) {
                    reject("unproved pre-entry TLS callback effects", function);
                }

                candidate.origins.emplace(function, origins->size());
                for (const auto &[site, caller] : *origins) {
                    // Entering the current activation, not returning from that call.
                    enqueue(caller, site);
                }
            }

            void check(CallLocation point) {
                const auto *cfg = graph(point);
                if (!cfg) {
                    reject("unavailable or mutable caller path", point.instruction);
                }

                if (point.caller == point.instruction) {
                    enter(point.caller);
                }

                const auto before = [&](const Step &step) {
                    if (const auto why = interference(point.caller, step)) {
                        reject(*why, step.rva);
                    }

                    enqueue(point.caller, step.rva);
                    return true;
                };

                if (!cfg->predecessors(point.instruction, before)) {
                    reject("missing predecessor", point.instruction);
                }
            }
        };
    } // namespace

    void proveLocalCall(LocalCall &candidate, const Step &call, const Module &module,
                        const CallInputAnalysis &inputs, CallerCFG graph,
                        const llvm::MCInstrInfo &instructions,
                        const InstructionOperands &operands) {
        const uint64_t cell = call.requireRegisterLoad().slot;
        Prefix prefix{candidate, module, inputs, graph, instructions, operands, {cell, cell + 8}};
        candidate.origins.clear();
        const auto *cfg = graph({candidate.caller, candidate.producer});
        if (!cfg || adjacentPointerLoad(*cfg, call) != candidate.producer) {
            prefix.reject("edge bypasses adjacent load", call.rva);
        }

        // The scan found nothing in the image that names the cell, so no prefix is walked.
        // That does not show the cell keeps its value. The live target check is the only
        // evidence at the call.
        if (candidate.basis == CellAdmission::GuardedInitialTarget) {
            return;
        }

        while (!prefix.work.empty()) {
            const auto point = prefix.work.back();
            prefix.work.pop_back();
            prefix.check(point);
        }

        if (!candidate.origins.contains(module.entryPoint)) {
            prefix.reject("no proven path from PE entry", candidate.caller);
        }
    }

    std::optional<uint32_t> LocalCall::changedOrigin(const CallInputAnalysis &inputs) const {
        for (const auto &[function, count] : origins) {
            const auto *now = inputs.origins(function);
            if (!now || now->size() != count) {
                return function;
            }
        }

        return {};
    }
} // namespace forge::x86
