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

## Dependency graph and critical path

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
[serial workflow](https://github.com/RecastIR/forge/actions/runs/47099852688)
failed before either native suite started. The GitHub runner rejected the
`vars` context in the composite action manifest. Forge CI now reads the
repository variable in the workflow and supplies it to the action through
the environment. The correction preserved the serial fallback and the
mandatory test and oracle checks.

### Controlled CTest measurements

[Qualification run 47100336434](https://github.com/RecastIR/forge/actions/runs/47100336434)
uses two GitHub-hosted `macos-26` ARM64 runners with the same image revision
`20261130.0538.1`, each with three vCPUs and 7 GiB of memory. Each runner
provisioned its preset with the pinned LLVM 23.1.5, Conan lock, and Unicorn
2.1.4, then configured and built with CMake 4.5.1, Xcode 26.6, and build
parallelism set to three. Dev configure and build took 4.2 s and 56.4 s.
Sanitize took 6.0 s and 75.1 s. The checked-out qualification commit was
`4b0658ca20e12774665a96f63397b774a5b49e3d`.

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
test passed. No additional serial-only test was identified.

### Complete hosted workflow

The corrected [serial baseline](https://github.com/RecastIR/forge/actions/runs/47100536445)
passed all 15 jobs at `883a8a4bf8351bab1505a81b8379de810dd86677`. Workflow wall
time was 62.0 min and the sum of job execution times was 88.7 runner-min
(75.1 macOS, 10.9 Ubuntu, and 2.6 Windows, before rounding). Dev and Sanitize
CTest took 678.1 s and 991.8 s, respectively. Sanitize spent 20.2 min waiting
for a runner, ran for 18.9 min, and then unblocked the 22.1 min differential
job. The gate recorded 62 passing functions in each PE configuration, in
both baseline and O2 native IR, with 16 reference-only and two blocked
entries per configuration. All mandatory Windows and Wine captures passed.

## Next stages (projections, not measured gains)

| Priority | Opportunity | Possible wall saving | Extra runner use | Isolation, evidence, complexity, risk |
| --- | --- | --- | --- | --- |
| 1 | Split Debug and Release differential jobs | Up to about half the 19–24 min comparison step if balanced | One extra macOS job, with similar total runner minutes plus setup | Separate output roots and per-config artifacts; gate must verify both run IDs, binary hashes, case inventories. Medium complexity; macOS capacity can erase gain. |
| 2 | Reuse immutable validated build artifacts for preset checks | Up to several minutes of repeated compilation | Potentially less total runner time | Bind toolchain and source hashes to artifacts; never skip preset-specific configure or required CTests. Medium/high complexity; stale provenance is the key risk. |
| 3 | Remove unnecessary dependencies after gate provenance review | Up to wait on a redundant predecessor | No added runner time | Audit each `needs` output and coverage gate input first. Low/medium complexity; missing evidence could false-pass. |
| 4 | Parallelize independent preset validation | Part of the 16–20 min presets job | Additional macOS jobs, likely higher total runner minutes | Independent build directories, bounded compiler concurrency, separate tested configurations. Medium complexity; macOS queue and memory dominate. |
| 5 | Deterministic fixture sharding | Portion of 2.5 min fixture job and later capture steps | Extra Linux jobs | Stable partition manifest, content hashes, complete coverage merge. High complexity; modest current payoff. |
| 6 | Windows and Wine reference capture parallelization | At most a few minutes outside the present critical path | Extra Windows/Linux jobs | Independent capture directories and per-shard raw observations, versioned environment identity and manifest. Medium/high complexity; reference drift risk. |
| 7 | Reduce repeated provisioning | Potentially several minutes per macOS job | Usually lower runner use | Measure cache hits first; retain locked Conan and LLVM identities. Medium complexity; cache provenance and misses matter. |

These are upper bounds from observed job durations, not promises. Re-rank
after a candidate run yields per-stage timings and cache hit data.
