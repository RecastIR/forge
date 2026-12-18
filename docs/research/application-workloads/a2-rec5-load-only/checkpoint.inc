// Included only in a disposable observer of the application checkpoint. 'row' is a staged
// writable-cell call, 'step' its CALL, 'phase' the point of observation and 'walk' whether
// to add the diagnostic prefix walk. The walk runs on a copy and its result goes to the
// log alone. Nothing here feeds recovery.
{
    const bool guarded = row.basis == CellAdmission::GuardedInitialTarget;
    llvm::errs() << '@' << phase << ' ' << row.caller << ' ' << step.rva << ' ' << row.producer
                 << ' ' << step.registerLoad->slot << ' ' << row.target << ' '
                 << (guarded ? "guarded-initial-target" : "prefix-proof") << '\n';

    if (walk && guarded) {
        LocalCall walked{row.caller, row.producer, row.target};
        std::string verdict = "proved";
        try {
            proveCell(walked, step);
        } catch (const InspectionError &error) {
            verdict = std::string("refused ") + error.what();
        }

        llvm::errs() << "@walk " << phase << ' ' << step.rva << ' ' << verdict << '\n';
    }
}
