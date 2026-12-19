#include "lift/recovery.h"
#include "lift/bounded_table.h"
#include "lift/call_inputs.h"

#include "analysis/analysis.h"
#include "forge/guest_range.h"
#include "lift/asm_info.h"
#include "lift/frame_store.h"
#include "lift/guarded_call.h"
#include "lift/initializer_table.h"
#include "lift/jump_table.h"
#include "lift/leaf_recovery.h"
#include "lift/local_call.h"

#include "llvm/MC/MCContext.h"
#include "llvm/MC/MCDisassembler/MCDisassembler.h"
#include "llvm/MC/MCInstrInfo.h"
#include "llvm/MC/MCRegisterInfo.h"
#include "llvm/MC/MCSubtargetInfo.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/TargetSelect.h"

#include <algorithm>
#include <exception>
#include <mutex>
#include <utility>

namespace forge::x86 {
    using namespace llvm;

    namespace {
        InspectionError atRva(FailureCode kind, uint32_t rva, const Twine &why) {
            return InspectionError(hex(rva) + ": " + why.str(), kind);
        }

        FailureContext entryLocation(const ParsedImage &source, uint32_t rva) {
            FailureContext location;
            location.input = source.module().path;
            location.entryRva = rva;
            return location;
        }

        FailureContext entryLocation(const ParsedImage &source, uint32_t rva, MappedRange code) {
            auto location = entryLocation(source, rva);
            location.endRva = rva + static_cast<uint32_t>(code.bytes.size());
            location.fileOffset = code.fileOffset;
            return location;
        }

        void addLocation(InspectionError &failure, const ParsedImage &source,
                         const FailureContext &location) {
            failure.context.input = location.input;
            failure.context.entryRva = location.entryRva;

            if (failureKind(failure.kind).stage == "pe" && !failure.context.instructionRva) {
                return;
            }

            failure.context.endRva = location.endRva;
            if (failure.context.fileOffset) {
                return;
            }

            failure.context.fileOffset = location.fileOffset;
            const auto rva = failure.context.instructionRva ? failure.context.instructionRva
                                                            : failure.context.functionRva;
            if (rva && rva != location.entryRva) {
                if (auto code = source.mapRva(*rva)) {
                    failure.context.fileOffset = code->fileOffset;
                }
            }
        }

        template <class Work>
        decltype(auto) withLocation(const ParsedImage &source, const FailureContext &location,
                                    FailureCode internal, Work work) {
            try {
                return work();
            } catch (InspectionError &failure) {
                addLocation(failure, source, location);
                throw;
            } catch (const std::exception &error) {
                InspectionError failure(error.what(), internal);
                failure.context = location;
                throw failure;
            }
        }

        constexpr StringLiteral invalidFunctionStart =
            "expected an exact, valid, unambiguous discovered function start";

        struct RecordedCode {
            const FunctionRange &range;
            MappedRange code;
        };

        std::optional<RecordedCode> validateFunction(const AnalyzedImage &analysis, uint32_t rva,
                                                     const RelocationIndex &relocations,
                                                     FailureContext &location) {
            const auto &functions = analysis.functions();
            auto it = llvm::lower_bound(functions, rva, [](const auto &function, uint32_t address) {
                return function.record.begin < address;
            });

            const auto first = it;
            // An invalid empty record can share its start with a valid, disjoint record.
            while (it != functions.end() && it->record.begin == rva &&
                   (it->defect || it->overlapGroup)) {
                ++it;
            }

            if (it == functions.end() || it->record.begin != rva) {
                if (first == it) {
                    return std::nullopt;
                }

                auto kind = FailureCode::InvalidEntry;

                if (it - first == 1 && !first->overlapGroup &&
                    first->defect == RecordDefect::UnmappedCode) {
                    kind = FailureCode::UnmappedCode;
                    location.endRva = first->record.end;
                }

                throw atRva(kind, rva, invalidFunctionStart);
            }

            const auto end = it->record.end;
            location.endRva = end;

            if (const auto version = it->unsupportedUnwindVersion) {
                throw atRva(FailureCode::UnsupportedUnwind, rva,
                            "unsupported unwind version " + Twine(*version));
            }

            if (it->chainedFragment) {
                throw atRva(FailureCode::ChainedEntry, rva,
                            "chained unwind fragment has no independent function entry");
            }

            auto code = analysis.image().mapRva(rva, end - rva);

            if (!code) {
                throw atRva(FailureCode::UnmappedCode, rva,
                            "function bytes outside file-backed sections");
            }

            location.fileOffset = code->fileOffset;

            if (const auto *rel = relocations.firstOverlap({rva, end})) {
                throw atRva(FailureCode::RelocationOverlap, rva,
                            "function bytes overlap base relocation at " + hex(rel->rva));
            }

            // Roots and callees share this check. Compiled code must not outlive its bytes.
            if (code->section.writableCode()) {
                throw atRva(FailureCode::WritableCode, rva,
                            "function bytes are in writable executable section " +
                                code->section.name);
            }

            return RecordedCode{*it, *code};
        }

        std::optional<RecordedCode> validateCallee(const AnalyzedImage &analysis,
                                                   const RelocationIndex &relocations,
                                                   const Step &step, uint32_t target) {
            const auto *section = analysis.image().sectionAtRva(target);

            const auto invalid = step.flow == Flow::TailJump ? FailureCode::InvalidBranchTarget
                                                             : FailureCode::InvalidCallTarget;
            if (!section || section->permissions[2] != 'x') {
                step.reject(invalid, "target outside executable image sections", target);
            }

            if (step.flow == Flow::TailJump && !section->immutable()) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "tail jump requires immutable target code", target);
            }

