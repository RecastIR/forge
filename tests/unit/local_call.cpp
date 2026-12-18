#include "analysis/analysis.h"
#include "forge/process.h"
#include "lift/lift.h"
#include "lift/operands.h"
#include "lift/recovery.h"
#include "lift/service_location.h"
#include "report.h"

#include "llvm/Analysis/ConstantFolding.h"
#include "llvm/IR/Dominators.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/raw_ostream.h"

#include <optional>

namespace {
    using namespace forge;
    using namespace llvm;

    void check(bool ok, const char *message) {
        if (!ok) {
            throw std::runtime_error(message);
        }
    }

    uint32_t symbol(const AnalyzedImage &analysis, StringRef name) {
        for (const auto &item : analysis.module().exports) {
            if (is_contained(item.names, name)) {
                return item.rva;
            }
        }

        throw std::runtime_error("fixture lacks " + name.str());
    }

    bool number(const Value *value, uint64_t expected) {
        const auto *n = dyn_cast_or_null<ConstantInt>(value);
        return n && n->equalsInt(expected);
    }

    bool field(const Value *value, StringRef base, unsigned index) {
        const auto *address = dyn_cast<GetElementPtrInst>(value);
        return address && address->getPointerOperand()->getName() == base &&
               number(address->getOperand(address->getNumOperands() - 1), index);
    }

    void checkFault(const BasicBlock &failure) {
        const auto *ret = dyn_cast<ReturnInst>(failure.getTerminator());
        check(ret && number(ret->getReturnValue(), 0), "mismatch did not stop the body");
        bool control = false;

        for (const auto &step : failure) {
            if (const auto *store = dyn_cast<StoreInst>(&step)) {
                const auto *address = store->getPointerOperand();
                check(field(address, "process.result", 0) || field(address, "process.result", 1) ||
                          field(address, "process.result", 4),
                      "mismatch mutated the guest frame");
                control |= field(address, "process.result", 4) &&
                           number(store->getValueOperand(), FORGE_RT_FAULT_CONTROL);
            } else {
                check(!step.mayWriteToMemory(), "unexpected side effect on control fault");
            }
        }

        check(control, "missing control fault");
    }

    bool readsCell(const PHINode &source, uint64_t cell) {
        bool image = false, managed = false;
        for (const auto &incoming : source.incoming_values()) {
            const auto *call = dyn_cast<CallBase>(incoming.get());
            if (!call || call->arg_size() != 4 || !call->getCalledFunction()) {
                continue;
            }

            const auto name = call->getCalledFunction()->getName();
            image |= name == "forge_image_address" && number(call->getArgOperand(0), cell) &&
                     number(call->getArgOperand(1), 8) && number(call->getArgOperand(2), 0);
            managed |= name == "forge_rt_resolve_process_scalar" &&
                       number(call->getArgOperand(1), cell) && number(call->getArgOperand(2), 8) &&
                       number(call->getArgOperand(3), FORGE_RT_SCALAR_READ_SAVED);
        }

        return image && managed;
    }

    // In this fixture RAX is defined by exactly one checked qword read before the CALL.
    const LoadInst *checkedLoad(const LoadInst &live, uint64_t cell) {
        check(field(live.getPointerOperand(), "registers", 0), "CALL did not read RAX");
        const LoadInst *load = nullptr;
        for (const auto &step : *live.getParent()) {
            if (&step == &live) {
                break;
            }

            const auto *store = dyn_cast<StoreInst>(&step);
            if (store && field(store->getPointerOperand(), "registers", 0)) {
                load = dyn_cast<LoadInst>(store->getValueOperand());
            }
        }

        check(load && load->getType()->isIntegerTy(64), "missing qword load into RAX");
        const auto *location = dyn_cast<PHINode>(load->getPointerOperand());
        check(location, "missing checked address selection");

        for (const auto &address : location->incoming_values()) {
            const auto *source = dyn_cast<PHINode>(address.get());
            if (source && readsCell(*source, cell)) {
                return load;
            }
        }

        throw std::runtime_error("load lost checked guest memory resolution");
    }

