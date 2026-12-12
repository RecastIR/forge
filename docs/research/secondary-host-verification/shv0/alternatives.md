# Comparing the verification options

**Prefer existing portable checks, independent controls and CI analysis.** Retain the x64 supplemental route for focused investigations. Defer both resolved Linux profiles. [Measured campaigns](economics.md) identify scheduling opportunities, while [the strongest new compiler result](discrepancies.md) came from existing translation infrastructure plus a tiny independent reduction.

## Marginal coverage over today's gate

“Independent” means a separately derived expected result. None of the translated alternatives creates that by itself. All alternatives keep native Darwin qualification.

| Choice | New diagnostic or evidence | ISA and native ABI reach | Principal blind spot or cost of misinterpretation |
|---|---|---|---|
| 0. Continue today | No new coverage. Existing campaigns and targeted reuse continue. | Darwin ARM64, independent Windows and existing bounded supplemental paths | Expensive late failures and unresolved discrepancies persist. |
| A. Expand portable work | PE recovery, data-flow errors, ABI rejection, archive mutations, runtime models and protocol controls earlier. Independent only where a separate model/reference exists. | Host compiler and OS variation. Cross-object inspection without native translated execution. | A portable pass may omit Apple branches, host-specific skips or target execution. |
| B. Existing Linux x64 supplemental | Vary lowering, compare verified baseline and optimized IR, localize false guards and stale observers. | Same ISA as guest, different native SysV convention. No resolved Linux ABI. | Late overrides mix target identities. Apparent disagreements can reflect compiler or retargeting defects. |
| C. Resolved Linux x64 harness | Check pre-lift configuration, matched x64 ABI and actual ELF calls. Helps separate target mismatch from genuine divergence. | Same ISA, different ABI and backend from Darwin. No cross-ISA or ARM memory-order coverage. | Shares semantics and LLVM. Cannot reproduce Darwin delivery. Stronger x86 ordering can mask weak-order issues. |
| D. Resolved Linux ARM64 harness | Exercise guest-to-ARM lowering, generic ARM atomics and Linux ARM ABI. Separate ISA from OS by comparing with C and Darwin if both exist. | Cross-ISA, same ISA family as production, different platform calling details. | Shared LLVM can correlate failures. [E5c](evidence/E5c.txt) shows both ARM objects self-comparing. Darwin signals, SDK and process behavior differ. ARM execution was unavailable. |
| E. Full Linux ARM64 | Adds Linux startup, ELF linking, executable lifecycle, deployment and real output mechanisms. | Cross-ISA and native Linux ARM64 end to end. | A different product still cannot qualify Darwin. No accepted application needs that product. |
| F. Planned Windows x64 | Eventual same-PE original versus translated comparisons and Windows-native runtime behavior within HOST scope. | Same ISA, native Windows ABI, different platform from Darwin. | Original and translated products must stay separate. No ARM64 signal. Timing and future coverage are unknown. |
| G. CI and evidence | Earlier structural failures, deterministic receipt tests, correct sibling reuse and shorter feedback where critical-path work changes. | No ISA or ABI increment | Predecessor errors can hide independent failures. Serial barriers can add latency. |
| R. Strengthen independent verification | Original-code and formula cross-checks, adversarial input partitions and mutation sensitivity isolate shared-lift errors. | Varies with reference scope. No new translated ABI. | References can disagree or share assumptions. Restrict each to existing semantic authority. |

## Implementation and maintenance

Hours below are sensitivity inputs from [the economic model](economics.md), not approved budgets. No Linux option earns an automatic macOS credit.

| Option | Architecture and initial work | Recurring work | CI and A2 implications |
|---|---|---|---|
| 0 | None | Continue present triage | No scheduling overhead. Leaves current waste. |
| A + G | Small bounded owner and dependency audit, 16–64 h | 1–4 h/month to keep applicability current | Lowest conflict with HOST and A2. Measure avoided submissions before moving any obligation. |
| R | Add cases to existing reference owners, independent derivations and failing controls. Size per actual form. | Maintain expected sets and provenance | Can add Windows time. Prefer offline model checks where sufficient. Benefits A2 semantic questions directly. |
| B | Retain today's scripts or budget 24–80 h for focused diagnostics | 1–4 h/month for pinned tools and divergence triage | On demand, outside admission. No recurring job justified. |
| C | Medium, 120–320 h for isolated resolution, probe, object and harness controls | 4–12 h/month for x64, sysroot, tooling and negative tests | Local availability helps. New profile must not precede Windows as a product. Competes with A2 for compiler ownership. |
| D | Medium to high, 160–400 h including access, execution and ARM controls | 6–16 h/month plus capacity uncertainty | Existing ARM quality infrastructure is no authorization for execution. A2 would still require Darwin and Windows. |
| E | Highest. D plus standalone publication, startup and support. No defensible upper estimate. | Long-lived product and OS testing matrix | Conflicts with HOST-D01 as a first additional product. Reject in this track. |
| F | Major work already sequenced in HOST. Incremental verification effort unknown. | Windows toolchains, services, product lifecycle | Compatible with roadmap. Do not accelerate or treat future work as free. |

## How to choose

A+G with focused R attacks known failures and common-mode risk without a backend. Add B only when a specific symptom benefits from a second lowering. Prefer C over D if a Linux ABI resolution issue can be isolated locally and cross-ISA behavior is irrelevant. Prefer D only when real ARM behavior discriminates a repeated application issue that x64 and static ARM inspection miss. Building C and D together adds a second maintenance matrix before either has a demonstrated marginal benefit.

The best case for D is cheaper, earlier exposure of ARM-only bugs. There is no genuine ARM execution sample here, and neither the timeout incidents nor the native cleanup failure has a demonstrated Linux ARM predictor. The best argument for continued inaction is zero new overhead. It misses the low-cost opportunity to check known portable mistakes before submission. Those checks can be studied without establishing SHV as a permanent execution service.
