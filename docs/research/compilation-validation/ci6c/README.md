# CI.6c integrated native qualification

**Failed. A1.EXEC.1 qualification remains blocked.** [Forge CI run 48926454932, attempt 1](https://github.com/RecastIR/forge/actions/runs/48926454932/attempts/1)
was the single authorized ordinary allocation for [draft PR #106](https://github.com/RecastIR/forge/pull/106).

## First failed gate

The [`windows-fixtures` host and runner contract step](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150478024385)
failed `python3 -B tests/differential/reference/test_runner.py`. It ran 30 tests
with 11 errors. The tests patch `execution_retirement.environment`, which the
module does not expose. This stopped the job before the mandatory fixture build,
Wine capture and validated fixture upload. The mandatory
`windows_reference_runner` CTest reproduced the same error in Dev and
Sanitize, at 88/89 each. The native producer files were absent.

Release's seven CTests passed. Its hosted oracle reader then rejected the
`guest_process` receipt with `wrong process producer, command or interval`.
Replay reproduced the command-digest mismatch. The
[native receipt audit](native-receipt-audit.json) records the configured and
reported digests and the separate raw replay outcomes.

Presets also recorded a separate shared-scalar `O0-link` failure with
unresolved arm64 libc++ atomic symbols. macOS lint completed all 157 units.
Linux quality and the Xcode Debug and Release checks passed.

The [aggregate regression gate](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150487945780)
failed. Debug and Release differential lacked trusted fixture inputs. The
four native workspace configurations lacked qualifying same-PE Windows and
Wine comparisons. All 26 mandatory negative controls were skipped. All 19
ordinary selections were unknown. The five managed selections were blocked
before evaluation by the missing Dev producer file. The independent CPU
acceptance also failed with `independent control lacks forge-baseline/cpuq_add8`.
Independent reference jobs retained their individual outcomes.

## Identities and allocation

| Boundary | Git identity |
| --- | --- |
| Approved candidate | `8dbc580299ab26ae49ace1f506a6cf98aa61077d` |
| Main / integration base | `9c55afbbfa141a3baaf2ffefcc9307586b54c081` |
| Content-identical trigger | `46f49f14d340cf8c19c5705b1a23e8e1c44bfdc2` |
| Tested merge producer | `fba52ff3f6cf525c5937898db81709b2ebe24482` |
| Candidate, trigger and tested tree | `d66640d75955389d1dc2523d57bf2e92178b9fc4` |

Preflight checked 430 retained contracts, 134 source hashes, 29 active
successors and 29 form transitions against the [approved proposal](../ci6b/proposal.json)
and the [activation record](../ci6b1/README.md). It matched the reviewed CI.6b
implementation and the frozen A1.EXEC.1 workload sources and corpus. The frozen
PE identities come from the unchanged A1.1 build receipts. Both RecastIR
Actions queues were clear at trigger time. The other open Forge PR documented
a publication hold for the application track. All three native jobs received
`macos-26` runners. The retained organization workflow snapshots show zero
competing launches through completion.

## Native process observations

Durations are seconds. Combined CTest time is the sum of the group durations.
The owner span and gap come from the terminal monotonic time bounds. Cleanup
latency had no separate measurement. The retained receipts do not explain the
Sanitize scheduling gap.

| Preset | CTests passed | Ordinary | Managed | Combined | Fixture | Owner span | Inter-group gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | 88/89 | 26.837 | 20.612 | 47.449 | 15.318 | 47.309 | 0.234 |
| Sanitize | 88/89 | 70.788 | 35.768 | 106.556 | 17.013 | 549.683 | 443.598 |
| Release | 7/7 | 26.736 | — | 26.736 | 16.126 | 26.106 | — |

All group times stayed within the engineering targets and mandatory watchdogs.
The Dev and Sanitize owner receipts match the ordered 424 ordinary and 206
managed occurrences and have nonoverlapping intervals. Release retained its
424 ordinary occurrences. All five terminal digests match their corresponding
raw artifacts. All five command digests differ from the configured CTest
commands, so the approved binding check rejects the receipts. The origin of
the command-digest difference remains unresolved.

The original raw owner readers validated 36 retirement records per preset,
including raw and traced pairs. Dev and Sanitize each replayed all ten managed
families in both variants, 31 independent reference cases and five mutations.
The matching terminal records were emitted after the owner released the build
marker. No unresolved quarantine marker was retained. Sanitize's native
`runtime_memory_qualification` CTest passed in 96.06 s.

## Workflow and evidence

All 16 job records are preserved, with 11 successes and five failures.
The workflow took 33 min 13 s from creation to final update. Job assignment
totaled 88 min 49 s overall and 76 min 48 s on macOS, with 8 s of aggregate
macOS queue wait. These are wall times. Whole-job CPU, peak RSS and billing
were unmeasured.

The [run record](run.json), [receipt audit](native-receipt-audit.json),
[archive inventory](archive.json), [evidence archive](hosted-receipts.tar.xz)
and [checksums](SHA256SUMS) retain the producer identities, raw observations,
complete job logs, aggregate reports, and original artifact digests.
All 28 downloaded artifact ZIPs matched their GitHub sizes and SHA-256
digests. Reopening the evidence archive verified all 1,835 files.

## Historical limitations

The [Darwin EPERM incident](../../application-workloads/a1-exec1/retirement-investigation.md)
remains under Disposition D. The demonstrated
[supplemental Linux guard discrepancies](../ci6b1/README.md) and the separate
Linux sanitizer `runtime_memory_qualification` timeout remain open. Previous
failed allocations and diagnostics retain their original results. PR #106
remains draft and unmerged for maintainer review. A1.2 remains blocked.
