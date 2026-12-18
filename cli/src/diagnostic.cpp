#include "diagnostic.h"
#include "lift/lift.h"
#include "lift/operands.h"
#include "pe/image.h"
#include "report.h"
#include "tls_report.h"

#include "llvm/Support/JSON.h"

#include <utility>

namespace forge {
    namespace {
        // A cursor proof names its cell and load before its array span validates.
        void printTableEvidence(const FailureContext &context, llvm::raw_ostream &err) {
            if (context.tableFirstRva) {
                err << " (guest pointer range [" << hex(*context.tableFirstRva) << ", "
                    << hex(*context.tableLastRva) << "), load at " << hex(*context.pointerLoadRva);
            } else if (context.cursorCellRva) {
                err << " (guest cursor cell " << hex(*context.cursorCellRva);

                if (context.pointerLoadRva) {
                    err << ", load at " << hex(*context.pointerLoadRva);
                }
            } else {
                err << " (guest pointer table " << hex(*context.tableHeaderRva);
            }

            if (context.cursorCellRva && context.tableFirstRva) {
                err << ", cursor cell " << hex(*context.cursorCellRva);
            }

            if (context.terminatorRva) {
                err << ", terminator " << hex(*context.terminatorRva);
            }

            if (context.nextPointerLoadRva) {
                err << ", next load at " << hex(*context.nextPointerLoadRva);
            }

            if (context.tableTargetRva) {
                err << ", target " << hex(*context.tableTargetRva);
            }

            err << ")";
        }
    } // namespace

    void printFailure(const InspectionError &error, const fs::path &input, llvm::raw_ostream &err) {
        const auto prefix = failureKind(error.kind).legacy;

        if (prefix != "forge") {
            err << input.string() << ": ";
        }

        err << prefix << ": " << error.what();

        const auto callee = error.context.functionRva;
        const auto site = error.context.sourceCall;
        if (error.context.tableHeaderRva || error.context.tableFirstRva ||
            error.context.cursorCellRva) {
            printTableEvidence(error.context, err);

            if (site && site->instruction != error.context.instructionRva) {
                err << " (reached from call at " << hex(site->instruction) << " in "
                    << hex(site->caller) << ")";
            }
        } else if (site && error.context.initializerTargetRva) {
            err << " (initializer " << hex(*error.context.initializerTargetRva) << " from call at "
                << hex(site->instruction) << " in " << hex(site->caller) << ")";
        } else if (site && error.context.terminationTargetRva) {
            err << " (termination callback " << hex(*error.context.terminationTargetRva)
                << " from registration at " << hex(site->instruction) << " in " << hex(site->caller)
                << ")";
        } else if (site && callee && error.context.branchTarget == site->caller &&
                   error.context.importSlot) {
            err << " (function " << hex(*callee) << " calls " << hex(site->caller) << ", import "
                << error.context.importDll << "!" << error.context.importSymbol << " at "
                << hex(site->instruction) << ")";
        } else if (site && callee) {
            err << " (function " << hex(*callee) << " reached from call at "
                << hex(site->instruction) << " in " << hex(site->caller) << ")";
        }

        err << '\n';
    }

