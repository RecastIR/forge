#include "../support/switch_guard.h"
#include "analysis/analysis.h"
#include "forge/process.h"
#include "lift/lift.h"
#include "lift/operands.h"
#include "lift/recovery.h"
#include "lift/service_location.h"

#include "llvm/Analysis/ConstantFolding.h"
#include "llvm/IR/Dominators.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Instructions.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/Endian.h"
#include "llvm/Support/raw_ostream.h"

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
