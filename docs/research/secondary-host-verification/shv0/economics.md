# What could another host actually save?

Across ten ordinary first attempts, **three Linux jobs already failed before the first macOS assignment of their respective runs**. Those runs used 12,326 macOS seconds. No retained incident establishes an additional defect that a Linux translated harness would have caught before allocation. This strongly favors testing the scheduling hypothesis first. The short failure-heavy sample cannot predict steady-state rates.

## Measured campaigns

Take every retained ordinary CPU.2 and EXEC.1 allocation in A1, including CI.6c and CI.6c.3, the targeted recovery and both A1.2 application attempts on December 11–12, 2026. This covers two overlapping workstreams. Exclude dedicated mechanism diagnostics, local trials and unrelated workflows. All numbers below are **seconds**. Wall is the owner-reported workflow interval from creation to completion or final update, scoped to the attempt. M is macOS ARM64, Lx Linux x64, La Linux ARM64, W Windows x64. Q sums assigned macOS job waits, which can overlap. Links identify exact tested producers, including merge revisions distinct from triggering heads.

| Run / attempt and evidence | Wall | M | Lx | La | W | Q | Disposition and detection opportunity |
|---|---:|---:|---:|---:|---:|---:|---|
| [48769735687](../../application-workloads/a1-exec1/hosted-qualification.md) | 2849 | 4890 | 698 | 112 | 231 | 924 | Failed. Linux quality and macOS lint rejected missing workspace ownership. |
| [48811671507](../../application-workloads/a1-exec1/hosted-qualification-second.md) | 2863 | 4874 | 751 | 120 | 306 | 607 | Failed. Synthetic ZIP timestamp instability under Sanitize. A deterministic clock control is portable. |
| [48811927002](../../application-workloads/a1-cpu2/hosted-qualification.md) | 1993 | 2828 | 640 | 56 | 258 | 6 | Failed. Stale managed inventory on Linux, missing analysis owner, ZIP instability, unassigned Sanitize. |
| [48826002312](../../application-workloads/a1-exec1/hosted-qualification-third.md) | 1350 | 1225 | 324 | 104 | 171 | 3 | Failed. Dev and Sanitize never acquired runners. |
| [48836006383](../../application-workloads/a1-cpu2/second-qualification.md) | 2763 | 5375 | 726 | 110 | 237 | 307 | Failed. Sanitize guest process watchdog. No proven semantic cause. |
| [48860423553](../../application-workloads/a1-cpu2/qualification.md) | 3023 | 5004 | 655 | 89 | 228 | 1514 | Passed. All 16 jobs. |
| [48877853344](../../application-workloads/a1-exec1/hosted-qualification-fourth.md) | 2558 | 4480 | 703 | 110 | 256 | 1207 | Failed. Debug O2 SBB process cleanup unconfirmed on Darwin. |
| [48892092174](../../application-workloads/a1-exec1/hosted-qualification-fifth.md) | 3075 | 5254 | 571 | 92 | 253 | 2010 | Failed. Sanitize guest process timeout. |
| [48926454932](../../compilation-validation/ci6c/README.md) | 1993 | 4608 | 428 | 106 | 187 | 8 | Failed. Linux runner-contract error also on both native presets. Separate receipt digest and arm64 libc++ link failures. |
| [48956426210/1](../../compilation-validation/ci6c3/README.md) | 2298 | 4812 | 617 | 118 | 220 | 8 | Failed. Wine capture parent exited before readiness. Cause unresolved. |
| [48956426210/2](../../compilation-validation/ci6c3/attempt-2/README.md) | 282 | 0 | 274 | 0 | 0 | 0 | Passed. Two fresh jobs. Fourteen retained. |
| [49000183321](../../application-workloads/a1-2/attempt-1/README.md) | 491 | 457 | 0 | 0 | 28 | 3 | Failed. Windows Release receipt duration zero. Debug products completed. |
| [49004487761](../../application-workloads/a1-2/fresh-campaign/README.md) | 287 | 248 | 0 | 0 | 32 | 2 | Passed. Fresh application matrix with reference admission before native setup. |

