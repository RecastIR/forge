#include "lift/recovery.h"
#include "analysis/analysis.h"
#include "forge/guest_range.h"
#include "lift/asm_info.h"
#include "lift/call_inputs.h"
#include "lift/group_analysis.h"
#include "lift/guarded_call.h"
#include "lift/import_preservation.h"
#include "lift/jump_table.h"
#include "lift/memory.h"
#include "lift/operands.h"

#include "llvm/ADT/STLExtras.h"
#include "llvm/ADT/StringExtras.h"
#include "llvm/MC/MCContext.h"
#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"
#include "llvm/MC/MCSubtargetInfo.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"

#include <array>
#include <bit>
#include <future>
#include <map>
#include <type_traits>
#include <utility>

namespace {
    using namespace forge;
    using x86::RecoveredFunctionGroup;
    using x86::ValidatedEntry;

    static_assert(!std::is_aggregate_v<ValidatedEntry> &&
                  !std::is_constructible_v<ValidatedEntry, const AnalyzedImage &, uint32_t,
                                           MappedRange, RelocationIndex &&>);
    static_assert(!std::is_copy_constructible_v<ValidatedEntry> &&
                  !std::is_move_constructible_v<ValidatedEntry>);
    static_assert(std::is_const_v<decltype(ValidatedEntry::rva)> &&
                  std::is_const_v<decltype(ValidatedEntry::code)> &&
                  std::is_const_v<decltype(ValidatedEntry::relocations)>);

    template <class Group>
    constexpr bool borrowsFromTemporary = requires { std::declval<Group &&>().functions(); } ||
                                          requires { std::declval<Group &&>().function(0); } ||
                                          requires { std::declval<Group &&>().registers(); };

    static_assert(!borrowsFromTemporary<RecoveredFunctionGroup> &&
                  !borrowsFromTemporary<const RecoveredFunctionGroup>);

    void check(bool condition, const char *message) {
        if (!condition) {
            throw std::runtime_error(message);
        }
    }

    void checkGuestRanges() {
        const auto bytes = GuestRange::fromOffset({0x1000}, 8, 8);
        const auto adjacent = GuestRange::fromOffset({0x1010}, 0, 2);
        const auto overlap = GuestRange::fromOffset({0x100f}, 0, 2);
        const auto interior = GuestRange::fromOffset({0x100b}, 0, 2);

        if (!bytes || !adjacent || !overlap || !interior) {
            throw std::runtime_error("valid guest range failed construction");
        }

        check(bytes->contains({0x1008}) && bytes->contains({0x100f}) &&
                  !bytes->contains({0x1007}) && !bytes->contains({0x1010}),
              "guest range did not contain exactly its requested bytes");
        check(!bytes->overlaps(*adjacent) && !adjacent->overlaps(*bytes) &&
                  bytes->overlaps(*overlap) && overlap->overlaps(*bytes) &&
                  bytes->overlaps(*interior) && interior->overlaps(*bytes),
              "guest range confused adjacency and overlap");

        const auto highest = GuestRange::fromOffset({UINT64_MAX - 4}, 3, 2);
        const auto lastByte = GuestRange::fromOffset({UINT64_MAX}, 0, 1);
        const auto lowest = GuestRange::fromOffset({0}, 0, 1);
        check(highest && lastByte && lowest && highest->overlaps(*lastByte) &&
                  lastByte->contains({UINT64_MAX}) && !lastByte->contains({UINT64_MAX - 1}) &&
                  !highest->contains({0}) && !highest->overlaps(*lowest),
              "guest range at the top of the address space wrapped through zero");
        check(!GuestRange::fromOffset({UINT64_MAX}, 0, 0) &&
                  !GuestRange::fromOffset({UINT64_MAX - 4}, 5, 1) &&
                  !GuestRange::fromOffset({UINT64_MAX - 4}, 3, 3),
              "guest range accepted an empty span or a wrapping start or last byte");
    }

    void checkImportPreservation() {
        using namespace win64;
        using x86::importPreservationFailure;

        const auto refusal = [](const ServiceBinding &binding, int64_t offset, bool managed,
                                llvm::StringRef reason) {
            const auto *failure = importPreservationFailure(binding, offset, managed);

            if (!failure || reason != failure) {
                throw std::runtime_error("expected refusal '" + reason.str() + "', got " +
                                         (failure ? failure : "preservation"));
            }
        };

        check(!importPreservationFailure(crtStricmp, 56, true),
              "managed comparison should preserve a disjoint save on every return");
        refusal(crtStricmp, 56, false, "unproved managed errno disjointness");
        refusal(getLastError, 56, true, "unknown returning service effects");
        refusal(crtStrcmp, 56, true, "unknown returning service effects");
        refusal(crtMemcpy, 56, true, "service may write through an output argument");
        refusal(exitProcess, 56, true, "invalid returning service binding");

        auto invalid = crtStricmp;
        invalid.callback = Callback::Registration;
        refusal(invalid, 56, true, "invalid returning service binding");
        invalid = crtStricmp;
        invalid.requirement = Requirement::Instance;
        refusal(invalid, 56, true, "invalid returning service binding");
        invalid = crtStricmp;
        // Supply a malformed underlying byte to exercise the binding validator.
        invalid.returningEffects = std::bit_cast<ReturningEffects>(uint8_t{0xff});
        refusal(invalid, 56, true, "invalid returning service binding");

        // Proof-only declarations isolate ABI overlap from unknown service effects.
        static constexpr std::array arguments{byteString, byteString, byteString, byteString,
                                              byteString, byteString, byteString, byteString};
        auto readOnly = withReturningEffects({"fixture.dll", "strings", "fixture_strings",
                                              arguments, Value::I32, LastError::Preserve},
                                             ReturningEffects::ReadOnlyInputs);
        refusal(readOnly, INT64_MIN, false, "invalid saved stack interval");
        refusal(readOnly, INT64_MAX, false, "invalid saved stack interval");
        refusal(readOnly, -16, false, "invalid saved stack interval");

        for (const auto start : {-15, -8, -1}) {
            refusal(readOnly, start, false, "saved import overlaps return-address push");
        }

        for (const auto start : {0, 24, 31}) {
            refusal(readOnly, start, false, "saved import overlaps home area");
        }

        for (const auto start : {32, 56, 63}) {
            refusal(readOnly, start, false, "saved import overlaps outgoing stack arguments");
        }

        check(!importPreservationFailure(readOnly, 64, false),
              "save adjacent to the eighth argument should be disjoint");
        readOnly.arguments = readOnly.arguments.first(5);
        refusal(readOnly, 39, false, "saved import overlaps outgoing stack arguments");
        check(!importPreservationFailure(readOnly, 40, false),
              "save adjacent to the fifth argument should be disjoint");
        readOnly.arguments = readOnly.arguments.first(2);
        check(!importPreservationFailure(readOnly, 32, false),
              "register inputs require only the home area");
    }

    struct SavedPaths {
        unsigned padding = 0;
        unsigned tableEntries = 0;
        bool backedge = false;
        bool orphan = false;
        bool afterReload = false;
        bool direct = false;
    };

    // Decode real operands but supply predecessor multiplicity and frame coordinates
    // directly. An unreachable predecessor cycle cannot arise in a published CFG.
    x86::ImportProof savedProof(const llvm::MCDisassembler &decoder, const llvm::MCInstrInfo &info,
                                SavedPaths paths) {
        std::map<uint32_t, x86::Step> decoded;
        std::multimap<uint32_t, uint32_t> branches;
        uint32_t next = 0x1000;
        const auto append = [&](llvm::StringRef bytes, x86::Flow flow = x86::Flow::Fallthrough) {
            llvm::MCInst inst;
            uint64_t size = 0;
            const auto rva = next;
            check(decoder.getInstruction(inst, size, llvm::arrayRefFromStringRef(bytes), rva,
                                         llvm::nulls()) == llvm::MCDisassembler::Success &&
                      size == bytes.size(),
                  "saved-import control decode failed");
            next += static_cast<uint32_t>(size);
            x86::Step step{rva, next, inst, info.getName(inst.getOpcode()), bytes, flow};
            step.frameDepth = decoded.empty() ? 0 : 72;
            decoded.emplace(rva, std::move(step));
            return rva;
        };

        append("\x48\x83\xec\x48");                                 // SUB RSP, 72
        append(llvm::StringRef("\x48\x8b\x05\xf5\x0f\x00\x00", 7)); // MOV RAX, [RIP -> 0x2000]
        append("\x48\x89\x44\x24\x38");                             // MOV [RSP+56], RAX

        for (unsigned i = 0; i < paths.padding; ++i) {
            append("\x90");
        }

        const auto reload = [&] { append("\x48\x8b\x44\x24\x38"); }; // MOV RAX, [RSP+56]

        if (paths.afterReload) {
            reload();
        }

        if (paths.tableEntries || paths.orphan) {
            const auto jump = append("\xff\xe1", x86::Flow::Indirect); // JMP RCX

            if (paths.backedge) {
                // The initial store dominates this loop and supplies its definition.
                branches.emplace(jump, jump);
            }

            if (paths.orphan) {
                // Only the synthetic JNE reaches itself. Its fallthrough still reaches
                // the reload alongside any independent, grounded dispatch edges.
                const auto loop = append("\x75\xfe", x86::Flow::Conditional);
                branches.emplace(loop, loop);
            }

            for (unsigned i = 0; i < paths.tableEntries; ++i) {
                branches.emplace(next, jump);
            }
        }

        if (!paths.afterReload && !paths.direct) {
            reload();
        }

        const auto call = append("\xff\xd0");
        const x86::CallResolutions resolutions;
        const x86::ImportContext imports{resolutions, win64::services, false};
        return x86::reachingImportSlot(decoded, branches, decoded.at(call), info,
                                       *decoder.getContext().getRegisterInfo(), imports, 1);
    }

    // Exercise actual discovery, including non-sequential decode order. The synthetic
    // body occupies an immutable fixture RVA. Only the CALL classifier is supplied.
    struct FrameFixture {
        const ParsedImage &image;
        const llvm::MCDisassembler &decoder;
        const llvm::MCInstrInfo &info;
        const llvm::MCRegisterInfo &regs;
        const uint32_t start = 0x1000;
        std::optional<ImageInitialization> init = {};
        x86::BranchEvaluator branches{image, init};
        x86::JumpTableReader tables{image, regs};
        std::map<uint32_t, x86::RevokedBranch> revoked = {};
        x86::CallInputAnalysis inputs{start, revoked, false};
        x86::CallResolutions resolutions = {};
        x86::ImportContext imports{resolutions, win64::services, false};

