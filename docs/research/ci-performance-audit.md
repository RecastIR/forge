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

## CI.3a native differential builds

The [CI.2 qualification run](https://github.com/RecastIR/forge/actions/runs/47203503572) passed all 14 jobs at `1ab855a`. Its Git tree matches `main` at `c33393f`. Dev CTest took 469.97 s and Sanitize CTest took 786.99 s. The differential stages took 398.82 s for Debug, 86.01 s for Release and 973.98 s for the 26 negative tests. Four positive workers accumulated the following seconds. Overlap between workers accounts for totals above wall time.

| Hosted baseline phase | Debug | Release |
| --- | ---: | ---: |
| Configuration and generation | 107.33 | 32.55 |
| Object target | 603.21 | 135.48 |
| Executable target | 596.72 | 63.22 |
| Analysis / lift | 31.13 / 13.80 | 9.80 / 3.80 |
| Native execution | 1.56 | 1.22 |

A complete positive stage required four configurations and 248 build commands for 124 executions. Both target commands entered the build system and evaluated dependencies. Most negative cases configured once per variant. On the local baseline the external-call-frame test took 161.4 s, including 78.8 s in Debug and 82.6 s in Release. Rebased lstrlen took 57.8 s, instrumented linking 30.9 s, and the runtime-entry test 29.8 s. Recompiling the runtime for fresh variant projects accounted for much of that cost. The original single-fixture summary omitted those build phases.

### Matched native measurements

The local host was a 12-core Apple M2 Max with 96 GiB RAM, macOS 26.7.3, Xcode 27.2 (27B52), SDK 27.2, Apple Clang 21.0.0, LLVM 23.1.6 and CMake 4.5.1. Both checkouts used clones of the same 160 validated PE/reference pairs and the same six Forge/helper binaries. Dev Forge was `acbbb4a4d0ee` and Sanitize Forge was `74b7a399c04b`. Debug used Sanitize Forge with the ordinary Xcode harness configuration. Release and negatives used Dev Forge. The pinned hosted LLVM is 23.1.5.

| Local stage | Wall s | Python CPU s | CMake launches | C++ compilations | Link driver commands | Peak tree RSS MiB | Final stage footprint MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original Debug | 149.82 | 2.70 | 252 | 189 | 124 | 1,328 | 124.7 |
| Optimized Debug | 113.89 | 2.39 | 128 | 189 | 124 | 1,398 | 126.0 |
| Original Release | 52.35 | 2.33 | 252 | 65 | 124 | 856 | 59.6 |
| Optimized Release | 32.90 | 1.65 | 128 | 65 | 124 | 373 | 32.5 |
| Original negatives | 364.94 | 2.94 | 241 | 1,005 | 74 | 471 | 27.1 |
| Optimized negatives | 70.59 | 2.01 | 99 | 71 | 74 | 433 | 4.3 |

Wall and CPU cover the stage runner. The CPU column measures the Python process across its threads. CMake launches count configuration, target builds and diagnostic package lookups at the runner boundary. The C++ and link columns count commands in verbose target logs, including deliberately failing commands. Ninja echoes two failed link commands twice. Each contributes one invocation. Configure-time probes are outside those two columns. The existing CTest process-family sampler measured aggregate resident memory every 250 ms. This estimate can miss short-lived children and detached Xcode services. Footprint is the sum of retained file lengths after the stage, including the local build trees. Artifact transfers use the narrower CI upload selection.

A second complete candidate run took 110.58 s Debug, 33.56 s Release and 69.67 s negative, using 2.51, 1.76 and 1.98 s of Python CPU respectively. Against the original run, these are wall reductions of 26%, 36% and 81%. Debug's measured peak RSS increased by about 5% in the first matched pair.

The original negative suite configured 75 projects and issued 78 object builds plus 74 executable builds. The candidate configured seven projects and issued 78 combined builds. Four failed before linking, as intended. The seven configurations cover two reusable trees, four standalone variants in the explicit Makefiles/Xcode integration test and one Makefiles failure-isolation graph. Both suites also ran 14 CMake script-mode LLVM package lookups for independent diagnostic tests. In a separate measurement those lookups took 0.282 s total. Fourteen SDK, clang and linker lookups took 0.066, 0.114 and 0.109 s respectively.

Of the 1,005 original negative C++ compilations, 928 compiled runtime sources, 75 compiled harnesses and two compiled Xcode-generated sources. Reuse cuts these to 58, 11 and two. The four positive workers compiled 58 runtime objects and seven harness objects per configuration. Xcode also compiled 124 generated sources. The negative suites each launched Forge 175 times and native harnesses 138 times, plus 19 recovery checks, 16 disassemblies and two lift checks.

Each complete positive configuration issued 186 Forge commands and started 124 native harnesses. It retained 248 LLVM `opt` calls and 124 `llc` object generations by construction. Release verbose logs expose those commands directly. Xcode executes them inside generated custom build scripts. For Release the original target logs contained 1,752 recursive Make commands. The optimized target builds launched Ninja 124 times. Four configs plus 124 combined builds account for the 128 CMake launches in each optimized positive stage.

### Hosted qualification

The [first hosted measurement](https://github.com/RecastIR/forge/actions/runs/47242464093) exercised the optimized native code at `2b3b572`. The three macOS jobs passed on their first attempt. The timed differential runners reported the following wall times.

| Mandatory stage | Cited CI.2 baseline | CI.3a | Change | CI.3a Python CPU |
| --- | ---: | ---: | ---: | ---: |
| Debug, four Xcode workers | 398.82 s | 330.20 s | 17.2% faster | 5.37 s |
| Release, four workers | 86.01 s | 94.51 s | 9.9% slower | 3.44 s |
| All 26 negatives, serial | 973.98 s | 174.09 s | 82.1% faster | 4.16 s |

Total macOS runner time was 61m 01s (Dev 17m 15s, Sanitize 25m 32s and Presets 18m 14s), down from 76m 08s across the baseline's first three macOS jobs. The cited baseline subsequently repeated Sanitize for partial-rerun qualification, taking another 23m 43s. The totals use job start and completion times and exclude queues. Runner load and compiler-cache state varied across these runs. Release configuration accumulated 64.10 worker-seconds against 32.55 in the baseline. Cold configuration and repeated Xcode dependency evaluation still account for a substantial part of the native workload.

Both native presets passed the same 45 named CTests. The producer archives supplied the three verified tool digests for each preset. All 160 executable fixtures and 320 raw reference streams matched across the producer uploads. All three stages in each run referenced the same immutable fixture artifact ID. The independent comparison verified all 160 case reports, 248 native variant outcomes and their IR digests, and all 524 saved output streams. The build and reference metadata recorded different local Docker image IDs in the two hosted runs.

### Python and subprocess time

In separate CPython 3.15 function profiles using `cProfile.Profile(time.thread_time)`, the entire single-worker Release runner used 2.65 CPU seconds in 112.97 s on the baseline and 2.50 CPU seconds in 71.90 s on the candidate. Baseline self CPU seconds included SHA-256 (0.508), process creation (0.406), file reads (0.153), JSON encoding (0.037) and decoding (0.029). Candidate figures were 0.477, 0.349, 0.144, 0.037 and 0.034. The extra input-identity checks increased stat self time from 0.011 to 0.060 s. Eight startup samples gave median wall times of 0.018 s for the interpreter alone, 0.093 s for positive runner help and 0.184 s for the negative unittest entry point.

A separate profile of the external-call-frame and startup-readiness negative tests used 0.95 CPU seconds in 166.4 s originally and 0.49 in 21.0 s after reuse. Time inside process waits was 160.7 s and 16.5 s respectively. For the four-worker baseline Debug stage, waits on CMake accumulated 482 s across workers. CPU clocks exclude those waits. The low process CPU fraction bounds the potential saving from Python parsing, hashing or thread scheduling in this workload. The two-test profile spent 0.381 CPU seconds cleaning temporary directories on the baseline and 0.038 on the candidate. Catalog loading took 0.044 and 0.036 s, workspace creation 0.002 s in both, and fixture snapshotting 0.001 s in both. Exact GIL contention was not sampled. Keep the independent PE, reference and IR digest checks.

### Generator and architecture experiment

Use one generated Debug IR snapshot for each of `arithmetic/add_i64`, `frames/calculate`, and `imports/last_error`. Include baseline and O2, single-job builds, ARM64, an explicit SDK and a 26.0 deployment target. Configure the existing `FORGE_DIFFERENTIAL_CASES` graph in a fresh directory for each generator. Build the object and executable targets cold, rebuild the unchanged executable, then change only IR whitespace and time a single executable-target build. Repeat with reversed generator order. The entries below are seconds summed across the six variants, except for the single configure.

| Generator | Configure | Cold object targets | Cold link targets | Unchanged target | Changed IR to linked executable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Xcode 27.2 | 12.43–12.78 | 26.27–36.12 | 8.21–17.80 | 7.94–15.28 | 8.69–11.06 |
| Unix Makefiles, GNU Make 3.81 | 2.03–3.61 | 15.66–16.76 | 1.64–1.91 | 1.32–1.36 | 1.61–1.66 |
| Ninja 1.11.1.4 wheel | 2.00–3.81 | 15.35–24.48 | 0.37–0.60 | 0.09–0.13 | 0.72–1.11 |

A separate end-to-end comparison ran the three selected cases through the ordinary Debug runner with the same Sanitize Forge binary, references, Apple clang/clang++ paths, ARM64 SDK, 26.0 deployment target, unsanitized harness, and explicit Debug flags (`-O0 -g -DDEBUG=1`). Each generator started from a fresh tree in each round. Six variants, including analysis, lifting, compilation, linking, execution and comparison, took 32.15 and 33.63 s on Xcode, 16.74 and 17.69 s on Makefiles, and 15.08 and 15.23 s on Ninja. All 36 comparisons passed.

Separate instrumented generator trials sampled peak process-tree RSS at 415.0 MiB for Xcode, 208.0 MiB for Makefiles and 187.7 MiB for Ninja. In the Ninja and Makefiles trials, three harness compiles took 0.57 and 0.56 s, 29 runtime compiles took 12.47 and 12.43 s, and 12 link driver invocations took 0.48 s with each generator. Similar compiler and linker times alongside different unchanged-target times locate the extra cost in build-system startup and dependency evaluation.

The disposable direct-tools prototype reused CMake's harness objects and archive, ran the same verification/O2/object commands, and replayed the generated Makefiles link command in its original working directory. Across six variants, verification took 0.13–0.14 s, O2 optimization 0.055–0.062 s, LLVM object generation 0.116–0.119 s and linking 0.262–0.278 s. The total was 0.56–0.60 s. Direct invocation saved a fraction of a second over one Ninja build per changed variant. Maintaining an independent replay mechanism for linker arguments, working directories and generator-specific behavior would add cost for that saving. All 36 representative executions across both rounds matched the reference streams and exit status.

Ninja is the ordinary hosted generator for Release and negatives. Debug retains Xcode. On this host Xcode's default produced Mach-O minimum OS 26.7, while the Makefiles default produced 26.0. Comparing generators at a fixed deployment target alone would miss that difference. The matched stages retained their effective minimum versions, SDK, ARM64 architecture, dynamic library dependencies and exported Forge symbols across all three harnesses and both IR variants.

### Build ownership and negative coverage

```mermaid
flowchart LR
    P[Validate PE and Wine reference] --> L[Analyze and lift once]
    L --> I[Private baseline or O2 IR]
    C[Configure worker or serial negative project] --> H[CMake harness object and applicable runtime archive]
    I --> O[Verify IR and generate LLVM object]
    H --> M[Object target completion marker]
    O --> M
    M --> E[Link variant-owned executable]
    E --> R[Fresh process and byte comparison]
```

One CMake build covers the object and link phases. Every attempt clears the previous variant outputs and phase marker. A failed target before the marker reports object compilation failure. A subsequent failure reports linking failure. Negative tests pass their actual modified IR to the build slot and keep completed intermediate evidence on link failure. Shared resources have a single owner, and no worker writes another worker's project. Source, settings, compiler, LLVM tool, SDK and product identities govern reuse within the invocation. The [testing guide](../../tests/differential/README.md#regression-ci-and-local-reproduction) describes local and hosted selection.

| Contract | Mandatory negative methods, with the common `test_` prefix omitted |
| --- | --- |
| Startup recovery, edited PE and diagnostic attribution | `other_conventional_startup_blockers`, `conventional_startup_readiness`, `both_conventional_initializer_tables`, `mixed_import_and_guest_call_evidence`, `undefined_af_at_shared_entry_and_return`, `inferred_diagnostic_call_sites`, `real_unsupported_instruction_diagnostic`, `image_spill_selects_only_the_table` |
| Harness behavior, fresh processes and repeatability | `calculate_driver`, `runtime_entry`, `mutable_state_in_a_fresh_process`, `weighted_repeatability`, `continuation_faults`, `harness_failure` |
| Private changed PE, IR or call-frame inputs | `lstrlen_rebased_reference`, `bound_iat_and_external_call_frames`, `original_image_table`, `changed_return`, `signed_comparison_with_truncated_right_operand`, `stack_index_scale`, `word_sign_extension`, `nonterminating_lifted_loop` |
| Compiler/linker failure and stale reference | `native_build_failures`, `stale_reference` |
| Dedicated CMake state and generator behavior | `instrumented_harness_link` (Makefiles and Xcode), `suite_build_isolates_native_link_failures` (Makefiles shared graph) |

The complete comparison reopened all 160 positive reports, 496 positive streams and 28 negative streams. All matched byte-for-byte or, for reports, as parsed JSON. Both configurations retained 62 passed, 16 reference-only and two blocked cases. The 26 mandatory negative names passed. Two isolated processes, each owning its outputs and using one inner compiler job, completed alternating halves of the inventory in 68.98 s and 77.23 s across two trials. Serial trials took 70.93 s and 76.09 s with the same outer timing. The ranges overlap, and process isolation duplicates runtime compilation. The negative stage remains serial.


## CI.3b platform-aware quality

The [CI.3a qualification run](https://github.com/RecastIR/forge/actions/runs/47247929367)
took 19m 12s with all 14 jobs successful. The three macOS jobs used
45m 45s in total. `macos-presets` took 17m 43s and shared its runner between
formatting, 8m 12s of clang-tidy, Release CTest, and Xcode
Debug and Release verification. The new jobs have no dependency on native
behavioral verification. The aggregate gate checks both quality results
and lint inventories alongside the existing native and Windows evidence.

```mermaid
flowchart LR
  WF[windows-fixtures] --> DEV[macos-dev · Release and negatives]
  WF --> SAN[macos-sanitize · Debug]
  WF --> WINI[windows-integer-reference]
  DEV --> WINI & LEG[legacy-windows-capture] & WQ[wine-query-capture] & WINE[windows-executable-reference]
  MATH[matherr-windows] --> WINE
  TLSW[dynamic-tls-windows] --> TLSI[dynamic-tls-wine]
  CSW[critical-section-windows] --> CSI[critical-section-wine]
  WF & DEV & SAN & WINI & LEG & WQ & WINE & MATH & TLSW & TLSI & CSW & CSI --> GATE[regression-gate]
  PRE[macos-presets · Release and Xcode] --> GATE
  MQ[quality-macos · macOS analysis] --> GATE
  LQ[quality-linux · whole-tree format and Linux analysis] --> GATE
```

### Policy, source inventory, and platform evidence

The [style guide](../cpp-style.md#running-the-checks) defines blocking and
advisory checks, the whole-function and changed-line phases, and the
four exact LLVM operand-storage overlay annotations. The repository's
targeted naming suppressions remain in the public ABI headers and selected
test harnesses. The tooling verifies the pinned analyzer and configuration,
uses actual compile commands, and resolves project-owned header spellings
through the same VFS overlay on both hosts.

The baseline source tree at `0d33cdf` has 218 files in the formatter scope
(104 C++, 52 C, and 62 headers). The native database covers 101 first-party
translation units and 107 compile commands on macOS. Each of the 58 native
headers is reached by the native compiler's preprocessing inventory. Six
sources have multiple compile commands for production and test uses or
test-specific definitions. The generated CLI tool-settings unit is outside
the first-party lint inventory. [Source classification](../../cmake/analysis-owners.json)

| Component | Translation units | Native headers | Qualification |
| --- | ---: | ---: | --- |
| CLI | 10 | 7 | Linux qualifies parsing and the two report units. |
| Compiler | 28 | 30 | Linux qualifies the diagnostic catalogue and integer lifting. PE parsing, discovery, recovery, IR generation, and native publication retain macOS coverage. |
| Runtime | 30 | 19 | macOS retains Win32 compatibility, CRT services, runtime core, and the Darwin adapters. |
| Native tests and harnesses | 33 | 2 | Linux qualifies the LLVM assembly-information unit. Five Darwin harness files have no Linux compile command. |

The native Ubuntu 24.04 arm64 CMake database contained 96 first-party units
and 102 compile commands. All 96 units passed the pinned analyzer and all 58
native headers were reached. The Linux and macOS profiles use LLVM 23.1.5,
libc++, the same C++20 and C11 language requirements, and the same warning policy.
The Darwin SDK and Linux libc expose different predefined macros and types.
For example, `uint64_t` is `unsigned long long` on macOS and `unsigned long`
on Linux. The runtime service-signature header exposes that distinction to
several lifting units. The I/O adapter uses `sys/event.h` on macOS.
The CRT stream code reported a different conversion diagnostic, and the
Linux branch of the Darwin I/O adapter produced an extra signed-bitwise
warning. The Darwin runtime console, write tests, and native publication
also have relevant platform conditionals. The Linux probe did not qualify
those sources for sole ownership.

Six units matched first-party preprocessing and per-unit diagnostic messages
after checkout-path normalization. The host-specific `ZSTD_MULTITHREAD`
definition was present on macOS but did not change the preprocessed Forge
code for those units. Both platforms emitted the same 129 whole-phase
diagnostic and note records on the six units. A shared historical diff
scheduled all six changed-line checks on both hosts. A changed-header fixture
exercised the naming filter and a source fixture exercised a Darwin-only
blocking diagnostic. Keep the remaining 95 units on macOS. Portable
assignments are bound to the source contents, transitive first-party input
contents, and the shared toolchain and analysis definitions. Drift restores
macOS ownership without requiring the developer to refresh a stamp to run CI.

After adding include-path inventory and compile-variant checks, a fresh
comparison on Apple Silicon and Ubuntu ARM64 used style base `dfadbb84`.
All six portable units matched on resolved first-party files and their
preprocessed contents. Each host produced 129 whole-phase diagnostic and
note records, identical per unit, and zero changed-line diagnostics across
the six completed changed-line runs. The macOS database retained all 107
commands, including both target variants for each of the six multi-target
units. The portable assignment remains six units.

### Local timing method

The original serial `make lint` took 277.34 s on Apple Silicon with the
existing provisioned dependencies and a fixed style base at `0d33cdf`.
Whole-tree formatting took about 1 s. The existing monolithic macOS lint
emitted 359 unique primary diagnostics. The per-unit serial driver reproduced
all 359 and recorded 1,279 occurrences, including repeated header findings.
A two-worker Linux probe took 196.6 s and emitted 355 unique primary
diagnostics across its 96 units. Six qualified units produced matching
diagnostic sets in both phases. [Reproduction commands](../testing.md#qualifying-static-analysis)

| clang-tidy input | One worker | Two workers | Three workers |
| --- | ---: | ---: | ---: |
| Local Apple Silicon, 101 units | 321.7 / 326.8 s | 292.7 / 239.4 s | 113.3 / 115.3 s |
| Local Ubuntu ARM64, 96-unit probe | 452.8 / 355.1 s | 196.6 / 261.9 s | 169.4 / 170.3 s |

The trials kept the source, diagnostic policy, style base, and native database
fixed within each workload. Other qualification builds shared the local
machine. The spread in the two-worker runs limits timing comparisons across
rounds. All six macOS trials emitted the same blocking and advisory
diagnostics. One static analyzer note alternated between frame indices 7
and 8 while identifying the same call and location. The raw logs retain both
spellings. The longest units in the three-worker trials took about 18 s each,
including compiler memory and execution checks. Each evidence file records
the time and exit code of every unit.

The six Linux-owned units were also tested under a four-CPU cgroup, matching
the public Linux ARM64 runner's CPU allocation. The container used an 8 GiB
memory limit. This table measures `make lint` wall time, including configuration.

| Linux workers | Wall time | Highest sampled process-tree RSS |
| ---: | ---: | ---: |
| 1 | 25.9 / 29.1 s | 523 MiB |
| 2 | 17.4 / 19.1 s | 820 MiB |
| 3 | 14.1 / 14.1 s | 1,147 MiB |
| 4 | 11.6 / 12.3 s | 1,378 MiB |

Use three workers on macOS and four on Linux, capped by available CPU and
memory. The two trials for the 95-unit post-merge macOS assignment took
112.0 and 95.3 s at three workers. The measured peak in the second trial was
1.84 GiB. Cache-only Linux Conan provisioning took 3.94 s. Process-tree RSS
samples may count shared pages more than once. [Hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

### Provisioning and runner placement

An Ubuntu ARM64 prototype packaged LLVM, the compiler headers and tools,
and the pinned Python requirements. Two fresh copies of the prototype
at digest `sha256:49dd07b2738f11c938d4242a40602bedd38e3a8194181c41e4b7afed51e83dab` from
a local OCI registry took 25.5 and 32.0 s for 2.72 GB of compressed blobs.
Starting the loaded image and verifying the tool versions took 0.39 s.
The official LLVM archive transferred 1.10 GB in 16.6 s from GitHub and
took about 17 s to verify and unpack the supported tool subset. The
loopback test excludes remote registry latency and image unpacking on a
cold runner. The image's extra transfer and maintenance did not establish a
hosted advantage. CI uses the checksum-verified LLVM archive cache and the
existing dependency tools.

The dedicated macOS analysis job lets presets start immediately and gives
clang-tidy its own CPU and memory budget. On a shared three-CPU runner,
Release and Xcode builds already take three compiler slots. Sharing would
require either reducing both budgets during overlap or sequencing lint and
the preset builds. The independent arrangement pays a second setup and job
allocation while preserving immediate starts and independent failure evidence.

### Hosted quality stages

The [first hosted candidate](https://github.com/RecastIR/forge/actions/runs/47338380911)
ran all 101 macOS units at three workers and the six Linux-owned units at
two workers. Changes to the analysis policy intentionally kept the complete
macOS inventory enabled for this revision.

| Stage | CI.3a | CI.3b first candidate |
| --- | ---: | ---: |
| macOS clang-tidy | 492.3 s | 219.1 s |
| macOS lint database configure | about 6 s | 6.2 s |
| macOS presets job | 17m 43s | 9m 01s |
| Independent macOS quality job | — | 4m 58s |
| Independent Linux quality job | — | 1m 23s |
| Linux LLVM provisioning | — | 35 s |
| Linux dependency provisioning | — | 5 s |
| Linux formatting | — | 1.36 s |
| Linux lint database configure | — | 1.5 s |
| Linux clang-tidy, six required units | — | 26.5 s |

The macOS preset job and independent analysis job took 8 s each from job
creation to runner start. The Linux quality job took 4 s. The CI.3a
presets job started in 3 s.

| Complete hosted workflow | CI.3a | CI.3b first candidate |
| --- | ---: | ---: |
| Passing jobs | 14 | 16 |
| End-to-end elapsed | 19m 12s | 21m 53s |
| macOS runner time | 45m 45s | 47m 13s |
| Linux runner time | 8m 25s | 11m 04s |
| Windows runner time | 2m 14s | 2m 27s |

Runner time sums job execution intervals and excludes queue time. The
combined macOS time for presets and quality fell by 3m 44s. Dev and
Sanitize used 5m 12s more macOS time in this run, so overall macOS runner
time increased by 1m 28s. End-to-end elapsed increased by 2m 41s. Both
quality jobs finished before the native producers. This sample establishes
the lint-stage improvement and leaves the end-to-end objective open.

## CI.3e macOS capacity and host compatibility

CI.3b introduced a fourth macOS allocation. On its first complete run, the
preset and quality jobs occupied 541 s and 298 s. Even their sum of 839 s
was shorter than Sanitize alone at 1,067 s. This supports testing sequential
co-location before introducing overlap on a three-vCPU, 7 GiB runner. A fourth runner gives quality its own rerun
and CPU budget at the cost of another allocation and a second provisioning operation. The selected
three-runner design uses one LLVM installation, Python environment and Conan home.
Release and Xcode have their own build trees. Lint retains its own compilation
database and independently checked analysis artifact. Retrying the combined
producer reruns both workloads. A failed preset still permits lint, and a
failure in one runnable preset leaves the other preset's diagnostics available.

```mermaid
flowchart LR
  R[Linux runner selection] --> D[macos-dev] & S[macos-sanitize] & P[macos-presets]
  A[Linux formatting and portable lint] -->|analysis runner image| P
  F[Windows fixture and Wine reference production on Linux] --> D & S & I[Windows integer references]
  D --> L[Release and negatives on Dev]
  S --> B[Debug differential on Sanitize]
  P --> Q[macOS lint inventory] & X[Release and Xcode checks]
  D --> I & C[Conditional Windows and Wine captures] & E[Executable references]
  M[Windows math oracle] --> E
  W[Windows TLS and critical-section oracles] --> V[Wine TLS and critical-section observations]
  R & F & D & S & L & B & Q & X & I & C & E & M & W & V & A --> G[regression-gate]
```

The [CI.3b implementation](https://github.com/RecastIR/forge/pull/35) merged
as `956fa6d`. The following measurements use Actions job creation, runner
start and completion timestamps. Peak concurrency counts overlapping allocated
macOS job intervals. Exclude jobs without a runner or executed steps and
count identical execution intervals carried forward on a rerun only once.

| Four-allocation baseline | macOS allocation delays | Peak Macs | macOS runner time | Workflow elapsed |
|---|---|---:|---:|---:|
| [First complete CI.3b](https://github.com/RecastIR/forge/actions/runs/47338380911) | 3–8 s | 4 | 47m 13s | 21m 53s |
| [Qualification with quality retry](https://github.com/RecastIR/forge/actions/runs/47343148902) | 1–19 s originally, 303 s on retry | 3 | 49m 19s | 37m 16s |
| [Merged PR head](https://github.com/RecastIR/forge/actions/runs/47371630461) | 3 s for each allocated Mac | 3 | 54m 21s | 46m 16s |

In the second run GitHub canceled quality before assignment. In the third,
three initial jobs were canceled without a runner. The API supplies nominal
start times even for these cancellations. They contribute to elapsed time
and supply no execution interval. The records do not establish why GitHub
could not allocate the runners.

### Host inventory and production decision

GitHub lists both labels as standard Apple Silicon M1 runners. Each measured
runner exposed three vCPUs and 7 GiB of RAM. Both labels count against the
same five-job macOS ceiling on Free, Pro and Team. Neither the published
limits nor these experiments establish separate physical capacity pools.
[Runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) · [Concurrency limits](https://docs.github.com/en/actions/reference/limits)

| Installed environment | `macos-15` | `macos-26` |
|---|---|---|
| OS and build | 15.8.2 (24H232) | 26.7.2 (25G332) |
| Runner image | 20261130.0572.1 | 20261130.0538.1 and 20261123.0526.1 observed |
| Xcodes on the image | 16.0, 16.1, 16.2, 16.3, 16.4 (image default), 26.0.1, 26.1.1, 26.2, 26.3 | 26.0.1, 26.1.1, 26.2, 26.3, 26.4.1, 26.5, 26.6 (image default) |
| macOS SDKs in the published image manifest | 15.0, 15.1, 15.2, 15.4, 15.5, 26.0, 26.1, 26.2 | 26.0, 26.1, 26.2, 26.4, 26.5 |
| Matched compiler and linker | Xcode 26.3 (17C529), Apple Clang 17.0.0 (clang-1700.6.4.2), ld 1230.1 | Same |
| Matched SDK and target | SDK 26.2 (25C58), macOS 15.0 | Same |
| Production compiler and linker | Qualification only | Xcode 26.6 (17F113), Apple Clang 21.0.0 (clang-2100.1.1.101), ld 1267, SDK 26.5 (25F70) |

The version lists describe the tested image generation. CI selects the
versioned Xcode path and verifies the compiler, linker and SDK build on each
allocation. GitHub updates these images in place.
[macOS 15 image](https://github.com/actions/runner-images/blob/macos-15-arm64/20261130.0572/images/macos/macos-15-arm64-Readme.md) · [macOS 26 image](https://github.com/actions/runner-images/blob/macos-26-arm64/20261130.0538/images/macos/macos-26-arm64-Readme.md)

The common environment uses CMake 4.5.1, Unix Makefiles for native
single-configuration builds, Xcode for multi-configuration verification,
and Ninja 1.11.1.4 for Release differential and ordinary negative tests.
The combined runner and matched Dev producer used Python 3.12.10,
Conan 2.34.0 and Unicorn 2.1.4. The recipe and lockfile pin CLI11
2.7.2. The Apple profiles select the actual compiler major, ARM64,
libc++ and C++20. Static analysis uses the same pinned LLVM 23.1.5 tools
on both operating systems. The inspected LLVM tools carry a macOS 14.0
minimum and SDK 14.5. The common-toolchain sanitizer smoke executable
and all 124 matched Release differential variants on macOS 15 carry a
macOS 15.0 minimum and SDK 26.2. On the baseline host, the observed Makefile
Release executable carries minimum 26.0 and the two Xcode products carry
minimum 26.5, all with SDK 26.5.

With the common Xcode, the Sanitize link failed on both operating systems.
The linker reported undefined C++ type information for
LLVM classes including `llvm::raw_ostream` and `llvm::IRBuilderFolder`.
The verified LLVM 23.1.5 archive reports `llvm-config --has-rtti` as
`NO`, and its CMake package sets `LLVM_ENABLE_RTTI` to `OFF`. Its support
archive defines the raw stream vtable without the required type information.
The C sanitizer smoke probe exercises the Xcode runtimes independently of
Forge's C++ LLVM dependencies. Full Sanitize CTest and the associated Debug
differential require that link. [macOS 15 linker diagnostics](https://github.com/RecastIR/forge/actions/runs/47396065858/job/145263296921) · [macOS 26 linker diagnostics](https://github.com/RecastIR/forge/actions/runs/47396065858/job/145326251806)

The standalone runtime controls found a second incompatibility with the
common Xcode. On macOS 15, plain C, UBSan, ASan and ASan+UBSan all entered
`main` and exited zero with empty stderr. On macOS 26.7.2, plain C and UBSan
did the same. Both ASan variants timed out before entering `main`. Each
one-second stack sample showed the main thread re-entering ASan initialization
through the allocator while shadow-memory initialization inspected the dyld
shared cache, then spinning in `StaticSpinMutex::LockSlow`. An earlier
combined probe had remained alive for more than ten minutes. The focused
20-second controls reproduced the stall and preserved both samples. The
macOS 26 diagnostic acquired a runner on its third attempt. GitHub canceled
the first two requests before allocation. [macOS 15 controls](https://github.com/RecastIR/forge/actions/runs/47399349892/job/145273308185) · [macOS 26 controls and stack samples](https://github.com/RecastIR/forge/actions/runs/47399349892/job/145300454565)

The first matched macOS 26 Dev trial completed 43 of the 45 CTests. Its
`build_config` case builds and executes a separate sanitized runtime.
`build_provisioning` still needed two CTest slots. After 54 minutes the
trial was stopped with a nested runtime IR smoke process still present.
The Dev producer therefore could not publish fully tested tools for the
matched Release and negative stages. The ensuing individual-role retries
kept the original fixture publication. Matched-host CTest commands now
supply a 900 s default for cases without their own timeout so an incompatible
runtime can yield a failed case and diagnostics. In the bounded run,
`build_config` timed out at 900.02 s and `build_provisioning` then passed in
92.97 s. JUnit recorded all 45 outcomes, with 44 passes, one timeout and
zero skips. The build completed in 135.9 s and CTest in 1,002.6 s. The
failed configuration produced no tested Dev artifact. [Original 26 Dev log](https://github.com/RecastIR/forge/actions/runs/47396065858/job/145263296951) · [Bounded Dev diagnosis](https://github.com/RecastIR/forge/actions/runs/47413886317/job/145326882328)

| Workload | macOS 15, matched Xcode 26.3 | macOS 26, matched Xcode 26.3 | macOS 26, production Xcode 26.6 |
|---|---|---|---|
| Dev CTest | 45/45 passed | 44/45 passed in bounded diagnosis | 45/45 passed |
| Release differential and negatives | 62 enabled cases, both variants passed. 16 reference-only and two blocked. All 26 negatives passed. | Stopped at failed Dev prerequisite | All required cases passed with the same classifications |
| Sanitize CTest and Debug differential | Link failed before CTest | Link failed before CTest | 45/45 and required Debug observations passed |
| Release, Xcode Debug/Release, layout and macOS lint | Five preset/layout stages and all 101 native units passed | [Same-label preset and lint retry](https://github.com/RecastIR/forge/actions/runs/47396065858/attempts/4) | Five preset/layout stages and required native inventory passed |

The matched trial used source `cfb7ffa` and fixture/reference artifact
`15871259275`. Its Linux comparison checks each successful role even when
another role lacks tested products. GitHub canceled the first individual
macOS 26 preset request before assigning a runner. Attempt 4 requests
that role on the same label with the same fixture publication. The bounded
Dev diagnosis used its own workflow and fixtures. [Matched trial and comparison](https://github.com/RecastIR/forge/actions/runs/47396065858) · [Production gate](https://github.com/RecastIR/forge/actions/runs/47396039419/job/145292689081)

Production therefore keeps Dev, Sanitize, and combined presets/quality on
`macos-26` with Apple Clang 21. Retain the existing Linux ARM64 quality
allocation. Repeat the matched qualification when a shared Xcode, SDK,
LLVM distribution or deployment target changes. A periodic full run during
a quiet window can detect hosted-image drift. Run it manually until the
team has a capacity budget for a schedule. A separately built, RTTI-enabled LLVM package
would have a new distribution identity and require its own dependency,
behavioral and cache qualification.

A local check of the six existing Linux-owned units used native Apple
Silicon and Ubuntu ARM64, the pinned analyzer, and the CI.3b style base
`dfadbb84` for both phases. All first-party preprocessing inputs and
their contents matched. The six units produced 129 identical diagnostic
and note records in the whole phase and zero in the changed-line phase.
The source fingerprint includes the host policy and combined quality
action. An unqualified macOS analysis environment runs the complete native
inventory. [Testing and configuration](../testing.md#hosted-macos-runners)

A supplemental comparison used the macOS 15 matched Dev bundle and the
production macOS 26 Dev bundle. Their source trees were identical
(`86664830286a966a613f41c7367af7670d419b9d`), with separately published
fixture artifacts. All 80 Release PEs, 160 raw Wine reference streams,
248 saved native streams, 80 classified fixture outcomes, 26 negative
outcomes and the 45-test inventory with full oracle output matched.
The independently built Wine images had different local image IDs. The
selected compiler, SDK and deployment target also differed between the
two hosts. [macOS 15 producer](https://github.com/RecastIR/forge/actions/runs/47396065858/job/145263296935) · [Production macOS 26 producer](https://github.com/RecastIR/forge/actions/runs/47396039419/job/145263492575)

### Four allocations versus three

| Stage (seconds) | Four, first CI.3b | Three, first CI.3e | Three, corrected CI.3e |
|---|---:|---:| ---: |
| Native setup, Dev / Sanitize | 66.4 / 66.3 | 78.8 / 87.3 | 68.2 / 64.7 |
| Native setup for presets and macOS quality | 68 + 60 | 62 shared | 68 shared |
| Release and Xcode preset verification | 455 | 464 | 442 |
| macOS lint database / clang-tidy | 6.2 / 219.1 | 5.9 / 245.5 | 5.3 / 242.4 |
| Linux lint database / clang-tidy | 1.5 / 26.5 | 1.5 / 13.2 | 0.8 / 14.6 |
| Dev configure / build / CTest | 6.4 / 200.3 / 419.8 | 7.4 / 201.3 / 350.2 | 15.8 / 127.0 / 438.4 |
| Sanitize configure / build / CTest | 11.1 / 143.4 / 628.5 | 7.7 / 208.2 / 914.0 | 5.8 / 176.5 / 755.0 |
| Debug / Release / negative differential | 188 / 54 / 137 | 294 / 47 / 129 | 312 / 61 / 126 |
| Allocated macOS seconds, presets plus quality | 839 | 799 | 781 |
| Allocated macOS seconds, all roles | 2,833 | 3,206 | 3,013 |
| Peak allocated macOS jobs | 4 | 3 | 3 |
| Wall time through first gate | 21m 53s | 30m 26s | 25m 45s |
| Wall time through passing gate | 21m 53s | 35m 13s | 31m 25s |

These measurements use Actions step timestamps for provisioning and the
published timing receipts for build, test and analysis. First candidate preset
times were 175 s for Release, 181 s for Xcode Debug and 108 s for the
Xcode Release build and CTest. Independent Linux quality analyzed six units.
The combined runner used image `20261123.0526.1` with the same OS build as
`20261130.0538.1`. Its native ownership safeguard analyzed all 101 units.
The first CI.3b candidate also analyzed all 101. [Candidate jobs and receipts](https://github.com/RecastIR/forge/actions/runs/47389669430/attempts/1)

Dev, Sanitize and presets waited 303, 4 and 2 s from job creation to start.
The baseline's corresponding waits were 3, 3 and 8 s, with 8 s for the
fourth quality allocation. Sequential co-location saved an allocation,
66 s of provisioning and 40 s of allocated preset/quality time in this
pair. Longer Sanitize execution accounted for much of the overall increase.
In the baseline, Sanitize and Dev’s Wine reference consumer finished in
the same second. In the candidate, fixture production, Sanitize including
Debug differential, then the aggregate determined the first gate time.
The 799 s combined job finished before either native job. Overlapping preset
builds and three lint workers would share three vCPUs and 7 GiB without
shortening this observed path. Retain the sequential arrangement.

The first candidate gate rejected one failed Linux `crt_vfprintf` observation.
Wine reported loader startup error `0x0000054f` before the capture parent
reported the large vfprintf case. A targeted Linux rerun consumed the same
verified inputs and passed. The second gate accepted the earlier native,
preset, Linux quality and differential producer artifacts, with zero new
macOS allocations. Keep the extra elapsed time separate from the cost of
the original macOS work. [Passing partial rerun](https://github.com/RecastIR/forge/actions/runs/47389669430/attempts/2)

The [corrected candidate](https://github.com/RecastIR/forge/actions/runs/47396039419/attempts/1)
waited 4 s each for Dev and Sanitize and 303 s for presets. Fixtures,
Sanitize and the gate again determined the critical path. Its separate
Wine parent exited 1 before reporting CRT stream case 04, with empty
stderr. The same producer and gate passed on a targeted replay. Both
three-allocation samples used fewer preset/quality runner-seconds than
the four-allocation baseline and more total macOS runner-seconds than
the first CI.3b sample. The observations support the smaller capacity
budget. They establish neither an end-to-end speedup nor improved
availability from switching labels. [Corrected candidate partial rerun](https://github.com/RecastIR/forge/actions/runs/47396039419/attempts/2)

A deliberate third attempt reran only `macos-presets` and its dependent
gate. The combined runner waited 304 s, ran 764 s, and published five
successful preset/layout outcomes and a successful lint receipt in
`quality-presets-a3` (artifact `15879840942`). The gate reopened it with
the first attempt’s Dev and Sanitize receipts (`15876632310` and
`15873359218`), all three first-attempt differential suites, and the
original Windows inputs (`15871909050`). The third gate passed. The
table ends at the first passing gate and excludes this verification-only
allocation. [Mixed-attempt gate](https://github.com/RecastIR/forge/actions/runs/47396039419/job/145292689081)

### Verification and limitations

Both full native configurations passed locally under the network-denying
macOS sandbox, 45/45 each, with all three deterministic CTest streams equal.
The recovered Unicorn stream was 1,169 bytes. The original CTest default had
clipped it at 1,024 bytes. Native publication and aggregate verification now
reject a clipped oracle. An earlier three-worker local run timed out in
`guest_stack`. The same case passed in isolation and in both one-worker suites.
The hosted worker budgets remain separately exercised. The 35 coverage tests,
four worker-qualification tests, actionlint, formatting and native clang-tidy
passed. Injecting a Release or Xcode Debug failure into the preset wrapper
produced a failing exit and the remaining runnable stage outcomes. The
focused independent review also replayed the old clipped receipt
and independently inspected the 124 saved Release executables.

The Dev inventories include guest stack and image memory, checked memory,
indirect control flow, the service ABI, process and console tests, plus native
publication and the Unicorn differential oracle. The executable and process
tests exercise VirtualQuery, VirtualProtect, dynamic TLS, critical sections
and CRT stream behavior. For enabled Release functions the cross-host checker
reopens each baseline and O2 observation and compares exit status, stdout and
stderr to the same verified PE/Wine reference. It checks the ARM64 header and
`LC_BUILD_VERSION` in every published native variant. The two
known blocked exit-status cases and reference-only cases retain their existing
classifications. Producer receipts carry runtime archive and helper hashes
for provenance. The binary hashes can differ across hosts.

## CI.3c native integration and nested builds

### Starting point

The CI.3e pull request head `e742c9f` was tested at merge SHA `b5b644e`.
Both producers passed all 45 tests. The
merged baseline for controlled trials is `e9e4618`. The hosted comparison
below lists elapsed CTest suite seconds. Concurrent suite times overlap.
[Dev baseline](https://github.com/RecastIR/forge/actions/runs/47419413847/job/145345896380) · [Sanitize baseline](https://github.com/RecastIR/forge/actions/runs/47419413847/job/145345896256)

The last two Sanitize suites occupied 439.20 consecutive seconds. Dev,
Sanitize and presets occupied 953, 1,445 and 860 runner-seconds, respectively.
The three jobs consumed 3,258 allocated macOS seconds. The Windows executable reference was the last
predecessor before the first gate, which failed after the integer reference
failed. Rerunning the integer reference and gate consumed zero further Mac
allocations. First job start to first gate completion was 29m 06s, and to
passing gate completion was 30m 33s. [First attempt](https://github.com/RecastIR/forge/actions/runs/47419413847/attempts/1) · [Passing rerun](https://github.com/RecastIR/forge/actions/runs/47419413847/attempts/2)

### Nested test contracts

Each row describes the existing methods in `BuildConfig` or `Provisioning`.
Every method owns its temporary directory. A sequence in one row uses the
same directory only for the transitions the method exercises.

| Test or subtest group | Required operation and independent state |
| --- | --- |
| Native gate worker validation, nested worker environment, qualification evidence | Run every gate mode and valid/invalid worker input, direct and Make child probes, and synthetic qualification success/failure cases. Private sentinels and evidence. |
| Fixture metadata and compiler-cache controls | Change bytes at the same path, inject failure, mutate caller-owned metadata and inspect private PEs twice. With a configured ccache, compile a real object again, change its header, reject a failed compile, and check the ASan link reference after an instrumentation change. |
| Runtime unity and IPO | Fresh unmanaged Release/arm64 unity and IPO configure. Build the real benchmark and sleep adapter, run both and inspect call instructions. |
| Runtime-only without compiler packages | Fresh standalone configure with LLVM, CLI11 and Python disabled. Build default targets, run all registered tests and closed-descriptor controls. Reconfigure the same tree for partial IR tools, then ASan/UBSan. Rebuild, inspect flags and rerun. |
| In-source Make/CMake, reserved container, unprovisioned CLI, runtime-only named preset | Separate rejected directories, source copies and decoy CLI11 package. Verify diagnostics and preserved Makefile/cache. |
| LLVM selector, invalid/unsupported package, conflicting selectors, unrelated tool, missing differential tool | Real configuration and Make entry points with private package/tool aliases. The valid-to-invalid selector pair exercises the previous cache. |
| Core and harness without CLI | Fresh real core graph, target inventory, build three selected targets, run nested fixture and command/object/contract tests. Check that runtime archive and CLI-only tests are absent. |
| Managed CLI selection conflicts | Fresh directories for each forbidden CLI/runtime selection with the matching parent toolchain and generator. |
| Core optional IR tool discovery | Private wrapper package. Configure partial tools with competing PATH, add selected tools and reconfigure. Build and execute the optional target. |
| Fresh CLI, external database and four output layouts | Fresh managed default build with a decoy header and excluded test targets. Check real compiler/link flags, lint invocation, six missing database entries, Xcode layout where selected. Each layout reconfigures and links the CLI, executes a translated guest, removes each archive and proves the expected failure. |
| Cache-only missing package | Private empty Conan home, then locked recipe only. Both real installs must fail offline for the correct reason. |
| Empty cache core | Different empty home, CLI disabled. Provision and configure under a custom root, inspect targets and reject a conflicting CLI request. |
| First configure and repair | Failed Sanitize preset, unowned integration sentinel, cache-only provision, rejection of every conflicting override, bare CMake recovery, missing-toolchain repair and clean of an absent directory. |
| Cached LLVM/build type | Provision Release under an oddly named directory. Check selection, pinned tool replacement, incompatible requests and preserved poisoned cache/toolchain on every rejected action. |
| Named clean checkout | Create and stage a clean checkout. Provision and configure each of five real presets. Preserve user presets, remove one Xcode integration and verify rejection, exercise skip/missing-Conan paths and legacy root. Build both harness objects, reject copied-tree cleanup, clean Dev and retain Release. |

The complete build suite calls nested CTest eleven times on this host. The
method traces and command sites identify five executions (IPO, standalone
runtime before and after sanitizer reconfiguration, core/harness, and the
optional IR target) and six inventory queries. Provisioning makes two
inventory queries during repair and runs its nested skip and missing-Conan
controls once each. These nested executions remain serial.

### Work removed and ownership

- The native setup action previously generated all five preset integrations
  on a cold Dev or Sanitize package cache. The lock contains one CLI11
  header-only recipe with a common binary ID. The job now provisions its own
  preset. The offline clean-checkout test still performs all five provisions,
  including all four Xcode configuration installs, in its own directories.
- Selected nested CMake tests can borrow the parent's pinned ccache executable.
  Each configure still detects its own toolchain and each build performs its
  own dependency checks, archive creation and links. The fresh CLI test
  preprocesses the actual header search and fixes Clang's debug compilation
  directory to the real source root. Generated sources and changed include
  content still participate in object selection. Makefiles continue to verify
  target help and the sanitizer link command. Unmanaged runtime and optional
  IR builds can use Ninja.
- Fixture generation assembles the common console input once for 25 distinct
  entry-point links. Two header-alignment images and the preferred/fixed
  image pair also share their assembled input within the generator's private
  directory. Every PE is linked with its original options. All 257 generated
  files matched the baseline SHA-256 manifest.
- The integration drivers already received CMake-built harness objects and
  startup/runtime archives. Shared preparation now covers root PE header and
  export metadata within one suite, bound to its Forge producer and the input
  bytes. Private edited PEs are inspected on each use. Callers receive private
  decoded metadata. Each LLVM module passes the verifier before and after O2
  in one process. Both serialized variants are compiled, linked and executed.
  Determinism probes still emit twice. Published executables and guest results
  have no cross-case cache.
- Provisioning's only explicit native builds compile one harness object in
  each of two trees. Its one-slot reservation also caps child builds at one.
  The two-slot reservation for `build_config`, serial child CTest, and ordinary
  three-worker Dev/two-worker Sanitize settings continue to bound concurrency.

A disposable LLVM 23.1.5 probe ran eight equivalent verification/optimization
pipelines per sample, alternating their order for three rounds. Three-process
batches took 0.228–0.240 s and fused batches took 0.076–0.082 s. The emitted
IR matched byte for byte. A separate same-object linker experiment compared
the existing SDK-selecting xcrun command with an explicit sysroot. Median
Dev link times were 39.5–40.8 ms and Sanitize medians were 38.0–41.6 ms.
The executable digests matched and the timings overlapped. The integration
drivers retain their existing linker invocation. Sharing mutable CMake trees
across methods would invalidate the cache-poisoning and recovery controls.
Reusing final executables would bypass publication and sanitizer execution.

A matched offline provisioning trial started each policy in a separate Conan
home restored from the same locked package archive. In two opposite-order
passes, generating all five integrations took 8.21 and 14.12 s. Dev alone
took 1.32 and 1.15 s, and Sanitize alone took 2.14 and 3.16 s. Each producer
went from five version/profile queries and eight installs to one query of
each kind and one install. These measurements cover preset generation with
the package present. Hosted package download and archive transfer vary
independently.

### Cold hosted trial and scheduling correction

The first implementation (`905b7b4`) ran with cold Conan and object caches.
Dev passed 45/45 in 656.88 s. Provisioning started at +9 s and occupied one
slot for 184.07 s. Two slots became available for `build_config` at +253 s.
It ran for 404.27 s and finished last. The Dev compiler launcher recorded
2 hits in 315 requests across the producer and its eligible children. CI.3e
had restored its object cache and recorded 100 hits in 100 producer requests.
The initial candidate and CI.3e had different nested cache participation.
[Trial Dev](https://github.com/RecastIR/forge/actions/runs/47441986825/job/145423058435)

In Sanitize, `guest_image` overlapped the end of `native_console` and later
behavioral suites. It exceeded its 180-second timeout at 180.07 s. CTest
finished with 44 passes in 1,117.06 s. The aggregate rejected the missing
Debug differential stage. This failed trial occupied 3,330 macOS seconds
and reached the failing gate 1,636 s after workflow creation.
[Trial Sanitize](https://github.com/RecastIR/forge/actions/runs/47441986825/job/145423058449) · [Rejecting gate](https://github.com/RecastIR/forge/actions/runs/47441986825/job/145434803245)

A cold CTest scheduling probe used the 45 registrations and replaced the
commands with short sleeps proportional to the CI.3e suite times. In two
Dev repetitions the one-slot provisioning policy admitted `build_config`
last. Reserving two slots for its fixture and prioritizing the pair admitted
it tenth or eleventh. This probe measures admission order. The corrected
Dev registration reserves two slots for PE generation and gives
`build_config` a cost of 350. Each PE link continues to use one thread.
Sanitize reserves two slots for `guest_image`. Its first local baseline took
77.78 s serially and 161.23 s with two CTest workers. The reservation
prevents that overlap at the hosted two-worker default. All image checks and
the 180-second timeout remain active.

### Hosted results with both scheduling corrections

| CTest (s) | CI.3e Dev | CI.3c Dev | CI.3e Sanitize | CI.3c Sanitize |
| --- | ---: | ---: | ---: | ---: |
| build_config | 350.56 | 230.62 | 334.76 | 355.71 |
| build_provisioning | 109.55 | 108.62 | 104.44 | 92.00 |
| native_console | 84.78 | 99.81 | 197.22 | 147.17 |
| guest_image | 54.24 | 56.00 | 150.98 | 86.54 |
| guest_stack | 40.47 | 45.28 | 122.70 | 86.63 |
| native_executable | 33.73 | 34.24 | 72.93 | 60.88 |
| guest_process | 20.78 | 20.27 | 56.85 | 50.84 |
| cpp_style | 57.19 | 45.10 | 44.93 | 44.61 |
| Complete CTest | 472.95 | 339.05 | 914.90 | 836.33 |

Both producers passed 45/45 for PR head `dd8af67` (tested merge SHA
`6b561f6`). Dev started `build_config`
9 s after fixture setup began. The suite fell 34.2% and complete Dev CTest
fell 28.3%. Sanitize ran the image suite alone in 86.54 s and complete CTest
fell 8.6%. Dev restored the previous trial's bounded object cache and
recorded 214 hits in 315 requests. Sanitize had a cold object cache and
recorded 3 hits in 321 requests. Both restored the locked Conan package.
CI.3e restored its producer object caches on both hosts. Timings include
cache state, host variation and scheduling. [Dev job](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145437530379) · [Sanitize job](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145437530392)

Dev, Sanitize and presets occupied 790, 1,421 and 799 seconds on the three
macOS runners. The total fell from 3,258 s to 3,010 s (7.6%). Sanitize was
the last predecessor on the first attempt. The gate finished 1,664 s after
workflow creation and correctly rejected a missing Wine CRT stream
observation. The capture parent exited 1 without reporting case 19 or
writing stderr. [Wine log](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145443511437) · [First-attempt gate](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145448381711)

A targeted retry of `windows-executable-reference` passed on the same SHA. Only it
and the gate ran again. The successful gate finished 1,901 s after workflow
creation, compared with 1,835 s including the CI.3e retry. It reopened
first-attempt Debug, Release and negative differential receipts
(`15900968242`, `15900193952`, `15900372423`).
[Wine retry](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145449107440) · [Passing gate](https://github.com/RecastIR/forge/actions/runs/47446212580/job/145450059426)

The quality gate reopened `quality-presets-a1` (artifact `15901453403`).
The combined macOS job completed native clang-tidy, Release, Xcode and
output-layout checks. Linux completed formatting. The ownership check selected zero Linux translation units, so the Linux
clang-tidy step was skipped. The separate
`wine-query-capture` result came from the first attempt.

Across these two workflows, all 160 PE hashes, captured reference exit
statuses and 320 reference streams matched. Each configuration validated 80
references, ran 62 enabled cases at baseline and O2, and retained 16
reference-only and two blocked cases. All 248 native variant outcomes,
canonical/compiler IR digests and 496 native stdout/stderr streams matched.
All 26 negative tests passed and their 28 saved streams matched. Both
45-test native inventories produced the same codegen, native and Unicorn
oracle output. The rebuilt container images have different local image
IDs. Each gate checked its own reference receipt hashes. Comparing the
published PEs, exit statuses and stream bytes across runs accounts for the
changed image provenance.

### Matched local qualification

The alternating comparison used one Apple Silicon machine (Mac14,6, 12
cores, 96 GiB), one checkout path, macOS 26.7.3, Xcode 27.2, Apple Clang
21.0.0, LLVM 23.1.5, CMake 4.5.1, Conan 2.34.0 and Python 3.12.16.
Both presets used the same pinned LLVM distribution and locked CLI11
package. The baseline and candidate had separate object caches, initially
cloned from the same producer build per preset. The parent Forge binary,
three archives and native test binaries had identical hashes in each
baseline/candidate pair. CTest regenerated the fixtures on every run.

The order was baseline R1, candidate R1 and R2, baseline R2. Each first round
ran serially then with the production count. Each second round reversed
that order. The second rounds used the same Python observer on both revisions
and restored each revision's own earlier CTest cost history. All trials used
the qualification tool's network-denying sandbox and process sampler. The
local machine differs from the three-core, 7 GiB hosted runners. Wall time
includes waiting for children. Sampled RSS is the sum of resident process
sizes and can count shared pages more than once.

All 16 trials passed 45/45. The 257 fixture hashes, 17 native product
hashes per preset, metadata and three deterministic oracle streams matched
across revisions. Every process sampler completed, sanitizer logs were clean
and no trial left child processes. [Round measurements and method profiles](ci3c-native-integration.json)

| Preset | Workers | Baseline R1 / R2 (s) | Candidate R1 / R2 (s) | Median change | Peak MiB, baseline / candidate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 1 | 586.5 / 587.8 | 598.5 / 610.3 | +2.9% | 779.8 / 758.4 |
| Dev | 3 | 310.1 / 277.0 | 267.8 / 283.4 | -6.1% | 851.4 / 856.4 |
| Sanitize | 1 | 710.1 / 648.7 | 700.3 / 629.2 | -2.2% | 1030.1 / 1068.1 |
| Sanitize | 2 | 622.0 / 440.4 | 468.2 / 425.3 | -15.9% | 1042.3 / 859.2 |

| CTest | Dev median, baseline → candidate (s) | Change | Sanitize median, baseline → candidate (s) | Change |
| --- | ---: | ---: | ---: | ---: |
| build_config | 172.7 → 138.2 | -20.0% | 177.7 → 135.4 | -23.8% |
| build_provisioning | 38.2 → 48.3 | +26.2% | 36.2 → 44.3 | +22.3% |
| native_console | 94.9 → 97.6 | +2.9% | 166.6 → 130.0 | -22.0% |
| guest_image | 74.5 → 99.8 | +34.0% | 122.6 → 75.2 | -38.7% |
| guest_stack | 65.3 → 86.5 | +32.6% | 97.2 → 76.1 | -21.7% |
| native_executable | 48.9 → 55.7 | +13.9% | 63.4 → 46.4 | -26.7% |
| guest_process | 40.5 → 36.9 | -8.9% | 38.3 → 35.4 | -7.6% |
| cpp_style | 23.4 → 23.4 | -0.1% | 23.4 → 22.6 | -3.5% |
| fixtures | 4.6 → 5.2 | +12.0% | 4.9 → 4.7 | -4.9% |

Median production-worker CTest time fell 6.1% in Dev and 15.9% in Sanitize.
Dev's profiled candidate round was 6.4 s slower than its matching baseline.
Sanitize improved in both rounds, with a substantially smaller gain in the
second. The build-config median fell 20.0% in Dev and 23.8% in Sanitize.
The 30% nested-suite target was reached in the warm hosted Dev build-config
sample. Controlled build-config medians fell short and local provisioning
rose 26.2% and 22.3%. Its held-independent clean checkout and package
recovery dominate this suite. Overlap changes its elapsed time.

With the combined changes, the Sanitize image production-worker median
fell 38.7%. Sanitized console, stack and native executable medians fell
22.0%, 21.7% and 26.7%. Dev image and stack took longer under their new
overlap schedule. The production defaults remain three Dev and two Sanitize workers.

#### What the Dev production-worker trace measured

| Operation or contract | Baseline | Candidate |
| --- | ---: | ---: |
| Build-config direct configure attempts / build invocations | 24 / 11 | 24 / 11 |
| Build-config captured completed configurations / generations | 13 / 13 | 13 / 13 |
| Build-config scheduled object / executable-link / archive edges | 244 / 20 / 22 | 244 / 20 / 22 |
| Provisioning Make provision / configure calls | 14 / 25 | 14 / 25 |
| Provisioning completed configurations / native object edges | 13 / 2 | 13 / 2 |
| Top-level fixture assembly / PE links | 248 / 257 | 222 / 257 |
| Stack optimizer / object-emitter calls | 306 / 204 | 102 / 204 |
| Image optimizer / object-emitter calls | 381 / 254 | 127 / 254 |
| Process optimizer / object-emitter calls | 150 / 100 | 50 / 100 |
| Process / console fixture inspections | 56 / 22 | 27 / 13 |
| Console / native-executable Forge lifts | 225 / 104 | 225 / 104 |

The direct counts describe synchronous commands launched by the suite
driver. Make/Ninja edges come from captured build output and include object
requests served by ccache. Outer Make commands also capture work performed
by their wrappers. The compiler/linker children launched internally by a
Forge executable publication are outside these Python counts. Both
revisions ran the fixture generator twice, once for CTest and once inside
the independent CLI-disabled core build.

The fresh CLI/database method fell from 70.43 to 54.87 s and the core/harness
method from 36.85 to 26.61 s. The standalone runtime method rose from 30.25
to 36.95 s in this pair. The candidate spent 7.91 s on one custom output
layout and 12.17 s on the Xcode subtest of the clean checkout. The clean
checkout as a whole took 22.83 s before and 33.20 s after. The provisioning
contract still performed 14 Conan install attempts, 11 profile queries and
11 version queries per full driver set.

The Dev build-config driver used 0.45/0.55 s of Python CPU and
159.80/143.12 s in synchronous children (baseline/candidate). For
provisioning those pairs were 0.70/0.79 s and 36.10/51.30 s. Its tracked
file copies took 0.15/0.20 s and per-method setup and cleanup took 0.35/0.38 s.
The console driver's 1.88/2.05 s of Python CPU and 89.05/99.19 s of child
wall time place the cost in actual translation, publication and execution.
Selected candidate methods took 15.29 s for stack register state, 14.26 s
for console vfprintf and 7.80 s for native initializer outcomes. Further
per-method and subtest timings are recorded in the qualification data.

In the instrumented production-worker local trials, ccache recorded
41 direct and 73 preprocessed hits from 215 eligible child requests in Dev.
Sanitize recorded 41 direct and 74 preprocessed hits from 221 requests.
All 56 eligible compiler-source requests and all 13 CLI-source requests
hit in each preset. Runtime-source requests had 32 hits and 64 misses in
each. Further runtime reuse would require proving compatibility across the
standalone, unity/IPO, normal and instrumented builds.

### Sanitizer cost controls

On the local Apple Silicon host (macOS 26.7.3, Xcode 27.2), the minimal
write-and-return control used the native producer's deployment target. Each
mode had three compiles and links and 30 successful executions. Median
process wall time was 2.74 ms plain, 6.75 ms with UBSan, 14.87 ms with ASan,
and 15.04 ms with both. Compile medians were 31.2–32.0 ms and link medians
were 40.2–43.5 ms for this single source.

Using the same PE fixture, median Dev/Sanitize wall time was 18.3/35.1 ms
for Forge help, 18.5/35.6 ms for inspection, 88.6/122.8 ms for native
translation and linking, and 4.5/16.7 ms to run the translated guest. These
short controls include process launch and exit and do not estimate the cost
of a complex guest. The CTest suite still exercises the instrumented Forge,
contract helpers, native harnesses and runtime under the original flags.
Whole-executable tests exercise their own production link/publication path.

Local verification also passed whole-tree `make format-check`, `make lint`
(Darwin full mode, 101 translation units), actionlint, all 37 coverage
verifier tests, all 51 differential runner tests and all four native
qualification tests. An independent reviewer checked the diff, cache and
metadata isolation, generated fixture digests, scheduling and evidence
attribution. The review led to an explicit empty launcher for unsupported
launcher chains and tighter attribution of nested profile records.

### Remaining work

Profile the remaining runtime object misses by compiler flags and generated
sources before broadening cache eligibility. Investigate Xcode configure
startup inside the independent clean checkout. Preserve its first-use and
repair assertions. For console and image tests, the remaining costs include
real links, sanitizer startup, process termination and guest execution.
Additional process reuse would need evidence that each case retains its
required fresh process state. Track the Wine capture parent separately using
its published diagnostics and the failed case number.

## CI.3d Debug generator and preset build costs

The [CI.3c baseline](https://github.com/RecastIR/forge/actions/runs/47459200577/attempts/1)
passed all 16 jobs in 19m 04s. Dev, Sanitize, and presets occupied 605,
961, and 733 runner-seconds, respectively. Debug differential took 199.08s
wall time. Its four fresh projects accounted for 101.43 worker-seconds of
configuration and generation, and 124 native builds accounted for another
547.26 worker-seconds. Worker times overlap. The archived Xcode logs list
189 compile tasks, including 124 compilations of the generated Xcode link
source, and 124 executable link tasks. All 124 published binaries were
ARM64 with Mach-O minimum macOS 26.5 and SDK 26.5.

### Controlled Debug comparison

The [matched macOS trial](https://github.com/RecastIR/forge/actions/runs/47464003676)
ran Xcode and Ninja in both orders on one admitted `macos-26` host. Both
used four workers with one build slot each and fresh CMake trees. The
trial verified the published PE and Wine inputs, native CTest receipt,
and the digests of the original Sanitize Forge and both helpers.
It explicitly selected the same SDK, 26.5 deployment target, Apple
Clang executables, and `-O0 -g -DDEBUG=1` flags. The existing sanitizer
boundary instruments Forge and its helpers and leaves these harnesses
plain. Both variants execute in every enabled case.

| Generator and run order | Debug wall (s) | Configure and generate (worker-s) | Build (worker-s) | Peak process-tree RSS (GiB) |
| --- | ---: | ---: | ---: | ---: |
| Xcode, first | 340.74 | 336.34 | 795.67 | 2.05 |
| Ninja, second | 55.91 | 16.03 | 91.36 | 0.40 |
| Ninja, third | 52.34 | 18.56 | 84.77 | 0.36 |
| Xcode, fourth | 320.32 | 187.70 | 858.72 | 1.15 |

Each run configured four fresh projects and linked all 124 executables.
Ninja ran 65 C++ compile commands versus 189 Xcode compile tasks. Xcode
also logged 620 build-system tool probes per run. The complete Debug
output tree occupied 83.35 MB under Ninja and 137.25–138.34 MB under
Xcode. The executable payloads occupied 6.56 and 8.93 MB, respectively.
Sampled RSS excludes detached build services. These Xcode samples were
slower than the separate CI.3c workflow baseline. The order reversal
still gave a large and consistent wall-time reduction on one host.

Every trial matched the archived Xcode case classifications, canonical and
compiler IR digests, guest streams and exits, ARM64 Mach-O versions,
dynamic dependencies and Forge symbol sets. The runtime harness also
exported its distinct `forge_lifted_with_runtime` entry. Ordinary hosted
Debug therefore uses Ninja with the measured 26.5 minimum. The SDK and
deployment setting are scoped to the admitted Sanitize differential
workload. The focused
negative suite retained Makefiles Release and added the equivalent
Xcode Debug two-case shared worker project. It exercises the generated link
source and verifies that a failed link leaves no executable while its
neighbor runs successfully in both variants. Independent instrumented
Makefiles and Xcode probes remain part of the negative suite.

### Preset build scope

The combined job already restored one locked Conan package archive, installed
tools once, and reused its Xcode project for Debug and Release. The baseline
spent 6.2s configuring Release and 46.3s configuring Xcode. Their build
times were about 161s for Release, 101s for Xcode Debug, and 82s for Xcode
Release. Each preset still configures its default target graph, links real
outputs in its own layout, and runs the CLI test and fixture setup. The three
fixture setup runs took 9.81s, 8.88s, and 8.71s. Sharing the fixture corpus
would save under 19s even before staging and validation. Separate fixture
generation avoids coupling each preset's CLI test to a sibling's result.
Xcode configuration continues to validate the locked integrations for all
four generated configurations. Building only the CLI would omit the
current default-target build contract, so the checks retain the full graph.
[Baseline preset log](https://github.com/RecastIR/forge/actions/runs/47459200577/job/145480576990)

The same hosted trial ran all three preset checks with ccache disabled,
with an empty object cache, and with the resulting warm cache. Each sample
used a fresh build tree at the same path and a fresh ThinLTO directory.
Preset configuration, archives, links, fixture generation, and CLI tests
executed in all three samples.

| Hosted preset stage (s) | Uncached | Cold ccache | Warm ccache |
| --- | ---: | ---: | ---: |
| Release | 207 | 225 | 106 |
| Xcode Debug | 154 | 140 | 73 |
| Xcode Release build and CTest | 111 | 98 | 28 |
| Complete preset verification | 472.35 | 463.24 | 207.62 |

The cold sample recorded 8/312 hits and the warm sample recorded 312/312.
The cache occupied 18.48% of its cap. Peak sampled process-tree RSS ranged
from 1.47 to 1.50 GiB. The savings justify the optional preset cache on
the admitted production host. The first full workflow after changing
the setup definitions repopulates the cache keys, so hosted cold and
warm qualification times should be reported separately from workflow totals.

Local Apple Silicon trials used macOS 26.7.3, Xcode and SDK 27.2, LLVM
23.1.5, and ccache 4.14.2. Each sample started from a clean build tree at
the same path. The warm sample reused only the cold sample's object cache.
Times include fresh fixture generation and CLI execution. Peak sampled
process-tree RSS remained between 2.37 and 2.49 GiB. This estimate excludes
detached Xcode services.

| Preset stage (s) | Uncached | Cold ccache | Warm ccache |
| --- | ---: | ---: | ---: |
| Release | 65 | 68 | 36 |
| Xcode Debug | 74 | 75 | 46 |
| Xcode Release build and CTest | 67 | 73 | 36 |
| Complete preset verification | 206.33 | 215.97 | 118.57 |

The local cold sample recorded eight hits and 304 misses, and the warm
sample hit all 312 eligible requests. The cache occupied 18.7% of its
256 MB limit and reported zero cleanups. The local compressed archive was
46.7 MB. Compression and extraction took 1.47s and 0.56s respectively,
excluding network transfer. Explicit Xcode launcher configuration exercised Apple's
build setting with the actual Apple Clang commands. The Release Makefiles
build used the ordinary CMake C++ launcher.

### Compiler-cache misses and ownership

CI.3c restored exact Dev and Sanitize cache keys in ~2.4s apiece and skipped
the save. Dev hit 214 of 315 eligible requests and used 44.9% of the cap.
Sanitize hit 215 of 321 and used 48.5%. The existing CI.3c child trace
attributed 64 misses in each preset to runtime sources. Different sanitizer
flags, unity sources, IPO flags, SDK and deployment inputs are valid reasons
for misses. The recorded hosted totals provide no evidence that capacity was
limiting those samples.

An isolated ccache control compiled the same runtime source in two working
directories. With ordinary debug flags both were misses. Setting Clang's
debug compilation directory to the real checkout converted the second
request into a direct hit and preserved the recorded source location.
Switching instrumentation or deployment target still caused misses.
Independent sysroot headers and an edited generated source also missed.
The regression checks cross-directory reuse, DWARF compilation directory,
failed compilation, changed headers and generated source, distinct SDK
inputs and Mach-O minimums, and the ASan symbol boundary.

The standalone runtime contract used a fresh Ninja tree for each invocation,
built and executed the plain and instrumented targets, and verified the same
CTest inventories. Normalizing its debug directory improved the local warm
run from 32.99s with 1/92 hits to 10.82s with 89/92 hits. Cold times were
34.04s and 32.52s, with 0/92 hits in both. The three remaining normalized
misses came from a generated CMake sanitizer probe and two builds of a
source that includes the tree-local generated `fatal_messages.h`. The
sample recorded zero cleanups and zero unsupported compiler invocations.
The change applies to the existing ccache-enabled standalone test. It
preserves its isolated CMake trees, plain and sanitized flags, test execution,
and independent configuration probes.

A separate local Ninja Debug probe used the published Dev tools and all
62 enabled cases to isolate the harness build cost. The uncached, cold,
and warm runs took 32.47s, 34.69s, and 20.41s. The cold run hit seven of
69 eligible requests and the warm run hit all 69. The published Sanitize
tools require the admitted Xcode 26.6 ASan runtime. This local probe used
a different toolchain and is supplementary. Retain runner-local CMake
reuse for these harnesses. A roughly 12s warm saving placed persistent
harness caching below the priority of the other measured changes.

Cache lookup still checks compiler contents and actual compilation inputs.
Hosted storage remains bounded at 256 MB per job. A preset archive is scoped
to its own producer, admitted toolchain, provisioning definitions and
dependency locks. A change to launcher policy or generated inputs can
publish a fresh archive. The optional preset accelerator falls back to
normal compilation if setup fails. Clang-tidy and the manual matched-host
qualification use their existing build settings. CMake projects, archives,
generated IR, linked executables, and all diagnostic and correctness
results belong to their producing invocation.

### Stopping point

| Remaining cost | Classification and disposition |
| --- | --- |
| Sanitize CTest and native guest publication, linking, and process startup | Essential verification. The Sanitize CTest baseline was 597.97s, making it the main remaining critical-path cost. Keep both complete native inventories and their independent oracles. |
| Xcode configuration and per-preset links, fixtures, and lint | Essential verification. Keep the multi-configuration project and stage receipts. |
| Runner placement, cache transfer variability, Wine capture timing | Infrastructure variability. Track queue delay separately from job time and retry failed reference jobs through the existing attempt-aware gate. |
| Shared fixture publication and persistent Ninja harness caching | Low-value optimization at current timings. Review again if the corpus or compile graph grows substantially. |
| Cache occupancy and growth in the number of fixture workers | Future scalability. Review live occupancy, evictions, and memory before increasing a cap or worker count. |

Current measurements leave no separate material inefficiency that warrants
extending this CI optimization series. Requalify the generator settings
on an admitted toolchain or SDK change and monitor total macOS usage, queue
delay, and Sanitize time as coverage grows.

## Earlier optimization projections

| Priority | Opportunity | Possible wall saving | Extra runner use | Isolation, evidence, complexity, risk |
| --- | --- | --- | --- | --- |
| 1 | Track differential costs after CI.3a | Compare matched runs against the measurements above | Track observed macOS minutes | Preserve the generator and negative evidence contracts. |
| 2 | Reuse immutable validated build artifacts for preset checks | Up to several minutes of repeated compilation | Potentially less total runner time | Bind toolchain and source hashes to artifacts; never skip preset-specific configure or required CTests. Medium/high complexity; stale provenance is the key risk. |
| 3 | Remove unnecessary dependencies after gate provenance review | Up to wait on a redundant predecessor | No added runner time | Audit each `needs` output and coverage gate input first. Low/medium complexity; missing evidence could false-pass. |
| 4 | Parallelize independent preset validation | Part of the 16–20 min presets job | Additional macOS jobs, likely higher total runner minutes | Independent build directories, bounded compiler concurrency, separate tested configurations. Medium complexity; macOS queue and memory dominate. |
| 5 | Deterministic fixture sharding | Portion of 2.5 min fixture job and later capture steps | Extra Linux jobs | Stable partition manifest, content hashes, complete coverage merge. High complexity; modest current payoff. |
| 6 | Windows and Wine reference capture parallelization | At most a few minutes outside the present critical path | Extra Windows/Linux jobs | Independent capture directories and per-shard raw observations, versioned environment identity and manifest. Medium/high complexity; reference drift risk. |
| 7 | Reduce repeated provisioning | Potentially several minutes per macOS job | Usually lower runner use | Measure cache hits first; retain locked Conan and LLVM identities. Medium complexity; cache provenance and misses matter. |

These are upper bounds from observed job durations, not promises. Re-rank
after a candidate run yields per-stage timings and cache hit data.
