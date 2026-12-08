# BUILD.0a / BUILD.0b: compilation evidence validation

BUILD.0a strengthens the interpretation of the retained BUILD.0 experiments.
The canonical measurement revision remains
`2eeb9ebf71a980068490abc70602b061ef30b84e`. The final observer qualification is a
separate observation at `a36f45fc547cafec611944129648a08d11ed9e95`; it does not
replace or contribute observations to the canonical performance models.

The [execution ledger](execution-ledger.json) records the measurement identities,
validation revision, validation producer hashes and output hashes separately.
[BUILD.0a validation results](build-0a-validation.json) record the four-capture
replay and numerical comparison. Original archives and their raw observations
are immutable. Recomputed reports are written outside their extraction trees.

[BUILD.0b validation results](build-0b-validation.json) add independent hosted
matrix configuration and execution-ledger reconciliation. The earlier reports
remain historical records; BUILD.0b writes separately named verification files
and appends their bindings without changing the recorded execution attempts.

## Independent evidence checks

`contracts.py` selects explicitly reviewed behavior from the recorded producer
digests. Historical verification reads those files from the measurement commit,
including the compiler/CLI sources defining profile fields, stage order and
diagnostic categories. A new revision cannot select the historical absence of
cleanup traces merely by declaring an old observer hash. New behavior requires
an explicit contract update; an unrecognized producer is not silently accepted.

`validate_observations.py` parses retained stdout/stderr independently of
`run.qualify`. It reconstructs the normalized profile and compares that value
with both the per-run receipt and aggregate result. It checks:

- Exact profile/counter/stage schemas and ownership by the measured PID.
- Raw diagnostic codes against their historical stage/category definitions.
- Required stages and their order for native/object/IR output and O0/O2.
- Completed stages, failed prefixes, exit status and artifact counters.
- Stage containment in the compiler/process intervals, serial stage ordering,
  and the relationship between serial durations and total durations.
- Parent lifetime high-water observations, parent CPU observations and root
  `wait4` records within their documented accounting scope.
- Compilation scan intervals and per-process observation lifetimes. Stage
  attribution uses only scans fully contained in a stage interval.
- Amplification and throughput calculated from the raw-bound counters and
  observer records. Omitted files still require consistent digest declarations
  wherever their identity appears.
- Resource-stop classifications, configured limits, observed exceedance,
  process exits, publication state and applicable cleanup observations. A
  killed compiler need not emit a profile; its absence does not authorize an
  unrelated failure classification.

The compiler emits the counts, timestamps, steady-clock durations, parent
resource readings and stage completion flags. The harness adds stage sample
counts and sampled RSS maxima. The verifier reconstructs those added fields
from retained samples; it does not mistake them for compiler output.

Wall-clock timestamps determine interval containment. Steady-clock durations
are compared with durations having the same semantics. The verifier does not
require a duration to equal the difference between UNIX timestamps.

`validate_calibration.py` independently checks both retained 2×2 calibration
experiments: the applicable workflow targets and three repetitions, per-cell
process receipts, raw CLI profiles and diagnostics, sampling configuration,
cleanup and publication state. It recomputes all medians and ratios. The
workflow contract prevents shortening the calibration inventory and then
recomputing internally consistent totals. All four captures retain 24 validated
calibration compilations; those successes do not erase a main-matrix observer
failure. Unsampled cells retain CPU observations but no process-group RSS or
parent `wait4` maximum, and the verifier does not manufacture those fields.

## Configured experiment inventory

`inventory.py` expands the recorded families, sizes, generator overrides,
external inputs, mode, optimization order, repetition count and repetition
threshold. It uses no unrecorded current defaults. Execution commands must
match their expected cell. The native workflow's external selection is bound
to the retained component build report and both source-optimization variants.
An arbitrary external manifest without a retained selection record cannot
establish experiment completeness.

Every expected cell has one accounted outcome. A single workload-level
input-build failure or budget skip names all affected cells without inventing
individual executions. Duplicate, unexpected, contradictory or unexplained
missing cells fail validation, even if reported completion totals are adjusted.
Retained execution records cannot be hidden behind an unattempted result.