    namespace {
        llvm::json::Object failureFields(const FailureContext &context, const fs::path &input) {
            const auto &source = context.input.empty() ? input : context.input;
            llvm::json::Object fields{{"input", llvm::json::fixUTF8(source.native())}};

            if (context.blockRva) {
                fields["block_rva"] = hex(*context.blockRva);
            }

            if (context.functionRva) {
                fields["function_rva"] = hex(*context.functionRva);
            }

            if (const auto site = context.sourceCall) {
                fields["caller_rva"] = hex(site->caller);
                fields["call_site_rva"] = hex(site->instruction);
            }

            if (context.tableHeaderRva) {
                fields["table_header_rva"] = hex(*context.tableHeaderRva);
            }
            if (context.tableFirstRva) {
                fields["table_first_rva"] = hex(*context.tableFirstRva);
                fields["table_last_rva"] = hex(*context.tableLastRva);
            }

            // A cursor proof can name its load before its array span validates.
            if (context.pointerLoadRva) {
                fields["pointer_load_rva"] = hex(*context.pointerLoadRva);
            }

            if (context.cursorCellRva) {
                fields["cursor_cell_rva"] = hex(*context.cursorCellRva);
            }

            if (context.terminatorRva) {
                fields["terminator_rva"] = hex(*context.terminatorRva);
            }

            if (context.nextPointerLoadRva) {
                fields["next_pointer_load_rva"] = hex(*context.nextPointerLoadRva);
            }

            if (context.tableTargetRva) {
                fields["table_target_rva"] = hex(*context.tableTargetRva);
            }
            if (context.initializerTargetRva) {
                fields["initializer_target_rva"] = hex(*context.initializerTargetRva);
            }

            if (context.terminationTargetRva) {
                fields["termination_target_rva"] = hex(*context.terminationTargetRva);
            }

            if (context.branchTarget) {
                fields["branch_target"] = *context.branchTarget;
            }

            if (context.importSlot) {
                fields["iat_slot_rva"] = hex(*context.importSlot);
            }

            if (context.importOwnership) {
                fields["import_descriptor_rva"] = hex(context.importOwnership->descriptorRva);
                fields["import_ownership_reason"] = context.importOwnership->reason;
            }

            if (!context.importDll.empty()) {
                fields["import_dll"] = context.importDll;
            }

            if (!context.importSymbol.empty()) {
                fields["import_symbol"] = context.importSymbol;
            }

            if (!context.output.empty()) {
                fields["output"] = llvm::json::fixUTF8(context.output.native());
            }

            if (context.endRva) {
                fields["end_rva"] = hex(*context.endRva);
            }

            if (context.instructionRva) {
                fields["instruction_rva"] = hex(*context.instructionRva);
            }

            if (context.fileOffset) {
                fields["file_offset"] = *context.fileOffset;
            }

            if (!context.architecture.empty()) {
                fields["architecture"] = llvm::json::fixUTF8(context.architecture);
            }

            if (!context.opcode.empty()) {
                fields["opcode"] = context.opcode;
            }

            if (!context.bytes.empty()) {
                fields["bytes"] = context.bytes;
            }

            return fields;
        }

        void writeFailure(const InspectionError &error, llvm::json::Object fields,
                          llvm::raw_ostream &out) {
            const auto &kind = failureKind(error.kind);
            out << llvm::json::Value(
                       llvm::json::Object{{"schema_version", 1},
                                          {"stage", kind.stage},
                                          {"category", kind.category},
                                          {"code", kind.code},
                                          {"message", llvm::json::fixUTF8(error.what())},
                                          {"context", std::move(fields)}})
                << '\n';
        }

        llvm::json::Object cSpecificHandlerJson(const CSpecificHandler &handler) {
            llvm::json::Object fields{{"dll", llvm::json::fixUTF8(handler.dll)},
                                      {"symbol", "__C_specific_handler"},
                                      {"iat_slot_rva", hex(handler.iatSlotRva)},
                                      {"scope_table_rva", hex(handler.tableRva)},
                                      {"limitation", handler.limitation}};
            if (handler.count) {
                fields["scope_count"] = *handler.count;
            }

            if (handler.scope) {
                const auto &scope = *handler.scope;
                fields["scope"] = llvm::json::Object{{"begin_rva", hex(scope.beginRva)},
                                                     {"end_rva", hex(scope.endRva)},
                                                     {"filter_rva", hex(scope.filterRva)},
                                                     {"continuation_rva", hex(scope.jumpRva)}};
            }

            return fields;
        }