    // The loop fixture sets RCX for atoi before preparing the local call's ECX.
    // It must also keep the checked dword store of EAX and its byte origins.
    void checkFrameLoop(const StoreInst &input, const StoreInst &argument,
                        const DominatorTree &tree) {
        const StoreInst *marks = nullptr, *data = nullptr;
        const CallBase *conversion = nullptr;
        for (const auto &step : instructions(input.getFunction())) {
            const auto *call = dyn_cast<CallBase>(&step);
            const auto *target = call ? call->getCalledFunction() : nullptr;
            if (target && target->getName() == "forge_rt_msvcrt_atoi") {
                check(!conversion, "duplicate conversion");
                conversion = call;
            }

            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store) {
                continue;
            }

            const auto *dest = store->getPointerOperand();
            const auto *part = dyn_cast<TruncInst>(store->getValueOperand());
            const auto *address = dyn_cast<GetElementPtrInst>(dest);
            if (!part || !part->getType()->isIntegerTy(32) || !address) {
                continue;
            }

            const auto *source = dyn_cast<LoadInst>(part->getOperand(0));
            const auto *backing = dyn_cast<LoadInst>(address->getPointerOperand());
            if (!source || !backing) {
                continue;
            }

            const auto name = backing->getPointerOperand()->getName();
            if (name == "stack.bytes" && field(source->getPointerOperand(), "registers", 0)) {
                check(!data, "duplicate frame write");
                data = store;
            }

            if (name == "stack.valid" && field(source->getPointerOperand(), "register.marks", 0)) {
                check(!marks, "duplicate mark write");
                marks = store;
            }
        }