            FailureContext location;
            try {
                return validateFunction(analysis, target, relocations, location);
            } catch (const InspectionError &error) {
                const auto kind = failureKind(error.kind).category == "invalid_input"
                                      ? invalid
                                      : FailureCode::UnsupportedControlFlow;
                step.reject(kind, error.what(), target);
            }
        }

        // No target was proved for this call. Its predecessor owns the failure and
        // may be scanned later if the dependency crosses a backward edge.
        struct BlockedImport {
            std::exception_ptr cause;
        };

        // Direct calls normally need no record here. Retain indirect choices and
        // replay failures in publication order so earlier sites remain visible.
        using CallResolutions =
            std::map<uint32_t, std::variant<ExternalCallTarget, BoundedTableCall, CheckedCellCall,
                                            std::exception_ptr, BlockedImport>>;

        struct FunctionDiscovery {
            FunctionDiscovery(uint32_t rva, MappedRange code, const MCDisassembler &dis,
                              const MCInstrInfo &instructions, JumpTableReader &tables,
                              bool allowRegisterLoads, BranchEvaluator &branches,
                              CallInputAnalysis &inputs)
                : code(code), cfg(code.bytes, rva, dis, instructions, tables, allowRegisterLoads,
                                  branches, inputs) {}

            MappedRange code;
            RecordedCFG cfg;
            CallResolutions resolutions;
            // Register imports become available only after their own proof and binding.
            std::map<uint32_t, size_t> registerOrder;
            // Keep the admitted table even when its current loop fails. A resumed call
            // can expose more of the graph before the ordered call scan replays the error.
            std::map<uint32_t, std::exception_ptr> loopFailures;
            std::set<uint32_t> inputSites;

            const ExternalCallTarget *returningImport(const Step &step) const {
                const auto it = resolutions.find(step.rva);
                if (step.flow != Flow::Fallthrough || it == resolutions.end()) {
                    return nullptr;
                }

                if (const auto *blocked = std::get_if<BlockedImport>(&it->second)) {
                    std::rethrow_exception(blocked->cause);
                }

                if (const auto *error = std::get_if<std::exception_ptr>(&it->second)) {
                    // Keep non-import failures on the ordinary unknown-effect path.
                    try {
                        std::rethrow_exception(*error);
                    } catch (const InspectionError &failure) {
                        if (failure.context.importSlot) {
                            throw;
                        }

                        return nullptr;
                    }
                }

                return std::get_if<ExternalCallTarget>(&it->second);
            }

            void validateTableLoops(uint32_t entry, const InstructionOperands &ops) {
                loopFailures.clear();

                for (auto &[site, resolution] : resolutions) {
                    auto *table = std::get_if<BoundedTableCall>(&resolution);
                    if (!table) {
                        continue;
                    }

                    try {
                        validateTableLoop(entry, cfg, cfg.steps().at(site), *table, ops);
                    } catch (const InspectionError &) {
                        loopFailures.emplace(site, std::current_exception());
                    }
                }
            }

            void validateInputs() {
                cfg.validateInputPaths();
                for (auto site : inputSites) {
                    cfg.refreshCallInputs(site);
                }
            }

            unsigned remainingTableEntries = 4096;
            std::exception_ptr failure;
            bool mayReturn = false;
            std::vector<CallLocation> waiting;

            // Each of these failures is replayed when the body is published.
            bool hasDeferredFailure() const {
                const auto failedCall = [](const auto &site) {
                    return std::holds_alternative<std::exception_ptr>(site.second);
                };

                return failure || llvm::any_of(resolutions, failedCall) || cfg.hasBypassedProof();
            }
        };

        struct LocalRefusals {
            std::map<uint32_t, std::string> sites;
            unsigned retries = 0;
        };

        struct SavedSite {
            uint32_t caller, instruction;
            size_t earlierRegisters;
            SavedImport evidence;
        };

        struct SavedRefusals {
            std::map<uint32_t, std::exception_ptr> sites;
            std::set<uint32_t> lateOrigins;
            unsigned retries = 0;
        };

        struct GroupDiscovery {
            GroupDiscovery(const ValidatedEntry &entry,
                           std::span<const win64::ServiceBinding> services,
                           std::map<uint32_t, RecoveredFunction> &functions,
                           const MCDisassembler &dis, const MCInstrInfo &instructions,
                           const MCRegisterInfo &regs, RecoveryMode mode,
                           ImportBindingObserver onImportBinding, CallInputAnalysis &inputs,
                           LocalRefusals &refusals, SavedRefusals &savedRefusals,
                           std::optional<CheckedCallExperiment> experiment)
                : entry(entry), services(services), functions(functions), dis(dis),
                  instructions(instructions), regs(regs),
                  tables(entry.analysis.image(), regs,
                         mode == RecoveryMode::PeEntry &&
                             entry.rva == entry.analysis.module().entryPoint),
                  branches(entry.analysis.image(), pointerInitialization), operands(regs, 0),
                  mode(mode), onImportBinding(onImportBinding), inputs(inputs), refusals(refusals),
                  savedRefusals(savedRefusals), experiment(experiment) {}

            const ValidatedEntry &entry;
            std::span<const win64::ServiceBinding> services;
            std::map<uint32_t, RecoveredFunction> &functions;
            std::set<uint32_t> pending;
            std::map<uint32_t, const ResolvedCallSite *> deferred;

            const MCDisassembler &dis;
            const MCInstrInfo &instructions;
            const MCRegisterInfo &regs;
            JumpTableReader tables;
            std::optional<ImageInitialization> pointerInitialization;
            BranchEvaluator branches;
            std::map<uint32_t, FunctionDiscovery> staging;
            std::set<uint32_t> ready, leafCandidates;
            // Guest call targets by caller, retained after publication because inferred leaves
            // still await final overlap checks. Cursor return evidence follows these edges.
            std::map<uint32_t, std::set<uint32_t>> dependencies;
            std::map<uint32_t, const ResolvedCallSite *> callbackSources;
            const InstructionOperands operands;
            RecoveryMode mode;
            ImportBindingObserver onImportBinding;
            CallInputAnalysis &inputs;
            LocalRefusals &refusals;
            std::map<uint32_t, LocalCall> localCalls;
            bool lostLocalProof = false;
            SavedRefusals &savedRefusals;
            std::vector<SavedSite> savedSites;
            std::map<uint32_t, std::pair<uint32_t, size_t>> savedOrigins;
            bool lostSavedProof = false;
            const std::optional<CheckedCallExperiment> experiment;
            std::optional<std::vector<RvaRange>> loaderWrites;
            std::optional<std::vector<RvaRange>> recordedRanges;
            std::set<uint32_t> thunkStarts;
            std::vector<RvaRange> tableData;
            std::map<uint32_t, const ResolvedCallSite *> tableSources;

            ArrayRef<RvaRange> loaderWrittenRanges();
            ArrayRef<RvaRange> functionRanges();
            RegisterCallEvidence pointerTarget(const Step &step, GuardedPointerCall proof);
            std::optional<uint64_t> firstLoaderWrite(uint32_t start, const MappedRange &code);
            void checkCalledExtent(uint32_t target, const MappedRange &code, const Step &step);
            void validateCallEvidence(uint32_t caller, const MappedRange &code, const Step &call,
                                      std::optional<int64_t> target);
            const ImportBindings &bindingsFor(const Step &step, uint32_t slot) const;
            const RecordedCFG *graphAt(CallLocation point) const;
            SavedImport savedImport(const FunctionDiscovery &body, const Step &call,
                                    size_t earlierRegisters) const;
            std::optional<RegisterLoad> stageSavedImport(uint32_t rva, FunctionDiscovery &active,
                                                         const Step &call);
            void recheckSavedCall(const SavedSite &site);
            void recheckSavedCalls();
            uint32_t initialTarget(const Step &call, uint32_t cell);
            CheckedCellCall checkedTargets(uint32_t caller, const MappedRange &code,
                                           const Step &call, uint32_t cell);
            Flow checkedFlow(uint32_t caller, FunctionDiscovery &active, const Step &call,
                             uint32_t cell);
            void publishCheckedCall(RecoveredFunction &caller, uint32_t leader, const Step &step,
                                    const CheckedCellCall &checked,
                                    const CallResolutions &resolutions);
            void proveCell(LocalCall &candidate, const Step &call) const;
            std::optional<Flow> localFlow(uint32_t caller, FunctionDiscovery &active, Step &call);
            void recheckLocalCalls();
            bool validateAttempt(unsigned &inputRetries);
            ExternalCallTarget bindImport(uint32_t caller, const MappedRange &code,
                                          const Step &step, uint32_t slot);
            std::optional<ExternalCallTarget> bindImportThunk(uint32_t caller, const Step &step,
                                                              uint32_t target);
            std::optional<RecordedCode> calleeCode(uint32_t target, const Step &step);
            void validateTailTarget(uint32_t target, const Step &step,
                                    const std::optional<RecordedCode> &code);
            bool schedule(uint32_t target, const Step &step, const CallResolutions &resolutions);
            void stage(uint32_t rva, MappedRange code);
            Flow guestCallFlow(uint32_t caller, const Step &step, std::optional<int64_t> target);
            Flow stageGuestTarget(uint32_t caller, const Step &step, std::optional<int64_t> target);
            bool advance(uint32_t rva, FunctionDiscovery &active);
            void resumeCallers(uint32_t target, FunctionDiscovery &callee);
            bool hasReturnEvidence(uint32_t target, RvaRange table);
            void discoverReturns();
            void publishImport(RecoveredFunction &caller, const GuestBlock &block, const Step &step,
                               const ExternalCallTarget &service,
                               InitializerRecovery &initializers);
            void admitCallback(const ResolvedCallSite &site, const Step &step, uint32_t rva);
            void scanCalls(RecoveredFunction &caller, const GuestBlock &block,
                           CallResolutions &resolutions, InitializerRecovery &initializers);
            Flow admitTableTarget(uint32_t caller, const Step &step, const BoundedTableCall &table,
                                  uint32_t target);
            Flow tableFlow(uint32_t caller, FunctionDiscovery &active, const Step &step);
            Flow indirectFlow(uint32_t rva, FunctionDiscovery &caller, Step &step);
            std::vector<ResolvedCallSite *> forwardedRegistrations;

            void resolveRegistrationOrigin(ResolvedCallSite &site,
                                           const ResolvedCallSite &incoming);
            void resolveForwardedRegistrations();
            void validateRegistrationOrigins() const;
            void checkDispatchReturns() const;
            void run();
        };

        ArrayRef<RvaRange> GroupDiscovery::loaderWrittenRanges() {
            if (!loaderWrites) {
                loaderWrites = entry.analysis.image().loaderWrittenRanges();
            }

            return *loaderWrites;
        }

        ArrayRef<RvaRange> GroupDiscovery::functionRanges() {
            if (!recordedRanges) {
                recordedRanges = recordedFunctionRanges(entry.analysis);
            }
            return *recordedRanges;
        }

        std::optional<uint64_t> GroupDiscovery::firstLoaderWrite(uint32_t start,
                                                                 const MappedRange &code) {
            const RvaRange extent{start, uint64_t(start) + code.bytes.size()};
            const auto overlaps = rangesIn(loaderWrittenRanges(), extent);
            if (overlaps.empty()) {
                return {};
            }

            return std::max(extent.begin, overlaps.front().begin);
        }

        void GroupDiscovery::checkCalledExtent(uint32_t target, const MappedRange &code,
                                               const Step &step) {
            if (const auto write = firstLoaderWrite(target, code)) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "callee overlaps loader-written bytes at " + hex(*write), target);
            }
        }

        std::optional<RecordedCode> GroupDiscovery::calleeCode(uint32_t target, const Step &step) {
            const auto code = validateCallee(entry.analysis, entry.relocations, step, target);

            if (code) {
                checkCalledExtent(target, code->code, step);
                return code;
            }

            if (const auto &table = entry.analysis.module().exceptions;
                table && table->trailingBytes()) {
                step.reject(
                    FailureCode::UnsupportedControlFlow,
                    "insufficient evidence for leaf recovery: partial runtime function record",
                    target);
            }

            return {};
        }

        void GroupDiscovery::validateTailTarget(uint32_t target, const Step &step,
                                                const std::optional<RecordedCode> &code) {
            if (!code) {
                const auto recorded = rangesIn(functionRanges(), {target, uint64_t(target) + 1});
                step.reject(FailureCode::UnsupportedControlFlow,
                            recorded.empty()
                                ? "tail jump requires an unwind-backed function entry"
                                : "tail jump enters the interior of a recorded function",
                            target);
            }

            const StableMetadata stable{entry.analysis.image(), entry.relocations,
                                        loaderWrittenRanges()};
            if (!stable.containsUnwindRecord(code->range)) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "tail jump requires stable target function table and unwind metadata",
                            target);
            }
        }

        bool GroupDiscovery::schedule(uint32_t target, const Step &step,
                                      const CallResolutions &resolutions) {
            // The selected root was seeded without an incoming call. A recursive call
            // can reach it before the root's final extent check.
            if (target == entry.rva) {
                checkCalledExtent(target, entry.code, step);
                return true;
            }

            if (const auto failed = resolutions.find(step.rva);
                failed != resolutions.end() &&
                std::holds_alternative<std::exception_ptr>(failed->second)) {
                std::rethrow_exception(std::get<std::exception_ptr>(failed->second));
            }

            if (leafCandidates.contains(target)) {
                return false;
            }

            if (!functions.contains(target)) {
                pending.insert(target);
            }

            return true;
        }

        void GroupDiscovery::stage(uint32_t rva, MappedRange code) {
            staging.try_emplace(rva, rva, code, dis, instructions, tables,
                                mode == RecoveryMode::PeEntry, branches, inputs);
            ready.insert(rva);
        }

        RegisterCallEvidence GroupDiscovery::pointerTarget(const Step &step,
                                                           GuardedPointerCall proof) {
            const auto &image = entry.analysis.image();
            if (!pointerInitialization) {
                pointerInitialization = image.imageInitialization();
            }
            return {guardedCallTarget(step, proof.slot, image, *pointerInitialization),
                    proof.producer};
        }

        Flow GroupDiscovery::guestCallFlow(uint32_t caller, const Step &step,
                                           std::optional<int64_t> immediate) try {
            return stageGuestTarget(caller, step, immediate);
        } catch (const InspectionError &) {
            staging.at(caller).resolutions.emplace(step.rva, std::current_exception());
            return Flow::Fallthrough;
        }

        Flow GroupDiscovery::stageGuestTarget(uint32_t caller, const Step &step,
                                              std::optional<int64_t> immediate) {
            int64_t target;
            if (immediate) {
                target = *immediate;
            } else if (step.guardedPointerCall) {
                target = pointerTarget(step, *step.guardedPointerCall).target;
            } else {
                step.reject(FailureCode::LiftingInternal, "guest call lacks target evidence");
            }
            const bool tail = step.flow == Flow::TailJump;
            if (step.isRegisterCall() || tail) {
                validateCallEvidence(caller, staging.at(caller).code, step, target);
            }

            if (target < 0 || target > UINT32_MAX) {
                step.reject(step.flow == Flow::TailJump ? FailureCode::UnsupportedControlFlow
                                                        : FailureCode::InvalidCallTarget,
                            "transfer target outside the guest RVA space", target);
            }

            const auto address = static_cast<uint32_t>(target);
            const bool known = staging.contains(address) || functions.contains(address) ||
                               leafCandidates.contains(address);
            if (tail || !known) {
                const auto code = calleeCode(address, step);
                if (!code && (tail || step.isDirectCall())) {
                    if (const auto service = bindImportThunk(caller, step, address)) {
                        staging.at(caller).resolutions.emplace(step.rva, *service);
                        return service->binding.control == win64::Control::Terminates
                                   ? Flow::TerminalCall
                                   : Flow::Fallthrough;
                    }
                }

                if (tail) {
                    validateTailTarget(address, step, code);
                }

                if (!code) {
                    leafCandidates.insert(address);
                } else if (!known) {
                    stage(address, code->code);
                }
            }

            dependencies[caller].insert(address);

            if (leafCandidates.contains(address)) {
                return Flow::Fallthrough;
            }

            inputs.admit(address, caller, step.rva);
            auto &source = staging.at(caller);
            if (source.inputSites.insert(step.rva).second) {
                source.cfg.refreshCallInputs(step.rva);
            }

            // An initializer can call a body whose return proof is already published.
            if (const auto published = functions.find(address); published != functions.end()) {
                return published->second.mayReturn ? Flow::Fallthrough : Flow::TerminalCall;
            }

            if (address == entry.rva) {
                checkCalledExtent(address, entry.code, step);
            }

            auto &callee = staging.at(address);
            if (callee.mayReturn) {
                return Flow::Fallthrough;
            }

            callee.waiting.push_back({caller, step.rva});
            return Flow::TerminalCall;
        }

        Flow GroupDiscovery::admitTableTarget(uint32_t caller, const Step &step,
                                              const BoundedTableCall &table, uint32_t target) try {
            const auto &image = entry.analysis.image();
            const auto *section = image.sectionAtRva(target);
            if (!section || !section->immutable() || section->permissions[2] != 'x') {
                step.reject(FailureCode::InvalidCallTarget,
                            "bounded table target outside immutable executable code at table " +
                                hex(table.originRva()),
                            target);
            }

            const auto code = calleeCode(target, step);
            if (code && !StableMetadata{image, entry.relocations, loaderWrittenRanges()}
                             .containsUnwindRecord(code->range)) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "unstable bounded target function record", target);
            }

            const auto flow = stageGuestTarget(caller, step, target);
            const bool unproven = flow == Flow::Fallthrough && table.cursor() &&
                                  !hasReturnEvidence(target, table.extent());
            return unproven ? Flow::TerminalCall : flow;
        } catch (InspectionError &failure) {
            table.annotate(failure.context, target);
            throw;
        }

        Flow GroupDiscovery::tableFlow(uint32_t caller, FunctionDiscovery &active,
                                       const Step &step) try {
            const auto &image = entry.analysis.image();
            if (!pointerInitialization) {
                pointerInitialization = image.imageInitialization();
            }
            validateCallEvidence(caller, active.code, step, std::nullopt);
            auto table = recoverTableCall(active.cfg.steps(), step, operands, image,
                                          *pointerInitialization, functionRanges(),
                                          loaderWrittenRanges(), active.remainingTableEntries);

            bool returns = false;
            for (const auto target : table.targets) {
                returns |= admitTableTarget(caller, step, table, target) == Flow::Fallthrough;
            }

            active.resolutions.emplace(step.rva, std::move(table));
            return returns ? Flow::Fallthrough : Flow::TerminalCall;
        } catch (const InspectionError &failure) {
            auto error = std::current_exception();
            if (!failure.context.instructionRva && failureKind(failure.kind).stage == "pe") {
                error = std::make_exception_ptr(
                    step.errorAtInstruction(failure.kind, failure.what(), failure.context));
            }

            active.resolutions.emplace(step.rva, std::move(error));
            // Other forms continue past the failure to publish earlier diagnostics in order.
            // A cursor CALL has no independent edge to its continuation.
            return step.tableCandidate == Step::TableCandidate::Cursor ? Flow::TerminalCall
                                                                       : Flow::Fallthrough;
        }

        std::optional<RegisterLoad> GroupDiscovery::stageSavedImport(uint32_t rva,
                                                                     FunctionDiscovery &active,
                                                                     const Step &call) try {
            if (entry.rva != entry.analysis.module().entryPoint) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "unsupported register call outside managed entry");
            }

            const auto refused = savedRefusals.sites.find(call.rva);
            if (refused != savedRefusals.sites.end()) {
                std::rethrow_exception(refused->second);
            }

            if (savedRefusals.lateOrigins.contains(call.rva)) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "late origin invalidates saved import frame");
            }

            if (savedRefusals.retries >= CallInputAnalysis::maxRetries) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "saved import replay budget exhausted");
            }

            const auto order = active.registerOrder.size();
            const auto proof = savedImport(active, call, order);
            savedSites.push_back({rva, call.rva, order, proof});
            return RegisterLoad{proof.slot, RegisterLoad::Source::SavedImport};
        } catch (const InspectionError &error) {
            const auto source = error.context.instructionRva;
            if (!source || !error.context.importSlot) {
                throw;
            }

            // Only the original failure in this attempt can stand in for
            // a missing proof. Never suppress a refusal at the saved call.
            const auto prior = active.resolutions.find(*source);
            if (prior == active.resolutions.end() ||
                !std::holds_alternative<std::exception_ptr>(prior->second)) {
                throw;
            }

            active.resolutions.emplace(call.rva, BlockedImport{std::current_exception()});
            return {};
        }

        bool GroupDiscovery::advance(uint32_t rva, FunctionDiscovery &active) try {
            const auto classify = [&](Step &step, std::optional<int64_t> target) {
                if (const auto it = active.resolutions.find(step.rva);
                    it != active.resolutions.end() &&
                    std::holds_alternative<BlockedImport>(it->second)) {
                    // The saved target depends on an earlier failed call. Keep decoding
                    // for ordered diagnostics without binding a speculative target.
                    return Flow::Fallthrough;
                }

                if (step.tableCandidate != Step::TableCandidate::None ||
                    (step.isMemoryCall() && !operands.ripRva(step, 0))) {
                    return tableFlow(rva, active, step);
                }

                return step.isMemoryCall() || step.isDirectImportJump() || step.registerLoad
                           ? indirectFlow(rva, active, step)
                           : guestCallFlow(rva, step, target);
            };
            const auto saved = [&](const Step &call) {
                return stageSavedImport(rva, active, call);
            };
            const bool returned = active.cfg.advance(classify, saved);
            active.validateTableLoops(rva, operands);
            return returned;
        } catch (const InspectionError &) {
            // Preserve the failed body for publication in caller-first order.
            active.failure = std::current_exception();
            return true;
        }

        // A cursor CALL has no NULL-skip edge to its continuation, so only a returning target
        // exposes the loop update. Ordinary recovery lets a failed call fall through, so it can
        // publish earlier sites in instruction order, and assumes an inferred leaf returns until
        // final leaf recovery. Neither is return evidence here, even behind a recorded wrapper
        // that reached RET. Every body reachable from the target must be free of deferred
        // failures, and every inferred leaf must reach a RET.
        bool GroupDiscovery::hasReturnEvidence(uint32_t target, RvaRange table) {
            std::vector<uint32_t> work{target};
            std::set<uint32_t> seen;

            while (!work.empty()) {
                const auto current = work.back();
                work.pop_back();

                if (!seen.insert(current).second) {
                    continue;
                }

                const auto body = staging.find(current);
                if (body != staging.end() &&
                    (!body->second.loopFailures.empty() || body->second.hasDeferredFailure())) {
                    return false;
                }

                if (leafCandidates.contains(current) &&
                    !hasLeafReturn(entry, current, functionRanges(), loaderWrittenRanges(), table,
                                   dis, instructions, regs)) {
                    return false;
                }

                if (auto edges = dependencies.find(current); edges != dependencies.end()) {
                    work.insert(work.end(), edges->second.begin(), edges->second.end());
                }
            }

            return true;
        }

        void GroupDiscovery::resumeCallers(uint32_t target, FunctionDiscovery &callee) {
            callee.mayReturn = true;
            for (const auto &site : callee.waiting) {
                auto &caller = staging.at(site.caller);
                if (caller.failure) {
                    continue;
                }

                const auto &call = caller.cfg.steps().at(site.instruction);
                if (call.tableCandidate == Step::TableCandidate::Cursor) {
                    const auto &resolution = caller.resolutions.at(site.instruction);
                    const auto *table = std::get_if<BoundedTableCall>(&resolution);

                    if (!table || !hasReturnEvidence(target, table->extent())) {
                        continue;
                    }
                }

                caller.cfg.resume(site.instruction);
                ready.insert(site.caller);
            }

            callee.waiting.clear();
        }

        void GroupDiscovery::discoverReturns() {
            while (!ready.empty()) {
                std::set<uint32_t> closed;
                while (!ready.empty()) {
                    const auto rva = ready.extract(ready.begin()).value();
                    auto &active = staging.at(rva);
                    const bool returned = advance(rva, active);
                    if (active.mayReturn) {
                        continue;
                    }

                    if (returned) {
                        resumeCallers(rva, active);
                    } else {
                        closed.insert(rva);
                    }
                }

                // A closed recursive cycle can prove non-return. A failed target or a
                // bypassed proof cannot. Check changed bodies after the RET worklist settles,
                // so an ordinary returning callee never forces a rescan of its caller's proofs.
                for (auto rva : closed) {
                    auto &body = staging.at(rva);
                    if (!body.mayReturn && body.hasDeferredFailure()) {
                        resumeCallers(rva, body);
                    }
                }
            }
        }

        void GroupDiscovery::publishImport(RecoveredFunction &caller, const GuestBlock &block,
                                           const Step &step, const ExternalCallTarget &service,
                                           InitializerRecovery &initializers) try {
            auto imported = service;
            const auto callback = imported.binding.callback;
            if (!pointerInitialization && (callback == win64::Callback::Initializer ||
                                           callback == win64::Callback::Registration)) {
                pointerInitialization = entry.analysis.image().imageInitialization();
            }

            if (callback == win64::Callback::Initializer) {
                imported.initializers = recoverInitializerTable(
                    caller, block, step, imported.binding, entry.analysis.image(),
                    *pointerInitialization, instructions, regs, initializers);
            }

            if (callback == win64::Callback::Registration) {
                auto &proof = imported.registration.emplace();
                if (const auto target =
                        terminationTarget(caller, block, step, entry.analysis.image(),
                                          *pointerInitialization, instructions, regs)) {
                    proof.targets.emplace(0, *target);
                } else {
                    proof.forwarded = true;
                    caller.receivesRegistrationOrigin = true;
                }
            }

            const auto leader = block.steps.front().rva;
            const auto continuation =
                step.flow == Flow::TailJump ? std::nullopt : std::optional{step.next};
            auto &site = caller.calls
                             .emplace(step.rva, ResolvedCallSite{caller.entry, leader, step.rva,
                                                                 continuation, std::move(imported)})
                             .first->second;
            if (const auto &proof = site.external()->registration) {
                if (proof->forwarded) {
                    forwardedRegistrations.push_back(&site);
                } else if (const auto target = proof->targets.at(0)) {
                    admitCallback(site, step, target);
                }
            }

            if (site.external()->initializers) {
                for (const auto rva : site.external()->initializers->targets) {
                    admitCallback(site, step, rva);
                }
            }
        } catch (InspectionError &error) {
            if (error.context.instructionRva == step.rva) {
                error.context.branchTarget = service.thunkRva;
            }
            service.annotate(error.context);
            throw;
        }

        void GroupDiscovery::admitCallback(const ResolvedCallSite &site, const Step &step,
                                           uint32_t rva) try {
            const auto *section = entry.analysis.image().sectionAtRva(rva);
            if (!section || section->permissions[2] != 'x' || !section->immutable()) {
                step.reject(FailureCode::InvalidCallTarget,
                            site.external()->registration
                                ? "termination callback requires immutable executable bytes"
                                : "initializer target requires immutable executable bytes");
            }

            inputs.independent(rva, {site.caller, site.instruction});
            if (!callbackSources.try_emplace(rva, &site).second || functions.contains(rva)) {
                return;
            }

            if (!staging.contains(rva) && !leafCandidates.contains(rva)) {
                if (const auto code = calleeCode(rva, step)) {
                    stage(rva, code->code);
                } else {
                    leafCandidates.insert(rva);
                }
            }

            if (leafCandidates.contains(rva)) {
                deferred.insert_or_assign(rva, &site);
            } else {
                pending.insert(rva);
            }
        } catch (InspectionError &error) {
            site.annotateCallbackFailure(error.context, rva);
            throw;
        }

        void GroupDiscovery::validateCallEvidence(uint32_t caller, const MappedRange &code,
                                                  const Step &call, std::optional<int64_t> target) {
            const auto &image = entry.analysis.image();
            if (image.advertisesDynamicRelocations() || !code.section.immutable()) {
                const auto transfer = call.flow == Flow::TailJump ? "tail jump" : "indirect call";
                call.reject(FailureCode::UnsupportedControlFlow,
                            Twine("cannot prove a stable ") + transfer +
                                " in mutable or dynamically relocated code",
                            target);
            }

            // Nested recorded extents have already passed the loader-write check at admission.
            if (caller != entry.rva) {
                return;
            }

            std::optional<uint64_t> write;
            try {
                write = firstLoaderWrite(caller, code);
            } catch (const InspectionError &error) {
                call.reject(error.kind, error.what(), target);
            }

            if (write) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            Twine(call.flow == Flow::TailJump ? "tail jump" : "indirect call") +
                                " proof depends on loader-written code at " + hex(*write),
                            target);
            }
        }

        std::optional<ExternalCallTarget>
        GroupDiscovery::bindImportThunk(uint32_t caller, const Step &step, uint32_t target) try {
            const auto code = entry.analysis.image().mapRva(target, amd64ImportThunkSize);
            const auto slot = code ? amd64ImportThunkSlot(target, code->bytes) : std::nullopt;
            if (!slot) {
                return {};
            }

            const RvaRange extent{target, uint64_t(target) + amd64ImportThunkSize};
            if (!code->section.immutable() || !rangesIn(functionRanges(), extent).empty() ||
                entry.relocations.firstOverlap(extent) ||
                !rangesIn(loaderWrittenRanges(), extent).empty()) {
                step.reject(
                    FailureCode::UnsupportedControlFlow,
                    "import thunk overlaps mutable, loader-written, relocated or recorded code",
                    target);
            }

            const auto next = thunkStarts.lower_bound(target);
            if ((next != thunkStarts.end() && *next != target && *next < extent.end) ||
                (next != thunkStarts.begin() &&
                 uint64_t(*std::prev(next)) + amd64ImportThunkSize > target)) {
                step.reject(FailureCode::UnsupportedControlFlow, "overlapping import thunks",
                            target);
            }

            if (!std::in_range<uint32_t>(*slot)) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "import thunk target outside guest RVA space", target);
            }
            auto binding =
                bindImport(caller, staging.at(caller).code, step, static_cast<uint32_t>(*slot));
            binding.thunkRva = target;
            thunkStarts.insert(next, target);
            return binding;
        } catch (InspectionError &error) {
            error.context.branchTarget = target;
            throw;
        }

        const ImportBindings &GroupDiscovery::bindingsFor(const Step &step, uint32_t slot) const {
            try {
                return entry.analysis.image().importBindings();
            } catch (const InspectionError &error) {
                step.reject(error.kind, error.what(), {}, slot, error.context.importOwnership);
            }
        }

        ExternalCallTarget GroupDiscovery::bindImport(uint32_t caller, const MappedRange &code,
                                                      const Step &step, uint32_t slot) {
            std::string identity;
            const auto imported = bindingsFor(step, slot).at(slot);
            try {
                if (!imported) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                "no complete validated IAT slot at " + hex(slot));
                }

                const auto &descriptor = imported->descriptor;
                const auto &symbol = imported->symbol;
                identity = symbol.ordinal ? "#" + std::to_string(*symbol.ordinal) : symbol.name;
                if (descriptor.bound && !descriptor.lookupRva) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                "bound IAT has no independent import lookup table");
                }

                if (const auto changed =
                        imported->unstableIdentityRva(entry.relocations, loaderWrittenRanges())) {
                    step.reject(
                        FailureCode::UnsupportedControlFlow,
                        "import identity overlaps loader-written or relocated bytes at RVA " +
                            hex(*changed));
                }

                const auto *binding = findService(services, descriptor, symbol);
                if (descriptor.delayed || !binding) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                Twine(descriptor.delayed ? "unsupported delay import "
                                                         : "unsupported import ") +
                                    descriptor.name + "!" + identity + " at IAT slot " + hex(slot));
                }

                validateCallEvidence(caller, code, step, slot);
                if (const auto error = binding->error(); !error.empty()) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                "unsupported native service signature for " + descriptor.name +
                                    "!" + identity + ": " + std::string(error));
                }

                if (step.flow != Flow::TailJump && binding->control == win64::Control::Returns &&
                    step.next >= uint64_t(caller) + code.bytes.size()) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                "external call has no in-function continuation");
                }

                if (step.flow != Flow::TailJump && binding->control == win64::Control::Returns) {
                    inputs.returningImport(step.rva, binding->returningEffects);
                }

                return {slot, descriptor, *binding};
            } catch (InspectionError &error) {
                error.context.branchTarget.reset();
                error.context.importSlot = slot;
                if (imported) {
                    error.context.importDll = imported->descriptor.name;
                    error.context.importSymbol = identity;
                }

                throw;
            }
        }

        const RecordedCFG *GroupDiscovery::graphAt(CallLocation point) const {
            const auto it = staging.find(point.caller);
            if (it == staging.end() || it->second.failure || !it->second.code.section.immutable()) {
                return nullptr;
            }

            // Admission can record an origin before a later check fails.
            // Its diagnostic continuation cannot witness a frame transition.
            const auto &calls = it->second.resolutions;
            const auto site = calls.find(point.instruction);
            if (site != calls.end() && std::holds_alternative<std::exception_ptr>(site->second)) {
                return nullptr;
            }

            return &it->second.cfg;
        }

        SavedImport GroupDiscovery::savedImport(const FunctionDiscovery &body, const Step &call,
                                                size_t earlierRegisters) const {
            const auto service = [&](const Step &step) -> const win64::ServiceBinding * {
                const auto *target = body.returningImport(step);
                if (!target) {
                    return nullptr;
                }

                const auto order = body.registerOrder.find(step.rva);
                if (step.isRegisterCall() &&
                    (order == body.registerOrder.end() || order->second >= earlierRegisters)) {
                    return nullptr;
                }

                const auto same = [&](const auto &item) {
                    return item.dll == target->binding.dll && item.name == target->binding.name;
                };
                return llvm::count_if(services, same) == 1 ? &target->binding : nullptr;
            };

            const auto graph = [&](CallLocation point) { return graphAt(point); };
            FrameStores frames(inputs, graph, instructions, operands,
                               FrameStores::Use::SavedImport);
            return proveSavedImport(body.cfg, call, frames, service, instructions, regs);
        }

        void GroupDiscovery::proveCell(LocalCall &candidate, const Step &call) const {
            const auto graph = [&](CallLocation point) { return graphAt(point); };
            proveLocalCall(candidate, call, entry.analysis.module(), inputs, graph, instructions,
                           operands);
        }

        uint32_t GroupDiscovery::initialTarget(const Step &call, uint32_t slot) {
            const RvaRange field{slot, uint64_t(slot) + importSlotWidth};
            if (!rangesIn(loaderWrittenRanges(), field).empty()) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "loader write overlaps writable pointer cell at " + hex(slot));
            }

            const auto &image = entry.analysis.image();
            if (!pointerInitialization) {
                pointerInitialization = image.imageInitialization();
            }

            const auto target =
                localPointerTarget(call, slot, image, *pointerInitialization, functionRanges());
            const auto code = calleeCode(target, call);
            if (!code || !code->code.section.immutable() ||
                !StableMetadata{image, entry.relocations, loaderWrittenRanges()}
                     .containsUnwindRecord(code->range)) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "writable pointer requires a stable recorded guest entry", target);
            }

            return target;
        }

        CheckedCellCall GroupDiscovery::checkedTargets(uint32_t caller, const MappedRange &code,
                                                       const Step &call, uint32_t cell) try {
            if (!experiment) {
                call.reject(FailureCode::LiftingInternal, "checked call outside observer");
            }

            validateCallEvidence(caller, code, call, {});
            CheckedCellCall result{cell, {initialTarget(call, cell)}};
            const auto &other = experiment->fixture;
            if (other && other->instruction == call.rva) {
                const auto field = other->field;
                if (bindingsFor(call, field)
                        .overlapsIat({field, uint64_t(field) + importSlotWidth})) {
                    call.reject(FailureCode::UnsupportedControlFlow,
                                "alternative initializer overlaps import storage");
                }

                const auto target = initialTarget(call, field);
                if (target != result.targets.front()) {
                    result.targets.push_back(target);
                }
            }

            return result;
        } catch (const InspectionError &error) {
            if (error.context.instructionRva == call.rva) {
                throw;
            }

            throw call.errorAtInstruction(error.kind, error.what());
        }

        Flow GroupDiscovery::checkedFlow(uint32_t caller, FunctionDiscovery &active,
                                         const Step &call, uint32_t cell) {
            // Validate every entry before adding the first edge. Coverage is partial,
            // but every possible hit must take part in input and return discovery.
            auto checked = checkedTargets(caller, active.code, call, cell);
            bool returns = false;
            for (const auto target : checked.targets) {
                returns |= stageGuestTarget(caller, call, target) == Flow::Fallthrough;
            }

            active.resolutions.emplace(call.rva, std::move(checked));
            return returns ? Flow::Fallthrough : Flow::TerminalCall;
        }

        void GroupDiscovery::publishCheckedCall(RecoveredFunction &caller, uint32_t leader,
                                                const Step &step, const CheckedCellCall &checked,
                                                const CallResolutions &resolutions) {
            // Partition follows the return worklist. Recheck the actual instruction and
            // both entry identities before making this attempt's call visible.
            if (!step.isMemoryCall() || operands.ripRva(step, 0) != checked.cell ||
                checkedTargets(caller.entry, caller.code, step, checked.cell) != checked) {
                step.reject(FailureCode::LiftingInternal,
                            "checked memory call changed during recovery");
            }

            if (step.flow == Flow::Fallthrough && !caller.instructionContaining(step.next)) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "checked memory call has no in-function continuation");
            }

            for (const auto target : checked.targets) {
                if (!schedule(target, step, resolutions)) {
                    step.reject(FailureCode::LiftingInternal,
                                "checked memory call lost its recorded target", target);
                }
            }

            caller.calls.emplace(
                step.rva, ResolvedCallSite{caller.entry, leader, step.rva, step.next, checked});
        }

        std::optional<Flow> GroupDiscovery::localFlow(uint32_t caller, FunctionDiscovery &active,
                                                      Step &call) try {
            if (mode != RecoveryMode::PeEntry || !call.registerLoad ||
                call.registerLoad->source != RegisterLoad::Source::Direct ||
                entry.rva != entry.analysis.module().entryPoint) {
                return {};
            }

            // A partial slot, terminator, aggregate IAT range or failed binding must
            // stay on the import path. Never infer a local target from a binding error.
            const auto slot = call.registerLoad->slot;
            const RvaRange field{slot, uint64_t(slot) + importSlotWidth};
            if (bindingsFor(call, slot).overlapsIat(field)) {
                return {};
            }

            const auto producer = adjacentPointerLoad(active.cfg, call);
            if (!producer) {
                return {};
            }

            call.registerLoad->source = RegisterLoad::Source::LocalCandidate;
            if (const auto found = refusals.sites.find(call.rva); found != refusals.sites.end()) {
                call.reject(FailureCode::UnsupportedControlFlow, found->second);
            }

            if (refusals.retries >= CallInputAnalysis::maxRetries) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "local call replay budget exhausted");
            }

            // Ordinary callees passed loader extent checks on admission. The root
            // is seeded independently and can be an ancestor of this site.
            validateCallEvidence(entry.rva, entry.code, call, {});
            const auto target = initialTarget(call, slot);
            LocalCall candidate{caller, *producer, target};
            proveCell(candidate, call);
            const auto flow = stageGuestTarget(caller, call, target);
            localCalls.emplace(call.rva, std::move(candidate));
            return flow;
        } catch (const InspectionError &error) {
            if (error.context.instructionRva == call.rva) {
                throw;
            }

            throw call.errorAtInstruction(error.kind, error.what());
        }

        bool GroupDiscovery::validateAttempt(unsigned &inputRetries) {
            // Ordered publication may have stopped at a failed dependency. Include
            // late edges of all bodies that still own provisional CFGs.
            for (auto &[rva, body] : staging) {
                body.validateInputs();
            }

            // A callback or a new tail origin can invalidate a fresh activation
            // even after the body moved into the partial group. Rebuild without it.
            for (const auto &[rva, snapshot] : savedOrigins) {
                const auto *origins = inputs.origins(rva);
                const auto [site, count] = snapshot;
                if (!origins || origins->size() != count) {
                    savedRefusals.lateOrigins.insert(site);
                    lostSavedProof = true;
                }
            }

            if (lostSavedProof) {
                ++savedRefusals.retries;
                return false;
            }

            // The only new origins after the initial return worklist come from
            // independent callbacks or their descendants. Neither has a known prefix.
            for (const auto &[site, candidate] : localCalls) {
                if (const auto changed = candidate.changedOrigin(inputs)) {
                    refusals.sites.emplace(site, "unproved callback origin at " + hex(*changed));
                    lostLocalProof = true;
                }
            }

            if (lostLocalProof) {
                // Drop provisional targets and all derived return and input facts.
                // The next ordered scan will report the refusal.
                ++refusals.retries;
                return false;
            }

            if (inputs.validate(functions)) {
                return true;
            }

            if (++inputRetries == CallInputAnalysis::maxRetries) {
                inputs.exhausted();
            }

            return false;
        }

        Flow GroupDiscovery::indirectFlow(uint32_t rva, FunctionDiscovery &caller, Step &step) {
            try {
                if (const auto local = localFlow(rva, caller, step)) {
                    return *local;
                }

                const auto slot = step.registerLoad
                                      ? std::optional<int64_t>(step.registerLoad->slot)
                                      : operands.ripRva(step, 0);
                if (!slot || !std::in_range<uint32_t>(*slot)) {
                    step.reject(FailureCode::UnsupportedControlFlow,
                                "expected RIP-relative transfer through a mapped IAT slot");
                }

                if (!step.registerLoad) {
                    operands.decodeAddress(step, 0, true);
                }

                const auto cell = static_cast<uint32_t>(*slot);
                if (experiment && step.isMemoryCall() &&
                    !bindingsFor(step, cell)
                         .overlapsIat({cell, uint64_t(cell) + importSlotWidth})) {
                    return checkedFlow(rva, caller, step, cell);
                }

                const auto imported = bindImport(rva, caller.code, step, cell);
                caller.resolutions.emplace(step.rva, imported);
                if (step.isRegisterCall()) {
                    caller.registerOrder.emplace(step.rva, caller.registerOrder.size());
                }

                if (onImportBinding && (step.isDirectImportJump() || step.registerLoad)) {
                    onImportBinding(rva, step, imported);
                }

                return imported.binding.control == win64::Control::Terminates ? Flow::TerminalCall
                                                                              : Flow::Fallthrough;
            } catch (const InspectionError &) {
                // Only a proven non-returning import or guest can stop decoding. Report failed
                // proofs in order, after recording every preceding call in that block.
                caller.resolutions.emplace(step.rva, std::current_exception());
                return Flow::Fallthrough;
            }
        }

        void GroupDiscovery::scanCalls(RecoveredFunction &caller, const GuestBlock &block,
                                       CallResolutions &resolutions,
                                       InitializerRecovery &initializers) try {
            const auto leader = block.steps.front().rva;
            // Partitioning has already placed every possible entry to the sequence at a leader.
            const Step *previous = nullptr;
            for (const auto &step : block.steps) {
                if (isNoop(step)) {
                    continue;
                }

                const auto *producer = std::exchange(previous, &step);
                const auto found = resolutions.find(step.rva);
                if (found != resolutions.end() &&
                    std::holds_alternative<BlockedImport>(found->second)) {
                    continue;
                }

                if (found != resolutions.end() &&
                    (step.isMemoryCall() || step.isDirectImportJump() ||
                     step.tableCandidate != Step::TableCandidate::None || step.registerLoad ||
                     std::holds_alternative<ExternalCallTarget>(found->second))) {
                    auto &resolution = found->second;

                    if (const auto *error = std::get_if<std::exception_ptr>(&resolution)) {
                        std::rethrow_exception(*error);
                    }

                    if (const auto *checked = std::get_if<CheckedCellCall>(&resolution)) {
                        publishCheckedCall(caller, leader, step, *checked, resolutions);
                        continue;
                    }

                    if (auto *table = std::get_if<BoundedTableCall>(&resolution)) {
                        if (table->extent().begin < table->extent().end) {
                            tableData.push_back(table->extent());
                        }
                        const auto &site =
                            caller.calls
                                .emplace(step.rva, ResolvedCallSite{caller.entry, leader, step.rva,
                                                                    step.next, *table})
                                .first->second;
                        for (const auto target : table->targets) {
                            tableSources.try_emplace(target, &site);
                            if (!schedule(target, step, resolutions)) {
                                deferred.try_emplace(target, &site);
                            }
                        }
                        continue;
                    }

                    const auto &service = std::get<ExternalCallTarget>(resolution);
                    if (mode == RecoveryMode::FunctionLift &&
                        service.binding.callback != win64::Callback::None) {
                        auto error = step.errorAtInstruction(
                            FailureCode::UnsupportedControlFlow,
                            service.descriptor.name + "!" + std::string(service.binding.name) +
                                " requires a managed process artifact or --executable");
                        if (step.flow == Flow::TailJump) {
                            service.annotate(error.context);
                            error.context.branchTarget = service.thunkRva;
                        } else if (step.isMemoryCall()) {
                            error.context.importSlot = service.slot;
                        }

                        throw error;
                    }

                    publishImport(caller, block, step, service, initializers);
                    continue;
                }

                if (step.flow == Flow::TailJump) {
                    if (found != resolutions.end()) {
                        std::rethrow_exception(std::get<std::exception_ptr>(found->second));
                    }

                    const auto target = static_cast<uint32_t>(step.relativeTarget());
                    schedule(target, step, resolutions);
                    caller.calls.emplace(
                        step.rva,
                        ResolvedCallSite{caller.entry, leader, step.rva, std::nullopt,
                                         GuestCallTarget{target, CallKind::TailJump, step.rva}});
                    continue;
                }

                CallKind kind;
                int64_t target;
                uint32_t evidence;
                if (const auto direct = step.directCallTarget()) {
                    kind = CallKind::Direct;
                    target = *direct;
                    evidence = step.rva;
                } else if (const auto local = localCalls.find(step.rva);
                           local != localCalls.end()) {
                    target = local->second.target;
                    evidence = local->second.producer;
                    kind = CallKind::RipRelativeRegister;
                } else if (step.isRegisterCall()) {
                    const auto proof = step.guardedPointerCall
                                           ? pointerTarget(step, *step.guardedPointerCall)
                                           : operands.leaCallTarget(step, producer);
                    target = proof.target;
                    evidence = proof.producer;
                    validateCallEvidence(caller.entry, caller.code, step, target);
                    kind = CallKind::RipRelativeRegister;
                } else {
                    continue;
                }

                if (target < 0 || target > UINT32_MAX) {
                    step.reject(FailureCode::InvalidCallTarget,
                                "call target outside the guest RVA space", target);
                }

                const auto address = static_cast<uint32_t>(target);
                const auto &site =
                    caller.calls
                        .emplace(step.rva,
                                 ResolvedCallSite{caller.entry, leader, step.rva, step.next,
                                                  GuestCallTarget{address, kind, evidence}})
                        .first->second;

                if (!deferred.contains(address) && !schedule(address, step, resolutions)) {
                    deferred.emplace(address, &site);
                }
            }
        } catch (InspectionError &error) {
            if (error.context.instructionRva) {
                error.context.blockRva = block.steps.front().rva;
            }

            throw;
        }

        void GroupDiscovery::resolveRegistrationOrigin(ResolvedCallSite &site,
                                                       const ResolvedCallSite &incoming) try {
            auto &proof = *std::get<ExternalCallTarget>(site.target).registration;
            if (proof.targets.contains(incoming.instruction)) {
                return;
            }

            const auto &caller = functions.at(incoming.caller);
            const auto &step = *caller.instructionContaining(incoming.instruction);
            if (incoming.table() || incoming.checkedCell() ||
                incoming.guest().kind == CallKind::RipRelativeRegister ||
                proof.targets.size() >= 4096) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "unsupported CRT registration wrapper origin");
            }

            const auto target = terminationTarget(caller, caller.graph.at(incoming.block), step,
                                                  entry.analysis.image(), *pointerInitialization,
                                                  instructions, regs);
            if (!target) {
                step.reject(FailureCode::UnsupportedControlFlow,
                            "unproven callback at caller of CRT registration wrapper");
            }

            proof.targets.emplace(incoming.instruction, *target);
            if (*target) {
                admitCallback(site, step, *target);
            }
        } catch (InspectionError &error) {
            auto &context = error.context;
            context.functionRva = incoming.caller;
            context.blockRva = incoming.block;
            context.branchTarget = site.caller;
            if (!context.sourceCall) {
                site.annotateCallbackFailure(context, {});
            }
            throw;
        }

        void GroupDiscovery::resolveForwardedRegistrations() {
            if (forwardedRegistrations.empty()) {
                return;
            }

            std::map<uint32_t, std::vector<const ResolvedCallSite *>> callers;
            for (const auto &[rva, function] : functions) {
                for (const auto &[address, call] : function.calls) {
                    for (const auto target : call.guestTargets()) {
                        callers[target].push_back(&call);
                    }
                }
            }

            for (auto *site : forwardedRegistrations) {
                for (const auto *incoming : callers[site->caller]) {
                    resolveRegistrationOrigin(*site, *incoming);
                }
            }
        }

        void GroupDiscovery::validateRegistrationOrigins() const {
            for (const auto *site : forwardedRegistrations) {
                const auto source = callbackSources.find(site->caller);
                if (site->caller != entry.rva && source == callbackSources.end() &&
                    !site->external()->registration->targets.empty()) {
                    continue;
                }

                FailureContext context;
                site->annotateFailure(context);
                if (site->caller != entry.rva) {
                    context.functionRva = site->caller;
                }
                if (source != callbackSources.end()) {
                    source->second->annotateCallbackFailure(context, site->caller);
                }

                const auto &step =
                    *functions.at(site->caller).instructionContaining(site->instruction);
                throw step.errorAtInstruction(
                    FailureCode::UnsupportedControlFlow,
                    "CRT registration wrapper requires a proven direct guest caller",
                    std::move(context));
            }
        }

        // The two SCC traversals borrow the same transfer records in opposite directions.
        std::vector<uint32_t>
        incomingFinishOrder(const std::map<uint32_t, RecoveredFunction> &functions) {
            std::set<uint32_t> seen;
            std::vector<uint32_t> order;
            for (const auto &[entry, function] : functions) {
                if (!seen.insert(entry).second) {
                    continue;
                }

                std::vector<std::pair<uint32_t, size_t>> stack{{entry, 0}};
                while (!stack.empty()) {
                    auto &[rva, index] = stack.back();
                    const auto &incoming = functions.at(rva).incoming;
                    if (index == incoming.size()) {
                        order.push_back(rva);
                        stack.pop_back();
                        continue;
                    }

                    const auto source = incoming[index++]->caller;
                    if (seen.insert(source).second) {
                        stack.emplace_back(source, 0);
                    }
                }
            }

            return order;
        }

        std::map<uint32_t, uint32_t>
        transferComponents(const std::map<uint32_t, RecoveredFunction> &functions) {
            const auto order = incomingFinishOrder(functions);
            std::map<uint32_t, uint32_t> components;
            for (auto start : llvm::reverse(order)) {
                if (!components.emplace(start, start).second) {
                    continue;
                }

                std::vector<uint32_t> pending{start};
                while (!pending.empty()) {
                    const auto rva = pending.back();
                    pending.pop_back();
                    for (const auto &[site, transfer] : functions.at(rva).calls) {
                        for (const auto target : transfer.guestTargets()) {
                            if (functions.contains(target) &&
                                components.emplace(target, start).second) {
                                pending.push_back(target);
                            }
                        }
                    }
                }
            }

            return components;
        }

        // Also classify the published portion of a group when a later dependency fails.
        const ResolvedCallSite *indexTransfers(std::map<uint32_t, RecoveredFunction> &functions) {
            bool hasTailJump = false;
            for (const auto &[caller, function] : functions) {
                for (const auto &[instruction, call] : function.calls) {
                    for (const auto rva : call.guestTargets()) {
                        const auto target = functions.find(rva);
                        if (target != functions.end()) {
                            target->second.incoming.push_back(&call);
                            hasTailJump |= call.isTailJump();
                        }
                    }
                }
            }

            if (!hasTailJump) {
                return nullptr;
            }

            const auto components = transferComponents(functions);
            const ResolvedCallSite *first = nullptr;

            for (auto &[rva, function] : functions) {
                for (auto &[site, transfer] : function.calls) {
                    if (!transfer.isTailJump() || transfer.external()) {
                        continue;
                    }

                    auto &target = std::get<GuestCallTarget>(transfer.target);
                    const auto component = components.find(target.rva);
                    if (component == components.end() || component->second != components.at(rva)) {
                        continue;
                    }

                    target.recursiveTail = true;

                    if (!first) {
                        first = &transfer;
                    }
                }
            }

            return first;
        }

        void checkCellReturns(const std::map<uint32_t, RecoveredFunction> &functions,
                              const RecoveredFunction &caller, const ResolvedCallSite &site) {
            const auto *instruction = caller.instructionContaining(site.instruction);
            if (!instruction || instruction->rva != site.instruction ||
                site.guestTargets().empty()) {
                throw atRva(FailureCode::LiftingInternal, site.instruction,
                            "missing checked call instruction or targets");
            }

            const auto &step = *instruction;
            bool returns = false;
            for (const auto target : site.guestTargets()) {
                const auto body = functions.find(target);
                if (body == functions.end() ||
                    body->second.origin != RecoveryOrigin::UnwindBacked ||
                    !body->second.graph.contains(target) ||
                    body->second.graph.at(target).steps.empty()) {
                    step.reject(FailureCode::LiftingInternal, "missing checked call body", target);
                }

                returns |= body->second.mayReturn;
            }

            const auto *next = caller.instructionContaining(step.next);
            if (site.continuation != step.next ||
                step.flow != (returns ? Flow::Fallthrough : Flow::TerminalCall) ||
                (returns && (!next || next->rva != step.next))) {
                step.reject(FailureCode::LiftingInternal, "inconsistent checked call continuation");
            }
        }

        // Every returning arm must reach a decoded continuation. A terminal
        // CALL never resumed its next PC. Reaching it would be a recovery defect.
        void GroupDiscovery::checkDispatchReturns() const {
            for (const auto &[rva, caller] : functions) {
                for (const auto &[instruction, site] : caller.calls) {
                    if (site.checkedCell()) {
                        checkCellReturns(functions, caller, site);
                        continue;
                    }

                    const auto *table = site.table();
                    const auto *step = caller.instructionContaining(instruction);
                    if (!table || !step || step->flow != Flow::TerminalCall) {
                        continue;
                    }

                    for (const auto target : table->targets) {
                        const auto callee = functions.find(target);

                        if (callee == functions.end() || !callee->second.mayReturn) {
                            continue;
                        }

                        auto error = step->errorAtInstruction(
                            FailureCode::LiftingInternal,
                            "terminal bounded call admits a returning target at " + hex(target));

                        if (rva != entry.rva) {
                            error.context.functionRva = rva;
                        }

                        site.annotateFailure(error.context);
                        error.context.tableTargetRva = target;
                        throw error;
                    }
                }
            }
        }

        void GroupDiscovery::recheckSavedCall(const SavedSite &site) {
            const auto &body = staging.at(site.caller);
            // A failed ordinary binding has no certificate to recheck. A
            // diagnostic fallthrough must not mask its original IAT error.
            if (body.failure || !body.registerOrder.contains(site.instruction)) {
                return;
            }

            const auto &call = body.cfg.steps().at(site.instruction);
            if (savedImport(body, call, site.earlierRegisters) != site.evidence) {
                call.reject(FailureCode::UnsupportedControlFlow,
                            "saved import changed after discovery", {}, site.evidence.slot);
            }

            const auto *origins = inputs.origins(site.caller);
            if (!origins) {
                call.reject(FailureCode::UnsupportedControlFlow, "unproved saved import activation",
                            {}, site.evidence.slot);
            }

            savedOrigins.try_emplace(site.caller, site.instruction, origins->size());
        }

        void GroupDiscovery::recheckSavedCalls() {
            // Recompute on the settled graph in discovery order. No later
            // register import can justify an earlier one through a backedge.
            for (const auto &site : savedSites) {
                try {
                    recheckSavedCall(site);
                } catch (const InspectionError &) {
                    savedRefusals.sites.emplace(site.instruction, std::current_exception());
                    lostSavedProof = true;
                    break;
                }
            }

            savedSites.clear();
        }

        void GroupDiscovery::recheckLocalCalls() {
            // All ordinary predecessors are now known, including resumed calls,
            // table backedges and restored branches. Partition moves decoded Steps.
            for (auto &[site, candidate] : localCalls) {
                try {
                    proveCell(candidate, staging.at(candidate.caller).cfg.steps().at(site));
                } catch (const InspectionError &error) {
                    refusals.sites.emplace(site, error.what());
                    lostLocalProof = true;
                }
            }
        }

        void GroupDiscovery::run() {
            stage(entry.rva, entry.code);
            pending.insert(entry.rva);
            discoverReturns();
            recheckSavedCalls();
            recheckLocalCalls();

            if (lostLocalProof || lostSavedProof) {
                return;
            }

            while (!pending.empty()) {
                const auto rva = pending.extract(pending.begin()).value();
                auto staged = staging.extract(rva);
                auto &state = staged.mapped();
                state.validateInputs();
                auto &function =
                    functions.try_emplace(rva, rva, RecoveryOrigin::UnwindBacked, state.code)
                        .first->second;

                try {
                    if (state.failure) {
                        std::rethrow_exception(state.failure);
                    }

                    function.mayReturn = state.mayReturn;
                    function.graph = state.cfg.finish();

                    for (const auto &[site, error] : state.loopFailures) {
                        state.resolutions.at(site) = error;
                    }

                    InitializerRecovery initializers;
                    for (const auto &[leader, block] : function.graph) {
                        scanCalls(function, block, state.resolutions, initializers);
                    }

                    // Give a register CALL or table JMP its more specific proof diagnostic first.
                    if (rva == entry.rva) {
                        if (const auto write = firstLoaderWrite(rva, function.code)) {
                            throw atRva(FailureCode::ImageMemory, rva,
                                        "function overlaps loader-written bytes at " + hex(*write));
                        }
                    }
                } catch (InspectionError &error) {
                    if (rva != entry.rva) {
                        error.context.functionRva = rva;
                    }

                    const auto indirect = tableSources.find(rva);
                    if (!error.context.sourceCall && indirect != tableSources.end()) {
                        indirect->second->annotateTableFailure(error.context, rva);
                    }
                    const auto source = callbackSources.find(rva);
                    if (!error.context.sourceCall && source != callbackSources.end()) {
                        source->second->annotateCallbackFailure(error.context, rva);
                    }
                    throw;
                }

                if (pending.empty()) {
                    resolveForwardedRegistrations();
                }

                // Independent callbacks can stage additional bodies during publication.
                discoverReturns();
                recheckSavedCalls();
                if (lostSavedProof) {
                    return;
                }
            }

            validateRegistrationOrigins();

            if (!deferred.empty()) {
                std::vector<RvaRange> thunks;
                for (const auto start : thunkStarts) {
                    thunks.push_back({start, uint64_t(start) + amd64ImportThunkSize});
                }
                tableData = mergeRanges(std::move(tableData));
                recoverLeaves(entry, functions, deferred, functionRanges(), thunks,
                              loaderWrittenRanges(), tableData, dis, instructions, regs);
            }

            checkDispatchReturns();

            for (const auto &[rva, site] : callbackSources) {
                functions.at(rva).callbackSource = site;
            }
        }
    } // namespace

    void ExternalCallTarget::annotate(FailureContext &context) const {
        context.importSlot = slot;
        context.importDll = descriptor.name;
        context.importSymbol = std::string(binding.name);
    }

    void ResolvedCallSite::annotateFailure(FailureContext &context) const {
        if (const auto *import = external()) {
            context.blockRva = block;
            if (isTailJump()) {
                context.branchTarget = import->thunkRva;
            }
            import->annotate(context);
        } else if (const auto *bounded = table()) {
            context.blockRva = block;
            bounded->annotate(context);
        }
    }

    void ResolvedCallSite::annotateCallbackFailure(FailureContext &context,
                                                   std::optional<uint32_t> targetRva) const {
        if (external()->registration) {
            context.terminationTargetRva = targetRva;
        } else {
            context.initializerTargetRva = targetRva;
        }

        context.sourceCall = CallLocation{caller, instruction};

        // A nested tail owns its operand evidence, including an unrepresentable slot.
        if (!context.importSlot && (!context.tailJump || context.instructionRva == instruction)) {
            external()->annotate(context);
        }
    }

    const win64::ServiceBinding *findService(std::span<const win64::ServiceBinding> services,
                                             const Import &descriptor, const Symbol &symbol) {
        const auto binding = std::ranges::find_if(services, [&](const auto &service) {
            return service.dll == descriptor.normalizedName && service.name == symbol.name;
        });

        return binding == services.end() ? nullptr : &*binding;
    }

    ValidatedEntry::ValidatedEntry(const AnalyzedImage &analysis, uint32_t rva, MappedRange code,
                                   RelocationIndex &&relocations)
        : analysis(analysis), rva(rva), code(code), relocations(std::move(relocations)) {}

    ValidatedEntry validateEntry(const AnalyzedImage &analysis, uint32_t rva) {
        auto location = entryLocation(analysis.image(), rva);
        return withLocation(analysis.image(), location, FailureCode::EntryInternal, [&] {
            const auto &module = analysis.module();
            if (module.dll) {
                throw atRva(FailureCode::DllLift, rva, "DLL lifting is unsupported");
            }

            RelocationIndex relocations(module.relocations);
            auto code = validateFunction(analysis, rva, relocations, location);
            if (!code) {
                throw atRva(FailureCode::InvalidEntry, rva, invalidFunctionStart);
            }

            return ValidatedEntry{analysis, rva, code->code, std::move(relocations)};
        });
    }

    uint64_t validateGuestBase(const ValidatedEntry &entry, std::optional<uint64_t> requested) {
        const auto &source = entry.analysis.image();
        const auto location = entryLocation(source, entry.rva, entry.code);
        return withLocation(source, location, FailureCode::EntryInternal, [&] {
            const auto &module = source.module();
            const auto guestBase = requested.value_or(module.imageBase);
            if (module.relocationsStripped && guestBase != module.imageBase) {
                throw atRva(FailureCode::ImageMemory, entry.rva,
                            "base relocations are stripped: selected guest base " + hex(guestBase) +
                                " differs from preferred image base " + hex(module.imageBase));
            }

            for (const auto &section : module.sections) {
                if (section.virtualSize &&
                    !GuestRange::fromOffset({guestBase}, section.rva, section.virtualSize)) {
                    throw atRva(FailureCode::ImageMemory, entry.rva,
                                "selected guest load base overflows section " + section.name);
                }
            }

            return guestBase;
        });
    }

    const Step *RecoveredFunction::instructionContaining(uint32_t rva) const {
        const auto after = graph.upper_bound(rva);
        if (after == graph.begin()) {
            return nullptr;
        }

        const auto &steps = std::prev(after)->second.steps;
        const auto it = std::partition_point(steps.begin(), steps.end(),
                                             [rva](const Step &s) { return s.next <= rva; });
        return it == steps.end() ? nullptr : &*it;
    }

    const ResolvedCallSite *RecoveredFunction::callAt(uint32_t instructionRva) const {
        const auto found = calls.find(instructionRva);
        return found == calls.end() ? nullptr : &found->second;
    }

    struct RecoveredFunctionGroup::Decoder {
        explicit Decoder(uint32_t rva);

        const Triple guestTriple{"x86_64-pc-windows-msvc"};
        std::unique_ptr<MCRegisterInfo> regs;
        std::unique_ptr<MCInstrInfo> instructions;
        std::unique_ptr<MCSubtargetInfo> sub;
        // LLVM's assembly info borrows options, and the disassembler borrows the MC context.
        const MCTargetOptions options;
        std::unique_ptr<MCAsmInfo> assembly;
        std::optional<MCContext> context;
        std::unique_ptr<MCDisassembler> dis;
    };

    RecoveredFunctionGroup::Decoder::Decoder(uint32_t rva) {
        // LLVM registry writes must finish before another lift looks up its decoder.
        static std::once_flag registerAmd64;
        std::call_once(registerAmd64, [] {
            LLVMInitializeX86TargetInfo();
            LLVMInitializeX86TargetMC();
            LLVMInitializeX86Disassembler();
        });

        std::string error;
        const auto *target = TargetRegistry::lookupTarget(guestTriple, error);

        if (!target) {
            throw atRva(FailureCode::BackendSetup, rva, error);
        }

        regs.reset(target->createMCRegInfo(guestTriple));
        instructions.reset(target->createMCInstrInfo());
        sub.reset(target->createMCSubtargetInfo(guestTriple, "generic", ""));

        if (!regs || !instructions || !sub) {
            throw atRva(FailureCode::BackendSetup, rva, "AMD64 decoder metadata unavailable");
        }

        assembly = createAsmInfo(*target, *regs, guestTriple, options);

        if (!assembly) {
            throw atRva(FailureCode::BackendSetup, rva, "AMD64 assembly information unavailable");
        }

        context.emplace(guestTriple, *assembly, *regs, *sub);
        dis.reset(target->createMCDisassembler(*sub, *context));

        if (!dis) {
            throw atRva(FailureCode::BackendSetup, rva, "AMD64 disassembler unavailable");
        }
    }

    RecoveredFunctionGroup::RecoveredFunctionGroup(const AnalyzedImage &analysis, uint32_t rva)
        : RecoveredFunctionGroup(validateEntry(analysis, rva)) {}

    RecoveredFunctionGroup::RecoveredFunctionGroup(
        const ValidatedEntry &entry, std::span<const win64::ServiceBinding> services,
        llvm::function_ref<void(const RecoveredFunctionGroup &, const InspectionError &)> onFailure,
        RecoveryMode mode, ImportBindingObserver onImportBinding,
        std::optional<CheckedCallExperiment> experiment)
        : source(entry.analysis.image()), entryRva(entry.rva), observing(experiment.has_value()) {
        const auto location = entryLocation(source, entryRva, entry.code);
        withLocation(source, location, FailureCode::LiftingInternal, [&] {
            if (observing && (mode != RecoveryMode::PeEntry || !entryRva ||
                              entryRva != source.module().entryPoint)) {
                throw atRva(FailureCode::UnsupportedControlFlow, entryRva,
                            "checked call experiment requires the managed PE entry");
            }

            decoder = std::make_unique<Decoder>(entryRva);
            // The observer runs synchronously against the settled path. Only observational
            // clients need a final replay to avoid duplicate or superseded notifications.
            bool notify = false;
            unsigned retries = 0;
            LocalRefusals localRefusals;
            SavedRefusals savedRefusals;
            try {
                for (;;) {
                    // Previous discovery indices die before the records they borrow.
                    recovered.clear();
                    CallInputAnalysis inputs(entryRva, revoked,
                                             retries < CallInputAnalysis::maxRetries);
                    GroupDiscovery discovery(entry, services, recovered, *decoder->dis,
                                             *decoder->instructions, *decoder->regs, mode,
                                             notify ? onImportBinding : nullptr, inputs,
                                             localRefusals, savedRefusals, experiment);
                    std::exception_ptr failure;
                    try {
                        discovery.run();
                    } catch (const InspectionError &) {
                        failure = std::current_exception();
                    }

                    if (!discovery.validateAttempt(retries)) {
                        continue;
                    }

                    if (onImportBinding && !notify) {
                        notify = true;
                        continue;
                    }

                    if (failure) {
                        std::rethrow_exception(failure);
                    }

                    break;
                }
            } catch (const InspectionError &error) {
                if (onFailure) {
                    indexTransfers(recovered);
                    onFailure(*this, error);
                }

                throw;
            }

            if (const auto *cycle = indexTransfers(recovered)) {
                const auto &function = recovered.at(cycle->caller);
                try {
                    function.instructionContaining(cycle->instruction)
                        ->reject(FailureCode::UnsupportedControlFlow,
                                 "recursive cross-function tail transfer", cycle->guest().rva);
                } catch (InspectionError &failure) {
                    failure.context.functionRva = cycle->caller;
                    failure.context.blockRva = cycle->block;

                    if (onFailure) {
                        onFailure(*this, failure);
                    }

                    throw;
                }
            }
        });
    }

    RecoveredFunctionGroup::~RecoveredFunctionGroup() = default;

    const MCRegisterInfo &RecoveredFunctionGroup::registers() const & { return *decoder->regs; }

    std::set<std::pair<std::string_view, std::string_view>>
    RecoveredFunctionGroup::requiredImports() const & {
        std::set<std::pair<std::string_view, std::string_view>> names;

        for (const auto &[rva, function] : recovered) {
            for (const auto &[site, call] : function.calls) {
                if (const auto *service = call.external()) {
                    names.emplace(service->binding.dll, service->binding.name);
                }
            }
        }

        return names;
    }

    bool RecoveredFunctionGroup::returnsFrom(const RecoveredFunction &owner,
                                             const GuestBlock &block) const {
        if (block.exit != Flow::TailJump) {
            return block.exit == Flow::Return;
        }

        const auto &site = *owner.callAt(block.steps.back().rva);
        if (const auto *external = site.external()) {
            return external->binding.control == win64::Control::Returns;
        }

        return function(site.guest().rva).mayReturn;
    }

    void RecoveredFunctionGroup::annotateFailure(InspectionError &failure) const {
        addLocation(failure, source, entryLocation(source, entryRva, function(entryRva).code));
        const auto instruction = failure.context.instructionRva;

        if (!instruction) {
            return;
        }

        const auto found = std::ranges::find_if(recovered, [instruction](const auto &entry) {
            return entry.second.instructionContaining(*instruction) != nullptr;
        });

        if (found == recovered.end()) {
            return;
        }

        const auto &[rva, owner] = *found;
        auto &context = failure.context;

        if (const auto *site = owner.callAt(*instruction)) {
            site->annotateFailure(context);
        }

        if (rva == entryRva) {
            return;
        }

        context.functionRva = rva;

        if (context.sourceCall) {
            return;
        }

        for (const auto *incoming : owner.incoming) {
            if (incoming->table()) {
                incoming->annotateTableFailure(context, rva);
                return;
            }
        }

        if (const auto *sourceSite = owner.callbackSource) {
            sourceSite->annotateCallbackFailure(context, rva);
        } else if (owner.origin == RecoveryOrigin::InferredLeaf && !owner.incoming.empty()) {
            const auto &site = *owner.incoming.front();
            context.sourceCall = CallLocation{site.caller, site.instruction};
        }
    }
} // namespace forge::x86