| Dimension | Meaning |
| --- | --- |
| Inventory completeness | Every configured cell has one consistent accounted outcome. |
| Matrix completion | A completion record exists and no cell is missing or deliberately unattempted. Workload build failures remain accounted failures. |
| Measurement integrity | Retained observations satisfy the applicable source, raw-data and resource-control contracts. |
| Compilation success | The compiler completed successfully and published the recorded artifact; admission failures and resource stops are distinct outcomes. |
| Native environment qualification | The native environment is recorded separately from compilation and evidence outcomes. |
| Performance-model applicability | Only an integrity-passing completed matrix supplies aggregate scenarios, subject to the original scenario limitations. This is not application feasibility or a memory bound. |

A completed matrix can contain valid admission failures and timeouts. A partial
matrix can retain useful validated individual measurements. The summary exposes
those measurements but withholds aggregate scenarios for incomplete or invalid
experiments. An input-build exception or a resource-observer failure never
becomes a successful compiler measurement.

## Historical hosted configuration and ledger binding (BUILD.0b)

The capture verifier selects the hosted contract using the recorded workflow
path and its exact committed bytes. The reviewed workflow hashes and producer
hashes select the existing versioned contract in `contracts.py`. This contract
records which settings the workflow supplied and which its exact historical
producer supplied as defaults. It never imports today's argument parser or
uses the retained manifest as the authority for the hosted experiment request.
Unknown workflow or producer behavior requires a reviewed contract.

| Configuration | Historical value | Authority |
| --- | --- | --- |
| Families | `independent`, `wide`, `deep`, `dense`, `large-body`, `branches`, `data`, `recursive` | Pinned `run.py` default and `workloads.py` family order |
| Requested targets | 1,000; 3,000; 10,000; 100,000; 1,000,000 | Explicit workflow `--sizes` |
| Repetitions | 3 | Explicit workflow `--repetitions` |
| Repetition threshold | Targets at most 10,000; larger targets run once | Pinned `run.py` default |
| Compilation mode | `native` | Pinned `run.py` default |
| Optimization configurations | O0 and O2; order alternates by repetition | Pinned `run.py` cell expansion |
| Generator overrides | `functions=0`, `body=0`, `fanout=0`, `data_bytes=0` | No workflow overrides; pinned defaults select family behavior |
| External inputs | Pinned musl `strcmp`, source O0 and O2 variants | Explicit component manifest selection, workflow musl revision and pinned `components.py` |
| Per-cell timeout | 30 seconds | Explicit workflow `--timeout` |
| Total cutoff for starting work | 1,200 seconds | Explicit workflow `--total-seconds` |
| Sampled memory budget | 4,096 MiB | Explicit workflow `--memory-limit-mib` |
| Sampling interval | 0.02 seconds | Pinned `run.py` default |
| Calibration | Targets 1,000 and 10,000; 3 repetitions of all four profile/sampling combinations | Explicit workflow targets/repetitions and pinned calibration expansion |
| Calibration limits | 60-second timeout; 0.02-second sampling interval | Pinned `calibrate.py` defaults |

`inventory.py` expands actual identities after comparing the retained
configuration with this independently selected request. The 42 workloads are
eight families at five targets plus two external variants. The 188 compilation
cells are 144 small-target cells, 32 larger-target cells and 12 external cells.
The two calibration targets each request four configurations at three
repetitions, producing 24 calibration compilations. These totals are derived
checks, not a substitute for matching each configured workload and cell.

Hosted selection is explicit at the capture-verification boundary. A local
compilation matrix remains governed by its recorded configuration and producer
semantics, including when it uses the same source revision. Existing calibration
contracts are unchanged. A reduced local
matrix cannot become a passing historical hosted capture by adjusting its
configuration, completion totals, raw-file digests and recalculated summary.
The full-history regression control makes all those adjustments, first
establishes that the smaller experiment is internally consistent, and then
requires substantive hosted configuration validation to reject it.

The verifier also reconciles reconstructed observations with the selected
execution-ledger attempt. Matching run, artifact and revision identities alone
does not establish agreement about what happened. The historical ledger uses
different fields across attempts; their interpretations are explicit:

