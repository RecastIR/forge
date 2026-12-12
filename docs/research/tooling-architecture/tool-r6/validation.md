# TOOL.R6 validation

The [history and ownership matrix](README.md) identifies the two reconciliation points. The combined implementation `9e8739a30a2cf245ee425096a96d5f0528b45e73` was tested on native Darwin arm64 with Go 1.27.4, CPython 3.12.16, Unicorn 2.1.4, CMake/CTest 4.5.1, Conan 2.34.0 and LLVM 23.1.5. The [sealed source guard](evidence/live-guard.json), [authenticated offline build](evidence/offline.json) and [stage session](evidence/stage-session.json) identify the same worker, SHA-256 `518c6680e20f1cfb3bdba37f5df0d72b4d4d348b8332a7dff217fc0fc9c1850a`.

## Real operations, synthetic workload

[Sealed corpus](live_corpus.py) · [Outcomes and vectors](evidence/live.json) · [Output and diagnostic stream hashes](evidence/streams.json) · [Registration builder](fixtures.py)

The live job removed its private compiler and cache before running. The disposable build PATH independently excludes Go. The job uses the unchanged Make recipe, the scoped [workflow patch](handoff.py), the original flock and a real configure, compile, registration and CTest execution. The [interpreter](interpreter.md) is pinned by spelling. Each synthetic test appends its own name, independently of CTest's report. The setup fixture writes the original run ID and consumers check it. The compiled C++ fixture uses the preset's flags, including the Sanitize configuration's instrumentation. Only that miniature program was built and exercised here. Lift streams and method receipts are test data. No application binary, real guest or hosted reference was qualified.

| Operation | Observed result |
| --- | --- |
| Standard and external roots, with spaces and Unicode | Dev and Sanitize each executed all 89 rows under Debug. Release executed all seven rows. Each registration matched the executed multiset and included the expected fixture setup. Prior XML moved aside and both new hashes matched bytes on disk |
| Serial native | Dev then Sanitize shared the run ID, produced four ordered records and one process summary per report. The two reports have separate configuration, execution, evidence and admission scopes |
| Invocation | Default and validated worker handling, explicit levels two and three, exact Make quoting, post-shlex argument comparison, standard presets, exact and root-based directory selection, native matched timeout 900 and both 1048576-byte limits |
| Preflight | Removed mandatory and extra rows, added unexpected and duplicate rows, changed process command, fixture edge or watchdog. All seven registrations completed and were retained. None started execution, ran a fixture or produced JUnit |
| Refusals | Repeat, rerun-failed, wrong directory, alias, mismatched configuration, malformed workers, guest marker, unusable publication, conflicting run, revision, source or preset. No test body ran. The [stream ledger](evidence/streams.json) identifies the Python cause when a closed channel also reports an error |
| Nonzero CTest | Dev and Release returned CTest 8 and Make 2, preserving both statuses. Native inspected once and published only debug failure. Release skipped admission and recorded failure |
| Missing terminal receipt | Dev and Release retained successful child and Make exits alongside failed admission 1. Both original evidence hashes remained available |

The independent Python sources at current main still require 57 mandatory and 89 configured native rows. Release uses `cli`, `execution_observation`, `fixtures`, `guest_process`, `native_executable`, `runtime_contract` and `runtime_process_admission` in that order. The [earlier separate R5 transport control](evidence/preflight.json) also compared Python and Go against independent CMake registration, including two mutations per preset.

## Ownership and failure boundaries

[Compiled controls](controls.py) · [21 cases and eight omission pairs](evidence/controls.json) · [Captured interrupted processes](evidence/interruptions.json) · [Sealed retirement and continuation](boundaries.py) · [Boundary observations](evidence/boundaries.json)

The fault campaign uses private Go overlays. An intact instrumented worker and each separately compiled mutant share the same rendezvous points. These binaries are distinct from the protected live worker. Probe locations record entry to the inventory writer, validation, execution, XML parse, Make completion and publication. The driver signals real processes after observable phase checkpoints.

