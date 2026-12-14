# Capacity belongs to the original obligation

[Overview](README.md) · [Scheduling](scheduling.md) · [Reproducible inputs](integration.md)

## Time accounts

Keep the [original workload limits](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/plan.json)
and [existing gate policy](../../../testing.md) during investigation.
Targets trigger engineering review. Hard watchdogs terminate work.
Neither is a promise that every future host can absorb unlimited growth.

| Current obligation | Hard seconds | Target seconds |
| --- | ---: | ---: |
| Dev console | 180 | 144 |
| Dev, Sanitize or selected Release executable, each | 180 | 144 |
| Sanitize console | 300 | 240 |
| Ordinary / managed process | 95 / 65 | 75 / 50 |
| Both process bodies | 160 | 125 |
| Release ordinary process | 95 | 45 |
| Lift general / cyclic / writable | 75 / 55 / 50 | Preserve 180 cumulative ceiling |
| Stack, image, jump and indirect, each | 180 | No new target assigned |

The two executable-driver ceilings sum to 360 Dev, 480 Sanitize and 180
selected Release seconds. Their target sums are 288, 384 and 144. Sums
of work are neither elapsed time under overlap nor transferable credit.
Preserve the matched native 900 s timeout where applicable. Keep the
differential 180 s command, 360 s native-build allowance, 10 s
execution and separate 1 s cleanup, plus all shorter helper timeouts.
Do not apply the trial or BUILD retirement windows to another caller.

Maintain a monotonic record per clock domain with parent-child edges.

- **Job and allocation.** Account for all exclusive preparation, builds,
  fixture generation, scheduling gaps, child activity, settlement, evidence
  verification, transfer and finalization. The [workflow](../../../../.github/workflows/ci.yml)
  caps Dev, Sanitize and presets/quality at 55, 65 and 40 minutes. Track
  wall-clock critical path separately from summed worker time. Report
  CPU, peak concurrent memory and storage without adding overlapping
  samples or nested command times twice.
- **Original suite.** Bind the earliest admitted start, including launcher
  startup, to the current outer watchdog. Carry the absolute expiry through
  every internal group or external handoff. Include setup, internal queues,
  all commands, gaps, teardown and in-driver publication. A driver's later
  first message cannot reset the clock. If an exact CTest start cannot be
  supplied, use a conservative earlier bound or refuse admission. Record
  external fixture work, pre-start waits and independent readback against
  the job. Keep the existing process-body accounting distinct.
- **Next operation.** Compute slack against every enclosing expiry using
  the same clock, or a conservatively translated remaining duration on a
  verified handoff. Require the unchanged command window plus necessary
  drain, settlement, remaining mandatory work and publication reserves to
  fit. A missing safe bound defers admission. Never shorten an assertion's
  timeout to fit, multiply the reserve at each group, or allow an inner
  timer to extend an outer one. A stop during retirement never resets it.

Use two checks. Planning evaluates measured demand, dispersion, overhead
and headroom across the full graph. Dispatch rechecks the next unchanged
window and a reviewed residual reserve immediately before work. A sequence
of worst-case watchdogs is not a duration forecast. The policy may refuse
work that would have completed. Flag that as capacity pressure and retain
a failed incomplete receipt. If a watchdog fires, bounded safety cleanup
can continue under its original outer allocation reserve, always accounted
and never credited to suite success. A late result stays late.

## What would a correction have to save?

Use the F1 profile seconds and original command-order proxy from
[#132](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/attribution.md).
Let `T` be isolated elapsed time, `F` the sum of first-use proxy commands,
`n` their count, `r` a hypothetical fractional reduction of that component,
and `Q` extra seconds for queueing, ownership, evidence and any other new
critical-path cost. Hold every other duration fixed. No causal effect is
assumed.

```text
projected elapsed = T - r × F + Q
required mean reduction per proxy call (ms) = 1000 × (T + Q - 144) / n
```

| Isolated profile | T / hard margin (s) | Direct / native / proxy count | Native / proxy (s) | Gap to 144 s |
| --- | --- | --- | --- | --- |
| Dev console | 179.646 / 0.354 | 853 / 392 / 305 | 124.610 / 123.960564 | 35.646 s |
| Sanitize executable | 161.110 / 18.890 | 777 / 259 / 234 | 106.595 / 106.066004 | 17.110 s |

| Added cost Q (s) | Required ms per call, Dev / Sanitize | Projected seconds at 20% reduction, Dev / Sanitize | At 30%, Dev / Sanitize |
| ---: | ---: | ---: | ---: |
| 0 | 116.872 / 73.120 | 154.854 / 139.897 | 142.458 / 129.290 |
| 5 | 133.266 / 94.487 | 159.854 / 144.897 | 147.458 / 134.290 |
| 15 | 166.052 / 137.222 | 169.854 / 154.897 | 157.458 / 144.290 |

At zero overhead this requires about 28.8% and 16.1% of the proxy time.
Even a hypothetical 30% recovery misses Dev's target with 5 s added.
Spreading just 354 ms across all 853 Dev calls allows **0.415 ms per
call** before exhausting the hard margin with no improvement. This is a
sensitivity bound for delegation. Service cost remains unmeasured. Ten percent
more native work alone projects to 192.107 and 171.769 s. Replacing a
first launch by a subsequent one would change the experiment.

## Capability admission proposal

Submit one reviewed delta against the exact prior inventory. Include
additions, replacements and removals by configuration, test, ordered
method and subtest, variant, base, reference, expected success or refusal,
publication, links, subprocesses, dependent consumers and fresh-run
multipliers. Give each shared producer one identity. Charge its work once
and require each consumer's own observations. Declare changed failure
paths, fixture and build pressure, helper/settlement budgets, stream and
archive growth, instrumentation and unresolved costs.

Estimate each disjoint category from matched observations on the intended
profile, with spread and upper scenarios. Keep unknown work unknown.
Replay the fixture and scheduler graph with companions and existing worker
counts. Show slack at command, suite, grouped, job and total campaign
levels. Then require separately authorized full-work measurements on
clean equal-work producers, including failures and interruption costs.
Do not extrapolate reliable tails from the single retained cohort.

| Example from [#133](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/cost.md) | Per applicable preset | Dev and Sanitize |
| --- | ---: | ---: |
| Edited refusal lifts | 51 | 102 |
| Rebased lifts, image queries, O2 | 2 + 2 + 4 | 16 |
| Objects, links, native launches | 8 + 8 + 12 | 16 + 16 + 24 |
| Direct calls inside `guest_jump` | 87 | 174 |
| Successful observations, separate traps | 4 × (104 + 2), 4 | 848, 8 |

These are successful-path estimates. Four clean batches cover four paths,
two upper-bit patterns and 13 low bytes at two bases and two variants.
Four corrupt products each require a fresh trap and a separate two-input
check. Count expected refusal diagnostics and preserved destinations too.
Regenerate two fixture images inside existing invocations. Add four
positive recovery groups and ten edge attempts across presets. Charge
omission replays, descendants and private comparison builds separately.
No added Release row. The executable profiles provide no measured price
for these jump operations.

**Decision rule.** Preserve required coverage. A target miss needs explicit
maintainer capacity review even when the suite finishes within the hard deadline.
A hard miss, unknown material cost, unconfirmed settlement or missing
obligation blocks readiness. Possible decisions are to fund evidenced cost
reduction, defer the capability, qualify a different host or separately
review a new capacity policy with full-job and qualification evidence.
Do not silently increase timeouts, transfer unused seconds or use an
unrelated successful run to complete a failed producer.
