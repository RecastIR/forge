if (const auto *cell = call.checkedCell()) {
    const auto *next = fn.instructionContaining(step->next);
    for (const auto target : cell->targets) {
        llvm::outs() << "checked " << rva << ' ' << site << ' ' << cell->cell << ' ' << target
                     << ' ' << step->next << ' ' << call.continuation.value_or(0) << ' '
                     << (step->flow == x86::Flow::Fallthrough) << ' '
                     << (next && next->rva == step->next) << '\n';
    }
    continue;
}