* SIGTERM before preflight, inside inventory acquisition and after validation prevented all test execution. Cancellation after Make, inside admission and inside publication retained the completed child status. All six returned 130 with a retained claim and no successful oracle. The [unit controls](../../../../tools/internal/cteststage/live_test.go) separately preserve an earlier Make failure on late cancellation.
* A real setup process held a bounded barrier during CTest. Competing operations failed. Interrupting the worker, killing Python, killing the worker or killing CTest left the descendant alive after the outer process returned. Darwin process-exit events independently established its later exit after barrier release. Every retry failed under the retained claim. In the worker-loss case the driver also waited for the surviving CTest process. The killed worker left no final observation. The ledger records that absence as null.
* Changed inventory bytes and a changed generated CTest file stopped execution. Missing original inventory or an identical-byte XML inode substitution after completion rejected with 3 before parsing. Directory replacement was rejected and quarantined. A timing destination failure returned 5 even though individual actions succeeded. The summary destination failure returned 1. A producer shim runs real CTest then returns 8 after a good, absent or incomplete write. Make 2 won over diagnostic statuses 0, 3 and 4 respectively. Late Release owner loss after CTest success returned 2 with no diagnostic admission.
* A separate protected live reader and an actual retiring owner contended on the session lock while the fixture held the build. The owner was interrupted with SIGTERM while waiting. The intact reader then completed. A wrong receipt failed with 70 and preserved the reservation. The same session executed a failing Release and then retired exclusively. A disposable copy of the shell status accumulator invoked this live Release. Three inert Xcode command substitutes and the layout check continued in order. The aggregate exit stayed 1. Lint ran independently. No actual Xcode workload was run.

| Compiled omission | Detecting observation |
| --- | --- |
| Skip preflight | All 89 bodies ran without registration. The later binding rejection cannot repair the skipped boundary |
| Run despite invalid watchdog | The intact worker started zero tests. The mutant reached validation and ran 89 |
| Substitute postflight inventory | A real second CTest listing replaced the file after Make. The mutant rebound and accepted it. The intact worker rejected it with 3 |
| Accept old XML | Two runs shared the same ID. A controlled producer wrote the second report elsewhere. Only the mutant admitted the first digest |
| Lose execution status | CTest 8 reached both paths. The mutant returned success to Python and Make exited 0 instead of 2 |
| Bypass admission | A successful child omitted the terminal receipt. The mutant parsed zero reports and changed rejection 1 to success |
| Publish before Make | The workflow was killed after successful CTest and before acknowledgement. Both observed Make 2. Only the mutant published a contradictory success first |
| Unlock early | A competing nonblocking flock acquired the configuration while the fixture was still alive only for the mutant |

## Preserved checks