        void addLoaderFields(llvm::json::Object &fields, const ExecutableReadiness &readiness) {
            if (readiness.tls) {
                auto tls = tlsJson(*readiness.tls);
                tls["limitation"] = "PE TLS initialization and loader callbacks are unsupported";
                fields["tls"] = std::move(tls);
            }

            if (readiness.entryHandlerUnwindRva) {
                llvm::json::Object handler{{"unwind_rva", hex(*readiness.entryHandlerUnwindRva)}};
                if (readiness.entryHandlerRva) {
                    handler["handler_rva"] = hex(*readiness.entryHandlerRva);
                }
                if (readiness.entryCHandler) {
                    handler["c_specific_handler"] = cSpecificHandlerJson(*readiness.entryCHandler);
                } else if (!readiness.entryHandlerError.empty()) {
                    handler["analysis_error"] = llvm::json::fixUTF8(readiness.entryHandlerError);
                }
                fields["entry_unwind_handler"] = std::move(handler);
            }

            if (!readiness.importInventoryError.empty()) {
                fields["load_imports_error"] = llvm::json::fixUTF8(readiness.importInventoryError);
                return;
            }

            llvm::json::Array directories;
            for (const auto &directory : readiness.loadImports) {
                llvm::json::Array slots;
                for (const auto &slot : directory.slots) {
                    slots.emplace_back(
                        llvm::json::Object{{"name", llvm::json::fixUTF8(slot.name)},
                                           {"iat_slot_rva", hex(slot.iatRva)},
                                           {"catalogued_service", slot.hasService},
                                           {"catalogued_data_export", slot.hasDataExport}});
                }
                directories.emplace_back(
                    llvm::json::Object{{"dll", llvm::json::fixUTF8(directory.dll)},
                                       {"descriptor_rva", hex(directory.descriptorRva)},
                                       {"delayed", directory.delayed},
                                       {"bound", directory.bound},
                                       {"symbols", std::move(slots)}});
            }
            fields["load_imports"] = std::move(directories);
        }

        llvm::StringRef predicateName(x86::BranchPredicate predicate) {
            switch (predicate) {
            case x86::BranchPredicate::Equal:
                return "equal";
            case x86::BranchPredicate::NotEqual:
                return "not_equal";
            case x86::BranchPredicate::SignedLE:
                return "signed_le";
            }
            llvm_unreachable("invalid branch predicate");
        }

        llvm::json::Object inputRow(const x86::CallInputProof &input, unsigned width,
                                    uint64_t value) {
            llvm::json::Array origins;
            for (const auto &origin : input.origins) {
                llvm::json::Array definitions;
                for (auto rva : origin.definitions) {
                    definitions.emplace_back(hex(rva));
                }

                origins.emplace_back(
                    llvm::json::Object{{"caller_rva", hex(origin.caller)},
                                       {"instruction_rva", hex(origin.instruction)},
                                       {"definitions", std::move(definitions)}});
            }

            return llvm::json::Object{{"register", x86::registerName(input.reg)},
                                      {"width", width},
                                      {"value", hex(value)},
                                      {"guest_calls", std::move(origins)}};
        }

        llvm::json::Array branchRows(const std::vector<ExecutableBranch> &branches) {
            llvm::json::Array rows;
            for (const auto &site : branches) {
                const auto &proof = site.proof;
                llvm::json::Array definitions;
                for (const auto &source : proof.definitions) {
                    llvm::json::Object item{{"instruction_rva", hex(source.instruction)}};
                    if (source.pointerSlot) {
                        item["dir64_slot_rva"] = hex(*source.pointerSlot);
                    }

                    if (source.imageRva) {
                        item["image_rva"] = hex(*source.imageRva);
                    }

                    definitions.emplace_back(std::move(item));
                }

                llvm::json::Object row{{"function_rva", hex(site.function)},
                                       {"instruction_rva", hex(site.instruction)},
                                       {"bytes", site.bytes},
                                       {"compare_rva", hex(proof.compare)},
                                       {"width", proof.width},
                                       {"predicate", predicateName(proof.predicate)},
                                       {"lhs", hex(proof.lhs)},
                                       {"rhs", hex(proof.rhs)},
                                       {"taken", proof.taken},
                                       {"target_rva", hex(site.taken)},
                                       {"fallthrough_rva", hex(site.fallthrough)},
                                       {"definitions", std::move(definitions)}};
                if (proof.input) {
                    row["incoming"] = inputRow(*proof.input, proof.width, proof.lhs);
                    row["selected_rva"] = hex(proof.taken ? site.taken : site.fallthrough);
                    row["omitted_rva"] = hex(proof.taken ? site.fallthrough : site.taken);
                }

                rows.emplace_back(std::move(row));
            }

            return rows;
        }