| Existing ledger field or omission | Interpretation |
| --- | --- |
| `benchmark_cells` | Retained result count; for these four complete captures every result is an attempted compilation cell. It is checked against both reconstructed results and attempted-cell accounting. |
| No separate expected workload/cell fields | Expected identities come from the pinned hosted workflow and producer expansion. Absence does not authorize an arbitrary manifest inventory. |
| `benchmark_status_counts` or `reported_status_counts` | Producer-reported compilation outcomes. Compare the complete status map, including successes, resource stops and admission failures. |
| `successful_native_cells` or `reported_successful_native_cells` | Reported successful native compiler completions. These counts do not certify observer integrity. |
| `calibration` prose beginning `24/24` | Recorded successful/total calibration compilations. Compare both values with independently validated calibration observations and the configured inventory. |
| `summary_validation_errors` | The original observer failures must remain present with their recorded cell identities. Matching compilation counts cannot remove them. |
| Final `original_producer_summary_validation`, `observer_qualification` and `validation` | Separate historical summary and observer qualification observations; applicable outcomes and counts must agree with reconstructed evidence. |
| `native_environment` absent on the failed repeats | No separate ledger Boolean was recorded. Native observations remain checked in the retained manifest, completion and calibration evidence; absence supplies no new independent environment observation. |
| `used_for_resource_models` absent on the canonical attempt | The exact canonical measurement identity `2eeb9eb` supplies the documented default. The other three captures explicitly remain excluded from canonical models. |

The reconciliation report preserves the difference between reported compiler
success, independently validated measurements, experiment completion and use
in canonical models. Both failed observer captures retain their original
errors and failed measurement integrity. The final observer qualification is
valid evidence for its separate purpose and remains outside the canonical
performance baseline. BUILD.0b does not alter ledger observations to fit
contradictory records.

## Historical results

All four captures reconcile 42 workloads and 188 configured cells.

| Measurement revision | Recorded outcomes | Strengthened verification | Model use |
| --- | --- | --- | --- |
| `2eeb9eb` | 158 successful, 20 timeout, 10 admission rejection | Passed within the original historical scope | Canonical baseline only |
| `177c453` | 162 reported successful, 16 timeout, 10 admission rejection | Failed: original `ESRCH` observer error preserved | Excluded |
| `673631e` | 158 reported successful, 20 timeout, 10 admission rejection | Failed: original `EPERM` observer error preserved | Excluded |
| `a36f45f` | 158 successful, 20 timeout, 10 admission rejection | Passed; corrected observer drain qualified | Separate observer qualification |

The recomputed canonical workload/configuration groups, all numeric metrics and
resource scenarios are unchanged. BUILD.0a adds qualification and reconstruction
information; it does not correct a performance value or change the accepted
[architectural recommendations](../compilation-scalability-architecture.md).
The earlier failed observations are neither repaired nor averaged into a fit.

## Final observer evidence

