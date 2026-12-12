# Conditional roadmap

**No implementation, new runner assignment or qualification campaign is authorized here.** The [accepted decisions](decisions.md) use these milestones to guide reconsideration. They impose no project gates.

## 1. Preserve the signal

- **CPU and LLVM integration.** Review [E5b](evidence/E5b.txt) and [E5c](evidence/E5c.txt). Separate llc defaults from product flags. Preserve both an unchanged-cell check and an intentionally changed-cell check. Establish whether the issue occurs in a production recipe before proposing remediation. Keep the original expected count-one guard and both REP directions.
- **CI, BUILD and TOOL.** Study one deterministic error class from the [ledger](economics.md), such as missing ownership or a malformed receipt. Replay against retained passing and failed producers. Record when the check could finish and whether it would miss a second independent issue. No speculative queue cancellation. No assumption that a faster reader removes a native allocation.
- **A2 owners.** No additional work required. Use already planned application records once available. Retain Windows and Darwin comparison authority.

## 2. Reconsideration test

Review at the first frozen A2 success/error matrix with **ten consecutive comparable ordinary submissions** available from application work. Use existing records and report missing timing. Do not generate runs to meet this threshold.

1. Identify at least two distinct application-relevant regressions where candidate Linux translation would have given an actionable result earlier than portable checks, independent references and current supplemental execution. Demonstrate the counterfactual against the archived failing and corrected inputs, including timestamps, startup cost and false alarms. One repeated failure is one regression.
2. Require the measured intervention to clear both incremental runner consumption and the [engineering-hour break-even](economics.md) within 24 months under a central case. Show the pessimistic case. Keep mandatory Darwin work in the denominator. If minutes increase, require an explicit maintainer tradeoff for a uniquely important correctness benefit.
3. A single reproducible, high-impact correctness defect invisible to cheaper approaches can justify **earlier research review** independently of throughput. Report severity, incidence, evidence independence and projected upkeep. A reproduced x64 issue already diagnosable through B does not by itself justify C or D.

These sample thresholds guide review without guaranteeing statistical confidence. If there are too few observations, wait for natural workload evidence. If no unique benefit emerges, retain DEFER or close the implementation proposal. Any renewed work remains within the parent task limit.

## 3. Separately reviewable native Linux ARM64 experiment

**Question.** Can generic ARM64 execution detect a preserved-value or alignment defect that static object inspection and existing x64 diagnostics cannot settle? No such execution environment was available here.

| Predeclared item | Proposed single trial |
|---|---|
| Authorization and inputs | Separately authorized physical Linux AArch64 machine, no emulation or translated-execution fallback. Verify architecture, image, page size, ISA features, compiler archive digest against the reviewed LLVM 23.1.5 ARM64 pin, actual linker, sysroot and kernel policy. Freeze SHV base plus exact diagnostic source and tool hashes. |
| First stage | Compile the [E5b](evidence/E5b.txt) reduction with the native triple/layout from [E6](evidence/E6.txt). Use both a frozen value and concrete 123. Cross unchanged and incrementing callbacks with llc -O0 and -O2, no IR optimization. Eight observations. Require equality 1 for unchanged and 0 for incremented in every case. Preserve output, IR, object and disassembly. |
| Second stage | If prerequisites and prior controls hold, exercise E7's two variants and three input pairs on genuine ARM64 with existing harness. Verify ELF identity, exact output, child status and cleanup. Retain Darwin module origin and override label. This still cannot establish a resolved Linux target. |
| Scope limit | One machine, at most three CPUs, 12 GiB memory, 20 GiB temporary space, 30 minutes wall, 60 seconds per executable. Record actual consumption, no automatic retry. Use already provisioned tools. |
| Stop and retain | Stop on wrong host, missing or mismatched inputs, verification or link error, failed control, timeout, incomplete settlement or resource bound. Preserve remaining arms as unrun. Compare with the exact Linux x64 result. Separate cross-generated and executed evidence. |

A failed changed-cell control belongs first to compiler investigation. A positive experiment still requires separate architectural review before any target resolution work. No PR, workflow change, hosted capacity or Windows roadmap amendment is implied.

## 4. If the case is made

Select C or D according to the defect. Require fail-closed target selection before IR, independent ABI observations, negative archive and object controls where applicable, and an explicit separation from existing admission. Compare failing and corrected same-PE observations and measured critical-path cost with the simpler baseline. Stop if the new route only duplicates B or needs a standalone product to demonstrate its first benefit. Any managed service expansion requires the application owner to identify the missing observation.