        llvm::json::Object transferRow(uint32_t caller, uint32_t instruction,
                                       std::optional<uint32_t> target) {
            return llvm::json::Object{{"caller_rva", hex(caller)},
                                      {"instruction_rva", hex(instruction)},
                                      {"target_rva", target ? llvm::json::Value(hex(*target))
                                                            : llvm::json::Value(nullptr)}};
        }

        // The comparison Forge emits for a call through a writable local pointer cell.
        // These rows are recovery evidence. They never report a fault that a run observed,
        // and a run's control fault names neither the site nor the live value.
        constexpr llvm::StringLiteral cellMismatchFault = "FORGE_RT_FAULT_CONTROL";

        llvm::StringRef admissionName(x86::CellAdmission basis) {
            switch (basis) {
            case x86::CellAdmission::PrefixProof:
                return "prefix-proof";
            case x86::CellAdmission::GuardedInitialTarget:
                return "guarded-initial-target";
            }

            llvm_unreachable("unknown cell admission");
        }

        llvm::json::Object writableCellRow(const ExecutableWritableCell &cell, uint32_t expected) {
            const bool proved = cell.basis == x86::CellAdmission::PrefixProof;
            llvm::json::Object guard{{"evidence", "static"},
                                     {"expected_target_rva", hex(expected)},
                                     {"mismatch_fault", cellMismatchFault}};

            return llvm::json::Object{{"cell_rva", hex(cell.cellRva)},
                                      {"producer_rva", hex(cell.producerRva)},
                                      {"admission", admissionName(cell.basis)},
                                      {"cell_value_proved", proved},
                                      {"guard", std::move(guard)}};
        }

        void printWritableCell(const ExecutableWritableCell &cell, uint32_t expected,
                               llvm::raw_ostream &out) {
            out << "    through writable cell " << hex(cell.cellRva) << " loaded at "
                << hex(cell.producerRva) << ": ";

            if (cell.basis == x86::CellAdmission::PrefixProof) {
                out << "prefix proof, cell value proved";
            } else {
                out << "guarded initial target, cell value not proved";
            }

            out << "; static guard expects " << hex(expected) << ", any other value raises "
                << cellMismatchFault;

            if (cell.basis == x86::CellAdmission::GuardedInitialTarget) {
                out << " where Windows would call it";
            }

            out << '\n';
        }

        llvm::json::Array tailRows(const std::vector<ExecutableTailTransfer> &transfers) {
            llvm::json::Array rows;
            for (const auto &edge : transfers) {
                auto row = transferRow(edge.callerRva, edge.instructionRva, edge.targetRva);
                if (const auto &service = edge.imported) {
                    row["iat_slot_rva"] = hex(service->slot);
                    row["import_dll"] = service->dll;
                    row["import_symbol"] = service->name;
                }

                rows.emplace_back(std::move(row));
            }

            return rows;
        }

