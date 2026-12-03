# CI performance and CTest isolation audit

Audit revision: `35f6be786af1c397a8f7cecba904d6657918baec` (2026-12-03).
Historical observations use the public GitHub Actions run and job APIs for
three completed, successful runs. They are nearby revisions, not identical
inputs. Durations below are elapsed seconds from API timestamps, rounded to
minutes. Reproduce with `GET /repos/RecastIR/forge/actions/runs/{id}` and
`GET /repos/RecastIR/forge/actions/runs/{id}/jobs?per_page=100`; subtract
`run_started_at` from `updated_at`, and sum each job's `completed_at -
started_at`. Job `created_at` to `started_at` approximates scheduling and
provisioning wait; it does not distinguish the two.

| Run (revision) | Workflow wall | Runner sum | macOS Dev | macOS Sanitize | Presets | Differential | Largest observed macOS wait |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [46942015359](https://github.com/RecastIR/forge/actions/runs/46942015359) (`bdfa957e1`) | 50.4 min | 89.8 min | 14.1 min | 21.0 min | 20.4 min | 23.8 min | 6.6 min |
| [46931533559](https://github.com/RecastIR/forge/actions/runs/46931533559) (`fb9c191bc`) | 45.2 min | 84.5 min | 13.6 min | 22.2 min | 17.8 min | 20.1 min | 11.0 min |
| [46930795096](https://github.com/RecastIR/forge/actions/runs/46930795096) (`e956e9861`) | 42.7 min | 86.3 min | 15.8 min | 23.3 min | 16.4 min | 19.1 min | 0.1 min |

The corresponding `windows-fixtures` jobs took 2.5–2.6 min;
`windows-executable-reference` took 2.3–3.4 min; the final regression gate
took 0.2–0.3 min. For run 46930795096, fixture image preparation took 37 s
and fixture build, Wine capture, and boundary checks took 93 s. The
differential job spent 47 s installing LLVM, 8 s downloading the two tested
artifacts, and 1073 s comparing both configurations and negative paths.
Artifact uploads on this run generally took 1–7 s each. The native composite
action appears as a single 925 s Dev or 1383 s Sanitize step in the job API,
so these API records alone cannot separate its dependency installation,
cache restore, compile, fixture, and CTest portions. Existing job summaries
contain stage timings and cache hit information; they are not available in
the public job API. No cache hit rate or individual CTest duration is inferred
from the aggregate job time. The new retained JUnit and TSV evidence makes
these fields directly available for future runs, including failures.

## Baseline dependency graph and critical path

```mermaid
flowchart LR
  TLSW[dynamic-tls-windows] --> TLSI[dynamic-tls-wine]
  CSW[critical-section-windows] --> CSI[critical-section-wine]
  DEV[macos-dev] --> LEG[legacy-windows-capture]
  DEV --> WQ[wine-query-capture]
  DEV --> WINI[windows-integer-reference]
  WF[windows-fixtures] --> WINI
  DEV --> WINE[windows-executable-reference]
  MATH[matherr-windows] --> WINE
  DEV --> DIFF[differential]
  SAN[macos-sanitize] --> DIFF
  WF --> DIFF
  TLSW --> GATE[regression-gate]
  TLSI --> GATE
  CSW --> GATE
  CSI --> GATE
  MATH --> GATE
  DEV --> GATE
  SAN --> GATE
  PRE[macos-presets] --> GATE
  WF --> GATE
  WINI --> GATE
  WINE --> GATE
  LEG --> GATE
  WQ --> GATE
  DIFF --> GATE
