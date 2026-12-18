// Inserted only in the disposable copy of the existing binding observer.
const auto inspect = [&](const x86::RecoveredFunctionGroup &g) {
    llvm::outs() << "group " << g.root() << ' ' << g.functions().size() << '\n';
    for (const auto &[rva, fn] : g.functions()) {
        llvm::outs() << "body " << rva << ' ' << fn.graph.size() << ' ' << fn.calls.size() << '\n';
        for (const auto &[leader, block] : fn.graph) {
            if (!block.table) {
                continue;
            }

            const auto &table = *block.table;
            const auto *guard = fn.instructionContaining(table.guardRva);
            if (!guard || guard->rva != table.guardRva || !guard->admitsTaken() ||
                !guard->admitsFallthrough() || guard->flow != x86::Flow::Conditional ||
                block.steps.empty() || block.exit != x86::Flow::Indirect ||
                block.successors.size() != table.count) {
                std::abort();
            }

            llvm::outs() << "switch " << rva << ' ' << block.steps.back().rva << ' '
                         << table.compareRva << ' ' << table.guardRva << ' ' << table.loadRva << ' '
                         << table.tableRva << ' ' << guard->relativeTarget();
            for (auto arm : block.successors) {
                if (!fn.graph.contains(arm)) {
                    std::abort();
                }

                llvm::outs() << ' ' << arm;
            }

            llvm::outs() << '\n';
        }

        for (const auto &[site, call] : fn.calls) {
            const auto *step = fn.instructionContaining(site);
            if (!step || step->rva != site || call.caller != rva || call.instruction != site) {
                std::abort();
            }

            if (const auto *ext = call.external()) {
                llvm::outs() << "resolved " << ext->thunkRva.value_or(0) << ' ';
                report(rva, *step, *ext);
                if (step->isRegisterCall()) {
                    llvm::outs() << "register " << rva << ' ' << site << ' ' << call.block << ' '
                                 << step->next << ' ' << call.continuation.value_or(0) << '\n';
                }
            } else if (!call.table()) {
                const auto &target = call.guest();
                llvm::outs() << "guest " << rva << ' ' << call.block << ' ' << site << ' '
                             << step->opcode << ' ' << target.evidenceRva << ' ' << target.rva
                             << ' ' << call.continuation.value_or(0) << ' '
                             << g.functions().contains(target.rva) << '\n';
            }
        }
    }
};
const auto failure = [&](const x86::RecoveredFunctionGroup &g, const InspectionError &e) {
    const auto &c = e.context;
    llvm::outs() << "failure " << failureKind(e.kind).stage << ' '
                 << c.functionRva.value_or(g.root()) << ' ' << c.blockRva.value_or(0) << ' '
                 << c.instructionRva.value_or(0) << ' ' << c.opcode << ' '
                 << c.importSlot.value_or(0) << ' ' << c.branchTarget.value_or(0) << '\n';
    inspect(g);
};
