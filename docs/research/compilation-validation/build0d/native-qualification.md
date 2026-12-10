# BUILD.0d ordinary native qualification — blocked

The single ordinary [PR #98](https://github.com/RecastIR/forge/pull/98) [CI run](https://github.com/RecastIR/forge/actions/runs/48457315159), attempt 1, completed **failure**. Both compilation summaries passed the complete 257-case inventory, but **Dev took 26.7358 seconds**, leaving only **3.2642 seconds** beneath the unchanged 30-second watchdog. Sanitize took **13.8613 seconds**. Dev also failed an independent standalone runtime test, preventing required producer publication and downstream acceptance. BUILD.0d remains blocked.

The run occurred December 9, 2026, **9:32:37–10:03:30 p.m. America/New_York (EST)**. Raw GitHub timestamps are retained in UTC. No retry, dedicated experiment, timeout change or runner-allocation increase was performed.

## Exact source and observation identity

| Identity | Value |
| --- | --- |
| Baseline main | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` |
| Published implementation head | `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` |
| Actual tested merge producer | `8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67` |
| Reviewed/head/producer tree | `ba7842a345c5ddaa433f72aac93ca5a3b4954aef` |
| Workflow / run / attempt | `ci.yml` / `48457315159` / `1` |
| Event | `pull_request` |
| Producer run identity | `48457315159-1-8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67` |

`source-tree-verification.json` records read-only Git-object checks: the tested producer has main and the implementation head as its parents, and the reviewed, implementation and producer trees are identical. The Sanitize and presets producers name this exact merge. Dev's top-level `producer.json` is absent because publication was skipped after its failed CTest stage. The unrelated execution-retirement fixture's nested producer is retained separately and does not substitute for that missing Dev producer.

## Native summary and required CTest results

| Configuration | Outer CTests | Summary CTest wall seconds | Python suite seconds | Required tests / skips | Headroom below 30 seconds |
| --- | --- | ---: | ---: | --- | ---: |
| [Dev](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135759) | 78 passed, 1 failed; 641.24 seconds total | 26.7358 | 26.105 | 257 / 0 | 3.2642 |
| [Sanitize](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135755) | 79 passed, 0 failed; 1005.50 seconds total | 13.8613 | 13.537 | 257 / 0 | 16.1387 |

Both outer inventories contain the same 79 named CTests, with zero disabled or skipped tests. Exact inventory, test results, complete summary output and failure tracebacks are in the retained `required-tests.xml` members. The native XML rounds aggregate CTest duration to whole seconds; the table uses each job log's more precise total. There is **one sample per configuration**: each configuration's observed median and maximum equal its one reported sample. Pooling these different configurations gives a descriptive median of 20.29855 seconds and maximum 26.7358 seconds, but is not an equivalent-configuration repeat estimate. The requested median-at-most-15 and native-samples-below-20 targets are not established.

All 250 original required unittest IDs remain present in their original relative order. Seven focused regression controls bring the expected inventory to 257. Both native outputs match that exact ordered list, SHA-256 `a00eb4c5a2bb037e60bdb7d7e8a615b5d4afa92222b38ae5f386e0c314874cc3`. The original list hash is `fce764b258c18a11b7093efd1538a05b744c099a712f032c909ad1dcc7a4c001`. Full lists are `expected-suite-inventory.txt` and `baseline-suite-inventory.txt`; `native-summary.json` identifies every addition.

| Summary module | Executed tests per configuration |
| --- | ---: |
| `test_summary` | 34 |
| `test_inventory` | 31 |
| `test_observations` | 40 |
| `test_verification` | 16 |
| `test_ledger_evidence` | 18 |
| `test_calibration_evidence` | 21 |
| `test_profile_compatibility` | 32 |
| `test_validation_budget` | 19 |
| `test_profile_validation` | 46 |

This includes all 46 profiler/ownership controls, historical missing-object-after-success rejection, evidence mutation controls, observer and partial-construction failure cleanup, identity-release and FIFO EOF-retention controls. Their observed native success remains specific to these samples; it does not repair unrelated failed mandatory tests or prove that incomplete cleanup cannot ever occur.

## Same recorded host comparison and its limits

| Configuration | Successful exact-main run 48426558754 | Candidate ordinary run | Difference |
| --- | ---: | ---: | ---: |
| Dev summary CTest seconds | 18.0949 | 26.7358 | +8.6409 |
| Sanitize summary CTest seconds | 19.1603 | 13.8613 | -5.2990 |

Both runs record macOS 26.7.2 build 25G332, arm64, image 20261130.0538.1, three CPUs, 7 GiB host memory, Python 3.12.10, Apple Clang 21.0.0, Xcode 26.6 build 17F113, SDK 26.5 build 25F70, CMake 4.5.1 and LLVM 23.1.5. The baseline and candidate Sanitize producer fields `host`, `llvm`, `llvm_version` and `build_tools` compare exactly equal; Dev's captured host JSON matches. The LLVM archive SHA-256 is `503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b`.

These are **unpaired historical observations on separate allocations**, with 250 tests before and 257 after. They establish neither a native performance regression nor a native improvement caused by the patch. Earlier retained failures reached 30.0507s (INT.1b Sanitize) and 30.0227s (INT.2a Dev); historical successful samples include 25.3320s and 23.2432s. All remain part of the existing historical receipt set. No outlier is discarded. Native cold/warm cache state and host contention were not controlled or measured.

Ordinary native CI records summary **wall time**, not summary CPU time, Git/subprocess counts or latency, fixture/class-phase timing, cleanup duration or RSS high-water values. Those fields remain explicitly unavailable in the machine-readable report. Linux passive-profile operation reductions are separate supplemental evidence in the main investigation; they are not Darwin measurements. The ordinary 30-second timeout and serial CTest registration are unchanged.

## Primary Dev failure, trace interpretation and downstream effects

Dev's primary failure is `build_config` (480.067s), specifically `BuildConfig.test_runtime_only_without_compiler_packages` at `tests/integration/test_build.py:279`. Its **second standalone-runtime CTest invocation, after enabling sanitizers**, passed 8/9 tests; `runtime_contract` failed in 3.96s with the generic diagnostic “Guest thread access or destruction violated its lifetime contract.” The earlier outer `runtime_contract` passed in 2.83129s. This is an application assertion diagnostic, not an ASan/UBSan report. `tests/unit/runtime.cpp:233` combines `sleepContract`, up to 64 `raceDestruction` trials and final destruction; the failed subcondition is unknown. See `runtime-failure-assessment.md` for the bounded source and lifecycle assessment and its unresolved wait-error limitation.

The runtime failure was reported at 02:54:28 UTC, before the summary began at 02:56:29 UTC. Execution of the changed summary fixtures is therefore not its direct preceding cause. This chronology does not establish the runtime root cause or exclude environmental effects. No PID/process-tree, I/O or CPU receipt establishes that a leaked child or host contention caused the slower summary.

At 25 seconds, Dev's existing diagnostic watchdog captured `WorkerPipes.await_ready` in the existing `test_outer_timeout_retires_an_active_nested_worker` control, through `synchronized` and `run_attempt`. That control subsequently reported `ok`; the remaining controls and whole suite finished successfully. This is a progress snapshot, not a demonstrated persistent hang. The complete trace and surrounding output are retained in `16361362225/summary-output.txt` and the raw XML.

The failed native stage skipped Dev producer publication. Both Darwin CPU ordinary/control receipts then failed on missing `build/dev/producer.json`; the independence-control verifier reported missing `forge-baseline/cpuq_add8`. These are **downstream missing-evidence failures**, not observed CPU semantic mismatches. The Windows CPU reference receipt completed, and both Windows-reference jobs are green, but 15 Dev-dependent stages in the integer-reference job are `not_run`. Their exact names are retained in coverage errors and the machine-readable report.

The regression gate failed CPU qualification/control, observed-behavior reconciliation and managed-memory producer qualification. Its missing Dev producer, skipped release differential/negative controls and incomplete mandatory observations leave all 13 required regression claims failed. Existing validators preserve failed and missing states; no qualification success is inferred from the two summary passes. Raw gate outputs are retained from artifact 16361730657, and both original failed CPU receipts from 16361596464.

## Other ordinary stages

macOS presets and quality passed: Release 7/7 CTests (71.17s), Xcode Debug 2/2 (13.57s), Xcode Release 2/2 (16.49s), layout and lint. Both Xcode subsets contain `fixtures` and `cli`; the exact seven-test Release inventory is in the preset diagnostic XML. Linux quality passed, including the existing BUILD.1a historical replay (10 validated invocations, 60 object-capture cells; it explicitly makes no native guest-qualification claim).

The table records final job conclusions. A green conditional reference job does not mean every downstream evidence selection completed. The two optional capture jobs were skipped by the ordinary PR workflow; neither is a silently skipped summary or CTest case.

| Job | Conclusion | Runner label | Queue seconds | Execution seconds |
| --- | --- | --- | ---: | ---: |
| [dynamic-tls-windows](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848575673) | success | windows-2022 | 2 | 31 |
| [matherr-windows](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848576012) | success | windows-2022 | 2 | 34 |
| [quality-linux](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848576014) | success | ubuntu-24.04-arm | 4 | 89 |
| [windows-fixtures](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848576015) | success | ubuntu-24.04 | 3 | 198 |
| [critical-section-windows](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848576110) | success | windows-2022 | 2 | 29 |
| [runners](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848576214) | success | ubuntu-24.04-arm | 4 | 12 |
| [critical-section-wine](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848817773) | success | ubuntu-24.04 | 2 | 70 |
| [dynamic-tls-wine](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148848838518) | success | ubuntu-24.04 | 2 | 58 |
| [macos-presets](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148849297491) | success | macos-26 | 2 | 1177 |
| [macos-sanitize](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135755) | success | macos-26 | 2 | 1604 |
| [macos-dev](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135759) | failure | macos-26 | 2 | 1273 |
| [windows-executable-reference](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148859661576) | success | ubuntu-24.04 | 2 | 268 |
| [windows-integer-reference](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148859661583) | success | windows-2022 | 2 | 66 |
| [wine-query-capture](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148859664055) | skipped | ubuntu-24.04 | 0 | 0 |
| [legacy-windows-capture](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148859664086) | skipped | windows-2022 | 0 | 0 |
| [regression-gate](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148862040560) | failure | ubuntu-24.04 | 2 | 41 |

## Actual hosted resources

One ordinary workflow attempt allocated **14 jobs**, including **three macOS jobs**. macOS execution was **4,054 allocation-seconds (67m34s)**: presets 1,177s, Dev 1,273s, Sanitize 1,604s. Each macOS job waited 2s after creation, totaling 6s queue time. All allocated jobs sum to 4,950 execution-seconds (82m30s) and 33 queue-seconds. Workflow creation to final update was 1,853s (30m53s).

Execution is API `completed_at - started_at`, including setup, build, tests and upload; queue is `started_at - created_at`. Dependency waiting before job creation is a separate machine-readable field. These values are not process CPU time or a billed-minute calculation. Raw skipped-job API timestamps end one second before their nominal start; they remain unchanged in the raw metadata and count as zero allocations. Receipt analysis and packaging executed no additional suites or native jobs.

## Retention, artifact checksums and archival contract

`native-receipt-manifest.json` indexes every retained member by SHA-256 and records original artifact digests, sizes and provenance. The full decoded job-log payloads, final/intermediate API snapshots, exact selected artifact members, immutable source-tree check and follow-up assessments are retained in `native-receipts.zip`. Every downloaded original ZIP was checked against its GitHub digest before extraction. The large native timing archives are represented by exact selected members plus their verified original ZIP hashes; compiled-product archives not needed here have metadata-only retention explicitly marked.

| Artifact ID | Name | Original ZIP SHA-256 | Retention |
| --- | --- | --- | --- |
| 16361730657 | regression-coverage | f32ec3e1755a18144666fc69a523fbfa4d5e5f95f8f8f47f43856e8ff6f6bdea | full ZIP + selected members |
| 16361596464 | cpu3c-target-outcomes-a1 | 1b524d5110f7060341e06b8acd2fb79e5e460a3ba7ee94a066a2d733feabafb6 | full ZIP + selected members |
| 16361510960 | quality-presets-a1 | bfd89ff3a109334caaad6c517b870da08faf5954b810e24fe49a6c610436a97d | full ZIP + selected members |
| 16361471925 | executable-reference-inputs | 6544dd5eebb1eed1d5679083abeab12d12e122a21137acd24051f778b90349c3 | full ZIP + selected members |
| 16361362225 | native-timings-dev-a1 | df10f5a573bf51b8354a4690ca49d0e46e3a860b6f7b69174be697efe180e112 | selected exact members |
| 16361231417 | cpu3c-reference-inputs-a1 | ea3e2353f9aecb16307e39d3b1dc3fe8b2c9546889403f5798f2b4a4a84ee656 | full ZIP + selected members |
| 16361156482 | native-diagnostics-dev-a1 | f943a829802e520972d33a38128a91372713a8cbf5b29a5f31085b523f4bf373 | full ZIP + selected members |
| 16361101782 | matherr-wine-a1 | 24cf236979899777861c377339ac46b89d30f09f45fc6ef718ccf909f87cc76d | full ZIP + selected members |
| 16360969459 | macos-arm64-differential-debug-a1 | ed93ce5a413b618f0daee83d433abb705e0ad3f516e8fd656362fb6745b42a7a | full ZIP + selected members |
| 16360819829 | native-timings-sanitize-a1 | c9dc142839fa55e995b0862b5c53aa0c97caf6ad779bfc6e0e8ba88ffd563395 | selected exact members |
| 16360811668 | diagnostics-presets-a1 | 061649e4a9afe097f4de339fc4bfa013707d68e4e83ef7dc89fac90b99de4143 | full ZIP + selected members |
| 16360789812 | wine-crt-stream-observations-a1 | 37a34d9c9b0419d8a90855642453b2e96bfba54aafbbfbc09a0be6002b4d6917 | full ZIP + selected members |
| 16360784088 | execution-retirement-windows-a1 | 86062551862dcf276f2f49d11566adc448db17ca01b0ca03dafc49e71d795ad6 | full ZIP + selected members |
| 16360570575 | amsg-observer | 1c5babef7ba6e9c816b2a151dd590bbf495fc9c4aeaf54c9a6283002dccbfd05 | metadata only |
| 16360240517 | quality-diagnostics-linux | 480d0b71776c1d480bc894d3656db2eb79619c0bd2fdf214fb08e7cbd9c6ffe8 | full ZIP + selected members |
| 16360204202 | cpu3c-windows-reference-a1 | 2a4d23c698bbb857994582296af925e19662a6e2206d20c71422f40104795979 | full ZIP + selected members |
| 16360170928 | critical-section-wine-a1 | 3fa85bd9e4829206115e1a0cbc17fc4092589b0d8b3720a1cfd262d4a0e947f4 | full ZIP + selected members |
| 16360079878 | tested-macos-arm64-sanitize-a1 | f5ddb6e0625310f9e18ef0b233bbf10a91013ad5511b8fd0ae1253ef5890b999 | metadata only |
| 16359558477 | matherr-reference-a1 | a91da24e7fe3a68044b3823851f89f8162cf1ea379120a2cff94c77d37620dca | full ZIP + selected members |
| 16359506656 | dynamic-tls-windows-a1 | 84d595773f31d63884c7d10204f27b16f7b1f0cec9322b692f01f9452a4c46be | full ZIP + selected members |
| 16359434246 | windows-x64-inputs | 0662babf3615b616727970ab2458fce1551b51be318b8038c03519217daaef06 | metadata only |
| 16358938146 | critical-section-windows-a1 | ab68772e64579cd401d6ccb9a75214364b040dbb94231e53455b99fc287756ea | full ZIP + selected members |
| 16358933341 | dynamic-tls-wine-a1 | 1f207093148a61dd2af9aed0cff0e6e64d3af39d790bda7961f0d61331f7d5c9 | full ZIP + selected members |

The supplement's publication contract is an **evidence-only archival commit directly parented by the actual tested merge `8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`**. It preserves that producer and the implementation ancestry without changing the tested PR head or asserting another native run. The archival commit itself is not a separately qualified producer. **Merging PR #98 alone does not import this supplementary branch's receipts**; immutable archival links must accompany the PR. This is documentary retention within the existing BUILD research mechanism, not a new qualification ledger.

## Remaining decision

The full native performance margin, the standalone runtime failure and required aggregate acceptance remain unresolved. The two observed passes cannot prove that future timeouts will not recur. `remaining-cost-assessment.md` separates demonstrated Linux work reductions from unmeasured Darwin latency. `native-followup-proposal.md` specifies one proposed 15-minute macOS allocation with six predeclared instrumented attempts, no retries and the unchanged 30-second per-attempt watchdog. **It has not been dispatched.** BUILD.0d sections 11.3 and 14 require explicit maintainer authorization before that extra native experiment; it cannot replace failed ordinary qualification.