        static constexpr auto allocation = "\x48\x83\xec\x48";          // SUB RSP, 72
        static constexpr auto dispatch = "\x48\x8b\x05\xff\xff\xff\xff" // MOV RAX, [RIP-1]
                                         "\x48\x89\x44\x24\x38"         // MOV [RSP+56], RAX
                                         "\x48\x8b\x44\x24\x38"         // MOV RAX, [RSP+56]
                                         "\xff\xd0\xc3";                // CALL RAX; RET

        x86::RecordedCFG discover(llvm::StringRef bytes) {
            return {bytes, start, decoder, info, tables, true, branches, inputs};
        }

        static void lost(x86::RecordedCFG &cfg, const x86::ImportContext &context, uint32_t call) {
            check(cfg.hasBypassedProof(context), "late frame evidence did not revoke saved proof");
            try {
                cfg.finish(context);
                throw std::runtime_error("published a lost saved-import frame");
            } catch (const InspectionError &error) {
                check(
                    error.kind == FailureCode::UnsupportedControlFlow &&
                        error.context.instructionRva == call &&
                        error.context.importSlot == call - 11 &&
                        llvm::StringRef(error.what())
                            .ends_with(
                                "saved import lost on an incoming path: unproved stack coordinate"),
                    "lost frame did not identify the provisional CALL and slot");
            }
        }

        void priorJoin(bool conflict) {
            // The taken edge already reaches the producer. The fallthrough
            // adds a second, possibly incompatible coordinate before activation.
            std::string code = allocation;
            code.append(384, '\x90');
            code += "\x75\x04";
            code += conflict ? "\x48\x83\xec\x10" : "\x90\x90\x90\x90";
            code += dispatch;
            auto cfg = discover(code);
            const auto call = start + static_cast<uint32_t>(code.size()) - 3;
            const auto classify = [](const x86::Step &, auto) { return x86::Flow::Fallthrough; };

            try {
                cfg.advance(classify, imports);
                check(!conflict, "activation ignored a conflicting earlier predecessor");
            } catch (const InspectionError &error) {
                check(conflict && error.context.instructionRva == call &&
                          llvm::StringRef(error.what())
                              .ends_with("saved import: unproved stack coordinate"),
                      "activation failed to recover a compatible prefix");
                return;
            }

            const auto &site = cfg.steps().at(call);
            check(site.frameDepth == 72 && site.registerImport &&
                      site.registerImport->frameOffset == -16 && !cfg.hasBypassedProof(imports),
                  "activation lost the saved interval");
            auto inherited = imports;
            inherited.inheritedFrame = true;
            lost(cfg, inherited, call);
        }

        void resume(bool conflict) {
            // The first arm ends at a suspended CALL. Its continuation is
            // already decoded via the second arm when the callee returns.
            std::string code = allocation;
            code += "\x75\x1d";
            code += conflict ? "\x48\x83\xec\x10" : "\x90\x90\x90\x90";
            code += "\xe8\xff\xff\xff\xff";
            code += dispatch;
            code += "\xeb\xea"; // branch back to the producer
            auto cfg = discover(code);
            const auto classify = [&](const x86::Step &step, auto) {
                if (step.isDirectCall()) {
                    check(!cfg.steps().at(start).frameDepth,
                          "frame tracking started without a reload");
                    return x86::Flow::TerminalCall;
                }

                return x86::Flow::Fallthrough;
            };
            cfg.advance(classify, imports);
            check(!cfg.hasBypassedProof(imports), "suspended call contributed a premature edge");
            cfg.resume(start + 10);
            cfg.advance(classify, imports);

            if (conflict) {
                lost(cfg, imports, start + 32);
                return;
            }

            check(!cfg.hasBypassedProof(imports), "compatible resume lost its proof");
            const auto graph = cfg.finish(imports);
            for (const auto &[rva, block] : graph) {
                for (const auto &step : block.steps) {
                    check(!step.frameDepth, "attempt-local depth escaped partition");
                }
            }
        }

        void restore() {
            // JLE is initially false. A later branch into CMP bypasses MOV
            // and restores the edge that skips the second SUB RSP.
            std::string code = allocation;
            code += "\x75\x22"             // JNE bypass
                    "\xb9\x01\x01\x01\x01" // MOV ECX, 0x1010101
                    "\x83\xf9\x01"         // CMP ECX, 1
                    "\x7e\x04"             // JLE producer
                    "\x48\x83\xec\x10";
            code += dispatch;
            code += "\xeb\xe1"; // bypass: JMP CMP
            auto cfg = discover(code);
            bool bound = false;
            cfg.advance(
                [&](const x86::Step &step, auto) {
                    check(cfg.steps().at(start + 14).branchProof && step.frameDepth == 88 &&
                              step.registerImport && step.registerImport->frameOffset == -32,
                          "restored branch was never pruned");
                    bound = true;
                    return x86::Flow::Fallthrough;
                },
                imports);
            check(bound && !cfg.steps().at(start + 14).branchProof,
                  "branch bypass was not restored");
            lost(cfg, imports, start + 37);
        }
    };

    enum class BytePath { Complete, Restore, Resume, Conflict };