```

The dominant execution chain in the three successful runs is Sanitize →
differential → gate. Sanitize takes 21–23 min and the combined differential
job takes 19–24 min after it. The longest macOS scheduling wait adds 0–11 min
but is independent of test execution. Windows and Wine capture jobs are much
shorter and mostly run concurrently. The aggregate runner cost is 84–90 min,
roughly twice wall time. Lowering a short Windows step cannot materially
shorten this critical chain. Dev and Sanitize builds, preset validation, and
the differential job are the principal execution costs. macOS queue delay is
the principal observed scheduling cost. Cache effectiveness and provisioning
cost require the retained per-stage evidence from the next run.

## CTest isolation inventory

This covers every `add_test` declaration and generated `foreach` test in
`tests/CMakeLists.txt` for the hosted Apple Silicon configuration. CTest
processes share a build tree but execute tests only after the outer build.
No test changes the parent CMake configuration or build outputs. The fixture
producer writes `build/<preset>/fixtures/<config>`; its `pe_images` setup
fixture orders all consumers. Native harnesses use read-only fixture inputs.

| Classification | Registered tests | Reason and control |
| --- | --- | --- |
| Isolation required | `fixtures` | Sole writer of fixture images; `FIXTURES_SETUP pe_images` and consumers' `FIXTURES_REQUIRED` order access. Its intermediate files use a private temporary directory. |
| Resource-constrained | `build_config`, `build_provisioning`, `cpp_style` | Each has a private temporary tree under `build/tmp`, but runs nested CMake, compilers, Conan, or clang-tidy. `PROCESSORS 2` budgets these when CTest workers exceed one. |
| Parallel-safe | `integer_semantics`, `asm_info_lifetime`, `input_lifetime`, `recovery_contract`, `lift_contract`, `lift_command`, `runtime_contract`, `runtime_process_admission`, `runtime_sleep_adapter`, `runtime_c_smoke`, `runtime_ir_smoke` | Separate processes; no shared output. Runtime tests use process-local state. The sleep adapter replaces its clock calls within its own process. |
| Parallel-safe | `windows_fixture_manifests`, `windows_fixture_manifest_validation`, `windows_fixture_shape`, `windows_reference_runner`, `windows_fatal_reference`, `windows_differential_runner`, `differential_coverage` | Read-only checked-in data or private temporary fixtures; no shared reference capture. |
| Parallel-safe | `executable_contract`, `executable_object`, `executable_readiness`, `metadata`, `dependencies`, `malformed`, `cli`, `discovery`, `lift`, `guest_imports` | Python cases create private temporary directories and copy inputs before mutation. |
| Resource-constrained | `codegen`, `native`, `differential`, `native_executable`, `native_console`, `guest_stack`, `guest_image`, `guest_jump`, `guest_indirect`, `guest_checked_memory`, `guest_service_abi`, `guest_lstrlen`, `guest_process` | Private outputs, subprocesses, and no fixed TCP port; LLVM, linker, and sanitizer processes may compete for memory. Keep the Sanitize hosted suite at one worker pending measured memory data. |
| Serial-only | None identified | No global exclusive resource was found. |

The Python CLI base and executable base create a `TemporaryDirectory` per
test case. The build and style harnesses also create unique directories under
`build/tmp`; their compiler output does not touch the outer build. The native
and guest runners create private temporary roots. The reference and coverage
unit harnesses create private test roots. Test subprocesses use bounded timeouts
or scoped cleanup; no fixed network ports were found. A future parallel test
must still check memory pressure and process cleanup on the hosted runner.
No isolation defect requiring a source correction was found in this static
audit. A serial versus parallel behavioral equivalence claim requires runs.

## CI.1 implementation and initial validation

This section records the state of CI.1 before the native qualification below.

The native gate now accepts standard `CTEST_PARALLEL_LEVEL` (positive integer)
and defaults to explicit serial mode. CTest presets, fixture ordering,
timeouts, skip codes, JUnit failure reporting, and the mandatory oracle check
remain in place. Hosted CI reads `FORGE_CTEST_PARALLEL_LEVEL`, defaulting to
one. Nested build jobs remain bounded separately by
`CMAKE_BUILD_PARALLEL_LEVEL=3`. The existing stage summary mechanism now also
writes `stages.tsv`, including exit status; native CI retains it with JUnit
per-test times on success and failure when the files exist. CMake workflow
stage timings append to that file. The previous failed-run diagnostics remain.

Historical before measurements are the table above. **No after wall-clock or
runner-consumption improvement is claimed.** The available Cloud executor is
Linux without CMake, LLVM, or an Apple Silicon host. It cannot execute Forge's
required native presets. Hosted CI had not run the candidate at the time of
this audit. Worker counts 1, 2, 3, and 4, three repeated Dev and Sanitize
runs, identical JUnit outcomes and deterministic outputs, sanitizer results,
and a full hosted workflow are therefore unverified. The safe CI default is
one until this evidence exists. The Linux checks passed shell syntax, Python
syntax, 23 regression coverage tests, 17 reference runner tests, 46
differential harness tests (one skipped), 6 manifest tests, 24 fixture shape
tests, and a timing writer success/failure probe. The 26-test native
differential suite was attempted but failed because `build/fixtures` was absent
on this unprovisioned executor; it provides no native equivalence evidence.

To finish qualification on the same candidate revision and fixed fixture
inputs, save each run's `required-tests.xml`, `stages.tsv`, and checksum of
the fixture directory; run Dev and Sanitize at levels 1, 2, 3, and 4, with
at least three repeats at the chosen parallel level. Compare `ctest
--show-only=json-v1` names, JUnit test names and pass/fail/skip statuses,
required oracle execution, deterministic output hashes, regression gate
evidence, sanitizer diagnostics, and remaining subprocesses. Measure wall
time and peak RSS for each level. Only then raise the hosted default to the
fastest stable level within memory limits and report actual before/after
workflow wall time and runner sum.

## CI.1b native qualification

The qualification carries forward CI.1 commit `8f5582167e7d4da50eab196fcef32a0a0ddc20d5`
on top of main at `2a971135f84d5492ffbd2ed612950f3c5f912116`. The first
serial workflow failed before either native suite started. The GitHub runner
rejected the `vars` context in the composite action manifest. Forge CI now reads the
repository variable in the workflow and supplies it to the action through
the environment. The correction preserved the serial fallback and the
mandatory test and oracle checks. [First serial workflow](https://github.com/RecastIR/forge/actions/runs/47099852688)

### Controlled CTest measurements

The dispatched qualification used two GitHub-hosted `macos-26` ARM64 runners
with image revision `20261130.0538.1`, three vCPUs, and 7 GiB of memory each.
Each runner
provisioned its preset with the pinned LLVM 23.1.5, Conan lock, and Unicorn
2.1.4, then configured and built with CMake 4.5.1, Xcode 26.6, and build
parallelism set to three. Dev configure and build took 4.2 s and 56.4 s.
Sanitize took 6.0 s and 75.1 s. The checked-out qualification commit was
`4b0658ca20e12774665a96f63397b774a5b49e3d`. The experiment took 177.2 min
wall time and 253.4 macOS runner-min. [Qualification run and raw artifacts](https://github.com/RecastIR/forge/actions/runs/47100336434#artifacts)

The [durable qualification summary](ci1b-native-qualification.json) preserves
the original trial measurements, inventory, evidence checks, and digests.
See [Qualifying native CTest concurrency](../testing.md#qualifying-native-ctest-concurrency)
for the current runner, subprocess budgets, and manual workflow.

The controlled interval covers only the offline CTest process and its
children. Every run includes the regular fixture setup, nested build and
provisioning tests, and native and Unicorn oracles. The experiment runs the
worker counts in orders `1, 2, 3, 4`, `3, 4, 1, 2`, and `4, 2, 1, 3`, reusing
one build per preset. The sampler records process-tree RSS about every 250 ms
and virtual-memory statistics about every ten seconds. The highest observed
sum of RSS can include shared pages in multiple processes and can miss short
peaks between samples. Each trial also retains JUnit, CTest output, fixture
and binary checksums, sanitizer output, and a process check after exit.
The comparator checks the full registered inventory and JUnit outcome map,
runs the mandatory oracle check against each JUnit file, and compares the
`codegen`, `native`, and `differential` transcripts and a strict CLI metadata
inspection against the serial run. The sorted 257-file fixture checksum
manifest has SHA-256
`aa917c49e3bab9a0017b3dda6b5b4e40f1abdb8cf592324648a8d15dcd810cc0` for both
presets.

| Preset | Workers | Round wall times (s) | Median (s) | Highest sampled RSS (MiB) |
| --- | ---: | --- | ---: | ---: |
| Dev | 1 | 409.6, 403.2, 515.2 | 409.6 | 1157 |
| Dev | 2 | 298.8, 488.0, 497.8 | 488.0 | 1168 |
| Dev | 3 | 255.9, 260.8, 353.6 | 260.8 | 1301 |
| Dev | 4 | 250.4, 263.5, 454.8 | 263.5 | 1216 |
| Sanitize | 1 | 1162.5, 979.7, 1049.4 | 1049.4 | 1675 |
| Sanitize | 2 | 864.4, 915.5, 1010.6 | 915.5 | 1628 |
| Sanitize | 3 | 640.5, 847.5, 691.3 | 691.3 | 1724 |
| Sanitize | 4 | 769.0, 741.5, 727.4 | 741.5 | 1607 |

**Dev qualifies at three workers.** All 12 runs passed the 45-test inventory
with zero skips and matching mandatory oracles, fixture and binary digests,
and deterministic observations. Three workers beat serial in all three
rounds and reduced the median CTest interval by 36.3%. At two workers the
second round lost 102 s in `build_config` relative to that round's serial
run. Four workers was slightly slower at the median, and one process-table
probe timed out in each round. The retained RSS values at four
workers have correspondingly less complete coverage. No Dev trial left
descendants or reported sanitizer diagnostics, swap-outs, or page throttling.

**Sanitize qualifies at two workers.** All 12 runs passed all 45 tests
with zero skips, identical fixtures and behavioral observations, and no
sanitizer diagnostics or subprocesses left after CTest. Two workers beat
serial in every round and cut the median CTest interval by 12.8%. Three and
four workers were faster but had process-table probe timeouts. The missing
sample intervals exclude those levels from selection.

`build_config`, `build_provisioning`, and `cpp_style` keep their two-slot
budgets. Nested compiler activity drove the sampled RSS peaks. At four
workers both nested builds can run together on the three-vCPU runner. In
Sanitize round one, `build_config` took 563 s at four workers versus 385 s at
three and 269 s serially. In round two, `native_console` took 274 s at four
workers against its existing 300 s timeout. Competing subprocess workloads
and incomplete samples limit the higher Sanitize counts even though each
test passed. The longest gap was 53 s at four workers. There were page-outs
and compression in both presets, with the largest page-out deltas in the
first serial runs. Swap-out and page-throttling counters stayed flat in all
24 trials. No additional serial-only test was identified.

### Complete hosted workflow

Both workflows passed all 15 jobs. The serial baseline tested `883a8a4`
with one worker per preset. The selected-default workflow tested `091c1eb`
with Dev at three workers and Sanitize at two. Workflow wall time runs
from `run_started_at` to completion. Runner consumption sums actual job
execution time across macOS, Ubuntu, and Windows.

| Workflow | Wall time | Total runner-min | macOS / Ubuntu / Windows runner-min | Dev CTest (s) | Sanitize CTest (s) |
| --- | ---: | ---: | --- | ---: | ---: |
| [Serial](https://github.com/RecastIR/forge/actions/runs/47100536445) | 62m 01s | 88.70 | 75.13 / 10.95 / 2.62 | 678.1 | 991.8 |
| [Selected defaults](https://github.com/RecastIR/forge/actions/runs/47131910183) | 61m 03s | 92.07 | 79.13 / 9.67 / 3.27 | 458.5 | 1055.9 |

The selected workflow finished 58 s sooner and used 3m 22s more aggregate
runner time. Dev's CTest stage took 219.6 s less and Sanitize's took 64.1 s
more. Both workflows restored the locked Conan cache and recorded 100/100
compiler-cache hits in each native build. The critical path in both runs
followed Sanitize and then differential. Sanitize's runner wait fell from
20m 14s to 5s, while the differential job's wait rose from 3s to 10m 04s.
The differential job itself grew from 22m 04s to 28m 17s. With this runner
and queue variation, the full workflow pair does not establish an
end-to-end performance gain from CTest parallelism. The controlled table
measures the CTest speedups within a fixed build and runner.

Both workflows passed the same 45 CTests per preset and all mandatory oracle
stages, including the Windows and Wine captures. The differential gates had
identical 160 case outcomes, fixture checksums, and 524 byte-identical stdout
and stderr streams. Each PE configuration passed 62 functions in baseline
and O2 native IR and recorded 16 reference-only and two blocked entries.
Each gate verified its own Forge binaries, container images, and result
records. Their producer digests differed across the separate builds. The
image recipes, Wine version, PE identities, and observed streams matched.

## CI.2 differential execution

The combined differential job waited for Dev, Sanitize, and Windows fixture
production. Dev provides Forge and both contract helpers for the negative
suite, which exercises both guest configurations. It can run independently
of the positive suites. The standalone Windows and Wine references, legacy
CRT captures, and VirtualQuery captures consume Dev's packaged PEs. They
depend on Dev job completion even when it uploads their inputs before
running differential stages.

| Baseline | Workflow wall | macOS / Ubuntu / Windows runner-min | Debug / Release / negative | Differential runner wait | Differential LLVM |
| --- | ---: | ---: | ---: | ---: | ---: |
| [CI.1b selected defaults](https://github.com/RecastIR/forge/actions/runs/47131910183) | 61m 03s | 79.13 / 9.67 / 3.27 | 652 s / 106 s / 854 s | 604 s | 53 s |
| [CI.1 follow-up](https://github.com/RecastIR/forge/actions/runs/47176755124/attempts/2) | 38m 11s | 69.00 / 9.45 / 3.67 | 388 s / 62 s / 765 s | 2 s | 31 s |

The stage durations come from the differential summaries and the negative
runner. The older combined stage also includes launcher overhead. The
fixture producer finished 234 s and 159 s after the initial jobs were created. Dev's
longest reference consumer finished 157 s and 232 s after Dev completed.

### Architecture comparison

| Option | Projected wall on CI.1b | Projected wall on CI.1 follow-up | Runner use |
| --- | ---: | ---: | --- |
| A. Independent Debug and Release jobs | 34m 56s with immediate differential runners, 45m 00s with the observed Debug runner wait | 30m 36s with immediate differential runners | Five macOS allocations, roughly 1–2 extra macOS runner-min for duplicated setup and transfer |
| B. Differential stages on native runners | 37m 41s | 31m 44s | Three macOS allocations, roughly one fewer macOS runner-min after transfer and upload overhead |

The estimates replay the observed DAG timings. Option A starts Debug after
Sanitize and fixtures, and Release plus the negatives after Dev and
fixtures. Each job pays the old differential job's setup and teardown
cost, estimated at 84 s and 53 s in the two baselines. Option B moves the
Dev and Sanitize start times back by the entire fixture producer's
elapsed time, then adds the measured stage durations and approximately
15 s for differential downloads and uploads. It also moves Dev's reference
consumers back by the additional time on Dev. Both projections preserve
the measured queue times for existing jobs. On CI.1b, Sanitize still paces
the co-located workflow. On the faster follow-up baseline, the Dev-to-Wine
chain can pace it. Runner contention and cache differences can move either
critical path.

Forge uses Option B. It removes the separate differential runner queue,
uses the native runners' pinned LLVM, and runs each suite against the
in-place tools that passed native verification. It retains the tested
native archives for inspection. Independent differential allocations can
be faster when macOS runners are immediately available, at the cost of
two separate post-build allocations and duplicated provisioning.

```mermaid
flowchart LR
  WF[windows-fixtures] --> DEV[macos-dev · Release and negatives]
  WF --> SAN[macos-sanitize · Debug]
  WF --> WINI[windows-integer-reference]
  DEV --> WINI & LEG[legacy-windows-capture] & WQ[wine-query-capture] & WINE[windows-executable-reference]
  MATH[matherr-windows] --> WINE
  TLSW[dynamic-tls-windows] --> TLSI[dynamic-tls-wine]
  CSW[critical-section-windows] --> CSI[critical-section-wine]
  WF & DEV & SAN & WINI & LEG & WQ & WINE & MATH & TLSW & TLSI & CSW & CSI & PRE[macos-presets] --> GATE[regression-gate]
