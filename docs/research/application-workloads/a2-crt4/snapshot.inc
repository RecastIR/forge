// Included only in a disposable observer, while all discovery objects are live.
// 'graph' is proveCell's unmodified lookup. None of the queries feed recovery.
llvm::errs() << "@snapshot " << phase << ' ' << staging.size() << ' ' << localCalls.size() << ' '
             << refusals.retries << '\n';

for (const auto &[caller, body] : staging) {
    llvm::errs() << "@body " << caller << ' ' << body.cfg.steps().size() << ' ' << body.mayReturn
                 << ' ' << body.hasDeferredFailure() << '\n';

    for (const auto &[site, step] : body.cfg.steps()) {
        llvm::errs() << "@step " << caller << ' ' << site << ' ' << step.opcode << ' ' << step.next
                     << ' ' << step.directCallTarget().value_or(0) << ' '
                     << inputs.hasImportReturn(site) << ' ' << inputs.preservesImage(site) << '\n';

        if (site == 0xe041 || site == 0xd66f || site == 0xd84b || site == 0xd85e) {
            FrameStores query{inputs, graph, instructions, operands};
            const auto reason = query.check(caller, step, site == 0xe041 || site == 0xd66f ? 8 : 4);
            llvm::errs() << "@frame " << site << ' ' << reason.value_or("proved") << '\n';
        }
    }

    for (const auto &[site, item] : body.resolutions) {
        if (const auto *ext = std::get_if<ExternalCallTarget>(&item)) {
            const auto &service = ext->binding;
            llvm::errs() << "@bound " << caller << ' ' << site << ' ' << ext->thunkRva.value_or(0)
                         << ' ' << ext->slot << ' ' << service.dll << ' ' << service.name << ' '
                         << service.nativeSymbol << ' '
                         << (service.returningEffects == win64::ReturningEffects::Unknown) << '\n';
        } else if (const auto *error = std::get_if<std::exception_ptr>(&item)) {
            try {
                std::rethrow_exception(*error);
            } catch (const InspectionError &e) {
                llvm::errs() << "@failed " << caller << ' ' << site << ' '
                             << failureKind(e.kind).code << ' ' << e.what() << '\n';
            }
        }
    }
}
llvm::errs() << "@end " << phase << '\n';