| Check | Result |
| --- | --- |
| [Offline](evidence/offline.json) | Verified the archive, installed tree, authenticated dependency and vendor bytes, four OS/architecture input listings, two matching native builds and 100 diagnostics. No new module |
| [Lifecycle](evidence/lifecycle.json) | 97 observations including three independently compiled omissions, checkout and executable drift, interrupted publication, compiler removal, protected exec and retirement |
| [R4 admission](evidence/admission.json) | 128 ordinary observations identical directly and sealed, plus two summary errors on both paths. Includes 54 archived observations and 74 additional controls |
| [R5 replay](evidence/stage-session.json) | All 35 comparisons matched between direct and sealed workers. Preserves the original boundary-specific expected differences, diagnostics and failure order documented in [R5 validation](../tool-r5/validation.md). All [five stage omissions](evidence/stage-omissions.json) detected |
| Historical controls | [R1 lifecycle and 16 omissions](evidence/history/r1.json), [53 frozen, 21 synthetic, eight compatibility, 87 policy, 34 inventory, 14 lazy and three retained cases](evidence/history/historical.json), [12 input changes](evidence/history/inputs.json), [12 omissions](evidence/history/omissions.json) and 40 shared selection decoding controls |
| [Historical v2](evidence/history/v2.txt) | 31 tests passed at each of H and C. Used the [R4 procedure](../tool-r4/validation.md#historical-controls) separately, with the pinned local Linux arm64 image, unprivileged user, read-only mounts and networking disabled. This checks historical installation behavior only |
| Negative and resource controls | [23 admission and stream omissions](evidence/omissions.json), [31 resource samples](evidence/resources.json) and [24 resource omissions](evidence/resource-omissions.json) passed. See [scope of the RSS observations](performance.md) |
| Go | [Module](evidence/module.txt), vet, gofmt, [race](evidence/race.txt) and [eight bounded fuzz targets](evidence/fuzz.txt) passed. Two fuzz workers, 15 seconds per target. Race instrumentation covered the Go test suites with CGO enabled. Sealed release builds use CGO disabled |
| Repository | Nine orchestration tests, focused native worker validation, 12 workspace and two reference workspace tests passed. Format, cache-only lint provision, clang-tidy across 157 translation units, actionlint, local links, shell syntax and whitespace checks passed |
| Qualification | Both validation modes succeeded. The two [candidate regression suites](qualification.md) remain red with precisely the thirteen inherited assertions |

R4 and R5 replay consume retained application observations and deliberately modified copies. Those historical comparisons supply no current live application outcome. The first Go, parser, resource and negative test runs used the same implementation bytes before the application-only refresh. Offline, combined lifecycle, direct and sealed replay, ownership, live checks, format and lint were repeated after reconciliation. New review scripts and ledgers are separately hashed or recorded. Re-establish a fresh session for each revision.

## Reproduction

Use [replay.sh](replay.sh) from the branch root. Run only on the authorized native Darwin arm64 fixture host with available capacity. The script runs the local steps sequentially. It never dispatches a workflow. The historical readers require the old exact revisions even when the live fixture uses newer main.

1. Follow [R4 input preparation](../tool-r4/validation.md#reproduction), [offline setup](../tool-r4/offline.md) and [lifecycle fixtures](../tool-r4/lifecycle.md). Use the official Darwin arm64 Go 1.27.4 archive SHA-256 `91a44a2b8a716600ad94a4f143e156116620db8828086a6e3602291be9bd0bb4`. Export physical paths for `GO_ARCHIVE`, `FORGE_CTEST_JUNIT_GO`, `MODULE_CACHE`, `R1_CACHE`, `FIXTURES`, a new private external `OUT`, job-private `GOPATH`, `GOMODCACHE`, `GOCACHE` and a physical `TMPDIR`. Keep the pinned driver first on PATH.
2. Export `I` at `137e807`, `CURRENT` at `02fd39b`, `R5` at `016ab9f`, `R2` at `d9d3468`, `H` at `00e7906`, `C` at `3e7fca9` and `M` at `8ad875f`. Use dedicated detached linked checkouts for sessions. `W` and `DISPOSABLE` must be separate clean detached linked checkouts at `9e8739a`. The latter needs a space in its path. The inherited lifecycle controls deliberately alter and temporarily commit files **only in that sacrificial checkout**.
3. Use the [interpreter setup](interpreter.md#reproduction), a private copy of the provisioned Conan cache and the approved LLVM distribution. Export `LLVM_CONFIG`, `LLVM_DIR`, `CONAN_HOME`, `VIRTUAL_ENV` and `DIRECT`. Put the venv launchers before Homebrew Python. The R5 preflight control uses the direct launcher because its fixture rewrites paths containing `/build/`. The R6 controls retain the venv spelling exactly.
4. Run `sh docs/research/tooling-architecture/tool-r6/replay.sh`. Review the emitted evidence under `OUT`. Controls verify observations before recording them. Raw IDs, directory names, file identities, times, hashes of path-bearing inputs and the exact job receipts vary. The published ledgers abbreviate local prefixes after hashing. The stream table uses SHA-256 and sizes of the two redirected files per job. Interrupted observations are the actual per-job event files.

Earlier harness attempts found an unprepared historical v2 binary, the R5 preflight fixture path issue, and test-driver errors in module resolution, prior-run ID reuse, Darwin event cleanup and the competing-lock assertion. The final complete runs used the corrected drivers and new roots. No compilation error or unrelated rejection counted as an omission detection.