- **Ordinary** — 9/10 failed first attempts, including 2 with unassigned macOS requests. The failed attempts consumed 38,346 of 43,350 assigned macOS seconds. The ten campaigns consumed 52,827 job seconds overall. Median feedback was 2,660.5 s (range 1,350–3,075). A failed aggregate does not imply a native translation failure. Two Sanitize timeouts and one cleanup incident require native investigation even if all Linux tests pass.
- **Combined** — 12 run IDs, 13 attempts, 166 job records after excluding reused rows, 160 assigned. The remaining six are three skipped dependencies and three unassigned cancellations. Assigned seconds sum to 53,866, split 44,055 M, 6,387 Lx, 1,017 La and 2,407 W. Summed assigned job queue seconds in that order were 6,599, 136, 89 and 117. The 3,562 additional seconds awaiting cancelled macOS requests (1,760 + 901 + 901) consumed no assigned time.
- **Recovery** — Run 48956426210 spent 249 s on the independent reference job and 25 s on the gate in attempt 2. Counting the previous jobs again would falsely include another 4,812 macOS seconds alone. Both attempts together consumed 6,041 assigned seconds. Waiting for review and authorization separates the two workflow intervals. Neither their sum nor queue totals measure developer idle time.

## Cost inside the jobs

The [ledger](evidence/campaign.tsv) uses job start to completion for assigned duration and creation to start for queue, excluding dependency time before job creation. Cancelled unassigned jobs use creation to completion for wait. Runner labels are the architecture mapping, checked against the [runner policy](../../../testing.md#hosted-macos-runners) and workflow assignments. The job called `windows-executable-reference` runs on Linux.

| Measured slice | Seconds | Interpretation |
|---|---:|---|
| 9 Dev + 8 Sanitize | 30,595 | 14,772 + 15,823, including failed jobs |
| Native setup | 1,310.094 | Nested native setup action, including toolchain, cache and provisioning |
| Configure / build / CTest | 132.7 / 9,528.9 / 16,458.7 | All 17 inner Debug stage timers. Omit encompassing stage rows to avoid double counting |
| Fixture comparison and negative suites | 2,080 | Named steps outside the native test composite. Some skipped after failure |
| Presets and quality | 12,755 | All ten combined jobs. Includes Release, Xcode and analysis work. Cannot presume portable |
| Top-level artifact uploads | 326 | All attempts, direct upload steps only. Composite uploads and downloads excluded |
| Regression gates | 395 | Eleven whole jobs including checkout, downloads, processing and publication. Aggregate qualification and reconciliation step names account for 43 s |

These are nested slices. Do not sum the table. Job durations include setup, publication and unallocated residual time. Step timestamps have whole-second resolution and zero-duration steps can contain work.

**Portable opportunity sample.** In the 17 required-test XML files, six candidate controls total 1,961.7 test-seconds. They cover compilation summary, reference runner, differential coverage, instruction qualification validation and evidence, and entry lifecycle replay. Preserve history, fixture dependencies, process assumptions and required native inventory. Four Apple-only owners (native console, standalone executable, guest image and stack) total 7,125.2 test-seconds. Build configuration and provisioning *tests* alone account for 10,228.5 test-seconds. These test timings include concurrent work within CTest, distinct from actual job provisioning. Of approximately 28,506 total test-seconds across all owners, the remaining 9,190 are mixed or unsized for relocation. See [coverage](coverage.md) for the current inventory. No removal of a required owner is assumed.

## Counterfactuals, with unchanged obligations

1. **G, earlier rejection.** Quality finished failed at 11:06:55 and 15:18:47 UTC on December 11, before any macOS assignment in runs 48769735687 and 48811927002. Fixtures failed at 03:40:58 on December 12 in 48926454932, five seconds before Dev started. Current [CI](../../../../.github/workflows/ci.yml) waits for fixtures on Dev and Sanitize and quality on presets, but checks cancellation and runner selection without requiring the other dependency to succeed. The **gross** range is 0–12,326 macOS seconds across these three incidents if doomed submissions could be stopped before qualification. The upper end assumes perfect decisions, no replacement allocations and no lost diagnostics. Two cases exposed additional independent failures. Deferral can cost another full campaign. A pre-submission check is safer to study than suppressing evidence after launch. A naive barrier waiting for both Linux jobs on the seven other ordinary runs delays presets eligibility by 92–208 s (later of both completion times minus presets creation), with no such delay for Dev or Sanitize. Queue changes and final latency remain unknown.
2. **A, relocation.** Model 0%, 25% or 50% of the six-control sample becoming removable from the critical path after a separate equivalence and policy review. This corresponds to 0, 490 or 981 macOS seconds. If the full sample costs 0.5–1.5 times its serial test-seconds on Linux, adding 981–2,943 Linux seconds yields about 0–2,943 *additional* assigned seconds before setup, unless an existing Linux job already covers the check. Current mandatory qualification gives zero removal credit. Prefer duplicate detection and cheap local mutations first.
3. **B/C/D, translated preflight.** Ten hypothetical five-minute Linux jobs add 3,000 seconds. At the ordinary mean of 4,335 macOS seconds, one genuinely prevented allocation would reduce the two-platform total by 1,335 seconds. Without a prevention, the full 3,000 seconds are additional consumption. This simplified runner-time model breaks even at a 6.9% prevention rate (300 / 4,335). A serial prerequisite could add five minutes to each passing submission. No observed failure establishes this incremental capability. A Linux pass cannot replace the corrected producer's mandatory Darwin run.
4. **BUILD, CI and TOOL.** A hypothetical 5–15% reduction in measured native build duration alone saves 476–1,429 seconds of assigned work if other costs hold. Measure the CI.6 split and timeout behavior on future authorized campaigns before attributing improvement. Reuse only validated same-run siblings under existing admission rules. Even removing every separately timed qualification/reconciliation step would save at most 43 nominal seconds in this sample. [TOOL.R1](../../tooling-architecture/tool-r1/README.md) also targets embedded work and correctness. Its microbenchmarks cannot establish workflow savings.

## Billing and break-even

**Observed policy, December 12, 2026.** The repository is public. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) makes these standard public runner assignments free. Larger runners can be billed. Storage, custom images and separate services are outside this compute comparison. For a hypothetical private repository, baseline listed USD per minute for M/Lx/La/W is 0.062/0.006/0.005/0.010. Applying those rates to raw assigned seconds divided by 60 gives about USD 46.65 gross usage, or USD 47.93 with each job rounded up to a minute as a sensitivity. Included compute, configuration and actual metering affect any invoice. No cash value is assigned to saved Forge minutes.