```

### Measurement method

Use the existing native timing files and the three differential artifacts'
`stages.tsv` files for stage durations. Use the same run and job APIs as
above, selecting `/attempts/{attempt}/jobs?per_page=100` for partial reruns.
That response can include reused jobs. For the incremental runner cost,
count only jobs that started on the new attempt. Measure workflow wall time
from the attempt's `run_started_at` through its completed `updated_at`.
Sum running time by macOS, Ubuntu, and Windows, and report
`created_at` to `started_at` separately for each job. The activation gap
after the latest predecessor completes is a separate Actions delay.
Use upload and download step timestamps for transfer overhead. For LLVM
nested inside native setup, measure from the LLVM archive selection marker
to the Python setup start in the timestamped job log. Record runner images,
toolchain and cache conditions with the measurements. Trace the latest
completing prerequisite from the gate back through the graph to identify the
observed critical path.

### Hosted qualification

The first [CI.2 attempt](https://github.com/RecastIR/forge/actions/runs/47196222870/attempts/1)
finished in 34m 53s and used 79.20 runner-min (67.00 macOS, 8.27 Ubuntu,
3.93 Windows). Debug took 318 s, Release 61 s, and the 26 negative tests
834 s. The critical path ran through Windows fixtures, Dev, and the
standalone Wine reference. Dev waited 304 s for a runner, Presets 302 s,
and Sanitize 2 s. LLVM provisioning took approximately 50 s on Dev, 39 s
on Sanitize, and 54 s on Presets. Each restored the pinned LLVM and Conan
archives, and both native test runners hit the compiler cache on 100 of 100
lookups. Dev and Sanitize reported Xcode 26.6 on different macOS 26 ARM64
image revisions.

The fixture upload took 4 s, and its downloads took 3 s on Dev and 1 s on
Sanitize. The Debug, Release, and negative evidence uploads took about 3 s,
5 s, and 3 s respectively. The gate downloaded the fixtures and all three
evidence artifacts in 6 s. There was no separate differential LLVM
provisioning step or tested executable download.

Both native CTest inventories and all differential stages passed. Two
standalone Wine probes reported loader startup error `0x0000054f` on the
same PE manifest published in both CI.1 baselines. The aggregate gate
rejected that oracle outcome and preserved the passing differential
evidence. The 34m 53s figure is the measured first attempt ending in that
failure.

The [targeted retry](https://github.com/RecastIR/forge/actions/runs/47196222870/attempts/2)
ran only the standalone Wine job and the gate. Both passed with the
original fixture and differential artifacts. The retry took 2m 50s,
using 2.65 additional Ubuntu runner-min. From the first attempt's start
through successful recovery, CI.2 took 38m 57s and 81.85 runner-min.
The CI.1 follow-up took 38m 11s and 82.12 runner-min. Measured time through
recovery therefore shows similar consumption and no wall-clock improvement
against that baseline. The first attempt's 34m 53s remains a separate
observation. These runs had different queue waits and runner image revisions.

Compared with both successful CI.1 baselines, the passing gate had the
same 45 CTests per native preset and matching outcomes for 160 differential
records. Each configuration retained 62 passing fixtures in both baseline
and O2 IR, 16 reference-only cases, and two blocked cases. All 524 saved
stdout and stderr streams matched byte for byte. All 26 negative tests and
the required Windows and Wine oracle stages passed.

The Dev tail included nearly 14 minutes in the negative suite followed by
the standalone Wine verification. Measure repeated native harness
configuration in the negative cases before changing worker counts or
reference scheduling.

The [fixture guide](../../tests/differential/README.md#regression-ci-and-local-reproduction)
documents configuration ownership, local reproduction, immutable artifacts,
and the gate's failure and partial-rerun behavior.

## Next stages (projections, not measured gains)

| Priority | Opportunity | Possible wall saving | Extra runner use | Isolation, evidence, complexity, risk |
| --- | --- | --- | --- | --- |
| 1 | Measure repeated harness configuration in the negative suite | Depends on how much configuration contributes to Dev's new critical path | Potentially less macOS runner time | Preserve private mutated IR, failure isolation, and both generator probes. |
| 2 | Reuse immutable validated build artifacts for preset checks | Up to several minutes of repeated compilation | Potentially less total runner time | Bind toolchain and source hashes to artifacts; never skip preset-specific configure or required CTests. Medium/high complexity; stale provenance is the key risk. |
| 3 | Remove unnecessary dependencies after gate provenance review | Up to wait on a redundant predecessor | No added runner time | Audit each `needs` output and coverage gate input first. Low/medium complexity; missing evidence could false-pass. |
| 4 | Parallelize independent preset validation | Part of the 16–20 min presets job | Additional macOS jobs, likely higher total runner minutes | Independent build directories, bounded compiler concurrency, separate tested configurations. Medium complexity; macOS queue and memory dominate. |
| 5 | Deterministic fixture sharding | Portion of 2.5 min fixture job and later capture steps | Extra Linux jobs | Stable partition manifest, content hashes, complete coverage merge. High complexity; modest current payoff. |
| 6 | Windows and Wine reference capture parallelization | At most a few minutes outside the present critical path | Extra Windows/Linux jobs | Independent capture directories and per-shard raw observations, versioned environment identity and manifest. Medium/high complexity; reference drift risk. |
| 7 | Reduce repeated provisioning | Potentially several minutes per macOS job | Usually lower runner use | Measure cache hits first; retain locked Conan and LLVM identities. Medium complexity; cache provenance and misses matter. |

These are upper bounds from observed job durations, not promises. Re-rank
after a candidate run yields per-stage timings and cache hit data.