        check(conversion && marks && data && tree.dominates(&input, conversion) &&
                  tree.dominates(conversion, marks) && tree.dominates(marks, data) &&
                  tree.dominates(data, &argument),
              "missing conversion or frame writes");
        const auto *bytes = cast<GetElementPtrInst>(data->getPointerOperand());
        const auto *valid = cast<GetElementPtrInst>(marks->getPointerOperand());
        check(bytes->getNumIndices() == 1 && valid->getNumIndices() == 1 &&
                  bytes->getOperand(1) == valid->getOperand(1),
              "frame and mark offsets disagree");
    }

    void checkArgument(const Instruction &load, const Function &callee, const DominatorTree &tree,
                       std::optional<uint64_t> string) {
        const auto rcx = x86::ServiceLocation{0}.registerIndex();
        const StoreInst *argument = nullptr, *input = nullptr;
        for (const auto &step : instructions(load.getFunction())) {
            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store || !field(store->getPointerOperand(), "registers", rcx)) {
                continue;
            }

            if (string && number(store->getValueOperand(), *string)) {
                check(!input, "duplicate conversion argument");
                input = store;
                continue;
            }

            check(!argument, "unexpected overwrite of the guest argument");
            argument = store;
        }

        check(argument && number(argument->getValueOperand(), 2) && tree.dominates(argument, &load),
              "caller lost the ECX argument before the pointer load");

        if (string) {
            check(input, "missing conversion argument");
            checkFrameLoop(*input, *argument, tree);
        }

        bool consumed = false, nested = false;
        for (const auto &step : instructions(callee)) {
            if (const auto *read = dyn_cast<LoadInst>(&step)) {
                consumed |= field(read->getPointerOperand(), "registers", rcx);
            }

            if (const auto *call = dyn_cast<CallBase>(&step)) {
                const auto *target = call->getCalledFunction();
                nested |= target && target->getName() == "forge_rt_msvcrt_iob_func";
            }
        }

        check(consumed && nested, "missing callee argument read or nested service");
    }

    struct Transfer {
        uint64_t cell, target, resume, alternate;
        bool frameLoop;
    };

    void checkGuard(Function &body, Transfer expected, const Function &callee) {
        ICmpInst *comparison = nullptr;
        for (auto &step : instructions(body)) {
            auto *cmp = dyn_cast<ICmpInst>(&step);
            if (cmp && cmp->getPredicate() == ICmpInst::ICMP_EQ &&
                cmp->getOperand(0)->getType()->isIntegerTy(64) &&
                number(cmp->getOperand(1), expected.target)) {
                check(!comparison, "ambiguous target check");
                comparison = cmp;
            }
        }

        check(comparison, "missing full-width guest target check");
        const auto *live = dyn_cast<LoadInst>(comparison->getOperand(0));
        check(live, "guard did not use the live register");
        const auto *load = checkedLoad(*live, expected.cell);
        const auto *branch = dyn_cast<CondBrInst>(comparison->getParent()->getTerminator());
        check(branch && branch->getCondition() == comparison, "comparison did not guard transfer");

        const DominatorTree tree(body);
        checkArgument(*load, callee, tree,
                      expected.frameLoop ? std::optional(expected.cell + 16) : std::nullopt);
        const auto *match = branch->getSuccessor(0);
        const Instruction *invoke = nullptr, *slot = nullptr, *rsp = nullptr;
        for (const auto &step : instructions(body)) {
            if (const auto *call = dyn_cast<CallBase>(&step);
                call && call->getCalledFunction() == &callee) {
                check(!invoke && call->arg_size() == 1 && call->getArgOperand(0) == body.getArg(0),
                      "expected one transfer with shared guest registers");
                invoke = call;
            }

            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store || !tree.dominates(load, store)) {
                continue;
            }

            const auto *address = store->getPointerOperand();
            if (tree.dominates(store, comparison)) {
                check(field(address, "registers", 0) || field(address, "register.marks", 0),
                      "frame mutation before comparison");
            }

            if (number(store->getValueOperand(), expected.resume)) {
                check(!slot, "duplicate return slot write");
                slot = store;
            }

            if (!rsp && field(address, "registers", x86::rspIndex)) {
                rsp = store;
            }
        }

        check(invoke && slot && rsp && tree.dominates(match, slot->getParent()) &&
                  tree.dominates(match, rsp->getParent()) && tree.dominates(slot, invoke) &&
                  tree.dominates(rsp, invoke),
              "target check must precede the return slot, RSP update and guest transfer");

        // Inject live values and fold the emitted predicate only. Nothing executes. In
        // order: identical low 32 bits, another recorded guest entry, a four-byte store over
        // the low half, a mid-body address and null.
        const uint64_t high = expected.target & ~uint64_t{UINT32_MAX};
        for (const auto value :
             {expected.target ^ (uint64_t{1} << 32U), expected.alternate,
              high | (~expected.target & UINT32_MAX), expected.target + 1, uint64_t{0}}) {
            check(value != expected.target, "injected value equals the admitted target");
            comparison->setOperand(0, ConstantInt::get(live->getType(), value));
            check(number(ConstantFoldInstruction(comparison, body.getDataLayout()), 0),
                  "another live value did not select the failure edge");
        }

        checkFault(*branch->getSuccessor(1));
    }

    void checkImage(const x86::ValidatedEntry &entry, uint64_t base, bool frameLoop) {
        const auto &analysis = entry.analysis;
        const auto cell = symbol(analysis, "cell");
        const auto target = symbol(analysis, "accessor");
        const auto &image = analysis.image();
        const auto bytes = image.imageBytes({cell, uint64_t(cell) + 8}, image.imageInitialization(),
                                            x86::validateGuestBase(entry, base));
        check(bytes.prefix.size() == 8 &&
                  support::endian::read64le(bytes.prefix.data()) == base + target,
              "relocated cell does not name the exported guest body");

        LLVMContext context;
        ExecutableReadiness readiness;
        const auto module = generateExecutableIR(analysis, base, context, readiness);
        verifyLiftedIR(*module, analysis.module().path, entry.rva);
        const auto *ranges = module->getNamedGlobal("image.ranges");
        check(ranges && ranges->hasInitializer(), "missing image ranges");
        bool writable = false;
        for (const auto &item : ranges->getInitializer()->operands()) {
            const auto *row = dyn_cast<ConstantStruct>(item.get());
            check(row && row->getNumOperands() == 5, "malformed image range");
            const auto start = cast<ConstantInt>(row->getAggregateElement(0U))->getZExtValue();
            const auto length = cast<ConstantInt>(row->getAggregateElement(1U))->getZExtValue();
            writable |= base + cell >= start && base + cell + 8 <= start + length &&
                        number(row->getAggregateElement(4U), FORGE_RT_READ | FORGE_RT_WRITE);
        }

        check(writable, "recovery lost the cell's write permission");
        auto *body = module->getFunction("forge_guest_" + utohexstr(entry.rva, true));
        const auto *callee = module->getFunction("forge_guest_" + utohexstr(target, true));
        check(body && callee, "missing guest body");
        checkGuard(*body,
                   {base + cell, base + target, base + symbol(analysis, "resume"), base + entry.rva,
                    frameLoop},
                   *callee);
    }

    const CallBase &serviceCall(const Function &body, StringRef name) {
        const CallBase *found = nullptr;

        for (const auto &step : instructions(body)) {
            const auto *call = dyn_cast<CallBase>(&step);
            const auto *target = call ? call->getCalledFunction() : nullptr;

            if (target && target->getName() == name) {
                check(!found, "duplicate service call");
                found = call;
            }
        }

        check(found, "missing service call");
        return *found;
    }

    // The fixture has a single straight-line path to each of these register reads.
    const Value *registerSource(const Value *value, unsigned index, const DominatorTree &tree) {
        const auto *read = dyn_cast<LoadInst>(value);
        check(read && read->getType()->isIntegerTy(64) &&
                  field(read->getPointerOperand(), "registers", index),
              "wrong service register or width");
        const StoreInst *last = nullptr;

        for (const auto &step : instructions(read->getFunction())) {
            const auto *write = dyn_cast<StoreInst>(&step);

            if (write && field(write->getPointerOperand(), "registers", index) &&
                tree.dominates(write, read) && (!last || tree.dominates(last, write))) {
                last = write;
            }
        }

        check(last, "missing service register definition");
        return last->getValueOperand();
    }

    void checkSearch(const x86::ValidatedEntry &entry, uint64_t base) {
        LLVMContext context;
        ExecutableReadiness readiness;
        const auto module = generateExecutableIR(entry.analysis, base, context, readiness);
        verifyLiftedIR(*module, entry.analysis.module().path, entry.rva);
        auto *body = module->getFunction("forge_guest_" + utohexstr(entry.rva, true));
        check(body, "missing search caller");
        const DominatorTree tree(*body);
        const auto &search = serviceCall(*body, "forge_rt_msvcrt_strchr");
        const auto &convert = serviceCall(*body, "forge_rt_msvcrt_atoi");
        check(search.arg_size() == 6 && convert.arg_size() == 5, "missing result or fault slot");

        const auto rcx = x86::ServiceLocation{0}.registerIndex();
        const auto rdx = x86::ServiceLocation{1}.registerIndex();
        const auto *character = dyn_cast<TruncInst>(search.getArgOperand(3));
        check(number(registerSource(search.getArgOperand(2), rcx, tree),
                     base + symbol(entry.analysis, "option")) &&
                  character && character->getType()->isIntegerTy(32) &&
                  number(registerSource(character->getOperand(0), rdx, tree), '='),
              "strchr lost RCX or EDX");

        const auto *branch = dyn_cast<CondBrInst>(search.getParent()->getTerminator());
        const auto *ok = branch ? dyn_cast<ICmpInst>(branch->getCondition()) : nullptr;
        check(ok && ok->getPredicate() == ICmpInst::ICMP_EQ && ok->getOperand(0) == &search &&
                  number(ok->getOperand(1), FORGE_RT_OK),
              "unchecked search status");

        const auto *suffix =
            dyn_cast<BinaryOperator>(registerSource(convert.getArgOperand(2), rcx, tree));
        check(suffix && suffix->getOpcode() == Instruction::Add &&
                  suffix->getType()->isIntegerTy(64) && number(suffix->getOperand(0), 1),
              "atoi did not receive the suffix address");
        const auto *match = dyn_cast<LoadInst>(registerSource(suffix->getOperand(1), 0, tree));
        check(match && match->getType()->isIntegerTy(64) &&
                  match->getPointerOperand() == search.getArgOperand(4) &&
                  tree.dominates(branch->getSuccessor(0), match->getParent()) &&
                  tree.dominates(match, &convert),
              "RAX must receive the full guest pointer only on success");
    }

    // Source recovery is base-independent. No executable can use the
    // disjointness fact with an image reservation covering the stack.
    void checkStackConflict(const AnalyzedImage &analysis) {
        LLVMContext context;
        ExecutableReadiness readiness;
        try {
            generateExecutableIR(analysis, FORGE_RT_STACK_BASE, context, readiness);
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::ImageMemory &&
                      StringRef(error.what()).contains("PE image overlaps the guest stack"),
                  "unexpected refusal at the overlapping base");
            return;
        }

        throw std::runtime_error("accepted an image overlapping the guest stack");
    }

    void reportCall(const x86::ResolvedCallSite &site) {
        if (const auto *ext = site.external()) {
            outs() << "import " << site.instruction << ' ' << ext->binding.name << ' ' << ext->slot
                   << ' ' << ext->thunkRva.value_or(0) << '\n';
        } else if (!site.table() && site.guest().kind == x86::CallKind::RipRelativeRegister) {
            outs() << "register " << site.caller << ' ' << site.instruction << ' '
                   << site.guest().evidenceRva << ' ' << site.guest().rva << ' '
                   << site.continuation.value_or(0) << '\n';
            if (const auto &cell = site.guest().writableCell) {
                const bool proved = cell->basis == x86::CellAdmission::PrefixProof;
                outs() << (proved ? "prefix-proof " : "guarded-initial-target ") << site.instruction
                       << ' ' << cell->cell << '\n';
            }
        }
    }

    // What executable generation leaves for both renderers, complete or partial.
    void renderReadiness(const AnalyzedImage &analysis) {
        LLVMContext context;
        ExecutableReadiness readiness;
        std::optional<InspectionError> failure;
        try {
            generateExecutableIR(analysis, analysis.module().imageBase, context, readiness);
        } catch (const InspectionError &error) {
            failure = error;
        }

        for (const bool json : {false, true}) {
            outs() << (json ? "json\n" : "text\n");
            printExecutableDiagnostic(readiness, analysis.module().path, "out",
                                      failure ? &*failure : nullptr, json, outs());
        }
    }

    void report(const x86::RecoveredFunctionGroup &group) {
        for (const auto &[rva, fn] : group.functions()) {
            outs() << "body " << rva << ' ' << fn.mayReturn << '\n';
            for (const auto &[pc, site] : fn.calls) {
                check(site.caller == rva && site.instruction == pc, "misindexed call");
                reportCall(site);
            }
        }
    }
} // namespace