**Engineering-hour sensitivity, not a delivery estimate.** Use 8-hour days to stress-test effort. Small changes cover owner audit, negative tests and scheduling review. A resolved harness additionally needs profile/ABI checks, linking, controlled execution, attribution and evidence work. ARM adds cross-ISA validation and access costs. Maintenance includes toolchain drift, fixtures and discrepancy triage.

| Option | Initial hours | Hours/month | 12-month total | 24-month total |
|---|---:|---:|---:|---:|
| A+G bounded pilot | 16–64 | 1–4 | 28–112 | 40–160 |
| B existing harness diagnostics | 24–80 | 1–4 | 36–128 | 48–176 |
| C resolved x64 | 120–320 | 4–12 | 168–464 | 216–608 |
| D resolved ARM64 | 160–400 | 6–16 | 232–592 | 304–784 |

E adds unbounded product work beyond D. F's eventual product budget and incremental verification cost are unknown. Assign neither a free implementation nor an invented delivery date.

For horizon H months, initial hours I, upkeep U per month, N submissions per month, incremental preventable fraction p and actual focused hours recovered per prevention d, require `H × N × p × d ≥ I + H × U`. Also debit delays and false positives if measured. This optimistic comparison charges neither. Exclude overlapping benefits already achievable by simpler options.

| Scenario | N | p | d | Recovered hours at 12 / 24 months |
|---|---:|---:|---:|---:|
| No unique early detection | 4 | 0% | 0.25 | 0 / 0 |
| Illustrative central | 12 | 2% | 0.5 | 1.44 / 2.88 |
| Favorable including avoided debugging | 24 | 10% | 1.5 | 43.2 / 86.4 |

At the favorable workload and hour value, even low-cost D needs 53.7% unique prevention over twelve months or 35.2% over twenty-four. Low-cost C needs 38.9% or 25%. A small A+G pilot can clear the favorable case, but requires evidence of actual engineering hours recovered. Revisit if new application defects reveal high-value unique observations or recurring debugging costs. Runner pressure alone does not establish payback.

## Offline reproduction

Use [campaign.go](evidence/campaign.go) with Go 1.27.4 and xz from the frozen checkout root. It reads only committed receipt archives, joining CI.6c.3 parts before decompression. It selects fresh attempt-2 IDs from the [closure record](../../compilation-validation/ci6c3/attempt-2/closure.json), since reused rows have new job IDs but old execution intervals. Dashes indicate inapplicable nested timers. Workflow intervals come from the linked owner summaries. The first CPU run's reported 1,993 s differs by one second from creation to API final update. Retain the owner's elapsed value.

```sh
d=docs/research/secondary-host-verification/shv0/evidence
GOWORK=off GOPROXY=off GOTOOLCHAIN=local go run "$d/campaign.go" > /tmp/shv-campaign.tsv
cmp /tmp/shv-campaign.tsv "$d/campaign.tsv"
```

The initial reducer incorrectly treated three archive fragments as independent xz streams and stopped at unexpected EOF after nine allocations. Concatenating the original bytes corrected the reader. The complete table reproduced byte-for-byte after additional checks on job counts, retained intervals and timer identity. Independent direct job JSON sums agree by label. No workflow ran for this analysis.