    void checkByteEdges(FrameFixture &fixture, llvm::StringRef bytes, BytePath path) {
        const auto start = fixture.start;
        auto code = bytes.str();
        check(code.size() == 88 && bytes.substr(15, 2) == "\x7e\x01" &&
                  bytes.substr(55, 4) == "\x48\x8b\x05\xc2" && bytes.ends_with("\xeb\xba"),
              "byte edge fixture layout changed");

        if (path == BytePath::Restore) {
            code[16] = '\x0c'; // Restored JLE targets MOVZX instead of CMP.
        } else if (path == BytePath::Resume) {
            code[87] = '\xc5'; // The suspended call's continuation jumps to MOVZX.
        } else if (path == BytePath::Conflict) {
            code[58] = '\xca'; // Only the table path saves a different slot.
        }

        auto cfg = fixture.discover(code);
        const auto &imports = fixture.imports;
        bool provisional = false;
        const auto classify = [&](const x86::Step &step, auto) {
            if (step.isDirectCall()) {
                return x86::Flow::TerminalCall;
            }

            const auto &branch = cfg.steps().at(start + 15).branchProof;
            check(step.rva == start + 72 && step.registerImport &&
                      step.registerImport->slot == start &&
                      step.registerImport->frameOffset == -16 && branch && !branch->taken &&
                      !cfg.steps().contains(start + 55),
                  "missing provisional saved call before table discovery");
            provisional = true;
            return x86::Flow::Fallthrough;
        };
        cfg.advance(classify, imports);
        check(provisional && !cfg.steps().at(start + 15).branchProof &&
                  cfg.steps().contains(start + 55) && !cfg.steps().contains(start + 86),
              "table path failed to restore JLE or exposed a suspended continuation");
        check(cfg.hasBypassedProof(imports) ==
                  (path == BytePath::Restore || path == BytePath::Conflict),
              "wrong proof status before resuming the call");
        cfg.resume(start + 81);
        cfg.advance(classify, imports);
        check(cfg.steps().contains(start + 86) &&
                  cfg.hasBypassedProof(imports) == (path != BytePath::Complete),
              "wrong proof status after resuming the call");

        try {
            const auto graph = cfg.finish(imports);
            const auto &saved = graph.at(start + 67).steps.at(1);
            check(path == BytePath::Complete && graph.at(start + 22).successors.size() == 3 &&
                      saved.registerImport && saved.registerImport->slot == start &&
                      !saved.frameDepth,
                  "incorrect byte edge publication");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::UnsupportedControlFlow, "unexpected failure kind");

            if (path == BytePath::Conflict) {
                check(error.context.instructionRva == start + 72 &&
                          error.context.importSlot == start &&
                          llvm::StringRef(error.what())
                              .ends_with(
                                  "saved import lost on an incoming path: conflicting IAT slots"),
                      "late slot conflict did not revoke the provisional saved call");
            } else {
                check(path != BytePath::Complete && error.context.instructionRva == start + 39 &&
                          error.context.branchTarget == start + 29 &&
                          llvm::StringRef(error.what()).contains("edge bypasses proof"),
                      "late guard bypass did not identify the dispatch and MOVZX");
            }
        }
    }

    void checkSavedProofLimits(const RecoveredFunctionGroup &group, const ParsedImage &image,
                               const ValidatedEntry &edges) {
        // The live group initialized the X86 target and owns the register metadata.
        const llvm::Triple triple("x86_64-pc-windows-msvc");
        std::string error;
        const auto *target = llvm::TargetRegistry::lookupTarget(triple, error);
        check(target != nullptr, "X86 target unavailable");
        std::unique_ptr<llvm::MCInstrInfo> info(target->createMCInstrInfo());
        std::unique_ptr<llvm::MCSubtargetInfo> sub(
            target->createMCSubtargetInfo(triple, "generic", ""));
        const llvm::MCTargetOptions options;
        auto assembly = x86::createAsmInfo(*target, group.registers(), triple, options);
        check(info && sub && assembly, "saved-import decoder metadata unavailable");
        llvm::MCContext context(triple, *assembly, group.registers(), *sub);
        std::unique_ptr<llvm::MCDisassembler> decoder(target->createMCDisassembler(*sub, context));
        check(decoder != nullptr, "saved-import decoder unavailable");

        FrameFixture fixture{image, *decoder, *info, group.registers()};
        fixture.priorJoin(false);
        fixture.priorJoin(true);
        fixture.resume(false);
        fixture.resume(true);
        fixture.restore();
        fixture.priorJoin(false);

        const auto expect = [&](SavedPaths paths, llvm::StringRef reason = {}) {
            const auto proof = savedProof(*decoder, *info, paths);

            if (reason.empty()) {
                const auto offset = paths.direct ? std::nullopt : std::optional{-16};
                check(!proof.failure && proof.target && proof.target->slot == 0x2000 &&
                          proof.target->frameOffset == offset,
                      "saved-import limit lost its slot or frame evidence");
            } else if (proof.target || !proof.failure || reason != proof.failure) {
                throw std::runtime_error("expected saved-import refusal '" + reason.str() +
                                         "', got " + (proof.failure ? proof.failure : "success"));
            }
        };

        // CALL, reload and store are three states. The final RIP load costs one
        // edge but no additional state. Parallel arms all revisit the same jump.
        expect({.padding = 253});
        expect({.padding = 254}, "state budget exhausted");
        expect({.padding = 256}, "state budget exhausted");
        expect({.tableEntries = 253});
        expect({.tableEntries = 254}, "edge budget exhausted");

        // The target-register phase shares the saved proof budget, including
        // when the 257th edge precedes the first sight of the stack reload.
        expect({.tableEntries = 253, .afterReload = true});
        expect({.tableEntries = 254, .afterReload = true}, "edge budget exhausted");
        expect({.tableEntries = 257, .afterReload = true}, "edge budget exhausted");
        expect({.tableEntries = 257, .direct = true});
        expect({.tableEntries = 1, .backedge = true});
        expect({.backedge = true, .orphan = true}, "cyclic definition");
        expect({.tableEntries = 1, .backedge = true, .orphan = true}, "cyclic definition");

        FrameFixture byteFixture{edges.analysis.image(), *decoder, *info, group.registers(),
                                 edges.rva};
        for (auto path : {BytePath::Complete, BytePath::Restore, BytePath::Resume,
                          BytePath::Conflict, BytePath::Complete}) {
            checkByteEdges(byteFixture, edges.code.bytes, path);
        }
    }

    uint32_t exportedRva(const AnalyzedImage &analysis, llvm::StringRef name) {
        const auto &exports = analysis.module().exports;
        auto symbol = llvm::find_if(
            exports, [&](const Export &item) { return llvm::is_contained(item.names, name); });
        check(symbol != exports.end(), "missing recovery fixture export");
        return symbol->rva;
    }

    // Windows reference fixtures start at a process entry that calls the program entry and then
    // KERNEL32!ExitProcess (tests/fixtures/generate.py). Checks of the program's own calls start
    // at the program.
    uint32_t programEntry(const AnalyzedImage &analysis) {
        const auto entry = analysis.module().entryPoint;
        const RecoveredFunctionGroup group(analysis, entry);
        const auto &process = group.function(group.root());
        check(!process.calls.empty() && process.calls.size() <= 2,
              "expected a process entry with one or two calls");

        const auto &program = process.calls.begin()->second;
        check(!program.external() && !program.table() && program.continuation,
              "process entry must first call its program");

        // A program that never returns leaves the ExitProcess call unreachable.
        if (process.calls.size() == 1) {
            check(!process.instructionContaining(*program.continuation),
                  "a returning program must reach ExitProcess");
            return program.guest().rva;
        }

        const auto *exit = std::next(process.calls.begin())->second.external();
        check(exit && exit->binding.name == "ExitProcess" &&
                  exit->binding.control == win64::Control::Terminates,
              "process entry must end through ExitProcess");

        return program.guest().rva;
    }

    void checkDirectCall(const x86::RecoveredFunction &caller, uint32_t instruction,
                         const x86::RecoveredFunction &target) {
        const auto *site = caller.callAt(instruction);
        const auto *guest = site ? std::get_if<x86::GuestCallTarget>(&site->target) : nullptr;
        check(guest && site->caller == caller.entry && guest->kind == x86::CallKind::Direct &&
                  guest->rva == target.entry,
              "missing expected direct guest call");
    }

    uint32_t checkBoundaryDefinition(const x86::RecoveredFunction &caller, uint32_t rva,
                                     const llvm::MCRegisterInfo &registers) {
        const auto *step = caller.instructionContaining(rva);
        if (!step || step->rva != rva || step->opcode != "MOV32ri" ||
            llvm::StringRef(registers.getName(step->inst.getOperand(0).getReg())) != "EDX" ||
            step->inst.getOperand(1).getImm() != 2) {
            throw std::runtime_error("boundary call requires MOV EDX, 2");
        }

        return step->next;
    }

    const x86::GuestBlock &branchBlock(const x86::RecoveredFunction &function, uint32_t branch) {
        const auto block = llvm::find_if(function.graph, [branch](const auto &row) {
            return row.second.steps.back().rva == branch;
        });
        check(block != function.graph.end() && block->second.exit == x86::Flow::Conditional,
              "missing fixture conditional branch");
        return block->second;
    }

    struct BranchArms {
        uint32_t fallthrough, taken;
    };

    const x86::CallInputProof &checkIncomingSelection(const x86::GuestBlock &block,
                                                      uint32_t compare, BranchArms arms,
                                                      uint64_t value) {
        const auto &branch = block.steps.back();
        check(block.successors.size() == 1 && block.successors.front() == arms.fallthrough &&
                  branch.next == arms.fallthrough && branch.relativeTarget() == arms.taken,
              "incoming comparison did not select only the expected fallthrough");
        const auto &proof = branch.branchProof;
        if (!proof || !proof->input) {
            throw std::runtime_error("missing incoming comparison proof");
        }

        check(x86::registerName(proof->input->reg) == "RDX" && proof->compare == compare &&
                  proof->width == 32 && proof->lhs == value && proof->rhs == value &&
                  proof->predicate == x86::BranchPredicate::NotEqual && !proof->taken,
              "unexpected incoming comparison evidence");
        return *proof->input;
    }

    void checkOpenBranch(const x86::GuestBlock &block, BranchArms arms) {
        check(block.successors.size() == 2 && block.successors[0] == arms.taken &&
                  block.successors[1] == arms.fallthrough && !block.steps.back().branchProof,
              "open branch requires taken then fallthrough successors without a proof");
    }

    void checkCalleePredecessorLimit(const AnalyzedImage &analysis, llvm::StringRef name,
                                     unsigned edgeCount) {
        const auto rva = [&](llvm::StringRef suffix) {
            return exportedRva(analysis, (name + suffix).str());
        };
        const auto root = rva("_root");
        const auto helper = rva("_helper");
        const auto compare = rva("_compare");
        const auto site = rva("_call");
        const auto definition = rva("_definition");
        const BranchArms arms{rva("_selected"), rva("_alternate")};
        const auto entry = x86::validateEntry(analysis, root);
        const RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                           x86::RecoveryMode::PeEntry);
        const auto &callee = group.function(helper);
        const auto &caller = group.function(root);
        const auto &block = branchBlock(callee, rva("_decision"));
        check(checkBoundaryDefinition(caller, definition, group.registers()) == site,
              "predecessor fixture call no longer follows its MOV");
        checkDirectCall(caller, site, callee);
        checkDirectCall(callee, arms.fallthrough,
                        group.function(exportedRva(analysis, "selected_marker")));

        // The entire path to the CMP is straight-line, with one edge for each decoded
        // instruction before it, starting with the stack-allocation prologue.
        auto pc = helper;
        for (unsigned edge = 0; edge < edgeCount; ++edge) {
            const auto &step = block.steps.at(edge);
            check(step.rva == pc && step.rva < compare && step.flow == x86::Flow::Fallthrough &&
                      (edge == 0 ? step.opcode == "SUB64ri8" : step.bytes == "\x90"),
                  "callee predecessor path changed shape");
            pc = step.next;
        }

        check(pc == compare && block.steps.at(edgeCount).rva == compare,
              "decoded callee predecessor edge count changed");

        if (edgeCount == 256) {
            const auto &proof = checkIncomingSelection(block, compare, arms, 2);
            const auto &origins = proof.origins;
            check(origins.size() == 1 && origins.front().caller == root &&
                      origins.front().instruction == site &&
                      origins.front().definitions == std::vector<uint32_t>{definition},
                  "callee predecessor proof lost its call provenance");
            check(!callee.callAt(arms.taken), "omitted callee arm published an alternate call");
        } else {
            checkOpenBranch(block, arms);
            checkDirectCall(callee, arms.taken,
                            group.function(exportedRva(analysis, "alternate_marker")));
        }
    }

    void checkCallAncestryLimit(const AnalyzedImage &analysis, llvm::StringRef name,
                                unsigned wrapperSites) {
        const auto rva = [&](llvm::StringRef suffix) {
            return exportedRva(analysis, (name + suffix).str());
        };
        const auto root = rva("_root");
        const auto wrapper = rva("_wrapper");
        const auto rootSite = rva("_call");
        const auto helper = rva("_helper");
        const auto decision = rva("_decision");
        const BranchArms arms{rva("_selected"), rva("_alternate")};
        const auto entry = x86::validateEntry(analysis, root);
        const RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                           x86::RecoveryMode::PeEntry);
        const auto &caller = group.function(wrapper);
        const auto &callee = group.function(helper);
        const auto &block = branchBlock(callee, decision);
        checkDirectCall(group.function(root), rootSite, caller);
        checkDirectCall(callee, arms.fallthrough,
                        group.function(exportedRva(analysis, "selected_marker")));
        check(caller.calls.size() == wrapperSites, "ancestry wrapper call count changed");

        std::map<uint32_t, uint32_t> expectedDefinitions;
        auto pc = rva("_first_definition");
        for (unsigned i = 0; i < wrapperSites; ++i) {
            const auto site = checkBoundaryDefinition(caller, pc, group.registers());
            const auto *call = caller.instructionContaining(site);
            check(call && call->rva == site, "ancestry call no longer follows its MOV");
            checkDirectCall(caller, call->rva, callee);
            expectedDefinitions.emplace(call->rva, pc);
            pc = call->next;
        }

        if (wrapperSites == 255) {
            const auto &proof = checkIncomingSelection(block, rva("_compare"), arms, 2);
            for (const auto &origin : proof.origins) {
                const auto expected = expectedDefinitions.find(origin.instruction);
                check(origin.caller == wrapper && expected != expectedDefinitions.end() &&
                          origin.definitions == std::vector<uint32_t>{expected->second},
                      "unexpected origin in finalized ancestry proof");
                expectedDefinitions.erase(expected);
            }

            check(expectedDefinitions.empty(),
                  "finalized ancestry proof lost agreeing call origins");
            check(!callee.callAt(arms.taken), "omitted ancestry arm published an alternate call");
        } else {
            const auto &revoked = group.revokedBranches().at(decision);
            check(revoked.function == helper && revoked.compare == rva("_compare") &&
                      revoked.selected == arms.fallthrough && revoked.restored == arms.taken &&
                      revoked.reason == "incoming call evidence budget exhausted" &&
                      revoked.width == 32 && revoked.value == 2,
                  "ancestry overrun did not revoke the provisional proof");
            const auto &cause = revoked.cause;
            check(cause && ((cause->caller == root && cause->instruction == rootSite) ||
                            (cause->caller == wrapper &&
                             expectedDefinitions.contains(cause->instruction))),
                  "ancestry budget cause is outside the verified call graph");
            checkOpenBranch(block, arms);
            checkDirectCall(callee, arms.taken,
                            group.function(exportedRva(analysis, "alternate_marker")));
        }
    }

    void checkCallInputReplayLimit(const AnalyzedImage &analysis) {
        const auto rva = [&](llvm::StringRef name) { return exportedRva(analysis, name); };
        const auto root = rva("replay_root");
        const auto entry = x86::validateEntry(analysis, root);
        const RecoveredFunctionGroup group(entry, win64::services, nullptr,
                                           x86::RecoveryMode::PeEntry);
        const auto fresh = rva("fresh_helper");
        checkDirectCall(group.function(root), rva("replay_conflict"),
                        group.function(rva("replay_b0")));

        auto conflictingCaller = root;
        auto conflictingSite = rva("replay_conflict");
        for (unsigned i = 0; i < 9; ++i) {
            const auto name = "replay_b" + std::to_string(i);
            const auto function = rva(name);
            const auto decision = rva(name + "_decision");
            const BranchArms arms{rva(name + "_selected"), rva(name + "_alternate")};
            const auto &body = group.function(function);
            const auto &revoked = group.revokedBranches().at(decision);
            checkOpenBranch(branchBlock(body, decision), arms);
            check(revoked.function == function && revoked.selected == arms.fallthrough &&
                      revoked.restored == arms.taken && revoked.width == 32 && revoked.value == 2,
                  "replay revocation lost the provisional selection");

            if (i < 8) {
                check(revoked.reason == "conflicting incoming register value" && revoked.cause &&
                          revoked.cause->caller == conflictingCaller &&
                          revoked.cause->instruction == conflictingSite,
                      "replay did not uncover the expected next conflicting caller");
            } else {
                check(revoked.reason == "recovery replay budget exhausted" && !revoked.cause,
                      "the ninth decision was not opened by replay exhaustion");
            }

            conflictingCaller = function;
            conflictingSite = rva(name + "_call");
            const auto target = i < 8 ? rva("replay_b" + std::to_string(i + 1)) : fresh;
            checkDirectCall(body, conflictingSite, group.function(target));
        }

        const auto &helper = group.function(fresh);
        const auto freshDecision = rva("fresh_decision");
        const BranchArms arms{rva("fresh_selected"), rva("fresh_alternate")};
        check(!group.revokedBranches().contains(freshDecision),
              "fresh helper was previously pruned");
        checkOpenBranch(branchBlock(helper, freshDecision), arms);
        checkDirectCall(helper, arms.fallthrough, group.function(rva("selected_marker")));
        checkDirectCall(helper, arms.taken, group.function(rva("alternate_marker")));

        const auto b8 = rva("replay_b8");
        const auto controlEntry = x86::validateEntry(analysis, b8);
        const RecoveredFunctionGroup control(controlEntry, win64::services, nullptr,
                                             x86::RecoveryMode::PeEntry);
        const auto &controlHelper = control.function(fresh);
        const auto &input = checkIncomingSelection(branchBlock(controlHelper, freshDecision),
                                                   rva("fresh_compare"), arms, 1);
        check(input.origins.size() == 1 && input.origins.front().caller == b8 &&
                  input.origins.front().instruction == rva("replay_b8_call") &&
                  input.origins.front().definitions ==
                      std::vector<uint32_t>{rva("replay_b8_alternate")},
              "fresh helper control lost the incoming definition at B8's call");
    }

    void checkCallInputLimits(const char *path) {
        const AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        checkCalleePredecessorLimit(analysis, "pred_at", 256);
        checkCalleePredecessorLimit(analysis, "pred_over", 257);
        checkCallAncestryLimit(analysis, "ancestry_at", 255);
        checkCallAncestryLimit(analysis, "ancestry_over", 256);
        checkCallInputReplayLimit(analysis);
    }

    void checkRange(const AnalyzedImage &analysis, const RecoveredFunctionGroup &group,
                    uint32_t rva) {
        const auto &ranges = analysis.functions();
        const auto found = llvm::find_if(ranges, [&](const FunctionRange &function) {
            return function.eligible() && function.record.begin == rva;
        });
        check(found != ranges.end(), "recovered function has no validated range");
        const auto mapped = analysis.image().mapRva(rva, found->record.end - rva);
        const auto &code = group.function(rva).code;
        check(mapped && &code.section == &mapped->section &&
                  code.fileOffset == mapped->fileOffset && code.bytes == mapped->bytes,
              "recovered range differs from the validated PE mapping");
    }

    void checkRepeatedCalls(const AnalyzedImage &analysis, const RecoveredFunctionGroup &group) {
        const auto root = exportedRva(analysis, "call_preserves_carry");
        const auto target = exportedRva(analysis, "call_result");
        check(group.root() == root && &group.image() == &analysis.image() &&
                  group.functions().size() == 2 && group.functions().begin()->first == target,
              "wrong selected image, root or ordered function group");
        checkRange(analysis, group, root);
        checkRange(analysis, group, target);
        const auto &caller = group.function(root);
        const auto &callee = group.function(target);
        check(caller.incoming.empty() && caller.graph.size() == 1 && caller.calls.size() == 2 &&
                  callee.incoming.size() == 2 && callee.calls.empty(),
              "a repeated call changed group membership, block boundaries or site count");

        const auto &steps = caller.graph.at(root).steps;
        constexpr std::array<unsigned, 7> offsets{0, 5, 10, 13, 18, 23, 27};
        check(steps.size() == offsets.size(), "wrong number of straight-line instructions");

        for (size_t i = 0; i < offsets.size(); ++i) {
            const auto &step = steps[i];
            const auto bytes = group.image().mapRva(step.rva, step.next - step.rva);
            check(step.rva == root + offsets[i] && bytes && step.bytes == bytes->bytes,
                  "wrong instruction extent, order or snapshot bytes");
        }

        for (size_t i = 0; i < callee.incoming.size(); ++i) {
            const auto &step = steps[2 * i + 1];
            const auto *site = caller.callAt(step.rva);
            check(site && site == callee.incoming[i] && site->caller == root &&
                      site->instruction == step.rva && site->block == root &&
                      site->continuation == steps[2 * i + 2].rva && site->guest().rva == target &&
                      step.opcode == "CALL64pcrel32",
                  "wrong ordered site, decoded opcode or same-block continuation");
        }

        check(steps[2].bytes == "\x48\x39\xd1" && !caller.callAt(steps[2].rva),
              "the instruction after the first call is not the original CMP");
    }

    void checkEntryContracts(const RecoveredFunctionGroup &group) {
        const auto base = group.image().module().imageBase;
        const auto state = x86::analyzeGroup(group, base, EntryMode::RegisterState);
        const auto typed = x86::analyzeGroup(group, base, EntryMode::WindowsX64I64Pair);
        const auto &stateFlow = state.flows.at(group.root());
        const auto &typedFlow = typed.flows.at(group.root());
        check(stateFlow.entry.registers[0] == UINT64_MAX && typedFlow.entry.registers[0] == 0,
              "mode-specific entry proofs interfered with each other");
        const auto &sites = group.function(group.root()).calls;
        const auto &stateCalls = stateFlow.blocks.at(group.root()).calls;
        const auto &typedCalls = typedFlow.blocks.at(group.root()).calls;
        check(sites.size() == 2 && stateCalls.size() == 2 && typedCalls.size() == 2,
              "analysis lost a repeated direct call");
        size_t index = 0;

        for (const auto &[rva, site] : sites) {
            check(stateCalls[index].site == &site && typedCalls[index].site == &site,
                  "entry proofs lost their authoritative call site");
            ++index;
        }
    }

    void checkRipOffsets(x86::Step lea, const llvm::MCRegisterInfo &regs) {
        constexpr uint64_t base = 0x140000000;
        const x86::InstructionOperands operands(regs, base);
        lea.next = UINT32_MAX;
        lea.inst.getOperand(4).setImm(INT32_MAX);
        const auto above = int64_t(UINT32_MAX) + INT32_MAX;
        check(operands.ripRva(lea, 1) == above && operands.ripAddress(lea, 1) == base + above,
              "RIP-relative calculation narrowed a destination above the RVA space");

        lea.next = 7;
        lea.inst.getOperand(4).setImm(0x80000000);
        const auto below = int64_t(7) + INT32_MIN;
        check(operands.ripRva(lea, 1) == below &&
                  operands.ripAddress(lea, 1) == base - static_cast<uint64_t>(-below),
              "RIP-relative calculation lost the sign bit of disp32");
    }

    void checkRegisterCalls(const AnalyzedImage &analysis) {
        const auto root = exportedRva(analysis, "call_indirect");
        const auto shared = exportedRva(analysis, "indirect_preserve");
        const auto leaf = exportedRva(analysis, "indirect_leaf");
        const auto recursive = exportedRva(analysis, "indirect_recurse");
        const RecoveredFunctionGroup group(analysis, root);
        const auto &caller = group.function(root);
        const auto &incoming = group.function(shared).incoming;
        check(group.functions().size() == 4 && caller.calls.size() == 5 && incoming.size() == 3 &&
                  group.function(shared).origin == x86::RecoveryOrigin::UnwindBacked &&
                  group.function(leaf).origin == x86::RecoveryOrigin::InferredLeaf,
              "mixed call sites lost a shared body or its recovery origin");

        const x86::InstructionOperands operands(group.registers(), 0);
        const auto flow =
            x86::analyzeGroup(group, analysis.module().imageBase, EntryMode::WindowsX64I64Pair);
        uint32_t previous = 0;
        for (const auto *site : incoming) {
            const auto *step = caller.instructionContaining(site->instruction);
            const auto &calls = flow.flows.at(root).blocks.at(site->block).calls;
            check(
                step && step->rva == site->instruction && site == caller.callAt(step->rva) &&
                    site->guest().rva == shared && site->caller == root &&
                    site->continuation == step->next && site->continuation > previous &&
                    llvm::any_of(calls, [site](const auto &effect) { return effect.site == site; }),
                "mixed call proof or continuation does not refer to the recovered site");
            previous = site->continuation.value();

            if (site == incoming.back()) {
                check(site->guest().kind == x86::CallKind::Direct && step->isDirectCall() &&
                          site->guest().evidenceRva == step->rva,
                      "direct call lost its encoded target evidence");
                continue;
            }

            const auto *lea = caller.instructionContaining(site->guest().evidenceRva);
            check(site->guest().kind == x86::CallKind::RipRelativeRegister &&
                      step->isRegisterCall() && lea && lea->opcode == "LEA64r" &&
                      operands.ripRva(*lea, 1) == shared &&
                      lea->inst.getOperand(0).getReg() == step->inst.getOperand(0).getReg(),
                  "register call lost its source LEA or operand");
        }

        checkRipOffsets(*caller.instructionContaining(incoming.front()->guest().evidenceRva),
                        group.registers());
        const auto &self = group.function(recursive);
        check(self.calls.size() == 1 && self.incoming.size() == 2 &&
                  self.calls.begin()->second.guest().rva == recursive &&
                  self.incoming.back() == &self.calls.begin()->second,
              "recursive register call did not reuse its own function");
    }

    void checkTailTransfer(const AnalyzedImage &analysis) {
        const auto root = exportedRva(analysis, "tail_caller");
        const auto bridge = exportedRva(analysis, "tail_only");
        const auto reader = exportedRva(analysis, "tail_reader");
        const RecoveredFunctionGroup group(analysis, root);
        const auto &source = group.function(bridge);
        const auto &block = source.graph.at(bridge);
        const auto *edge = source.callAt(bridge);

        check(block.exit == x86::Flow::TailJump && block.successors.empty() &&
                  block.steps.size() == 1 && source.mayReturn,
              "tail-only body requires a returning target and no local successor");
        check(edge && edge->isTailJump() && edge->guest().kind == x86::CallKind::TailJump &&
                  edge->guest().evidenceRva == bridge && edge->guest().rva == reader &&
                  group.function(reader).incoming.front() == edge,
              "tail transfer lost its location or acquired a continuation");
        check(source.incoming.front()->continuation && group.function(root).mayReturn,
              "caller did not resume after transitive return");
    }

    void checkSelfRecursion(const AnalyzedImage &analysis) {
        const auto root = exportedRva(analysis, "call_depth");
        const RecoveredFunctionGroup recursive(analysis, root);
        const auto &function = recursive.function(root);
        const auto *self = function.callAt(root + 12);
        check(recursive.functions().size() == 1 && function.incoming.size() == 1 && self &&
                  self == function.incoming.front() && self->caller == self->guest().rva &&
                  self->caller == root && self->continuation == root + 17,
              "self-recursion did not return to the selected function");
        const auto &branch = function.graph.at(root);
        check(branch.exit == x86::Flow::Conditional && branch.successors.size() == 2 &&
                  branch.successors[0] == root + 25 && branch.successors[1] == root + 5,
              "conditional successors lost taken-then-fallthrough ordering");
    }

    void checkMutualRecursion(const AnalyzedImage &analysis) {
        const auto a = exportedRva(analysis, "recovery_mutual_a");
        const auto b = exportedRva(analysis, "recovery_mutual_b");
        const RecoveredFunctionGroup mutual(analysis, b);
        const auto &first = mutual.function(a);
        const auto &second = mutual.function(b);
        const auto *toSecond = first.callAt(a + 4);
        const auto *toFirst = second.callAt(b + 8);
        const auto *self = second.callAt(b + 13);
        check(mutual.root() == b && mutual.functions().size() == 2 && first.incoming.size() == 1 &&
                  second.incoming.size() == 2 && toSecond && toFirst && self &&
                  first.incoming.front() == toFirst && second.incoming[0] == toSecond &&
                  second.incoming[1] == self && self->caller == b && self->guest().rva == b &&
                  toSecond->caller == a && toSecond->guest().rva == b && toFirst->caller == b &&
                  toFirst->guest().rva == a,
              "mutual recursion lost a function or a cycle edge");

        const auto loop = exportedRva(analysis, "recovery_no_base");
        const RecoveredFunctionGroup cycle(analysis, loop);
        const auto &only = cycle.function(loop);
        const auto *recurse = only.callAt(loop + 4);
        check(cycle.functions().size() == 1 && only.calls.size() == 1 && recurse &&
                  recurse->guest().rva == loop &&
                  !only.instructionContaining(recurse->continuation.value()),
              "recursion without a base case reached a dead call");
    }

    void checkParallelEdges(const AnalyzedImage &analysis) {
        const auto root = exportedRva(analysis, "parallel_memory_edges");
        const RecoveredFunctionGroup group(analysis, root);
        const auto &graph = group.function(root).graph;
        const auto &branch = graph.at(root);
        check(graph.size() == 2 && branch.exit == x86::Flow::Conditional &&
                  branch.successors.size() == 2 && branch.successors[0] == root + 10 &&
                  branch.successors[1] == root + 10,
              "recovery discarded one of two parallel CFG edges");
    }

    void checkFailure(const AnalyzedImage &analysis, uint32_t root, uint32_t caller,
                      uint32_t target, FailureCode expected) {
        const auto instruction = caller + 4;
        const auto mapped = analysis.image().mapRva(instruction, 5);

        try {
            const RecoveredFunctionGroup group(analysis, root);
            throw std::runtime_error("recovery accepted an invalid or unresolved call");
        } catch (const InspectionError &error) {
            const auto &location = error.context;
            check(mapped && error.kind == expected && location.input == analysis.module().path &&
                      location.entryRva == root && location.blockRva == caller &&
                      location.instructionRva == instruction && location.branchTarget == target &&
                      location.bytes == llvm::toHex(mapped->bytes, true) &&
                      location.opcode == "CALL64pcrel32" &&
                      location.fileOffset == mapped->fileOffset,
                  "bad call changed diagnostic classification or location");
            check(location.functionRva == (root == caller ? std::nullopt : std::optional(caller)),
                  "bad call lost its owning guest function");
        }
    }

    void checkLeafInstructions(const AnalyzedImage &analysis,
                               const x86::RecoveredFunction &function) {
        for (const auto &[leader, block] : function.graph) {
            for (const auto &step : block.steps) {
                const auto mapped = analysis.image().mapRva(step.rva, step.next - step.rva);
                check(mapped && step.bytes.data() == mapped->bytes.data() && !step.opcode.empty() &&
                          function.instructionContaining(step.rva) == &step,
                      "lost inferred instruction or borrow");

                const bool overlaps =
                    llvm::any_of(analysis.functions(), [&](const FunctionRange &record) {
                        return step.rva < record.record.end && record.record.begin < step.next;
                    });
                check(!overlaps, "leaf overlaps an observed PE range");
            }
        }
    }

    void checkLeaves(const AnalyzedImage &analysis, const RecoveredFunctionGroup &group) {
        const auto root = group.root();
        const auto &caller = group.function(root);
        check(group.functions().size() == 5 && caller.calls.size() == 5 &&
                  caller.origin == x86::RecoveryOrigin::UnwindBacked,
              "incorrect leaf group");
        const auto &first = caller.calls.begin()->second;
        const auto &second = std::next(caller.calls.begin())->second;
        const auto &shared = group.function(first.guest().rva);
        check(first.guest().rva == second.guest().rva && shared.incoming.size() == 2 &&
                  shared.incoming.front() == &first && shared.incoming.back() == &second &&
                  first.continuation == first.instruction + 5 &&
                  second.continuation == second.instruction + 5,
              "shared leaf lost call identity or continuation");

        for (const auto &[rva, f] : group.functions()) {
            if (rva == root) {
                continue;
            }

            check(f.entry == rva && f.origin == x86::RecoveryOrigin::InferredLeaf &&
                      f.calls.empty() && f.code.section.permissions[2] == 'x',
                  "wrong inferred evidence");

            checkLeafInstructions(analysis, f);
        }
    }

    void checkLeafRegisters(const AnalyzedImage &analysis) {
        for (auto caller : {"recovery_mov_source", "recovery_cmp_input", "recovery_store_source",
                            "recovery_extend_source", "recovery_cmov_source"}) {
            const auto root = exportedRva(analysis, caller);
            try {
                const RecoveredFunctionGroup group(analysis, root);
                throw std::runtime_error("recovery admitted an unmodeled source register");
            } catch (const InspectionError &error) {
                const auto &where = error.context;
                check(error.kind == FailureCode::UnsupportedRegister && where.functionRva &&
                          where.instructionRva == where.functionRva && where.sourceCall &&
                          where.sourceCall->caller == root &&
                          where.sourceCall->instruction == root + 4,
                      "unmodeled leaf operand lost its classification or source call");
            }
        }

        const auto root = exportedRva(analysis, "recovery_saved_input");
        const RecoveredFunctionGroup group(analysis, root);
        const auto target = group.function(root).calls.begin()->second.guest().rva;
        check(group.function(target).origin == x86::RecoveryOrigin::InferredLeaf,
              "reading a supported nonvolatile source disqualified a leaf");
    }

    struct ExpectedTable {
        unsigned count, duplicate;
        llvm::StringRef loadOpcode;
    };

    void checkDispatch(const AnalyzedImage &analysis, const x86::RecoveredFunction &function,
                       const x86::GuestBlock &block, const x86::GuestBlock &again,
                       ExpectedTable expected) {
        const auto [count, duplicate, loadOpcode] = expected;
        const auto start = block.steps.front().rva;
        const auto &jump = block.steps.back();
        const auto mapped = analysis.image().mapRva(jump.rva, jump.next - jump.rva);
        if (!block.table) {
            throw std::runtime_error("missing relative table proof");
        }

        const auto &table = *block.table;
        check(mapped && table.count == count && block.successors.size() == count &&
                  block.successors == again.successors && again.steps.back().rva == jump.rva &&
                  jump.opcode == "JMP64r" && function.instructionContaining(jump.rva) == &jump &&
                  jump.bytes.data() == mapped->bytes.data(),
              "dispatch identity, source bytes or repeated recovery differ");

        const auto after = function.graph.upper_bound(table.compareRva);
        check(after != function.graph.begin(), "table comparison precedes the function");
        const auto &guard = std::prev(after)->second;
        const auto *load = function.instructionContaining(table.loadRva);
        check(load && load->rva == table.loadRva && load->opcode == loadOpcode &&
                  table.loadRva >= start && table.loadRva < jump.rva,
              "table read does not name the displacement load");
        check(guard.exit == x86::Flow::Conditional && guard.steps.size() >= 2 &&
                  guard.steps.back().rva == table.guardRva &&
                  guard.steps[guard.steps.size() - 2].rva == table.compareRva &&
                  guard.successors.size() == 2 && guard.successors[1] == start &&
                  duplicate < count && block.successors[0] == block.successors[duplicate],
              "range guard or duplicate table edge lost");

        for (unsigned i = 0; i < table.count; ++i) {
            const auto word = analysis.image().mapRva(table.tableRva + 4 * i, 4);
            if (!word) {
                throw std::runtime_error("unmapped relative table entry");
            }

            const auto offset =
                llvm::SignExtend64<32>(llvm::support::endian::read32le(word->bytes.data()));
            const auto target = block.successors[i];
            check(int64_t(table.tableRva) + offset == target && function.graph.contains(target) &&
                      function.graph.at(target).steps.front().rva == target,
                  "table successor is not the linked entry's instruction boundary");
        }
    }

    void checkJumpTable(const AnalyzedImage &analysis, llvm::StringRef name,
                        llvm::ArrayRef<ExpectedTable> tables, size_t calls = 0) {
        const auto entry = exportedRva(analysis, name);
        const RecoveredFunctionGroup first(analysis, entry);
        const RecoveredFunctionGroup repeated(analysis, entry);
        const auto &function = first.function(entry);
        checkRange(analysis, first, entry);
        check(first.functions().size() == 1 + calls && function.calls.size() == calls &&
                  function.incoming.empty(),
              "table entries became call edges");

        size_t index = 0;
        for (const auto &[start, block] : function.graph) {
            if (block.exit == x86::Flow::Indirect) {
                check(index < tables.size(), "unexpected indirect terminator");
                checkDispatch(analysis, function, block, repeated.function(entry).graph.at(start),
                              tables[index]);
                ++index;
            }
        }

        check(index == tables.size(), "missing indirect terminator");
    }

    void checkAnalysisFailure(const AnalyzedImage &analysis) {
        const auto root = exportedRva(analysis, "call_bad_teardown");
        const auto callee = exportedRva(analysis, "bad_teardown");
        const auto entry = x86::validateEntry(analysis, root);
        const RecoveredFunctionGroup group(entry);

        // Placing .text on the guest stack rejects the first PUSH in the lower-RVA callee.
        const auto requestedBase = x86::GuestMemory::base - entry.code.section.rva;
        const auto base = x86::validateGuestBase(entry, requestedBase);
        const auto instruction = analysis.image().mapRva(callee, 1);

        try {
            x86::analyzeGroup(group, base, EntryMode::WindowsX64I64Pair);
            throw std::runtime_error("analysis accepted overlapping guest image and stack");
        } catch (const InspectionError &error) {
            const auto &location = error.context;
            check(error.kind == FailureCode::ImageMemory &&
                      llvm::StringRef(error.what()).contains("PE image overlaps the guest stack"),
                  "standalone analysis changed the image overlap diagnostic");
            check(location.input == analysis.module().path && location.entryRva == root &&
                      location.endRva == root + entry.code.bytes.size(),
                  "standalone analysis lost the requested entry range");
            check(instruction && location.functionRva == callee && location.blockRva == callee &&
                      location.instructionRva == callee &&
                      location.fileOffset == instruction->fileOffset &&
                      location.opcode == "PUSH64r" && location.bytes == "51",
                  "standalone analysis lost the failing nested instruction");
        }
    }

    void checkImportSnapshot(const fs::path &path) {
        const AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        auto lookup = [&] { return &analysis.image().importBindings(); };
        auto pending = std::async(std::launch::async, lookup);
        const auto *index = lookup();
        check(pending.get() == index, "concurrent lookups did not share the image index");

        const auto root = exportedRva(analysis, "last_error");
        const auto helper = exportedRva(analysis, "last_error_set");
        const RecoveredFunctionGroup first(analysis, root);
        const RecoveredFunctionGroup second(analysis, helper);
        const auto &calls = first.function(helper).calls;
        check(calls.size() == 1, "missing setter in nested helper");
        const auto &[site, call] = *calls.begin();
        const auto *target = call.external();
        const auto *repeat = second.function(helper).callAt(site);
        check(target && repeat && repeat->external(), "expected the same external call site");
        const auto slot = index->at(target->slot);
        check(slot && &target->descriptor == &slot->descriptor &&
                  &repeat->external()->descriptor == &target->descriptor,
              "the recovered groups do not share the image-owned descriptor");

        const x86::CallResolutions resolved{{site, *target}};
        const x86::ImportContext unique{resolved, win64::services, false};
        const std::array duplicates{target->binding, target->binding};
        const x86::ImportContext ambiguous{resolved, duplicates, false};
        check(unique.binding(site) == &target->binding && !unique.binding(site + 1) &&
                  !ambiguous.binding(site),
              "service effects require a resolved site and an unambiguous catalogue identity");
    }

    void checkTerminalGuestCall(const fs::path &path) {
        const AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        const RecoveredFunctionGroup group(analysis, programEntry(analysis));
        const auto &root = group.function(group.root());
        check(root.calls.size() == 1, "expected one call from the entry to its exit helper");
        const auto &site = root.calls.begin()->second;
        const auto *step = root.instructionContaining(site.instruction);
        check(!site.external() && step && step->next == site.continuation &&
                  !root.instructionContaining(site.continuation.value()),
              "terminal guest call must retain its return address and exclude dead instructions");
        const auto &helper = group.function(site.guest().rva);
        check(helper.incoming.size() == 1 && helper.incoming.front() == &site,
              "terminal callee lost its incoming call site");
    }

    void checkInitializerTables(const fs::path &path) {
        const AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        const RecoveredFunctionGroup group(analysis, programEntry(analysis));
        const auto &caller = group.function(group.root());
        std::vector<std::pair<uint32_t, size_t>> observed;
        std::map<uint32_t, const x86::ResolvedCallSite *> initializers;
        for (const auto &[rva, site] : caller.calls) {
            const auto *service = site.external();
            if (!service || !service->initializers) {
                continue;
            }

            check(service->binding.callback == win64::Callback::Initializer,
                  "callback proof attached to an unrelated service");
            const auto &table = *service->initializers;
            const auto size = table.last - table.first;
            observed.emplace_back(size / sizeof(uint64_t), table.targets.size());
            std::set<uint32_t> slotTargets;
            for (auto slot = table.first; slot < table.last; slot += sizeof(uint64_t)) {
                const auto bytes = analysis.image().mapRva(slot, sizeof(uint64_t));
                check(bytes && bytes->section.writableData(), "expected a writable table slot");
                const auto va = llvm::support::endian::read64le(bytes->bytes.data());
                if (va) {
                    slotTargets.insert(static_cast<uint32_t>(va - analysis.module().imageBase));
                }
            }
            check(std::ranges::equal(table.targets, slotTargets),
                  "initializer target set differs from the source PE slots");
            for (const auto target : slotTargets) {
                initializers.try_emplace(target, &site);
            }
        }
        const std::vector<std::pair<uint32_t, size_t>> expected{{0, 0}, {1, 0}, {1, 1}, {5, 3}};
        check(observed == expected && initializers.size() == 3, "wrong recovered table ranges");

        bool nestedLeaf = false;
        for (const auto &[rva, function] : group.functions()) {
            const auto origin = initializers.find(rva);
            check(function.callbackSource ==
                      (origin == initializers.end() ? nullptr : origin->second),
                  "initializer origin differs from its first admitting table");
            if (function.callbackSource && function.origin == x86::RecoveryOrigin::InferredLeaf &&
                !function.incoming.empty()) {
                nestedLeaf |= initializers.contains(function.incoming.front()->caller);
            }
        }
        check(nestedLeaf, "missing metadata-free initializer shared with an ordinary guest call");
    }

    void checkBoundedReturnEffects(const x86::ResolvedCallSite &site) {
        // Two normal returns write AX and AL respectively. Only the first defines CF
        // from scratch. Both define ZF. The third alternative has no continuation.
        const auto targets = site.guestTargets();
        x86::FunctionFlows flows;
        auto &first = flows[targets[0]];
        first.mayReturn = true;
        first.returns.writes[0] = 0xffff;
        first.returns.flags.generated.set(x86::CF).set(x86::ZF);
        auto &second = flows[targets[1]];
        second.mayReturn = true;
        second.returns.writes[0] = 0xff;
        second.returns.flags.generated.set(x86::ZF);
        auto &terminal = flows[targets[2]];
        terminal.returns.carried.fill(0);
        terminal.returns.flags = {};

        const auto effect = x86::callEffect(site, flows);
        const auto fresh = effect.apply({});
        x86::FlagSet zf;
        zf.set(x86::ZF);
        check(fresh.registers[0] == 0xff && fresh.flags == zf,
              "bounded return defined bits missing on a returning path");

        x86::Definitions incoming;
        incoming.registers[0] = 0xff00;
        incoming.flags.set(x86::CF);
        const auto carried = effect.apply(incoming);
        check(carried.registers[0] == 0xffff && carried.flags == (incoming.flags | zf),
              "bounded return lost incoming bits carried by a returning path");
    }

    void checkBoundedCalls(const fs::path &path) {
        const AnalyzedImage image(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        const RecoveredFunctionGroup group(image, image.module().entryPoint);
        const auto &runner = group.function(exportedRva(image, "run_count"));
        const auto site = runner.callAt(exportedRva(image, "count_site"));
        check(site && site->table() && !site->external(), "missing bounded memory call");
        const auto &table = *site->table();
        check(table.reverse() && !table.reverse()->sentinel &&
                  table.reverse()->header == exportedRva(image, "count_table") &&
                  table.first == table.reverse()->header + 8 && table.last == table.first + 32 &&
                  site->continuation == exportedRva(image, "after_count"),
              "incorrect counted range or continuation");
        const std::vector<uint32_t> expected{exportedRva(image, "one"), exportedRva(image, "two"),
                                             exportedRva(image, "writer")};
        check(table.targets == expected, "incorrect site-specific target set");
        checkBoundedReturnEffects(*site);
        for (const auto target : expected) {
            const auto &callee = group.function(target);
            check(!callee.callbackSource && callee.mayReturn &&
                      llvm::count(callee.incoming, site) == 1,
                  "ordinary bounded guest edge was missing or duplicated");
        }
        check(group.function(expected.front()).origin == x86::RecoveryOrigin::InferredLeaf,
              "bounded call did not use the inferred-leaf proof");

        const auto slot = exportedRva(image, "one_table") + 8;
        const auto other = exportedRva(image, "unrelated_cell");
        const auto init = image.image().imageInitialization({slot});
        check(init.exclusionsIn({slot, slot + 8}).empty() &&
                  !init.exclusionsIn({other, other + 8}).empty(),
              "bounded executable pointer field exposed an unrelated fixup");

        const auto &empty = group.function(exportedRva(image, "run_empty"));
        const auto &emptyCall = empty.calls.begin()->second;
        check(empty.mayReturn && emptyCall.table() && emptyCall.table()->reverse() &&
                  emptyCall.table()->reverse()->sentinel && emptyCall.guestTargets().empty() &&
                  empty.instructionContaining(emptyCall.instruction)->flow ==
                      x86::Flow::TerminalCall,
              "empty list needs a zero-trip exit and a terminal executed CALL");
    }

    void checkUnalignedForwardBase(const AnalyzedImage &image, const x86::ResolvedCallSite &call,
                                   const x86::BoundedTableCall &range) {
        // Select each runner separately so the first rejection cannot mask the empty range.
        const RecoveredFunctionGroup runner(image, call.caller);
        for (const auto output : {LiftOutput::Function, LiftOutput::ProcessArtifact}) {
            try {
                x86::analyzeGroup(runner, 0x10000001, EntryMode::WindowsX64I64Pair, true, output);
                throw std::runtime_error("accepted unaligned forward pointer range");
            } catch (const InspectionError &error) {
                const auto &ctx = error.context;
                check(error.kind == FailureCode::ImageMemory &&
                          ctx.instructionRva == call.instruction &&
                          ctx.tableFirstRva == range.first && ctx.tableLastRva == range.last &&
                          ctx.pointerLoadRva == range.forward()->pointerLoad,
                      "unaligned selected base lost its forward call evidence");
            }
        }
    }

    void checkForwardCalls(const fs::path &path) {
        const AnalyzedImage image(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        const RecoveredFunctionGroup group(image, image.module().entryPoint);
        const auto &outer = group.function(exportedRva(image, "outer"));
        const auto *site = outer.callAt(exportedRva(image, "many_site"));
        check(site && site->table() && site->table()->forward(), "missing forward call proof");
        const auto &table = *site->table();
        const auto &proof = *table.forward();
        check(table.first == exportedRva(image, "slots") &&
                  table.last == exportedRva(image, "slots_end") &&
                  proof.firstDefinition == exportedRva(image, "many_bounds") &&
                  proof.pointerLoad == exportedRva(image, "many_load") &&
                  outer.instructionContaining(proof.nullBranch)->relativeTarget() ==
                      site->continuation &&
                  outer.instructionContaining(proof.backedge)->relativeTarget() ==
                      proof.pointerLoad,
              "lost forward bounds, null skip or latch");
        const auto tail = exportedRva(image, "tail_callback");
        check(table.targets == std::vector<uint32_t>{exportedRva(image, "writer"), tail} &&
                  group.function(tail).mayReturn && group.function(tail).incoming.size() == 1 &&
                  group.function(tail).incoming.front() == site,
              "incorrect deduplication or tail return");

        for (const auto &[entry, function] : group.functions()) {
            for (const auto &[instruction, call] : function.calls) {
                if (const auto *range = call.table(); range && range->forward()) {
                    checkUnalignedForwardBase(image, call, *range);
                }
            }
        }
    }

    void checkUnalignedCursorBase(const AnalyzedImage &image, const x86::ResolvedCallSite &call) {
        // Select each walker separately so the first rejection cannot mask another list.
        const auto &table = *call.table();
        const auto &proof = *table.cursor();
        const RecoveredFunctionGroup walker(image, call.caller);

        for (const auto output : {LiftOutput::Function, LiftOutput::ProcessArtifact}) {
            try {
                x86::analyzeGroup(walker, 0x10000001, EntryMode::WindowsX64I64Pair, true, output);
                throw std::runtime_error("accepted an unaligned cursor table");
            } catch (const InspectionError &error) {
                const auto &ctx = error.context;
                check(error.kind == FailureCode::ImageMemory &&
                          ctx.instructionRva == call.instruction &&
                          ctx.cursorCellRva == proof.cell && ctx.tableFirstRva == table.first &&
                          ctx.terminatorRva == table.last &&
                          ctx.tableLastRva == table.extent().end &&
                          ctx.pointerLoadRva == proof.pointerLoad,
                      "unaligned selected base lost its cursor evidence");
            }
        }
    }

    void checkCursorCalls(const fs::path &path) {
        const AnalyzedImage image(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::Inspection),
            DebugInfo::Omit);
        const RecoveredFunctionGroup group(image, exportedRva(image, "check"));
        const auto symbol = [&](llvm::StringRef name) { return exportedRva(image, name); };
        const auto site = [&](llvm::StringRef name) -> const x86::ResolvedCallSite & {
            const auto &owner = group.function(symbol((llvm::Twine(name) + "_walk").str()));
            const auto *call = owner.callAt(symbol((llvm::Twine(name) + "_site").str()));
            check(call && call->table() && call->table()->cursor(), "missing cursor proof");
            return *call;
        };

        for (const llvm::StringRef name : {"empty", "single", "many", "text", "text_empty"}) {
            const auto &call = site(name);
            const auto &owner = group.function(call.caller);
            const auto &table = *call.table();
            const auto &proof = *table.cursor();
            const auto *exit = owner.instructionContaining(proof.nullBranch);
            check(proof.cell == symbol((llvm::Twine(name) + "_cell").str()) &&
                      table.extent().end == uint64_t(table.last) + 8 && exit &&
                      exit->relativeTarget() == proof.exit,
                  "cursor cell, read span or NULL exit");

            if (name.ends_with("empty")) {
                check(!proof.latch && table.targets.empty() && table.first == table.last,
                      "empty cursor reached its continuation");
            } else {
                const auto *backedge =
                    proof.latch ? owner.instructionContaining(proof.latch->backedge) : nullptr;
                check(backedge && backedge->relativeTarget() == call.instruction &&
                          proof.latch->pointerLoad < proof.latch->store,
                      "missing returning cursor latch or load/store order");
            }

            checkUnalignedCursorBase(image, call);
        }

        check(site("empty").table()->first == symbol("empty_slot"), "empty cursor origin");

        const auto &single = *site("single").table();
        check(single.targets == std::vector<uint32_t>{symbol("single_callback")} &&
                  single.first == symbol("single_slots") && single.last == single.first + 8,
              "incorrect inferred leaf or singleton extent");

        // Duplicate slots share one admitted target but still count toward the extent.
        const auto &many = *site("many").table();
        const auto &walk = *many.cursor();
        const std::vector<uint32_t> targets{symbol("changer"), symbol("writer"), symbol("append"),
                                            symbol("unexpected")};
        check(walk.cursorLoad == symbol("many_source") && walk.pointerLoad == symbol("many_load") &&
                  walk.latch->pointerLoad == symbol("many_next") && many.first == symbol("slots") &&
                  many.last == many.first + 56 && many.targets == targets,
              "incorrect cursor origins, duplicate accounting or targets");

        // Both executable-section lists end at the shared terminator, the section's last qword.
        const auto end = symbol("text_end");
        const auto &text = *site("text").table();
        const auto &textEmpty = *site("text_empty").table();
        const auto *section = group.image().sectionAtRva(end);
        check(text.first == symbol("text_slots") && text.last == end &&
                  text.targets == std::vector<uint32_t>{symbol("text_callback")} &&
                  textEmpty.first == end && textEmpty.last == end && section &&
                  section->permissions[2] == 'x' &&
                  uint64_t(section->rva) + section->virtualSize == uint64_t(end) + 8,
              "executable-section cursor lists");
    }

    void checkForwardTarget(const ParsedImage &image, const ImageInitialization &init,
                            llvm::ArrayRef<char *> args) {
        uint32_t first = 0, last = 0, target = 0;
        check(args.size() == 3 && !llvm::StringRef(args[0]).getAsInteger(0, first) &&
                  !llvm::StringRef(args[1]).getAsInteger(0, last) &&
                  !llvm::StringRef(args[2]).getAsInteger(0, target),
              "expected forward table bounds and target RVA");
        const auto *section = image.sectionAtRva(first);
        const RvaRange extent{first, last};
        check(win64::initializerRangeBytes(first, last) && section && !section->shared &&
                  (section->immutable() || section->writableData()) &&
                  last <= uint64_t(section->rva) + section->virtualSize &&
                  last <= image.module().sizeOfImage && target < image.module().sizeOfImage &&
                  !image.overlapsDirectory(extent) &&
                  rangesIn(image.loaderWrittenRanges(), extent).empty(),
              "invalid forward table for a reported target");
        init.validateRelocations(extent);
        bool found = false;
        for (uint32_t slot = first; slot < last; slot += 8) {
            const auto pointer = image.initialQword(slot);
            const auto fields = init.relocationsIn({slot, uint64_t(slot) + 8});
            if (!pointer && fields.empty()) {
                continue;
            }
            check(fields.size() == 1 && fields.front()->rva == slot &&
                      fields.front()->type == llvm::COFF::IMAGE_REL_BASED_DIR64 &&
                      pointer >= image.module().imageBase &&
                      pointer - image.module().imageBase < image.module().sizeOfImage,
                  "invalid relocated slot in the reported forward table");
            found |= pointer - image.module().imageBase == target;
        }
        check(found, "target lacks a relocated slot in the reported forward table");
    }

    // Query only the PE binding index. The Python harness independently decodes the JMP.
    llvm::json::Object importSlotEvidence(const fs::path &path, llvm::StringRef slotText) {
        uint32_t rva = 0;
        check(!slotText.getAsInteger(0, rva), "invalid import slot RVA");
        const ParsedImage image(InputFile(path), ParsePolicy::FunctionAnalysis);
        try {
            if (const auto slot = image.importBindings().at(rva)) {
                const auto &symbol = slot->symbol;
                llvm::json::Object evidence{{"lookup", "found"},
                                            {"import_dll", slot->descriptor.name}};
                if (symbol.ordinal) {
                    evidence["import_symbol"] = "#" + std::to_string(*symbol.ordinal);
                } else if (!symbol.name.empty()) {
                    evidence["import_symbol"] = symbol.name;
                }

                return evidence;
            }
        } catch (const InspectionError &error) {
            llvm::json::Object evidence{{"lookup", "error"},
                                        {"code", failureKind(error.kind).code}};
            if (const auto &owner = error.context.importOwnership) {
                evidence["import_descriptor_rva"] = hex(owner->descriptorRva);
                evidence["import_ownership_reason"] = owner->reason;
            }
            return evidence;
        }
        return llvm::json::Object{{"lookup", "absent"}};
    }

    llvm::json::Array
    publishedImports(const RecoveredFunctionGroup &group,
                     const std::map<std::pair<uint32_t, uint32_t>, uint32_t> &discovered) {
        llvm::json::Array sites;
        for (const auto &[location, slot] : discovered) {
            const auto &[caller, instruction] = location;
            const auto function = group.functions().find(caller);
            if (function == group.functions().end()) {
                continue;
            }

            const auto *call = function->second.callAt(instruction);
            const auto *target = call ? call->external() : nullptr;
            if (target && target->slot == slot) {
                sites.emplace_back(hex(instruction));
            }
        }

        return sites;
    }

    llvm::json::Object discoveryBindings(const fs::path &path) {
        const AnalyzedImage analysis(
            std::make_unique<ParsedImage>(InputFile(path), ParsePolicy::FunctionAnalysis),
            DebugInfo::Omit);
        const auto entry = x86::validateEntry(analysis, analysis.module().entryPoint);
        llvm::json::Array sites;
        std::map<std::pair<uint32_t, uint32_t>, uint32_t> discovered;
        const auto observe = [&](uint32_t caller, const x86::Step &step,
                                 const x86::ExternalCallTarget &target) {
            discovered.emplace(std::pair{caller, step.rva}, target.slot);
            sites.emplace_back(llvm::json::Object{{"caller", hex(caller)},
                                                  {"instruction", hex(step.rva)},
                                                  {"end", hex(step.next)},
                                                  {"slot", hex(target.slot)},
                                                  {"dll", target.descriptor.name},
                                                  {"symbol", std::string(target.binding.name)},
                                                  {"has_thunk", target.thunkRva.has_value()}});
        };

        llvm::json::Array published;
        llvm::json::Object report;
        try {
            const auto onFailure = [&](const RecoveredFunctionGroup &group,
                                       const InspectionError &) {
                published = publishedImports(group, discovered);
            };
            const RecoveredFunctionGroup group(entry, win64::services, onFailure,
                                               x86::RecoveryMode::PeEntry, observe);
            published = publishedImports(group, discovered);
        } catch (const InspectionError &error) {
            report["failure"] = failureKind(error.kind).code;
            if (error.context.instructionRva) {
                report["instruction"] = hex(*error.context.instructionRva);
            }
        }

        report["bindings"] = std::move(sites);
        report["published"] = std::move(published);
        return report;
    }

    // Check PE stability for the differential runner's independently disassembled caller.
    // The first interval is code. Each following interval is a relative table.
    void checkDispatchSpans(const fs::path &path, llvm::ArrayRef<char *> bounds) {
        const auto slots =
            llvm::find_if(bounds, [](llvm::StringRef arg) { return arg == "--iat-slots"; });
        const auto beforeSlots = bounds.take_front(static_cast<size_t>(slots - bounds.begin()));
        const auto forward = llvm::find_if(
            beforeSlots, [](llvm::StringRef arg) { return arg == "--forward-target"; });
        const auto intervals =
            beforeSlots.take_front(static_cast<size_t>(forward - beforeSlots.begin()));
        check(intervals.size() >= 2 && intervals.size() % 2 == 0,
              "expected a code RVA span and optional table spans");
        ParsedImage image(InputFile(path), ParsePolicy::FunctionAnalysis);
        check(!image.advertisesDynamicRelocations(), "unknown dynamic relocation writes");
        const auto init = image.imageInitialization();

        for (size_t i = 0; i < intervals.size(); i += 2) {
            uint32_t begin = 0, end = 0;
            check(!llvm::StringRef(bounds[i]).getAsInteger(0, begin) &&
                      !llvm::StringRef(bounds[i + 1]).getAsInteger(0, end) && begin < end,
                  "invalid dispatch span");
            const auto mapped = image.mapRva(begin, end - begin);
            check(mapped && mapped->section.immutable() &&
                      (mapped->section.permissions[2] == 'x') == (i == 0),
                  "dispatch requires stable file-backed bytes");
            init.validateRelocations({begin, end});
            check(init.exclusionsIn({begin, end}).empty() &&
                      init.relocationsIn({begin, end}).empty(),
                  "dispatch overlaps loader-written bytes or relocations");
        }

        if (forward != beforeSlots.end()) {
            checkForwardTarget(image, init, beforeSlots.drop_front(intervals.size() + 1));
        }

        if (slots != bounds.end()) {
            const RelocationIndex relocations(image.module().relocations);
            for (const auto *arg : bounds.drop_front(beforeSlots.size() + 1)) {
                llvm::StringRef text(arg);
                const bool tail = text.consume_front("tail:");
                const char *unproven = tail ? "unproven supported-service IAT tail"
                                            : "unproven supported-service IAT call";
                uint32_t rva = 0;
                check(!text.getAsInteger(0, rva), "invalid IAT slot RVA");
                const auto slot = image.importBindings().at(rva);
                check(slot && !slot->descriptor.delayed &&
                          (!slot->descriptor.bound || slot->descriptor.lookupRva) &&
                          !slot->unstableIdentityRva(relocations, init.excluded),
                      unproven);
                if (tail) {
                    const auto *service =
                        x86::findService(win64::services, slot->descriptor, slot->symbol);
                    check(service && service->callback == win64::Callback::None &&
                              service->error().empty(),
                          unproven);
                } else {
                    check(slot->descriptor.normalizedName == "kernel32.dll" &&
                              (slot->symbol.name == "GetLastError" ||
                               slot->symbol.name == "SetLastError" ||
                               slot->symbol.name == "lstrlenA"),
                          unproven);
                }
            }
        }
    }
} // namespace

