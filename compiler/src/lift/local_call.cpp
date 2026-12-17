#include "lift/local_call.h"

#include "llvm/MC/MCInstrInfo.h"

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

    namespace {
        // Prove only writes whose complete destination is known at every guest base.
        // PUSH and the CALL return slot use checked stack-only accesses. An arbitrary
        // store through RSP (or any other GPR) does not have that guarantee.
        std::optional<llvm::StringRef> interference(const Step &step, RvaRange field,
                                                    const Module &module,
                                                    const CallInputAnalysis &inputs,
                                                    const llvm::MCInstrInfo &instructions,
                                                    const InstructionOperands &operands) {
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
                if (desc.mayStore() || desc.hasUnmodeledSideEffects() || step.isAtomicExchange() ||
                    step.isRepeatedQwordStore()) {
                    return "unknown write extent";
                }

                return {};
            }

            const auto slot = operands.ripRva(step, 0);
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

        struct Prefix {
            LocalCall &candidate;
            const Module &module;
            const CallInputAnalysis &inputs;
            CallerCFG graph;
            const llvm::MCInstrInfo &instructions;
            const InstructionOperands &operands;

            const RvaRange field;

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
                const auto *cfg = graph(point.caller);
                if (!cfg) {
                    reject("unavailable or mutable caller path", point.instruction);
                }

                if (point.caller == point.instruction) {
                    enter(point.caller);
                }

                const auto before = [&](const Step &step) {
                    if (const auto why =
                            interference(step, field, module, inputs, instructions, operands)) {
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
        const auto *cfg = graph(candidate.caller);
        if (!cfg || adjacentPointerLoad(*cfg, call) != candidate.producer) {
            prefix.reject("edge bypasses adjacent load", call.rva);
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