        void addReadinessFields(llvm::json::Object &fields, const ExecutableReadiness &readiness) {
            if (!readiness.architecture.empty()) {
                fields["architecture"] = readiness.architecture;
            }

            if (readiness.entryRva) {
                fields["entry_rva"] = hex(*readiness.entryRva);
                addLoaderFields(fields, readiness);
            }

            fields["entry_recovered"] = readiness.entryRecovered;
            fields["recovery_complete"] = readiness.recoveryComplete;
            llvm::json::Array unresolved;

            if (!readiness.branches.empty()) {
                fields["branch_proofs"] = branchRows(readiness.branches);
            }

            if (!readiness.revokedBranches.empty()) {
                llvm::json::Array revoked;
                for (const auto &d : readiness.revokedBranches) {
                    llvm::json::Object row{{"function_rva", hex(d.function)},
                                           {"instruction_rva", hex(d.branch)},
                                           {"compare_rva", hex(d.compare)},
                                           {"selected_rva", hex(d.selected)},
                                           {"restored_rva", hex(d.restored)},
                                           {"reason", d.reason},
                                           {"incoming", inputRow(d.input, d.width, d.value)}};
                    if (d.cause) {
                        row["source_caller_rva"] = hex(d.cause->caller);
                        row["source_instruction_rva"] = hex(d.cause->instruction);
                    }

                    revoked.emplace_back(std::move(row));
                }
                fields["revoked_branch_proofs"] = std::move(revoked);
            }

            fields["tail_transfers"] = tailRows(readiness.tailTransfers);
            const auto importRows = [](const std::vector<ExecutableImport> &services) {
                llvm::json::Array rows;
                for (const auto &service : services) {
                    rows.emplace_back(
                        llvm::json::Object{{"dll", service.dll}, {"name", service.name}});
                }

                return rows;
            };

            for (const auto &site : readiness.unresolvedCalls) {
                llvm::json::Object call{{"caller_rva", hex(site.callerRva)},
                                        {"instruction_rva", hex(site.instructionRva)}};

                if (site.targetRva && std::in_range<uint32_t>(*site.targetRva)) {
                    const auto target = static_cast<uint32_t>(*site.targetRva);
                    call["target_rva"] = hex(target);

                    if (site.writableCell) {
                        call["writable_cell"] = writableCellRow(*site.writableCell, target);
                    }
                } else if (site.targetRva) {
                    call["branch_target"] = *site.targetRva;
                }

                unresolved.emplace_back(std::move(call));
            }

            llvm::json::Array calls;
            for (const auto &call : readiness.calls) {
                auto row = transferRow(call.callerRva, call.instructionRva, call.targetRva);

                if (call.writableCell) {
                    row["writable_cell"] = writableCellRow(*call.writableCell, call.targetRva);
                }

                calls.emplace_back(std::move(row));
            }

            fields["calls"] = std::move(calls);
            fields["imports"] = importRows(readiness.imports);
            fields["execution_imports"] = importRows(readiness.executionImports);
            fields["unresolved_calls"] = std::move(unresolved);

            const auto tableRows = [](const auto &sites) {
                llvm::json::Array tables;
                for (const auto &table : sites) {
                    llvm::json::Array targets;
                    for (const auto rva : table.initialTargetRvas) {
                        targets.emplace_back(hex(rva));
                    }
                    llvm::json::Object row{{"caller_rva", hex(table.callerRva)},
                                           {"instruction_rva", hex(table.instructionRva)},
                                           {"first_rva", hex(table.firstRva)},
                                           {"last_rva", hex(table.lastRva)},
                                           {"initial_target_rvas", std::move(targets)}};
                    const std::pair<llvm::StringRef, std::optional<uint32_t>> evidence[] = {
                        {"pointer_load_rva", table.pointerLoadRva},
                        {"cursor_cell_rva", table.cursorCellRva},
                        {"terminator_rva", table.terminatorRva},
                        {"next_pointer_load_rva", table.nextPointerLoadRva}};

                    for (const auto &[key, rva] : evidence) {
                        if (rva) {
                            row[key] = hex(*rva);
                        }
                    }

                    tables.emplace_back(std::move(row));
                }
                return tables;
            };
            if (!readiness.initializerTables.empty()) {
                fields["initializer_tables"] = tableRows(readiness.initializerTables);
            }
            if (!readiness.boundedCalls.empty()) {
                fields["bounded_calls"] = tableRows(readiness.boundedCalls);
            }
        }

