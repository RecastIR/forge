# SHV.0 · Should Forge add a secondary verification host?

**DEFER a new Linux execution profile.** The maintainer [accepted all five decisions](decisions.md) on December 12, 2026. Keep macOS ARM64 as the sole production target and preserve Windows x64 as the next production host. A2 can proceed independently. Focus near-term review on an LLVM equality discrepancy and on failures already detectable before native assignment.

Research only, based on [accepted main 1cc33fb9](baseline.md). No compiler, runtime, test, CI or qualification behavior changed.

## What changed the assessment

1. **Existing Linux diagnostics already exposed a material compiler issue.** We reproduced four historical baseline REP mismatches and all four affected ordinary groups on current main. A reduced LLVM 23.1.5 Linux x64 module returned inequality for an unchanged cell. ARM64 objects for both OSes compare a reloaded value with itself, raising a separate missed-change risk. This is static ARM evidence. No ARM execution or production failure is inferred. [Investigation and controls](discrepancies.md)
2. **Linux already has considerable reach.** The core-only build registered 62 of 89 ordinary native suite names. All 19 selected checks passed. One runtime-only test failed under sandbox restrictions and passed in isolation outside them. The retained gate shows 765/765 cells for its 24 selected qualified claims. A Linux execution could add variation but cannot fill the 56 missing cells in the wider 971-cell view. [Coverage and denominators](coverage.md)
3. **A function harness needs no standalone Linux publisher.** Existing tooling executed both retargeted add variants. Resolution before lifting, independent ABI checks and ELF validation would still require new work. Identical runtime record layouts coexist with different ARM64 stack argument conventions. [Minimum boundary](minimum-profile.md)
4. **The best observed cost opportunity precedes native execution.** Across 13 attempts, macOS consumed 44,055 of 53,866 assigned seconds. Three ordinary attempts had a Linux failure before any macOS assignment. Their combined 12,326 macOS seconds are an optimistic ceiling with potential lost diagnostics. No incremental translated Linux prevention was demonstrated. Public standard-runner minutes have no assumed cash value. [Economics and break-even](economics.md)

## What to review

- **CPU and LLVM integration** should independently examine the [small reproducer](evidence/E5b.txt) and [negative controls](evidence/E5c.txt). Keep failed observations and native obligations intact.
- **CI, BUILD and TOOL** should compare portable pre-submission checks and legitimate evidence reuse against the cost of another execution environment. No new hosted work is requested.
- **Application owners** should revisit the decision after comparable A2 evidence or a critical correctness gap that cheaper checks cannot isolate. [Application readiness](application-readiness.md) · [Conditional roadmap and ARM64 experiment](roadmap.md)

## Research record

[Baseline and publication guard](baseline.md) · [Dependency analysis](architecture.md) · [Machine inventory](inventory.json) · [Alternatives](alternatives.md) · [Evidence model](verification.md) · [Accepted decisions](decisions.md) · [Validation, costs and limitations](validation.md) · [Campaign ledger](evidence/campaign.tsv)

Implementation and hosted execution require separate authorization. The inventory is descriptive. Draft PR creation would start the ordinary workflow under the inspected triggers, so publication is limited to the research branch.
