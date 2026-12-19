#include "../support/switch_guard.h"
#include "analysis/analysis.h"
#include "forge/process.h"
#include "lift/executable.h"
#include "lift/lift.h"
#include "lift/operands.h"
#include "lift/recovery.h"
#include "lift/service_location.h"
#include "target/native_abi.h"

#include "llvm/Analysis/ConstantFolding.h"
#include "llvm/IR/Dominators.h"
#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/PatternMatch.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/raw_ostream.h"
#include "llvm/Transforms/Utils/Cloning.h"

#include <optional>
#include <set>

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

    void checkFault(const BasicBlock &failure, uint32_t expected = FORGE_RT_FAULT_CONTROL) {
        const auto *ret = dyn_cast<ReturnInst>(failure.getTerminator());
        check(ret && number(ret->getReturnValue(), 0), "mismatch did not stop the body");
        bool classified = false;

        for (const auto &step : failure) {
            if (const auto *store = dyn_cast<StoreInst>(&step)) {
                const auto *address = store->getPointerOperand();
                check(field(address, "process.result", 0) || field(address, "process.result", 1) ||
                          field(address, "process.result", 4),
                      "mismatch mutated the guest frame");
                classified |= field(address, "process.result", 4) &&
                              number(store->getValueOperand(), expected);
            } else {
                check(!step.mayWriteToMemory(), "unexpected side effect on control fault");
            }
        }

        check(classified, "wrong or missing guest fault");
    }

    bool readsCell(const PHINode &source, std::optional<uint64_t> cell, unsigned bytes,
                   unsigned access) {
        const Value *image = nullptr, *managed = nullptr;
        for (const auto &incoming : source.incoming_values()) {
            const auto *call = dyn_cast<CallBase>(incoming.get());
            if (!call || call->arg_size() != 4 || !call->getCalledFunction()) {
                continue;
            }

            const auto name = call->getCalledFunction()->getName();
            if (name == "forge_image_address" && number(call->getArgOperand(1), bytes) &&
                number(call->getArgOperand(2), 0)) {
                image = call->getArgOperand(0);
            }

            if (name == "forge_rt_resolve_process_scalar" &&
                number(call->getArgOperand(2), bytes) && number(call->getArgOperand(3), access)) {
                managed = call->getArgOperand(1);
            }
        }

        return image && managed == image && (cell ? number(image, *cell) : !isa<Constant>(image));
    }

    bool checkedRead(const LoadInst &load, std::optional<uint64_t> cell, unsigned bytes,
                     unsigned access) {
        const auto *location = dyn_cast<PHINode>(load.getPointerOperand());
        if (!location || !load.getType()->isIntegerTy(8 * bytes)) {
            return false;
        }

        for (const auto &address : location->incoming_values()) {
            const auto *source = dyn_cast<PHINode>(address.get());
            if (source && readsCell(*source, cell, bytes, access)) {
                return true;
            }
        }

        return false;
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

        check(load && checkedRead(*load, cell, 8, FORGE_RT_SCALAR_READ_SAVED),
              "missing checked qword load into RAX");
        return load;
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
        uint64_t cell, target, resume;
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

        // Inject a live value with identical low 32 bits. Fold the emitted predicate only.
        auto *wrong = ConstantInt::get(live->getType(), expected.target ^ (uint64_t{1} << 32U));
        comparison->setOperand(0, wrong);
        check(number(ConstantFoldInstruction(comparison, body.getDataLayout()), 0),
              "changed high bits did not select the failure edge");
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
                   {base + cell, base + target, base + symbol(analysis, "resume"), frameLoop},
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

    const Value *stackIndex(const Value *address, StringRef name) {
        const auto *gep = dyn_cast<GetElementPtrInst>(address);
        if (!gep || gep->getNumIndices() != 1) {
            return nullptr;
        }

        const auto *storage = dyn_cast<LoadInst>(gep->getPointerOperand());
        return storage && storage->getPointerOperand()->getName() == name ? gep->getOperand(1)
                                                                          : nullptr;
    }

    // The fixture saves one qword at RSP+56. Each checked return restores
    // RSP before the next address calculation, so the SSA loads differ.
    bool savedOffset(const Value *index) {
        const auto *offset = dyn_cast_or_null<BinaryOperator>(index);
        if (!offset || offset->getOpcode() != Instruction::Sub ||
            !number(offset->getOperand(1), FORGE_RT_STACK_BASE)) {
            return false;
        }

        const auto *address = dyn_cast<BinaryOperator>(offset->getOperand(0));
        if (!address || address->getOpcode() != Instruction::Add ||
            !number(address->getOperand(0), 56)) {
            return false;
        }

        const auto *rsp = dyn_cast<LoadInst>(address->getOperand(1));
        return rsp && rsp->getType()->isIntegerTy(64) &&
               field(rsp->getPointerOperand(), "registers", x86::rspIndex);
    }

    bool savesRax(const StoreInst &store, bool marks) {
        const auto *read = dyn_cast<LoadInst>(store.getValueOperand());
        return read && read->getType()->isIntegerTy(64) &&
               field(read->getPointerOperand(), marks ? "register.marks" : "registers", 0) &&
               stackIndex(store.getPointerOperand(), marks ? "stack.valid" : "stack.bytes");
    }

    void checkSave(const LoadInst &source, const Instruction &guard, const DominatorTree &tree) {
        const StoreInst *data = nullptr, *marks = nullptr;
        for (const auto &step : instructions(source.getFunction())) {
            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store || !tree.dominates(&source, store) || !tree.dominates(store, &guard)) {
                continue;
            }

            if (savesRax(*store, false)) {
                check(!data && registerSource(store->getValueOperand(), 0, tree) == &source,
                      "saved pointer did not come from the seed IAT load");
                data = store;
            }

            if (savesRax(*store, true)) {
                check(!marks, "duplicate saved pointer marks");
                marks = store;
            }
        }

        check(data && marks && tree.dominates(marks, data), "missing saved pointer or marks");
        const auto *index = stackIndex(data->getPointerOperand(), "stack.bytes");
        check(savedOffset(index) && stackIndex(marks->getPointerOperand(), "stack.valid") == index,
              "wrong saved pointer or mark offset");
    }

    void checkReload(const LoadInst &load) {
        const auto *offset = stackIndex(load.getPointerOperand(), "stack.bytes");
        const auto *before = load.getParent()->getSinglePredecessor();
        check(savedOffset(offset) && load.getType()->isIntegerTy(64) && before,
              "missing stack qword reload at saved offset");
        const auto *branch = dyn_cast<CondBrInst>(before->getTerminator());
        check(branch && branch->getSuccessor(0) == load.getParent() &&
                  isa<ReturnInst>(branch->getSuccessor(1)->getTerminator()),
              "stack reload lost its mark check");

        check(llvm::any_of(*before,
                           [&](const Instruction &step) {
                               const auto *marks = dyn_cast<LoadInst>(&step);
                               return marks && marks->getType()->isIntegerTy(64) &&
                                      stackIndex(marks->getPointerOperand(), "stack.valid") ==
                                          offset;
                           }),
              "reload and checked marks have different offsets");
    }

    const CondBrInst *importGuard(const Instruction &step, const DominatorTree &tree, uint64_t slot,
                                  bool seed) {
        const auto *cmp = dyn_cast<ICmpInst>(&step);
        if (!cmp || cmp->getPredicate() != ICmpInst::ICMP_EQ) {
            return nullptr;
        }

        const auto *cell = dyn_cast<LoadInst>(cmp->getOperand(1));
        if (!cell || !checkedRead(*cell, slot, 8, FORGE_RT_READ)) {
            return nullptr;
        }

        const auto *source = dyn_cast<LoadInst>(registerSource(cmp->getOperand(0), 0, tree));
        check(source, "live target did not come from a load");
        if (seed) {
            check(checkedRead(*source, slot, 8, FORGE_RT_SCALAR_READ_SAVED), "missing IAT load");
            checkSave(*source, *cmp, tree);
        } else {
            checkReload(*source);
        }

        const auto *guard = dyn_cast<CondBrInst>(cmp->getParent()->getTerminator());
        check(guard && guard->getCondition() == cmp, "full-width live comparison lost its branch");
        checkFault(*guard->getSuccessor(1));
        return guard;
    }

    void checkImportChain(const Function &body, const DominatorTree &tree, uint64_t base,
                          const x86::RecoveredFunction &fn, uint32_t seed) {
        const auto *first = fn.calls.at(seed).external();
        check(first && first->binding.name == "_stricmp", "missing initial binding");
        const auto slot = base + first->slot;
        std::set<uint64_t> continuations;
        for (const auto &[pc, site] : fn.calls) {
            const auto *target = site.external();
            if (!target || target->binding.name != "_stricmp") {
                continue;
            }

            if (!site.continuation || base + target->slot != slot ||
                !continuations.insert(base + *site.continuation).second) {
                throw std::runtime_error("wrong import or duplicate continuation");
            }
        }

        // Each successive call in the fixture is dominated by the previous
        // service. Match guards to pushes and services in this order.
        std::vector<const CondBrInst *> guards;
        std::vector<const StoreInst *> pushes;
        std::vector<const CallBase *> services;
        for (const auto &step : instructions(body)) {
            if (const auto *guard = importGuard(step, tree, slot, guards.empty())) {
                guards.push_back(guard);
            }

            const auto *write = dyn_cast<StoreInst>(&step);
            const auto *pc = write ? dyn_cast<ConstantInt>(write->getValueOperand()) : nullptr;
            if (pc && pc->getType()->isIntegerTy(64) &&
                stackIndex(write->getPointerOperand(), "stack.bytes") &&
                continuations.erase(pc->getZExtValue())) {
                pushes.push_back(write);
            }

            const auto *call = dyn_cast<CallBase>(&step);
            if (call && call->getCalledFunction() &&
                call->getCalledFunction()->getName() == StringRef(win64::crtStricmp.nativeSymbol)) {
                services.push_back(call);
            }
        }

        check(continuations.empty() && guards.size() == 14 && pushes.size() == guards.size() &&
                  services.size() == guards.size(),
              "incomplete saved call chain");
        for (size_t i = 0; i < guards.size(); ++i) {
            const auto *push = pushes[i];
            const auto *invoke = services[i];
            check((!i || tree.dominates(services[i - 1], guards[i])) &&
                      tree.dominates(guards[i]->getSuccessor(0), push->getParent()) &&
                      tree.dominates(push, invoke),
                  "wrong guard, push or service order");
            check(llvm::any_of(*push->getParent(),
                               [&](const Instruction &step) {
                                   const auto *store = dyn_cast<StoreInst>(&step);
                                   return store &&
                                          field(store->getPointerOperand(), "registers",
                                                x86::rspIndex) &&
                                          tree.dominates(push, store) &&
                                          tree.dominates(store, invoke);
                               }),
                  "missing RSP update between push and service");
        }
    }

    void checkDispatch(const SwitchInst &jump, const DominatorTree &tree, uint64_t base,
                       std::set<uint32_t> targets) {
        const auto *sum = dyn_cast<BinaryOperator>(registerSource(jump.getCondition(), 0, tree));
        check(sum && sum->getOpcode() == Instruction::Add && sum->getType()->isIntegerTy(64),
              "switch does not read the live full-width ADD result");
        checkFault(*jump.getDefaultDest());
        for (const auto &arm : jump.cases()) {
            const auto *destination = arm.getCaseSuccessor();
            uint32_t rva = 0;
            check(destination->getName().starts_with("rva_") &&
                      !destination->getName().drop_front(4).getAsInteger(16, rva) &&
                      number(arm.getCaseValue(), base + rva) && targets.erase(rva),
                  "wrong guest switch VA or destination");

            const auto &first = destination->front();
            const auto *phi = dyn_cast<PHINode>(&first);
            check(phi && phi->getBasicBlockIndex(jump.getParent()) >= 0, "missing switch flags");
            const auto *carry = dyn_cast<ICmpInst>(phi->getIncomingValueForBlock(jump.getParent()));
            check(carry && carry->getPredicate() == ICmpInst::ICMP_ULT &&
                      carry->getOperand(0) == sum && carry->getOperand(1) == sum->getOperand(0),
                  "case did not receive ADD carry");
        }

        check(targets.empty(), "missing switch case");
    }

    void checkGuardControls(x86::ControlFlowGraph graph, uint32_t guard) {
        check(test::switchDefault(graph, guard).has_value(), "missing original guard");
        auto &edges = std::prev(graph.upper_bound(guard))->second.successors;
        const auto taken = edges[0], next = edges[1];
        edges.pop_back();
        check(!test::switchDefault(graph, guard), "accepted a missing in-range edge");
        edges = {next};
        check(!test::switchDefault(graph, guard), "accepted a missing default edge");
        edges = {next, taken};
        check(!test::switchDefault(graph, guard), "accepted reversed guard edges");
        edges = {taken, next};
        graph.erase(next);
        check(!test::switchDefault(graph, guard), "accepted an absent in-range block");
    }

    void checkSwitches(const Function &body, const DominatorTree &tree, uint64_t base,
                       const x86::RecoveredFunction &fn, uint64_t selector) {
        std::map<size_t, std::set<uint32_t>> destinations;
        for (const auto &[leader, block] : fn.graph) {
            if (block.table) {
                checkGuardControls(fn.graph, block.table->guardRva);
                std::set<uint32_t> targets(block.successors.begin(), block.successors.end());
                check(destinations.emplace(targets.size(), targets).second,
                      "ambiguous test switch");
            }
        }

        const LoadInst *compare = nullptr, *reload = nullptr, *indexed = nullptr;
        const SwitchInst *last = nullptr;
        for (const auto &step : instructions(body)) {
            if (const auto *jump = dyn_cast<SwitchInst>(&step)) {
                const auto count = jump->getNumCases();
                checkDispatch(*jump, tree, base, destinations.at(count));
                destinations.erase(count);
                last = count == 12 ? jump : last;
            }

            const auto *load = dyn_cast<LoadInst>(&step);
            if (!load) {
                continue;
            }

            if (checkedRead(*load, selector, 4, FORGE_RT_READ)) {
                check(!compare, "duplicate selector compare");
                compare = load;
            } else if (checkedRead(*load, selector, 4, FORGE_RT_SCALAR_READ_SAVED)) {
                check(!reload, "duplicate selector reload");
                reload = load;
            } else if (reload && tree.dominates(reload, load) &&
                       checkedRead(*load, {}, 4, FORGE_RT_READ)) {
                check(!indexed, "duplicate indexed load");
                indexed = load;
            }
        }

        check(destinations.empty() && compare && reload && indexed && last &&
                  tree.dominates(compare, reload) && tree.dominates(indexed, last),
              "missing or reordered selector, reload or indexed read");
        const auto *guard = dyn_cast<CondBrInst>(compare->getParent()->getTerminator());
        check(guard && tree.dominates(guard->getSuccessor(1), reload->getParent()) &&
                  !tree.dominates(guard->getSuccessor(0), reload->getParent()),
              "selector reload bypassed JA");
    }

    void checkSavedIR(const AnalyzedImage &analysis, const x86::RecoveredFunctionGroup &group,
                      uint64_t base, StringRef mode) {
        LLVMContext context;
        ExecutableReadiness readiness;
        const auto module = generateExecutableIR(analysis, base, context, readiness);
        verifyLiftedIR(*module, analysis.module().path, analysis.module().entryPoint);
        const auto sample = symbol(analysis, "sample");
        const auto &fn = group.functions().at(sample);
        auto *body = module->getFunction("forge_guest_" + utohexstr(sample, true));
        check(body, "missing saved call body");

        if (mode == "omit-data" || mode == "omit-marks") {
            // Corrupt only this disposable module before computing dominance.
            auto save = llvm::find_if(instructions(*body), [&](const Instruction &step) {
                const auto *write = dyn_cast<StoreInst>(&step);
                return write && savesRax(*write, mode == "omit-marks");
            });
            check(save != inst_end(*body), "missing negative control store");
            save->eraseFromParent();
            verifyLiftedIR(*module, analysis.module().path, analysis.module().entryPoint);
        }

        const DominatorTree tree(*body);
        checkImportChain(*body, tree, base, fn, symbol(analysis, "seed"));
        checkSwitches(*body, tree, base, fn, base + symbol(analysis, "selector"));
        outs() << "verified " << base << '\n';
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
        } else if (const auto *checked = site.checkedCell()) {
            outs() << "cell " << site.caller << ' ' << site.instruction << ' ' << checked->cell
                   << ' ' << site.continuation.value_or(0);
            for (const auto target : checked->targets) {
                outs() << ' ' << target;
            }
            outs() << '\n';
        } else if (!site.table() && site.guest().kind == x86::CallKind::RipRelativeRegister) {
            outs() << "register " << site.caller << ' ' << site.instruction << ' '
                   << site.guest().evidenceRva << ' ' << site.guest().rva << ' '
                   << site.continuation.value_or(0) << '\n';
        }
    }

    void reportSwitch(const x86::RecoveredFunction &fn, const x86::GuestBlock &block,
                      const x86::RelativeTable &table) {
        check(!block.steps.empty() && block.exit == x86::Flow::Indirect &&
                  block.successors.size() == table.count,
              "incomplete switch or fallthrough");
        const auto taken = test::switchDefault(fn.graph, table.guardRva);
        if (!taken) {
            throw std::runtime_error("missing switch default or in-range edge");
        }

        outs() << "switch " << block.steps.back().rva << ' ' << table.compareRva << ' '
               << table.guardRva << ' ' << table.loadRva << ' ' << table.tableRva << ' ' << *taken;
        for (const auto target : block.successors) {
            check(fn.graph.contains(target), "unpartitioned switch target");
            outs() << ' ' << target;
        }

        outs() << '\n';
    }

    void report(const x86::RecoveredFunctionGroup &group) {
        for (const auto &[rva, fn] : group.functions()) {
            outs() << "body " << rva << ' ' << fn.mayReturn << '\n';
            for (const auto &[leader, block] : fn.graph) {
                if (block.table) {
                    reportSwitch(fn, block, *block.table);
                }
            }

            for (const auto &[pc, site] : fn.calls) {
                check(site.caller == rva && site.instruction == pc, "misindexed call");
                reportCall(site);
            }
        }
    }

    // These fixtures have one checked CALL and no other guest calls. Match LLVM
    // values and edges, independently of the recovery site's candidate list.
    const BasicBlock *selected(const SwitchInst &jump, uint64_t address) {
        const auto arm =
            jump.findCaseValue(ConstantInt::get(Type::getInt64Ty(jump.getContext()), address));
        return arm == jump.case_default() ? jump.getDefaultDest() : arm->getCaseSuccessor();
    }

    void bareFailure(const BasicBlock &block) {
        const auto *ret = dyn_cast<ReturnInst>(block.getTerminator());
        check(block.size() == 1 && ret && number(ret->getReturnValue(), 0),
              "failure changed the result or continued");
    }

    const BasicBlock &onSuccess(const BasicBlock &block, const Value *condition) {
        const auto *branch = dyn_cast<CondBrInst>(block.getTerminator());
        check(branch && branch->getCondition() == condition, "wrong success condition");
        bareFailure(*branch->getSuccessor(1));
        return *branch->getSuccessor(0);
    }

    // Trace both mappings to the one scalar operation. No native address may
    // escape the null checks, pointer PHIs and final load/store.
    const Value *scalarAddress(const Value *pointer, bool write) {
        const auto *location = dyn_cast<PHINode>(pointer);
        check(location && location->hasOneUse() && location->getNumIncomingValues() == 2,
              "wrong scalar borrow");
        const PHINode *source = nullptr;
        for (const auto &item : location->incoming_values()) {
            if (const auto *phi = dyn_cast<PHINode>(item.get())) {
                source = phi;
            }
        }

        check(source && source->hasOneUse() && source->getNumIncomingValues() == 2 &&
                  source->getParent()->getSingleSuccessor() == location->getParent() &&
                  location->getIncomingValueForBlock(source->getParent()) == source,
              "wrong process mapping");
        const auto *image = dyn_cast<CallBase>(source->getIncomingValue(0));
        const auto *resolver = dyn_cast<CallBase>(source->getIncomingValue(1));
        check(image && resolver && image->hasNUses(2) && resolver->hasNUses(2) &&
                  image->getCalledFunction() && resolver->getCalledFunction() &&
                  image->getCalledFunction()->getName() == "forge_image_address" &&
                  resolver->getCalledFunction()->getName() == "forge_rt_resolve_process_scalar" &&
                  number(image->getArgOperand(1), 8) && number(image->getArgOperand(2), write) &&
                  resolver->getArgOperand(1) == image->getArgOperand(0) &&
                  number(resolver->getArgOperand(2), 8) &&
                  number(resolver->getArgOperand(3), write ? FORGE_RT_WRITE : FORGE_RT_READ),
              "wrong scalar address, width or access");
        const auto *fallback = dyn_cast<CondBrInst>(image->getParent()->getTerminator());
        const auto *valid = dyn_cast<CondBrInst>(resolver->getParent()->getTerminator());
        using namespace PatternMatch;
        check(fallback && valid &&
                  match(fallback->getCondition(),
                        m_SpecificICmp(ICmpInst::ICMP_EQ, m_Specific(image), m_Zero())) &&
                  fallback->getSuccessor(0) == resolver->getParent() &&
                  fallback->getSuccessor(1) == source->getParent() &&
                  source->getIncomingBlock(0) == image->getParent() &&
                  match(valid->getCondition(),
                        m_SpecificICmp(ICmpInst::ICMP_NE, m_Specific(resolver), m_Zero())),
              "wrong mapping guard");
        const auto &success = onSuccess(*resolver->getParent(), valid->getCondition());
        check(source->getIncomingBlock(1) == &success &&
                  success.getSingleSuccessor() == source->getParent(),
              "resolver result bypassed the borrow");
        if (!write) {
            // No call, push or result store between mapping and coverage.
            for (const auto *block : {image->getParent(), resolver->getParent(), &success,
                                      source->getParent(), location->getParent()}) {
                for (const auto &step : *block) {
                    check(&step == image || &step == resolver ||
                              (!isa<CallBase>(step) && !step.mayWriteToMemory()),
                          "mutation before coverage");
                }
            }

            const auto *before = image->getParent()->getSinglePredecessor();
            const auto *choice = before ? dyn_cast<CondBrInst>(before->getTerminator()) : nullptr;
            check(choice && number(choice->getCondition(), 0) &&
                      choice->getSuccessor(1) == image->getParent(),
                  "cell read bypassed image memory");
        }

        return image->getArgOperand(0);
    }

    void checkMiss(const SwitchInst &coverage, const LoadInst &sample, uint32_t pc, uint32_t cell) {
        const auto &trace = serviceCall(*coverage.getFunction(), "forge_observe_uncovered_call");
        const auto &miss = *coverage.getDefaultDest();
        check(trace.getParent() == &miss && trace.arg_size() == 3 &&
                  number(trace.getArgOperand(0), pc) && number(trace.getArgOperand(1), cell) &&
                  trace.getArgOperand(2) == &sample,
              "unattributed coverage miss");
        const auto *ret = dyn_cast<ReturnInst>(miss.getTerminator());
        check(ret && number(ret->getReturnValue(), 0), "coverage miss resumed");
        unsigned writes = 0;
        for (const auto &step : miss) {
            if (const auto *store = dyn_cast<StoreInst>(&step)) {
                const auto *address = store->getPointerOperand();
                check(field(address, "process.result", writes) &&
                          number(store->getValueOperand(),
                                 writes ? FORGE_RT_OK : FORGE_RT_UNSUPPORTED),
                      "wrong coverage miss result");
                ++writes;
            } else {
                check(&step == &trace || !step.mayWriteToMemory(), "side effect on coverage miss");
            }
        }

        check(writes == 2, "incomplete coverage miss result");
    }

    // The address and data both pass through guest registers. Require the
    // alias store to dominate the actual load, even when B is uncovered.
    void checkBeforeCall(const LoadInst &sample, const SwitchInst &dispatch,
                         const DominatorTree &tree, uint64_t cell, uint64_t second, bool alias) {
        unsigned reads = 0, writes = 0, setup = 0, transfers = 0;
        for (const auto &step : instructions(sample.getFunction())) {
            check(!isa<IntToPtrInst, PtrToIntInst>(step), "guest/native pointer conversion");
            if (const auto *call = dyn_cast<CallBase>(&step)) {
                check(call->getCalledFunction(), "indirect native transfer");
                if (call->getCalledFunction()->getName().starts_with("forge_guest_")) {
                    check(tree.dominates(&dispatch, call), "guest call before selection");
                    ++transfers;
                }
            }

            if (const auto *load = dyn_cast<LoadInst>(&step)) {
                reads += checkedRead(*load, cell, 8, FORGE_RT_READ);
            }

            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store || !store->getValueOperand()->getType()->isIntegerTy(64)) {
                continue;
            }

            const auto *pointer = store->getPointerOperand();
            if (isa<PHINode>(pointer)) {
                const auto *sum = dyn_cast<BinaryOperator>(scalarAddress(pointer, true));
                check(sum && sum->getOpcode() == Instruction::Add &&
                          number(sum->getOperand(0), 8) &&
                          number(registerSource(sum->getOperand(1), 2, tree), cell - 8) &&
                          number(registerSource(store->getValueOperand(), 0, tree), second) &&
                          tree.dominates(store, &sample),
                      "lost alias write");
                ++writes;
            }

            if (field(pointer, "registers", x86::rspIndex) && !tree.dominates(&sample, store)) {
                check(tree.dominates(store, &sample) &&
                          PatternMatch::match(store->getValueOperand(),
                                              PatternMatch::m_Sub(PatternMatch::m_Value(),
                                                                  PatternMatch::m_SpecificInt(40))),
                      "CALL changed RSP before the read");
                ++setup;
            }

            if (stackIndex(pointer, "stack.bytes") ||
                (stackIndex(pointer, "stack.valid") &&
                 !number(store->getValueOperand(), UINT64_MAX))) {
                check(store->getParent() == dispatch.getParent(), "early return-slot change");
            }
        }

        check(reads == 1 && writes == unsigned(alias) && setup == 1 &&
                  transfers == dispatch.getNumCases(),
              "wrong scalar access, RSP setup or transfer count");
    }

    struct Choice {
        uint32_t rva;
        uint64_t result;
    };

    const BasicBlock &checkArm(const SwitchInst &jump, uint64_t base, Choice expected) {
        const auto [rva, result] = expected;
        const auto *block = selected(jump, base + rva);
        const auto *body = jump.getModule()->getFunction("forge_guest_" + utohexstr(rva, true));
        check(body && !body->empty(), "missing selected body");
        const auto &call = serviceCall(*jump.getFunction(), body->getName());
        check(call.getParent() == block && call.getArgOperand(0) == jump.getFunction()->getArg(0),
              "wrong selected body");
        unsigned definitions = 0;
        for (const auto &step : instructions(body)) {
            if (const auto *store = dyn_cast<StoreInst>(&step);
                store && field(store->getPointerOperand(), "registers", 0)) {
                const auto *ret = dyn_cast<ReturnInst>(step.getParent()->getTerminator());
                check(ret && number(ret->getReturnValue(), 1) &&
                          number(store->getValueOperand(), result),
                      "wrong returned constant");
                ++definitions;
            }
        }
        const auto *next = onSuccess(*block, &call).getSingleSuccessor();
        check(definitions == 1 && next, "missing body result or continuation");
        return *next;
    }

    constexpr uint64_t protectedWord = 0xfefefefefefefefeULL;

    const Value *checkPush(const SwitchInst &dispatch, uint64_t resume) {
        const Value *data = nullptr, *marks = nullptr, *rsp = nullptr;
        unsigned stores = 0;
        for (const auto &step : *dispatch.getParent()) {
            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store || !store->getValueOperand()->getType()->isIntegerTy(64)) {
                continue;
            }

            ++stores;
            const auto *address = store->getPointerOperand();
            const auto *value = store->getValueOperand();
            if (number(value, resume)) {
                data = stackIndex(address, "stack.bytes");
            } else if (number(value, protectedWord)) {
                marks = stackIndex(address, "stack.valid");
            } else if (field(address, "registers", x86::rspIndex)) {
                rsp = value;
            }
        }

        using namespace PatternMatch;
        const Value *current = nullptr;
        check(stores == 3 && data && marks == data && rsp &&
                  match(rsp, m_Sub(m_Load(m_Value(current)), m_SpecificInt(8))) &&
                  field(current, "registers", x86::rspIndex) &&
                  match(data, m_Sub(m_Specific(rsp), m_SpecificInt(FORGE_RT_STACK_BASE))),
              "wrong protected return push");
        return rsp;
    }

    void checkPop(const BasicBlock &join, const Value *rsp, uint64_t resume) {
        using namespace PatternMatch;
        const auto *frame = dyn_cast<CondBrInst>(join.getTerminator());
        const Value *actual = nullptr;
        check(frame &&
                  match(frame->getCondition(),
                        m_SpecificICmp(ICmpInst::ICMP_EQ, m_Value(actual), m_Specific(rsp))) &&
                  isa<LoadInst>(actual) &&
                  field(cast<LoadInst>(actual)->getPointerOperand(), "registers", x86::rspIndex),
              "wrong return RSP check");
        checkFault(*frame->getSuccessor(1));
        const auto *slot = dyn_cast<CondBrInst>(frame->getSuccessor(0)->getTerminator());
        const Value *bytes = nullptr, *marks = nullptr;
        check(slot && match(slot->getCondition(),
                            m_And(m_SpecificICmp(ICmpInst::ICMP_EQ, m_Load(m_Value(bytes)),
                                                 m_SpecificInt(resume)),
                                  m_SpecificICmp(ICmpInst::ICMP_EQ, m_Load(m_Value(marks)),
                                                 m_SpecificInt(protectedWord)))),
              "wrong return value or protection check");
        checkFault(*slot->getSuccessor(1));
        const auto *offset = stackIndex(bytes, "stack.bytes");
        check(offset && stackIndex(marks, "stack.valid") == offset &&
                  match(offset, m_Sub(m_Specific(rsp), m_SpecificInt(FORGE_RT_STACK_BASE))),
              "wrong protected slot");

        unsigned pops = 0, clears = 0, results = 0;
        for (const auto &step : *slot->getSuccessor(0)) {
            const auto *store = dyn_cast<StoreInst>(&step);
            if (!store) {
                continue;
            }
            const auto *address = store->getPointerOperand();
            const auto *value = store->getValueOperand();
            const Value *source = nullptr;
            clears += stackIndex(address, "stack.valid") == offset && number(value, UINT64_MAX);
            pops += clears == 1 && field(address, "registers", x86::rspIndex) &&
                    match(value, m_Add(m_Specific(actual), m_SpecificInt(8)));
            results +=
                pops == 1 && field(address, "registers", 0) &&
                match(value, m_ZExt(m_Add(m_Trunc(m_Load(m_Value(source))), m_SpecificInt(7)))) &&
                field(source, "registers", 0);
        }

        check(clears == 1 && pops == 1 && results == 1, "wrong pop or continuation");
    }

    // In both small fixtures the only writable section has a single 32-byte
    // fragment, with eight leading bytes before the first relocated pointer.
    void checkInitialCells(const llvm::Module &module, uint64_t cell,
                           std::array<uint64_t, 2> expected) {
        const auto [a, b] = expected;
        const auto *ranges = module.getNamedGlobal("image.ranges");
        const auto *fragment = module.getNamedGlobal("image.fragment.bytes");
        check(ranges && ranges->hasInitializer() && fragment && fragment->hasInitializer(),
              "missing live cell mapping");
        const auto *data = dyn_cast<ConstantDataSequential>(fragment->getInitializer());
        check(data && data->getRawDataValues().size() == 32, "unexpected cell initializer");
        const auto *bytes = data->getRawDataValues().data();
        check(support::endian::read64le(bytes + 8) == a &&
                  support::endian::read64le(bytes + 16) == b,
              "wrong relocated fixture values");
        const auto *row = ranges->getInitializer()->getAggregateElement(1U);
        check(row && number(row->getAggregateElement(0U), cell - 8) &&
                  number(row->getAggregateElement(1U), 32) &&
                  number(row->getAggregateElement(4U), FORGE_RT_READ | FORGE_RT_WRITE),
              "CALL cell lost writable storage");
    }

    void checkCellIR(const AnalyzedImage &analysis, const llvm::Module &module, uint64_t base,
                     bool pair, bool alias) {
        auto *root =
            module.getFunction("forge_guest_" + utohexstr(symbol(analysis, "entry"), true));
        check(root && !root->empty(), "missing caller");
        const DominatorTree tree(*root);
        SmallVector<const SwitchInst *, 2> switches;
        for (const auto &step : instructions(*root)) {
            if (const auto *jump = dyn_cast<SwitchInst>(&step)) {
                switches.push_back(jump);
            }
        }

        check(switches.size() == 2, "wrong selection count");
        const auto &coverage = *switches[0];
        const auto &dispatch = *switches[1];
        const auto *sample = dyn_cast<LoadInst>(coverage.getCondition());
        const auto cell = symbol(analysis, "cell");
        const auto a = symbol(analysis, "first");
        const auto b = symbol(analysis, "second");
        const auto resume = base + symbol(analysis, "resume");
        check(sample && sample->getType()->isIntegerTy(64) && sample->hasNUses(3) &&
                  sample->getParent() == coverage.getParent() &&
                  scalarAddress(sample->getPointerOperand(), false) ==
                      ConstantInt::get(sample->getType(), base + cell) &&
                  dispatch.getCondition() == sample && coverage.getNumCases() == 1U + pair &&
                  dispatch.getNumCases() == coverage.getNumCases() &&
                  isa<UnreachableInst>(dispatch.getDefaultDest()->getTerminator()),
              "wrong checked load or selection");
        checkInitialCells(module, base + cell, {base + a, base + b});
        checkBeforeCall(*sample, dispatch, tree, base + cell, base + b, alias);
        checkMiss(coverage, *sample, symbol(analysis, "invoke"), cell);
        const auto *hit = selected(coverage, base + a);
        check(hit != coverage.getDefaultDest() && tree.dominates(hit, dispatch.getParent()) &&
                  selected(coverage, base + b) == (pair ? hit : coverage.getDefaultDest()),
              "wrong set before frame mutation");
        for (const uint64_t va :
             std::array<uint64_t, 5>{0, 0x12345678fedcba98ULL, base + a + 1,
                                     (base + a) ^ (uint64_t{1} << 32U), uint32_t(base + b)}) {
            check(selected(coverage, va) == coverage.getDefaultDest(),
                  "uncovered VA selected a body");
        }

        const auto *rsp = checkPush(dispatch, resume);
        const auto &join = checkArm(dispatch, base, {a, 101});
        if (pair) {
            check(&checkArm(dispatch, base, {b, 202}) == &join, "different continuations");
        }
        checkPop(join, rsp, resume);
    }

    // Dispose of each modified copy without passing it back to the compiler.
    void corruptCellIR(const AnalyzedImage &analysis, const llvm::Module &module, uint64_t base,
                       StringRef change) {
        const auto copy = CloneModule(module);
        auto *body = copy->getFunction("forge_guest_" + utohexstr(symbol(analysis, "entry"), true));
        auto *other =
            copy->getFunction("forge_guest_" + utohexstr(symbol(analysis, "second"), true));
        check(body && other, "missing control body");
        if (change == "body") {
            other->deleteBody();
        } else {
            for (auto &step : instructions(body)) {
                auto *store = dyn_cast<StoreInst>(&step);
                if (change == "early" && store &&
                    field(store->getPointerOperand(), "registers", x86::rspIndex)) {
                    const auto &read = serviceCall(*body, "forge_observe_uncovered_call");
                    auto *sample = cast<LoadInst>(read.getArgOperand(2));
                    IRBuilder<> builder(sample);
                    builder.CreateStore(store->getValueOperand(), store->getPointerOperand());
                    break;
                }

                if (change == "alias" && store && isa<PHINode>(store->getPointerOperand())) {
                    store->eraseFromParent();
                    break;
                }

                if (change == "return" && store &&
                    stackIndex(store->getPointerOperand(), "stack.bytes")) {
                    store->setOperand(0, ConstantInt::get(store->getValueOperand()->getType(),
                                                          base + symbol(analysis, "resume") + 1));
                    break;
                }

                if (auto *jump = dyn_cast<SwitchInst>(&step); change == "upper" && jump) {
                    const auto arm = *jump->case_begin();
                    auto *value = arm.getCaseValue();
                    arm.setValue(ConstantInt::get(Type::getInt64Ty(value->getContext()),
                                                  value->getZExtValue() ^ (uint64_t{1} << 32U)));
                    break;
                }
            }
        }

        checkCellIR(analysis, *copy, base, true, true);
        throw std::runtime_error("negative control escaped the IR checks");
    }

    // A terminal callee can physically return to propagate a fault or exit.
    // Only the delayed RET in B may reach the protected pop in this fixture.
    void checkTerminalArms(const AnalyzedImage &analysis, const llvm::Module &module, uint64_t base,
                           bool late) {
        const auto *body =
            module.getFunction("forge_guest_" + utohexstr(symbol(analysis, "entry"), true));
        check(body && !body->empty(), "missing terminal caller");
        const auto a = symbol(analysis, "first");
        const auto b = symbol(analysis, "second");
        const auto &first = serviceCall(*body, "forge_guest_" + utohexstr(a, true));
        const auto &second = serviceCall(*body, "forge_guest_" + utohexstr(b, true));
        const auto *parent = first.getParent()->getSinglePredecessor();
        const auto *dispatch = parent ? dyn_cast<SwitchInst>(parent->getTerminator()) : nullptr;
        check(dispatch && dispatch->getNumCases() == 2 &&
                  selected(*dispatch, base + a) == first.getParent() &&
                  selected(*dispatch, base + b) == second.getParent(),
              "wrong terminal arm");
        const auto resume = base + symbol(analysis, "resume");
        const auto *rsp = checkPush(*dispatch, resume);

        const auto stops = [](const auto &call) {
            const auto *ret = dyn_cast_or_null<ReturnInst>(call.getNextNode());
            return call.getParent()->size() == 2 && ret && number(ret->getReturnValue(), 0);
        };
        check(stops(first), "terminal A resumed");
        if (late) {
            const auto *join = onSuccess(*second.getParent(), &second).getSingleSuccessor();
            check(join, "missing delayed continuation");
            checkPop(*join, rsp, resume);
        } else {
            check(stops(second), "terminal B resumed");
        }
    }

    // Only B writes RBX. Capture both bits and marks before selection and
    // compare both after either normal return, before the continuation.
    void checkNonvolatileArm(const AnalyzedImage &analysis, const llvm::Module &module) {
        auto *body =
            module.getFunction("forge_guest_" + utohexstr(symbol(analysis, "entry"), true));
        check(body && !body->empty(), "missing nonvolatile caller");
        const DominatorTree tree(*body);
        const auto &first =
            serviceCall(*body, "forge_guest_" + utohexstr(symbol(analysis, "first"), true));
        const auto &second =
            serviceCall(*body, "forge_guest_" + utohexstr(symbol(analysis, "second"), true));

        const auto *join = onSuccess(*first.getParent(), &first).getSingleSuccessor();
        check(join && onSuccess(*second.getParent(), &second).getSingleSuccessor() == join,
              "missing common RBX return path");

        const auto sameSlot = [&](const Value *predicate, StringRef storage) {
            const auto *eq = dyn_cast<ICmpInst>(predicate);
            if (!eq || eq->getPredicate() != ICmpInst::ICMP_EQ) {
                return false;
            }

            const auto *after = dyn_cast<LoadInst>(eq->getOperand(0));
            const auto *before = dyn_cast<LoadInst>(eq->getOperand(1));
            return before && after && before->getType()->isIntegerTy(64) &&
                   field(before->getPointerOperand(), storage, 9) &&
                   field(after->getPointerOperand(), storage, 9) &&
                   tree.dominates(before, &first) && tree.dominates(before, &second) &&
                   tree.dominates(join, after->getParent());
        };

        const CondBrInst *guard = nullptr;
        const Instruction *resume = nullptr;
        for (const auto &step : instructions(*body)) {
            if (const auto *branch = dyn_cast<CondBrInst>(&step)) {
                const auto *both = dyn_cast<BinaryOperator>(branch->getCondition());
                if (both && both->getOpcode() == Instruction::And &&
                    sameSlot(both->getOperand(0), "registers") &&
                    sameSlot(both->getOperand(1), "register.marks")) {
                    check(!guard, "duplicate RBX check");
                    guard = branch;
                }
            }

            if (step.getOpcode() == Instruction::Add && step.getType()->isIntegerTy(32) &&
                number(step.getOperand(1), 7)) {
                resume = &step;
            }
        }

        check(guard && resume && tree.dominates(join, guard->getParent()) &&
                  tree.dominates(guard->getSuccessor(0), resume->getParent()),
              "RBX or its origins escaped verification");
        checkFault(*guard->getSuccessor(1), FORGE_RT_FAULT_ABI);
    }

    void checkIsolation(const x86::RecoveredFunctionGroup &group, const llvm::Module &module) {
        ExecutableReadiness readiness;
        try {
            x86::recordExecutableRecovery(readiness, group);
            throw std::runtime_error("experimental recovery established readiness");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::ExecutableStartup && !readiness.recoveryComplete &&
                      readiness.calls.empty(),
                  "unexpected readiness failure");
        }

        try {
            validateNativeABI(module, NativeArtifactRole::Process);
            throw std::runtime_error("experimental module passed packaging checks");
        } catch (const InspectionError &error) {
            check(error.kind == FailureCode::VerificationFailed &&
                      StringRef(error.what()).contains("external C artifact accessor") &&
                      !module.getFunction("forge_lifted_artifact"),
                  "unexpected packaging failure");
        }
    }

    void checkedCalls(const AnalyzedImage &analysis, StringRef mode) {
        const auto base =
            analysis.module().imageBase + (mode.consume_back("-rebased") ? 0x3210000 : 0);
        if (mode == "function" || mode == "other") {
            const auto entry = x86::validateEntry(
                analysis, symbol(analysis, mode == "function" ? "entry" : "first"));
            const auto recovery =
                mode == "function" ? x86::RecoveryMode::FunctionLift : x86::RecoveryMode::PeEntry;
            const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr, recovery,
                                                    nullptr, x86::CheckedCallExperiment{});
            throw std::runtime_error("unexpected admission outside managed PE entry");
        }

        if (mode == "off") {
            LLVMContext context;
            ExecutableReadiness readiness;
            const auto module = generateExecutableIR(analysis, base, context, readiness);
            check(readiness.recoveryComplete &&
                      !module->getFunction("forge_observe_uncovered_call"),
                  "experiment leaked into ordinary admission");
            module->print(outs(), nullptr);
            return;
        }

        x86::CheckedCallExperiment experiment;
        if (mode.consume_front("pair")) {
            experiment.fixture = {symbol(analysis, "invoke"), symbol(analysis, "alternate")};
        } else {
            check(mode.consume_front("one"), "expected one or pair");
        }

        check(mode.empty() || mode == "-dump" || mode == "-oracle" || mode == "-alias" ||
                  mode == "-nonvolatile" || mode == "-late" || mode == "-terminal" ||
                  mode.starts_with("-break-"),
              "unknown checked call mode");
        x86::observeCheckedCallIR(
            analysis, base, experiment, [&](const auto &group, const auto &module) {
                checkIsolation(group, module);
                if (mode == "-dump") {
                    module.print(outs(), nullptr);
                    return;
                }

                if (mode.consume_front("-break-")) {
                    corruptCellIR(analysis, module, base, mode);
                }

                if (mode == "-nonvolatile") {
                    checkNonvolatileArm(analysis, module);
                } else if (mode == "-late" || mode == "-terminal") {
                    checkTerminalArms(analysis, module, base, mode == "-late");
                } else if (!mode.empty()) {
                    checkCellIR(analysis, module, base, experiment.fixture.has_value(),
                                mode == "-alias");
                }

                report(group);
                for (const auto &[pc, proof] : group.revokedBranches()) {
                    outs() << "revoked " << pc << ' ' << proof.reason << '\n';
                }
            });
    }

    std::vector<win64::ServiceBinding> testServices(StringRef mode) {
        std::vector<win64::ServiceBinding> catalogue(std::begin(win64::services),
                                                     std::end(win64::services));
        if (mode == "unknown" || mode == "ambiguous" || mode == "stack-arguments") {
            auto service = llvm::find_if(
                catalogue, [](const auto &binding) { return binding.name == "_stricmp"; });
            check(service != catalogue.end(), "missing test service");

            if (mode == "unknown") {
                service->returningEffects = win64::ReturningEffects::Unknown;
            } else if (mode == "ambiguous") {
                catalogue.push_back(*service);
            } else {
                static constexpr std::array arguments{win64::nullableString, win64::nullableString,
                                                      win64::nullableString, win64::nullableString,
                                                      win64::nullableString};
                service->arguments = arguments;
            }
        }

        return catalogue;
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
    auto checked = mode;
    if (checked.consume_front("checked-")) {
        checkedCalls(analysis, checked);
        return 0;
    }

    const auto root = mode == "other" ? symbol(analysis, "entry") : analysis.module().entryPoint;
    const auto entry = x86::validateEntry(analysis, root);
    for (const auto &item : analysis.module().exports) {
        for (const auto &name : item.names) {
            outs() << "label " << name << ' ' << item.rva << '\n';
        }
    }

    const auto partial = [](const x86::RecoveredFunctionGroup &group,
                            const InspectionError &error) {
        report(group);
        outs() << "failure " << error.context.instructionRva.value_or(0) << ' '
               << error.context.importSlot.value_or(0) << '\n';

        if (!error.context.importDll.empty()) {
            outs() << "failed-import " << error.context.importDll << ' '
                   << error.context.importSymbol << '\n';
        }
    };
    const auto bound = [](uint32_t, const x86::Step &step, const x86::ExternalCallTarget &target) {
        outs() << "binding " << step.rva << ' ' << target.binding.name << '\n';
    };

    const auto recovery =
        mode == "function" ? x86::RecoveryMode::FunctionLift : x86::RecoveryMode::PeEntry;
    const auto catalogue = testServices(mode);
    const x86::RecoveredFunctionGroup group(entry, catalogue, partial, recovery, bound);
    report(group);

    auto savedMode = mode;
    const bool rebased = savedMode.consume_back("-rebased");
    if (savedMode == "saved" || savedMode == "omit-data" || savedMode == "omit-marks") {
        checkSavedIR(analysis, group, analysis.module().imageBase + (rebased ? 0x3210000 : 0),
                     savedMode);
    }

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