int main(int argc, char **argv) try {
    check(argc == 3, "expected mode and PE");
    const StringRef mode(argv[1]);
    const AnalyzedImage analysis(
        std::make_unique<ParsedImage>(InputFile(argv[2]), mode == "raw"
                                                              ? ParsePolicy::FunctionAnalysis
                                                              : ParsePolicy::Inspection),
        DebugInfo::Omit);
    const auto root = mode == "other" ? symbol(analysis, "entry") : analysis.module().entryPoint;
    const auto entry = x86::validateEntry(analysis, root);
    for (const auto &item : analysis.module().exports) {
        for (const auto &name : item.names) {
            outs() << "label " << name << ' ' << item.rva << '\n';
        }
    }

    if (mode == "readiness") {
        renderReadiness(analysis);
        return 0;
    }

    const auto partial = [](const x86::RecoveredFunctionGroup &group,
                            const InspectionError &error) {
        report(group);
        outs() << "failure " << error.context.instructionRva.value_or(0) << ' '
               << error.context.importSlot.value_or(0) << '\n';
    };
    const auto bound = [](uint32_t, const x86::Step &step, const x86::ExternalCallTarget &target) {
        outs() << "binding " << step.rva << ' ' << target.binding.name << '\n';
    };

    const auto recovery =
        mode == "function" ? x86::RecoveryMode::FunctionLift : x86::RecoveryMode::PeEntry;
    const x86::RecoveredFunctionGroup group(entry, win64::services, partial, recovery, bound);
    report(group);

    if (mode == "search") {
        const uint64_t base = analysis.module().imageBase;
        checkSearch(entry, base);
        checkSearch(entry, base + (uint64_t{1} << 32U));
        outs() << "verified\n";
    }

    if (mode == "verify" || mode == "frame") {
        const uint64_t base = analysis.module().imageBase;
        checkImage(entry, base, mode == "frame");
        checkImage(entry, base + (uint64_t{1} << 32U), mode == "frame");

        if (mode == "frame") {
            checkStackConflict(analysis);
        }

        outs() << "verified\n";
    }
} catch (const InspectionError &error) {
    errs() << failureKind(error.kind).code << " " << error.what() << '\n';
    return 1;
} catch (const std::exception &error) {
    errs() << error.what() << '\n';
    return 2;
}