int main(int argc, char **argv) try {
    if (argc == 3 && llvm::StringRef(argv[1]) == "--discovery-bindings") {
        llvm::outs() << llvm::json::Value(discoveryBindings(argv[2])) << '\n';
        return 0;
    }

    if (argc == 4 && llvm::StringRef(argv[1]) == "--import-slot") {
        llvm::outs() << llvm::json::Value(importSlotEvidence(argv[2], argv[3])) << '\n';
        return 0;
    }

    if (argc >= 3 && llvm::StringRef(argv[1]) == "--check-dispatch-spans") {
        checkDispatchSpans(argv[2], llvm::ArrayRef(argv + 3, static_cast<size_t>(argc - 3)));
        return 0;
    }

    check(argc == 12, "expected stack, leaves, jump, indirect, last-error, noreturn, CRT, "
                      "bounded-call, forward-call, call-input limits and cursor-call fixtures");
    checkGuestRanges();
    checkImportPreservation();
    checkImportSnapshot(argv[5]);
    checkTerminalGuestCall(argv[6]);
    checkInitializerTables(argv[7]);
    checkBoundedCalls(argv[8]);
    checkForwardCalls(argv[9]);
    checkCallInputLimits(argv[10]);
    checkCursorCalls(argv[11]);
    const AnalyzedImage analysis(
        std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::Inspection),
        DebugInfo::Omit);
    const auto root = exportedRva(analysis, "call_preserves_carry");
    const RecoveredFunctionGroup first(analysis, root);

    {
        const RecoveredFunctionGroup second(analysis, root);
        checkRepeatedCalls(analysis, second);
    }

    // Destruction of an independent decoder must leave the first group's borrows intact.
    checkRepeatedCalls(analysis, first);
    const AnalyzedImage jumps(
        std::make_unique<ParsedImage>(InputFile(argv[3]), ParsePolicy::Inspection),
        DebugInfo::Omit);
    checkSavedProofLimits(first, analysis.image(),
                          x86::validateEntry(jumps, exportedRva(jumps, "byte_edges")));
    checkEntryContracts(first);
    checkTailTransfer(analysis);
    checkSelfRecursion(analysis);
    checkMutualRecursion(analysis);
    checkParallelEdges(analysis);
    checkLeafRegisters(analysis);
    checkAnalysisFailure(analysis);
    const auto nested = exportedRva(analysis, "recovery_invalid_callee");
    checkFailure(analysis, exportedRva(analysis, "recovery_invalid_entry"), nested, nested + 1,
                 FailureCode::InvalidCallTarget);
    const auto unrecorded = exportedRva(analysis, "recovery_unrecorded");
    const RecoveredFunctionGroup retOnly(analysis, unrecorded);
    check(retOnly.function(analysis.module().entryPoint).origin ==
              x86::RecoveryOrigin::InferredLeaf,
          "a direct call to the unrecorded RET should recover one leaf");

    const AnalyzedImage leaves(
        std::make_unique<ParsedImage>(InputFile(argv[2]), ParsePolicy::Inspection),
        DebugInfo::Omit);
    const auto caller = exportedRva(leaves, "call_leaves");
    const RecoveredFunctionGroup leafGroup(leaves, caller);
    {
        const RecoveredFunctionGroup other(leaves, caller);
        checkLeaves(leaves, other);
    }

    checkLeaves(leaves, leafGroup);
    checkJumpTable(jumps, "cfg_jump_table", {{5, 1, "MOVSX64rm32"}});
    checkJumpTable(jumps, "frame_switch", {{3, 2, "MOV32rm"}});
    checkJumpTable(jumps, "held_switch", {{4, 2, "MOVSX64rm32"}}, 2);
    checkJumpTable(jumps, "register_switch", {{4, 3, "MOV32rm"}});
    checkJumpTable(jumps, "byte_switch",
                   {{42, 41, "MOVSX64rm32"}, {129, 128, "MOVSX64rm32"}, {256, 255, "MOVSX64rm32"}});
    const AnalyzedImage indirect(
        std::make_unique<ParsedImage>(InputFile(argv[4]), ParsePolicy::Inspection),
        DebugInfo::Omit);
    checkRegisterCalls(indirect);
    return 0;
} catch (const std::exception &error) {
    llvm::errs() << error.what() << "\n";
    return 1;
}
