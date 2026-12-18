// Inspect a failed memory CALL in an unmodified recovered group.
// Nothing computed here is supplied to discovery, return analysis or publication.
#include "analysis/analysis.h"
#include "lift/guarded_call.h"
#include "lift/leaf_recovery.h"
#include "lift/recovery.h"

#include "llvm/ADT/STLExtras.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/raw_ostream.h"

#include <map>
#include <memory>
#include <set>
#include <stdexcept>
#include <vector>

namespace {
    using namespace forge;
    using namespace llvm;

    void require(bool condition, const char *reason) {
        if (!condition) {
            throw std::runtime_error(reason);
        }
    }

    // Retain edge multiplicity. A table with repeated destinations charges
    // several visits even when the predecessor instruction is processed once.
    void inspectPrefix(const x86::RecoveredFunction &fn, uint32_t site) {
        std::map<uint32_t, std::vector<uint32_t>> predecessors;
        for (const auto &[start, block] : fn.graph) {
            require(!block.steps.empty() && block.steps.front().rva == start, "invalid leader");
            const auto *previous = &block.steps.front();
            predecessors.try_emplace(start);
            for (const auto &step : llvm::drop_begin(block.steps)) {
                require(previous->next == step.rva && previous->flow == x86::Flow::Fallthrough,
                        "invalid sequential edge");
                predecessors[step.rva].push_back(previous->rva);
                previous = &step;
            }

            for (const auto dest : block.successors) {
                require(fn.graph.contains(dest), "unpartitioned successor");
                predecessors[dest].push_back(previous->rva);
            }
        }

        outs() << "partition " << fn.graph.size() << " calls " << fn.calls.size() << '\n';
        std::set<uint32_t> seen;
        std::vector<uint32_t> work{site};
        while (!work.empty()) {
            const auto pc = work.back();
            work.pop_back();
            if (!seen.insert(pc).second) {
                continue;
            }

            outs() << "pred " << hex(pc);
            for (const auto src : predecessors.at(pc)) {
                outs() << ' ' << hex(src);
                work.push_back(src);
            }
            outs() << '\n';
        }
    }

    void inspectField(const x86::ValidatedEntry &root, uint64_t base, const x86::Step &call,
                      uint32_t slot) {
        const auto &analysis = root.analysis;
        const auto &image = analysis.image();
        const RvaRange field{slot, uint64_t(slot) + 8};
        const auto &bindings = image.importBindings();
        require(!bindings.at(slot), "complete IAT entry");
        const bool owned = bindings.overlapsIat(field);
        outs() << "slot " << hex(slot) << " complete 0 overlap " << owned << '\n';
        if (owned) {
            return;
        }

        const auto mapped = image.mapRva(slot, 8);
        if (!mapped) {
            throw std::runtime_error("unmapped field");
        }

        const auto writes = image.loaderWrittenRanges();
        const auto functions = x86::recordedFunctionRanges(analysis);
        require(mapped->section.writableData() && !mapped->section.shared &&
                    !mapped->section.noncached && slot % 8 == 0 &&
                    field.end <= image.module().sizeOfImage && !image.overlapsDirectory(field) &&
                    rangesIn(writes, field).empty() && rangesIn(functions, field).empty(),
                "unproved private data extent");

        const auto init = image.imageInitialization();
        init.validateRelocations(field);
        require(init.exclusionsIn(field).empty(), "excluded field");
        const auto value = image.initialQword(slot);
        const auto target = x86::relocatedPointerRva(call, image.module(), init, slot, value);
        const auto rebased = image.imageBytes(field, init, base);
        require(rebased.prefix.size() == 8 && rebased.tail.empty() &&
                    support::endian::read64le(rebased.prefix.data()) == base + target,
                "rebased pointer disagrees");
        outs() << "cell " << mapped->section.name << " file " << hex(mapped->fileOffset)
               << " initial " << hex(value) << " selected " << hex(base + target) << '\n';

        const auto body = x86::validateEntry(analysis, target);
        const auto &ranges = analysis.functions();
        const auto found = llvm::find_if(
            ranges, [&](const FunctionRange &fn) { return fn.record.begin == target; });
        const StableMetadata stable{image, root.relocations, writes};
        require(found != ranges.end() && found->eligible() && body.code.section.immutable() &&
                    stable.contains(target, found->record.end - target) &&
                    stable.containsUnwindRecord(*found),
                "missing stable recorded target");
        outs() << "candidate " << hex(target) << " end " << hex(found->record.end) << " unwind "
               << hex(found->record.unwind) << " size " << found->unwindInfoSize << " indices";
        for (const auto index : found->indices) {
            outs() << ' ' << index;
        }
        outs() << '\n';
    }

    void inspectFailure(const x86::ValidatedEntry &root, const x86::RecoveredFunctionGroup &group,
                        const InspectionError &error, uint64_t base) {
        const auto &c = error.context;
        if (!c.instructionRva || !c.blockRva || !c.importSlot || c.opcode != "CALL64m" ||
            error.kind != FailureCode::UnsupportedControlFlow ||
            !StringRef(error.what()).contains("no complete validated IAT slot")) {
            throw std::runtime_error("unexpected first refusal");
        }

        const auto &fn = group.function(c.functionRva.value_or(group.root()));
        const auto *call = fn.instructionContaining(*c.instructionRva);
        require(call && call->rva == *c.instructionRva && call->isMemoryCall() &&
                    !call->registerLoad && !fn.callAt(call->rva) &&
                    llvm::any_of(fn.graph.at(*c.blockRva).steps,
                                 [&](const x86::Step &step) { return &step == call; }),
                "wrong form or already published");

        const x86::InstructionOperands operands(group.registers(), 0);
        operands.decodeAddress(*call, 0, true);
        require(operands.ripRva(*call, 0) == *c.importSlot, "operand disagrees with diagnostic");
        outs() << "caller " << hex(fn.entry) << " block " << hex(*c.blockRva) << " call "
               << hex(call->rva) << " next " << hex(call->next) << " base " << hex(base) << '\n';
        inspectField(root, base, *call, *c.importSlot);
        inspectPrefix(fn, call->rva);
    }
} // namespace

int main(int argc, char **argv) try {
    using namespace forge;
    uint64_t requested = 0;
    require(argc == 3 && !llvm::StringRef(argv[2]).getAsInteger(0, requested),
            "expected image and guest base");
    const AnalyzedImage analysis(
        std::make_unique<ParsedImage>(InputFile(argv[1]), ParsePolicy::FunctionAnalysis),
        DebugInfo::Omit);
    const auto root = x86::validateEntry(analysis, analysis.module().entryPoint);
    const auto base = x86::validateGuestBase(root, requested);
    bool observed = false;
    const auto failure = [&](const x86::RecoveredFunctionGroup &group, const InspectionError &err) {
        inspectFailure(root, group, err, base);
        observed = true;
    };

    try {
        const x86::RecoveredFunctionGroup group(root, win64::services, failure,
                                                x86::RecoveryMode::PeEntry);
    } catch (const InspectionError &) {
        if (observed) {
            return 0;
        }
        throw;
    }
    throw std::runtime_error("expected a refusal");
} catch (const std::exception &error) {
    llvm::errs() << error.what() << '\n';
    return 1;
}