        void printEntryHandler(const ExecutableReadiness &readiness, llvm::raw_ostream &out) {
            if (!readiness.entryHandlerUnwindRva) {
                return;
            }

            out << "  entry declares exception or termination handler, unwind RVA "
                << hex(*readiness.entryHandlerUnwindRva);
            if (readiness.entryHandlerRva) {
                out << ", handler RVA " << hex(*readiness.entryHandlerRva);
            }
            out << '\n';

            if (!readiness.entryHandlerError.empty()) {
                out << "    " << readiness.entryHandlerError << '\n';
            }

            if (readiness.entryCHandler) {
                const auto &handler = *readiness.entryCHandler;
                out << "    " << handler.dll << "!__C_specific_handler, IAT slot "
                    << hex(handler.iatSlotRva) << ", scope table " << hex(handler.tableRva) << '\n';
                if (handler.scope) {
                    const auto &scope = *handler.scope;
                    out << "    protected [" << hex(scope.beginRva) << ", " << hex(scope.endRva)
                        << "), filter " << hex(scope.filterRva) << ", continuation "
                        << hex(scope.jumpRva) << '\n';
                }
                out << "    " << handler.limitation << '\n';
            }
        }

        void printLoaderRequirements(const ExecutableReadiness &readiness, llvm::raw_ostream &out) {
            if (readiness.tls) {
                const auto &tls = *readiness.tls;
                out << "  TLS directory " << hex(tls.rva) << ", index VA " << hex(tls.index)
                    << ", template " << (tls.end - tls.start) << " bytes + " << tls.zeroFill
                    << " zero-filled bytes (PE TLS initialization and loader callbacks are "
                       "unsupported)\n";
                for (const auto va : tls.callbackVas) {
                    out << "    callback VA " << hex(va) << '\n';
                }
            }

            printEntryHandler(readiness, out);

            if (!readiness.importInventoryError.empty()) {
                out << "  import inventory unavailable: " << readiness.importInventoryError << '\n';
            }
            for (const auto &directory : readiness.loadImports) {
                out << "  " << (directory.delayed ? "delay" : "eager") << " imports from "
                    << directory.dll << (directory.bound ? " (bound)" : "") << '\n';
                for (const auto &slot : directory.slots) {
                    llvm::StringRef provider = "unavailable";
                    if (slot.hasService) {
                        provider = "catalogued service";
                    } else if (slot.hasDataExport) {
                        provider = "process-owned data";
                    }
                    out << "    " << hex(slot.iatRva) << " " << slot.name << " (" << provider
                        << ")\n";
                }
            }
        }
    } // namespace

    void printLiftDiagnostic(const InspectionError &error, const fs::path &input,
                             LiftRequest request, llvm::raw_ostream &out) {
        auto fields = failureFields(error.context, input);
        fields["entry_rva"] = hex(error.context.entryRva.value_or(request.startRva));
        fields["signature"] =
            request.mode == EntryMode::RegisterState ? "register-state" : "i64(i64,i64)";
        writeFailure(error, std::move(fields), out);
    }

