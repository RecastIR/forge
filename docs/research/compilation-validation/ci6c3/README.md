# CI.6c.3 — Integrated native requalification

**Blocked at the mandatory standalone Wine CRT stream capture.** Forge CI
attempt 1 finished with 14 successful jobs and two failures. The executable
reference job failed and the aggregate regression gate rejected ordinary
qualification. CI.6 and A1.EXEC.1 remain open. [Forge CI run](https://github.com/RecastIR/forge/actions/runs/48956426210/attempts/1)

## Exact blocker

The `windows-executable-reference` job's “Capture standalone PE behavior on
Linux amd64” step raised `CaptureParentFailure` for
`crt-stream-reference.exe ["28"]`. The Wine capture parent exited 1 with
empty stderr before reporting readiness or a terminal guest exit. The retained
`forge.wine-capture-failure.v2` receipt records `ready=false`,
`exit_record=false`, a missing failure record, and unresolved attribution.
`crt_streams=failure` is the executable-reference failure recorded by the
aggregate. [Job](https://github.com/RecastIR/forge/actions/runs/48956426210/job/150584437749) · [Raw failure receipt](wine-capture-failure.json)

The aggregate's required reconciliation step failed closed. All 19 ordinary
claims were unavailable. The five managed claims qualified through their
separate producer gate. [Aggregate job](https://github.com/RecastIR/forge/actions/runs/48956426210/job/150586372109) · [Run audit](run.json)

## Tested integration

| Boundary | Git identity |
| --- | --- |
| Approved candidate | `dd8282d932018ac9bb93ad807053a929016872c9` |
| Current main and tested first parent | `cd3a0bbe59dfc94000d8213194b713c0bbe07333` |
| Content-identical trigger | `13082889a2bcb434a190fa0b11e1164cfff4a788` |
| Candidate and trigger tree | `88adc74b3c65e9dc14c879db83dcd0fcba2d39c3` |
| Tested merge producer | `4229677841f8036888e3594e48a7541e592ee59c` |
| Locally reconciled and tested integration tree | `41d735b66dd9d28c2e242dfd32341422ffd52e62` |

Main contributed only merged TOOL.2d.1 research outside the source closure.
Preflight compared all 459 retained observation objects, the exact 29 active
successors and 29 dependent form transitions, and all 134 source hashes
against the actual integration tree. The frozen A1.EXEC.1 implementation,
workload and corpus hashes, original PE build receipts, workflow architecture,
and watchdogs matched the reviewed records. Both organization queues were
clear at trigger time, and the workflow assigned all three native jobs to
`macos-26`. The portable consumer preflight ran 1,116 Python tests with
31 skips across the reported suites. Go tests, formatting, both structural
reviews, and historical replay passed. [Source preflight](preflight.json) · [Portable checks](portable-validation.json)

## Fresh observations

| Required evidence | Attempt 1 |
| --- | --- |
| Windows host/runner contracts and reproducible fixtures | Passed. Debug and Release PEs and their Wine fixture captures were published and admitted. |
| Dev, Sanitize and Release CTests | 89/89, 89/89, and 7/7. All five process commands admitted. |
| Retirement and managed memory | Reopened 36 raw retirement records per preset. Both managed owners passed complete ten-family replay. |
| Native lint and quality | 157 macOS lint units and Linux quality passed. Xcode Debug and Release checks passed. |
| Shared scalar | Native O0 and O2 passed with 250 records each. The existing validator accepted all 500 with `--require-native`. |
| Differential and workspace | 82/82 required cases passed in each build. Debug and Release baseline/O2 workspace comparisons passed against independent references. |
| Mandatory negatives | 26/26 passed. |
| Independent CPU | Native qualification and the deliberate failure control passed. The control preserved the target failure. |
| Selected qualification claims | Five managed qualified. All 19 ordinary remained unavailable after the executable-reference failure. |

## Process execution and resources

All values below are seconds. Combined CTest time sums the process-group
durations with fixture preparation excluded. Owner body time sums the
separate terminal monotonic intervals. The scheduling gap is measured
between the group intervals.

| Preset | Ordinary | Managed | Combined CTest | Owner body | Scheduling gap | Fixtures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | 30.135 | 22.553 | 52.689 | 52.304 | 0.171 | 15.779 |
| Sanitize | 57.877 | 32.784 | 90.661 | 90.243 | 497.373 | 12.417 |
| Release | 24.109 | — | 24.109 | 23.898 | — | 9.514 |

Sanitize's log shows consecutive intervening CTests
`compilation_scalability_summary` (15.76 s), `build_config` (392.77 s),
and `guest_image` (88.62 s), totaling 497.15 s. Those tests occupy the
inter-group scheduling interval. All process groups met their engineering
targets and watchdogs.

The workflow took **38m18s** elapsed. The 16 jobs used **96m07s** of
assigned wall time including **80m12s** on macOS. The native jobs' aggregate
queue wait was **8s**. [Job timing and artifact identities](run.json)

The historical Darwin EPERM incident remains under Disposition D. The
supplemental Linux guard discrepancies, independent Linux sanitizer timeout,
prior failed allocations and focused diagnostic records retain their original
outcomes. The run stopped at this gate and PR #106 remains draft pending
maintainer review. A1.2 remains pending. [Darwin retirement investigation](../../application-workloads/a1-exec1/retirement-investigation.md) · [Linux historical evidence](../ci6b1/README.md) · [Prior CI.6c failure](../ci6c/README.md)

## Evidence archive

The archive retains all 16 decoded job logs, extracted artifacts, run and
job metadata, producer and aggregate receipts, preflight checks, and
organization run snapshots. All 38 GitHub artifact ZIP sizes and SHA-256
digests matched. Reassembling and extracting the three archive parts verified
all 6,438 file hashes plus the checksum manifest. The reassembled archive is
124,515,108 bytes. [Archive inventory](archive.json) · [Part checksums](SHA256SUMS)

From this directory, verify the part checksums with `sha256sum -c SHA256SUMS`,
then extract with `cat hosted-receipts.tar.xz.part-* | tar -xJf -`.
The extracted `files.sha256` verifies each retained file.
