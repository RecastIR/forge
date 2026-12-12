# CI.6 qualification closure — failed-jobs-only recovery

**All mandatory gates passed on attempt 2.** The original native, Windows and
Wine fixture producers retained their attempt-1 identities. GitHub reran only
the failed standalone Wine executable-reference job and the aggregate
regression gate. The two fresh jobs and all 14 retained jobs were successful
in the attempt-2 gate. [Attempt 2](https://github.com/RecastIR/forge/actions/runs/48956426210/attempts/2)

## Exact run and producer

| Boundary | Identity |
| --- | --- |
| Approved candidate | `dd8282d932018ac9bb93ad807053a929016872c9` |
| Content-identical trigger | `13082889a2bcb434a190fa0b11e1164cfff4a788` |
| Tested main parent | `cd3a0bbe59dfc94000d8213194b713c0bbe07333` |
| Tested merge producer, both attempts | `4229677841f8036888e3594e48a7541e592ee59c` |
| Tested integration tree, both attempts | `41d735b66dd9d28c2e242dfd32341422ffd52e62` |
| Original producer run ID | `48956426210-1-4229677841f8036888e3594e48a7541e592ee59c` |
| Final gate run ID | `48956426210-2-4229677841f8036888e3594e48a7541e592ee59c` |

The preflight verified all 38 original artifact IDs, digests, expiry states
and the stored outputs referenced by the two authorized jobs. The original
workflow had exactly two failed jobs and no additional downstream jobs.
Three existing reuse tests passed for the same-run, same-revision admission
path. GitHub keeps the original event ref and SHA and retains outputs for
successful jobs outside the rerun set. [GitHub rerun policy](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)

GitHub lists restored jobs in the attempt-2 job inventory. All 14 retained
jobs kept their attempt-1 runner IDs, start and completion times, step
records, and job outputs. Both fresh jobs used `ubuntu-24.04`. The existing
authoritative gate downloaded the original artifacts by ID and admitted
them with their original producer run IDs. The tested tree still binds all
459 retained contracts, 134 sources, and exact 29 successors and dependent
form transitions. [Job and producer ledger](closure.json) · [Original source verification](../preflight.json)

## Observations and acceptance

The standalone Wine job verified the same native-tested PE manifest from
Dev. `crt-stream-reference.exe` file case `28` reported status
`0xc0000005`, which the CRT stream owner accepted as a Wine page-fault
observation. The capture-parent failure from attempt 1 did not recur.
All required standalone reference stages completed. The original attempt
remains failed with unresolved attribution for its missing guest outcome.
[Attempt 2 Wine job](https://github.com/RecastIR/forge/actions/runs/48956426210/job/150684258352) · [Attempt 1 failure](../README.md)

| Qualification boundary | Accepted result |
| --- | --- |
| Native CTest and process admission | Dev 89/89, Sanitize 89/89, Release 7/7. All five configured commands admitted. |
| Retirement and managed memory | 36 retirement records per preset, plus both complete ten-family managed captures. |
| Shared scalar and quality | Complete native O0/O2, 500 accepted records. All 157 macOS lint units and required quality checks passed. |
| Independent reference and differential | Windows and Wine references admitted. Debug and Release each passed 82/82 required cases. All four native workspace variants passed. |
| Negative and CPU controls | All 26 differential controls passed. Independent CPU qualification passed, and the deliberate failure retained its original failed target outcome. |
| Named claims and aggregate | All 19 ordinary and five managed claims qualified. Aggregate passed with zero validation failures. |

The process limits, group durations, cumulative body time, fixtures, and
scheduling gaps come from the original native producers. The Sanitize
497.373-second gap remains separate from the 90.243-second owner body
total. The frozen A1.EXEC.1 implementation and workload identities retain
the tested applicability recorded in preflight. [Attempt 1 measurements](../README.md#process-execution-and-resources) · [Aggregate job](https://github.com/RecastIR/forge/actions/runs/48956426210/job/150685627147) · [A1.EXEC.1 closure](../../../application-workloads/a1-exec1/qualification-closure.md)

## Resource use and retained evidence

Attempt 2 used **4m42s elapsed**, **4m34s assigned Linux time** and
**4s aggregate Linux queue wait**. The Wine job used 4m09s assigned
and the gate used 25s. Additional macOS consumption was **0s**. Across
both attempts the total assigned time was **100m41s**, of which **80m12s**
was macOS time from the original allocation.

The verified attempt-2 archive contains both fresh job logs, the original
and final API and job-output snapshots, preflight, and all three new
artifact ZIPs. Its 23 file hashes and checksum manifest replayed
successfully. The original `regression-coverage` artifact ID
`16610453238` remains preserved in the committed attempt-1 archive;
attempt 2 published its own aggregate artifact `16624066533`.
Historical Darwin EPERM Disposition D, Linux guard discrepancies and the
independent Linux sanitizer timeout retain their original records.
[Attempt 2 archive](attempt-2.tar.xz) · [Checksums](SHA256SUMS) · [Attempt 1 archive inventory](../archive.json)

[PR #106](https://github.com/RecastIR/forge/pull/106) remains draft and
unmerged for final maintainer review. A1.2 remains pending.