    void printExecutableDiagnostic(const ExecutableReadiness &readiness, const fs::path &input,
                                   const fs::path &output, const InspectionError *failure,
                                   bool json, llvm::raw_ostream &out) {
        if (json) {
            auto fields = failure
                              ? failureFields(failure->context, input)
                              : llvm::json::Object{{"input", llvm::json::fixUTF8(input.native())}};
            fields["output"] = llvm::json::fixUTF8(output.native());
            addReadinessFields(fields, readiness);

            if (failure) {
                writeFailure(*failure, std::move(fields), out);
            } else {
                out << llvm::json::Value(llvm::json::Object{
                           {"schema_version", 1},
                           {"stage", "publication"},
                           {"category", "success"},
                           {"code", "EXECUTABLE_READY"},
                           {"message", "Published native ARM64 Mach-O executable"},
                           {"context", std::move(fields)}})
                    << '\n';
            }

            return;
        }

        if (failure) {
            printFailure(*failure, input, out);
            printLoaderRequirements(readiness, out);
        }

        if (readiness.entryRva) {
            out << input.string() << ": " << readiness.architecture << " PE entry "
                << hex(*readiness.entryRva)
                << (readiness.entryRecovered ? " recovered" : " unrecovered") << ", "
                << (readiness.recoveryComplete ? "complete" : "partial") << " call recovery"
                << ", " << readiness.calls.size() << " guest calls, " << readiness.imports.size()
                << " imported services\n";
        }

        for (const auto &call : readiness.calls) {
            out << "  " << hex(call.callerRva) << " calls " << hex(call.targetRva) << " at "
                << hex(call.instructionRva) << '\n';

            if (call.writableCell) {
                printWritableCell(*call.writableCell, call.targetRva, out);
            }
        }

        for (const auto &branch : readiness.branches) {
            const auto &proof = branch.proof;
            out << "  " << predicateName(proof.predicate) << " at " << hex(branch.instruction)
                << " in " << hex(branch.function) << " selects "
                << hex(proof.taken ? branch.taken : branch.fallthrough) << ", omits "
                << hex(proof.taken ? branch.fallthrough : branch.taken) << " after comparison at "
                << hex(proof.compare) << '\n';
            if (const auto &inputProof = proof.input) {
                out << "    " << x86::registerName(inputProof->reg) << " (" << proof.width
                    << " bits) = " << hex(proof.lhs) << '\n';
                for (const auto &origin : inputProof->origins) {
                    out << "    caller " << hex(origin.caller) << " at " << hex(origin.instruction)
                        << ", defined at";
                    for (auto rva : origin.definitions) {
                        out << " " << hex(rva);
                    }

                    out << '\n';
                }
            }
        }

        for (const auto &d : readiness.revokedBranches) {
            out << "  revoked branch at " << hex(d.branch) << ", restored " << hex(d.restored)
                << " (" << d.reason << ")";
            if (d.cause) {
                out << " at " << hex(d.cause->instruction) << " in " << hex(d.cause->caller);
            }

            out << '\n';
        }

        for (const auto &edge : readiness.tailTransfers) {
            out << "  " << hex(edge.callerRva) << " tail-jumps";
            if (edge.targetRva) {
                out << " to " << hex(*edge.targetRva);
            }

            out << " at " << hex(edge.instructionRva);
            if (const auto &service = edge.imported) {
                out << " (" << service->dll << '!' << service->name << " via IAT "
                    << hex(service->slot) << ')';
            }

            out << '\n';
        }

        for (const auto &table : readiness.initializerTables) {
            out << "  initializer table [" << hex(table.firstRva) << ", " << hex(table.lastRva)
                << ") at call " << hex(table.instructionRva) << " in " << hex(table.callerRva)
                << " with " << table.initialTargetRvas.size() << " distinct initial targets\n";
        }

        for (const auto &table : readiness.boundedCalls) {
            out << "  bounded guest table [" << hex(table.firstRva) << ", " << hex(table.lastRva)
                << ") at call " << hex(table.instructionRva) << " in " << hex(table.callerRva)
                << '\n';
        }
        for (const auto &service : readiness.imports) {
            out << "  requires " << service.dll << '!' << service.name << '\n';
        }

        for (const auto &call : readiness.unresolvedCalls) {
            out << "  unresolved call at " << hex(call.instructionRva) << " in "
                << hex(call.callerRva);

            if (call.targetRva && std::in_range<uint32_t>(*call.targetRva)) {
                out << " to " << hex(static_cast<uint32_t>(*call.targetRva));
            } else if (call.targetRva) {
                out << " to out-of-range target " << *call.targetRva;
            }

            out << '\n';

            if (call.writableCell && call.targetRva && std::in_range<uint32_t>(*call.targetRva)) {
                printWritableCell(*call.writableCell, static_cast<uint32_t>(*call.targetRva), out);
            }
        }
    }
} // namespace forge