[Workflow 47963698834, attempt 1](https://github.com/RecastIR/forge/actions/runs/47963698834)
produced artifact `16126253465` at the final measurement revision. Downloaded
archive length was **25,378,016 bytes** and SHA-256 was
`c433b1e4e0b2630233daef832c92bce0c71451c3bb23bab2f4780136f0c9396d`, matching the
retrieved artifact API metadata. All **923** original declared file hashes were
verified before selecting the durable records.

The [retained qualification archive](native-a36f45f-observer-qualification.zip)
contains 770 unchanged original text records, three workflow/artifact/job API
snapshots and a capture manifest: **774 files**, with **773** records covered by
capture hashes. It preserves raw process observations, receipts, cleanup states,
signal acceptance, calibration records, configuration and original summaries.
The omitted-record ledger lists all 154 omitted original products/large
generated assembly files, including their lengths and hashes. Original
`sha256.json` is retained unchanged.

For `recursive-100000-O2-r1`, independent replay establishes:

1. A timeout stop, root exit `-9` and accepted group signal.
2. The same `opt` descendant with literal state `?<E` and zero RSS in the first
   three cleanup scans.
3. An empty process group in the fourth scan.
4. Recorded drain duration **0.764365333 s**; outer cleanup accounting is
   **0.764451625 s**. These are different observed intervals.
5. Cleanup scans after compilation completion detection, outside compilation
   sample intervals and resource aggregates. All 20 timeout records report
   accepted signaling and confirmed drain completion.

Zero RSS is not interpreted as termination. The pinned observer's control flow
does not resend an accepted termination signal while waiting for observed
teardown. The accepted-signal flag and state sequence are retained; there is no
independent syscall event log. Negative controls preserve rejection of denied
observation, real signaling errors, surviving descendants and failed cleanup.
This qualification does not establish the cause of the earlier untraced EPERM.

## Remaining verification limits

- Compiler-emitted counters and parent resource readings are bound to their raw
  records and validated for coherence. Retained text cannot independently
  recount omitted IR, machine instructions or binary contents.
- Process-group samples preserve scan sums and per-process maxima, not every
  individual process row in every scan. Maxima cannot reconstruct the sums.
  Non-atomic scans, missed short-lived processes and incomplete process-tree CPU
  coverage remain material. RSS observations do not establish physical memory
  residency, allocator ownership, or a unique working set.
- The three older captures have no structured cleanup or signal-acceptance
  trace. Their absence is explicitly qualified only for their exact historical
  identities. The retained observer errors remain failures.
- Historical workload-build failures retain exception text, not independent
  build exit/log records. Budget skips lack individual monotonic cutoff
  timestamps. The verifier checks available configuration/outcome relationships
  and reports these producer limitations.
- Offline verification establishes consistency of retained API snapshots and
  ledger identities. It cannot authenticate the remote server or rehash the
  unretained original ZIP and product bytes. The separate download audit above
  records what was actually verified before omission.
- No translated guest program is executed by these evidence consumers. New
  platform support, application compatibility, partitioning and caching remain
  separate work.

## Reproduction and CI

The ordinary CTest summary entry runs the hermetic evidence controls without a
compiler, native workload or full Git history. It reads the captures' diagnostic
vocabulary from a [retained copy](retained-sources/compiler/src/diagnostics.def)
whose digest `contracts.py` pins, so a later wire code in the current source does not
change the historical definitions. The existing Linux quality job
also performs full historical verification from a full-history checkout. Since
BUILD.0 was squash-merged, that step explicitly fetches all four original
measurement revisions before replay; full `main` history alone need not contain
them. Missing historical objects still fail verification, and current sources
are never substituted. No additional native CI allocation is introduced.

```sh
python3 -B tests/benchmarks/compilation/test_harness.py
python3 -B tests/benchmarks/compilation/test_summary.py
python3 -B tests/benchmarks/compilation/test_observer.py
python3 -B tests/benchmarks/compilation/test_historical_evidence.py
```

The historical test expects both original observer captures to fail for their
recorded errors and expects the canonical/final captures to pass. Its own exit
status is successful only when all four interpretations are preserved. To
inspect an individual archive, use the extraction and `verify.py` commands in
the [harness guide](../../../tests/benchmarks/compilation/README.md). A failed
historical capture must continue to give verifier exit status 1.

The validator changes no compiler or measurement-observer behavior. Existing
native evidence supplies the essential observations; BUILD.0a and BUILD.0b do not repeat
the full scalability experiment.

### Required CI reference observations

The first two CI attempts at `2c204728` passed the compilation evidence replay,
formatting, static analysis, both 52-test native suites and both 64-case
differential comparisons. Each failed the separate Windows reference job and
its dependent regression gate. The first attempt reported an `_amsg_exit`
observer launcher error; the second passed that observation but timed out on
CRT stream case 47. Neither cause is established by the retained records.

[CI attempt history](build-0a-ci-history.json) preserves the distinct outcomes,
[selected original job logs](build-0a-ci-failures.json), and the unchanged
[partial second-attempt artifact](build-0a-ci-attempt-2-evidence.zip). Missing
temporary launcher diagnostics and missing timed-out pipe output are explicit
limits; absent files do not establish that a process emitted nothing.

The reference helpers now retain operational failure diagnostics before
propagating their original exceptions. Existing private diagnostic exclusions,
probe inputs, expected results and timeout limits remain in force. Attempt
suffixes keep Windows reference artifacts distinct across retries. These are
CI evidence-retention changes, separate from compiler/resource observations and
the four historical capture interpretations. The PR records subsequent hosted
results against the published head; the two failed attempts remain failures.
