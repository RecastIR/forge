# SHV.0 decision register

**Maintainer acceptance · December 12, 2026.** The maintainer accepted SHV0-D01 through SHV0-D05 and the **DEFER** disposition at [reviewed revision `9f720d1d6bd3889182ba3eddbd27b1e278bea9cd`](https://github.com/RecastIR/forge/tree/9f720d1d6bd3889182ba3eddbd27b1e278bea9cd/docs/research/secondary-host-verification/shv0). The [conditional roadmap](roadmap.md) guides reconsideration. The [original findings and limitations](validation.md) remain unchanged.

Acceptance preserves HOST-D01 and mandatory Darwin qualification. It authorizes no implementation, target admission, qualification change, hosted execution or merge. A2 proceeds independently.

## SHV0-D01 · Defer a resolved secondary host

**Decision.** Keep Darwin ARM64 as the sole production target and Windows x64 first in the accepted sequence. Do not implement C, D or E. Preserve the option of a verification-only harness.

**Basis and objection.** [E7](evidence/E7.txt) already executes scalar translations without product publication. [E6](evidence/E6.txt) demonstrates genuine ABI work left for either profile. Linux ARM64 could expose cross-ISA problems cheaply, and delaying a second target can hide assumptions. Yet both ARM objects share a suspicious comparison, and the [campaign sample](economics.md) establishes no unique early prevention. Windows timing is unknown.

**Consequences and review.** Avoid parallel ABI, linker, runner and evidence maintenance. Risk missing Linux-only divergence and earlier ARM feedback. Compare the same application defect under A, B and a genuinely native candidate before reconsideration. Reopen on the [specified triggers](roadmap.md), with separate review for any production sequence change.

## SHV0-D02 · Separate compiler diagnosis from qualification

**Decision.** Retain B as a diagnostic technique. Refer the freeze discrepancy to CPU and compiler integration for independent validation, including the ARM changed-cell negative control.

**Basis and objection.** [E4–E5c](discrepancies.md) isolate incorrect equality under a bounded x64 configuration. Discarding Linux observations would lose a useful compiler signal. Making them mandatory now could block unrelated work on a foreign ABI or optimization artifact. A fully resolved host would remove one ambiguity but would not remove the native reduction.

**Consequences and review.** Preserve the original failures and exact flags. Additional diagnostic ownership costs tool pinning and drift review. No production workaround is inferred. Revisit after independently validating the native reduction, transformed IR legality, legitimate negative guards and any behavior under the actual product recipes.

## SHV0-D03 · Prefer portable and independent checks before new assignments

**Decision.** Consider A+G with focused independent controls in existing owners, without changing the mandatory native inventory. Keep same-run targeted recovery where already applicable.

**Basis and objection.** [E3](evidence/E3.txt) passed 19 focused checks. [Three ordinary failures](economics.md) were observable on Linux before macOS assignment. A blanket prerequisite could delay green runs and lose native diagnostics. Doing nothing avoids that cost, while a new harness adds work without an observed incremental catch.

**Consequences and review.** Study one known portable failure class and reproduce historical missed or delayed signals offline. Measure net critical-path impact, false positives, missed sibling failures, added runner time and maintenance before policy review. Reject a pilot that merely shifts queueing or duplicates a selection without earlier useful evidence.

## SHV0-D04 · Keep the existing authority boundary

**Decision.** Supplemental Linux reports remain attached to their existing case owners. No new registry, replacement cell, acceptance by majority, cross-host substitution or broad Python migration.

**Basis and objection.** [Coverage](coverage.md) finds 971 required configuration cells and no Linux translated obligation. [E1](evidence/E1.txt) shows why even historical validation needs explicit source identity. A separate registry could simplify reporting but would duplicate applicability and risk stale results.

**Consequences and review.** Reuse validator interfaces and retain failures even if another host matches. Additional review effort is preferable to false admission. A future supplemental configuration needs tested [negative controls](verification.md) and separate owner approval. A mandatory Darwin omission must still fail.

## SHV0-D05 · Make the application the size limit

**Decision.** If reconsidered, begin with one identified workload observation, one ISA and the [smallest sufficient harness](minimum-profile.md). Leave runtime extension, standalone ELF and general platform design outside that decision.

**Basis and objection.** A2 needs startup and stream semantics that a scalar call cannot supply. A full product would exercise more of those paths, but only under another OS. [E2](evidence/E2.txt) demonstrates how host policy can create a misleading extra defect. Larger scope adds service, lifetime and publication ownership ahead of demand.

**Consequences and review.** Maintain the ability to discard the experiment. Require observed marginal benefit or a critical correctness case, reproducible negative controls and a funded maintenance owner. Reopen for managed work only if the narrow call demonstrably misses an application-required effect. A2 has no dependency on this outcome.
