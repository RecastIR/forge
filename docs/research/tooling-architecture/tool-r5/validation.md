# TOOL.R5 validation and qualification

## Reviewed revisions

| Input | Revision or SHA-256 |
| --- | --- |
| Common candidate | `5dd4d5718283af9f5621ff8b6ad5a69cc523ca77` |
| R4 implementation and acceptance | `5129679b441118edde7f1d2af4f664065e236924` and `c61a732503a25680d04f318071cf20088e14ab71` |
| Integrated main | `137e807786a8c94cd017415fd80c4fbf3cadbdb3` |
| R5-only reconciliation point | `a25fc39d5e2509e2f4c4d19dfb678526117be861` |
| Tested Go implementation | `1b0c3a0a5a4582ede876c89e70ad3ac91b2a6e60` |
| Sealed and offline worker | `a17d5d5319700cf6dcab7ec04fc04c7f2c692964f5393d11bc36a46fbd09ad08` |
| Darwin arm64 Go 1.27.4 archive | `91a44a2b8a716600ad94a4f143e156116620db8828086a6e3602291be9bd0bb4` |

[PR #118](https://github.com/RecastIR/forge/pull/118) was open at preparation. R5 starts at its accepted head. Only the R5 branch integrates pinned main, adding A2.1's 62 files. Review `git diff a25fc39..HEAD` to exclude that import. The temporary draft base is `codex/tool-r4-unified-admission`. Retarget to `codex/tool-r2-r3-base` after consolidation, checking ancestry and repeating applicability and sealed verification for any new revision. No common branch or reviewed history was rewritten.

The ledgers identify the tested implementation independently of subsequent research and documentation commits. The source assessment also hashes the review scripts. Each subsequent head needs a new sealed job, even with identical worker bytes.

## Stage evidence

[35-case ledger and lifetime controls](evidence/stage-session.json) · [Comparator](stages.py) · [Omission driver](omit.py) · [Five detected omissions](evidence/stage-omissions.json)

* The authenticated CI.6c.3 archive for `48956426210-1-4229677841f8036888e3594e48a7541e592ee59c` has SHA-256 `b1d84dd0e762e7f7377fb20824edb154e9583f3e8ad467ac334ae4af3650ff9d`. The Dev, Sanitize and Release reports, original captures and timings describe successful stages within a failed aggregate. They are retained observations from that revision only.
* The [fifth EXEC archive](../../application-workloads/a1-exec1/evidence/fifth-hosted-archive.json) for `48892092174-1-a66d5a486ebdea96298818480818c5423e80acfa` has SHA-256 `840b700974770ffc938a7a60597ee44873f9047331bbd3bdcf18c43a56c3be16`. Its Sanitize timeout had 87 of 88 passing, CTest 8 and Make 2. The old workflow lacked original preflight acquisition. The reconstructed inventory has no preflight binding. Diagnostic replay preserves exit 2.
* Archive and selected member checks precede use. The remaining variations are controlled simulations or changes to independent copies. A disposable integrated launcher uses the real gate with a replacement Make that checks previous XML removal, records arguments and environment, copies the specimen, emits nested observations and returns the selected exit. The worker receives the original build path in place of the disposable prefix. The study runs no native application, Xcode build, guest or hosted workload.
* The direct and sealed case arrays matched. Ordinary comparisons check status, stdout, stderr, stage outputs, timing and summary order. Normalize outer integer seconds only and compare nested seconds as observed. For Release, compare the individual stage before checking the original aggregate independently. Replace just the Release call in a second disposable shell, keep its original control flow and check Xcode Debug, Release build and CTest, layout and exit. Release Make 42 becomes aggregate 1. Release admission failure also permits unrelated stages.
* Make 42 with passing, missing or failing evidence always returns 42 and emits no oracle stage. The successful inspection still reports the original process timing. Other controls cover CTest failure, mandatory and nonmandatory failure, lift, run, preset, alias, working directory, dependency, fixture, late and split truncation on both streams, matched timeout and unsettled ownership. Original bytes remain unchanged.
* Nine cases use explicit expected differences or boundary diagnostics. A stale or missing report and the testcase limit give 3 in place of Python's 1. Missing input during failed Make preserves 42. Missing capture gives 1. A changed capture, a postflight listing, a wrong build root and a changed report would pass the incumbent in isolation. Bound admission rejects them with 1, 1, 1 and 3 respectively. Check the actual diagnostic, output and timing status on each path. The [R4 publication rules](../tool-r4/validation.md) omit interpreter frames.
* Independently compiled omissions expose overwritten Make failure, changed XML, wrong order, bypassed admission and changed preflight. The order mutation still exits 2 but wrongly publishes Sanitize. The output assertion detects it.

### Preflight and command transport

[Registration driver](preflight.py) · [Observed argv and hashes](evidence/preflight.json)

Real CMake registration in temporary paths containing spaces and π used declared test names and independent Python integration fixtures. The actual Makefile passed `CTEST_ARGS` through a small transport fixture in place of the build workflow. Real `ctest --show-only=json-v1` produced 89, 89 and 7 registrations. The probe verifies both output limits, the JUnit destination, matched Sanitize timeout and exact Release regex after Make expansion. Only the selection affects discovery.

The integrated Python preflight preserved the bytes exactly. An isolated Go test overlay called `Selection.ValidateConfigured` on the same bytes. Both owners accepted the originals and rejected a missing row and a mismatched process product for each preset. This method reuses R4's configured rows, lift obligations, process argv, fixture relationships and command digests. The caller must still bind the capture before execution. This is an acquisition fixture and a transport check, with no lock or execution handoff activated.

### Session and publication controls

[Sealed driver](session.py) · [97 lifecycle observations](evidence/lifecycle.json) · [Focused tests](../../../../tools/internal/cteststage/run_test.go)

The protected owner rejects an alternate root and the live source guard covers the expanded package set. The [R4 harness](../tool-r4/lifecycle.py) checked atomic construction, altered bootstrap, linked module and source identity, executable substitution, Rosetta rejection, exec and lock inheritance, three compiled omissions and exclusive retirement. The first R5 harness run encountered its old seven-package expectation. The R5 option now checks the exact nine packages, preserving the historical set by default.

In a separate job the private compiler and cache were physically removed before the stage controls and admission comparisons. Dev and Sanitize produced the four ordered records in one invocation. While the worker blocked on an external sleep fixture's pipe, the shared lock prevented exclusive acquisition. TERM ended the waiting worker by signal 15 with no publication. The fixture was still live. Its own caller terminated and waited for it separately. A wrong receipt digest refused retirement with 70, left the session usable and required subsequent verified retirement. A successful release of a tooling lock says nothing about guest settlement.

Deterministic clocks cover before-start and before-admission cancellation, failure order, existing timing-file retention and failed writers. The sealed controls exercised actual read-only stdout and stderr, directory destinations for timing, GitHub output and summary, and invalid workers. They produced statuses 5, 5, 5, 5, 1 and 2 respectively. The [stress operation](performance.md#sequential-memory-and-cancellation) exercised an interrupted second admission. No test assumes an external write is reversible.

## Other local checks

| Check | Observation |
| --- | --- |
| [Offline](evidence/offline.json) | Authenticated R2 module, both checksums, all 26 vendor files, native driver and installed tree. Four Linux and Darwin amd64 and arm64 listings, two matching native builds, 100 diagnostic controls. Execution here covers Darwin arm64 |
| [Admission](evidence/admission.json) | All 128 ordinary R4 observations and both summary failures passed directly and sealed. Ordinary results identical. Python traceback checkout prefix abbreviated as `$I` |
| [Historical comparison](evidence/history/historical.json) | 53 frozen, 21 synthetic, eight compatibility, 87 policy, 34 inventory and precedence, 14 lazy checks and three retained reports at the historical selection. [12 changed inputs](evidence/history/inputs.json), [12 omissions](evidence/history/omissions.json), [17 R1 lifetime controls and 16 omissions](evidence/history/r1.json). Local Git admin prefix abbreviated. Historical v2 passed 31 tests on each of H and C in unprivileged offline Linux arm64 containers |
| Negative controls | [23 admission and stream omissions](evidence/omissions.json), [31 resource samples](evidence/resources.json) and [24 resource omissions](evidence/resource-omissions.json) passed. Shared selection checks matched 40 decoding controls plus ordering, Make transport and isolated packaging |
| Go | [Module tests](evidence/module.txt), vet, formatting, [race](evidence/race.txt) and [seven bounded fuzz targets](evidence/fuzz.txt) passed. The race detector exercised Go tests with CGO enabled. The sealed release binary uses CGO disabled |
| Project | Nine shell orchestration tests, focused `BuildConfig.test_native_gate_worker_validation` and 12 workspace plus two reference workspace tests passed. Format, cache-only lint provisioning, clang-tidy on 157 translation units and actionlint passed. Existing compiler warnings remain. Shell syntax, local documentation links and whitespace checked |
| Outside scope | No new full native, application, sanitizer-instrumented C++ or Windows reference run. No workflow dispatch, qualification activation, hosted cost or hosted reliability claim |

### Sanitize interpreter identity

[Six independent observations](evidence/environment.json) · [Observer](environment.py)

The direct Homebrew CPython 3.12.16 passed all 15 process inventory tests on integrated main, R4 and R5. The virtual environment on each tree failed the same `CommandInvocation.test_ctest_producer_and_consumer` Sanitize check. Its configured command begins with the versioned Cellar framework `bin/python3.12`. The child reports `/opt/homebrew/opt/python@3.12/bin/python3.12`. Both identify the same file. The remaining arguments match, including the products. The receipt digest matches the child spelling only. Direct execution uses the same spelling at both ends.

The independent observer records the existing test's verdict without changing validation.

### Interpreter registration corrective obligation

**Open, separate from R5 acceptance.** The observed failure originates in the [disposable Sanitize fixture](../../../../tests/integration/test_process_inventory.py#L220-L247), which explicitly registers `sys._base_executable`. The [build_config test](../../../../tests/integration/test_build.py#L290-L292) invokes that suite, so a fixture error can still fail a native job. The [production registrations](../../../../tests/CMakeLists.txt#L743-L752) use `Python3_EXECUTABLE` for both process groups. Their exposure depends on the interpreter spelling chosen at configuration.

At `d2c3433` on Darwin arm64, four fresh Sanitize configurations used the real project, cache-only Conan 2.34.0, LLVM 23.1.5 and CMake/CTest 4.5.1. Each ran `CACHE_ONLY=1 make provision PRESET=sanitize` and `make configure PRESET=sanitize BUILD_TESTING=ON` under a distinct external `BUILD_ROOT`. All 89 registrations from `ctest --test-dir "$BUILD_ROOT/sanitize" -C Debug --show-only=json-v1` passed `native_oracles.configured_commands` in every configuration.

| Interpreter selection | Registered launcher | Exact digest match for process and managed |
| --- | --- | --- |
| [Native setup](../../../../.github/actions/native-setup/action.yml#L38-L42) style explicit `-DPython3_EXECUTABLE`, CPython 3.12.16 | Venv `bin/python` | Both matched |
| [Documented local setup](../../../building.md#python-and-conan), active 3.12.16 venv, no override | Venv `bin/python3.12` | Both matched |
| Explicit 3.12.16 `sys._base_executable` as in the fixture | Cellar framework `bin/python3.12` | Both differed. Child reported `/opt/homebrew/opt/python@3.12/bin/python3.12` |
| Automatic discovery with venv bin on PATH but no active venv or override | `/opt/homebrew/Frameworks/Python.framework/Versions/3.15/bin/python3.15` | Both differed. Homebrew 3.15.2 reported `/opt/homebrew/opt/python@3.15/bin/python3.15` |

For each group, a disposable CTest probe retained the registered interpreter, `-B` and product arguments, replacing only the test script with an inert observer calling the existing [command_digest](../../../../tests/integration/process_execution.py#L187-L206). The observer compared the digest to the probe's own exact configured argv. All arguments after the launcher matched. The two differing spellings in each mismatch identified the same file. These are local registration and launcher observations. No guest execution, production receipt or hosted result was obtained.

The mismatch can therefore reach production registration when a framework alias is selected. It was confined to the nested fixture under the two tested venv setups. A separate review must cover both paths, including changed-product and wrong-launcher negatives, before selecting a correction. Preserve the [exact command comparison](../../../../tests/integration/process_inventory.py#L137-L150). Same-file identity is diagnostic only. No correction was selected or applied here.

## Qualification applicability

[Assessment](assessment.py) · [Source, executable and assertion ledger](evidence/qualification.json)

The current prospective set covers **377 paths**, replacing the historical R4 projection of 362 for this review only. The ledger hashes 134 active paths, 106 review controls and the overlapping live guard of 150 files and 27 directory names. It includes both QR Go files byte-for-byte from integrated main, all current tooling and vendor sources, stage, publication, worker, bootstrap, research drivers and incumbent comparators. The two bootstrap packages have eight selected files. Six local and three upstream worker packages have 48 selected inputs including 23 upstream Go sources. The guard, compilation and review sets serve different purposes and overlap. There are four pilot-scope differences from main after reconciliation.

| Regression suite | Integrated main | R4 acceptance | R5 implementation |
| --- | --- | --- | --- |
| `test_coverage.py` | 59 passed | 51 passed, 8 methods with 9 failed assertions | Same 9 assertions |
| `test_qualification_evidence.py` | 66 passed | 62 passed, 4 failed assertions | Same 4 assertions |

**Both candidate suites still fail.** No additional failure or skip occurred. The ledger compares every case, subtest, expression and assertion result with R4 and its recorded common candidate. The same four previously changed source files affect all 29 observations and 36 form links across 29 forms. They are `Makefile`, `tests/differential/test_coverage.py`, `tests/integration/lift_inventory.py` and `tools/native_oracles.py`. Changed observer identities invalidate prior current claims and change acceptance counts. R5 changed none of these files.

Both structural and historical validation exited 0 with zero validation failures. Structural results were 29 stale, two unqualified and one unknown. Historical replay validated the pilot at its recorded identity and reported 31 stale and one unknown. The 17 protected path hashes and 459 retained observation objects remain accounted for. No protected baseline, test assertion, association or successor changed. Current qualification requires its own review and independent evidence.

## Reproduction

Use the [R4 preparation](../tool-r4/validation.md#reproduction), [offline inputs](../tool-r4/offline.md#reproduce) and [lifecycle fixtures](../tool-r4/lifecycle.md#reproduction). Use physical paths with the pinned driver first on PATH, Python 3.12.16 with Unicorn 2.1.4, CMake, Make and a private external `OUT`. Export `I` at integrated main, `B` at common, `R4` at acceptance, `C`, `M`, `H`, `A`, `R2` and `R3` as in those instructions. Use `W` at the tested implementation and `R4_W` at R4 acceptance, both fresh detached linked checkouts. `DISPOSABLE` is a separate sacrificial linked checkout with a space in the path, also at the implementation. The mutation harness deliberately changes files and Git state there. Never point it at a working checkout. Run from the review branch unless otherwise shown.

```sh
export D="$PWD/docs/research/tooling-architecture"
export R="$D/tool-r4" S="$D/tool-r5" HISTORY="$OUT/history/historical.json"
export W R4_W I B C M H A R2 R3 OUT GO_ARCHIVE MODULE_CACHE FORGE_CTEST_JUNIT_GO
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOPROXY=off GOSUMDB=off
export CGO_ENABLED=0 GOMAXPROCS=4 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT/history"
(
  cd tools
  go test -count=1 -buildvcs=false -mod=vendor ./...
  go vet -buildvcs=false -mod=vendor ./...
  CGO_ENABLED=1 go test -count=1 -race -buildvcs=false -mod=vendor ./...
  go build -trimpath -mod=vendor -buildvcs=false -o "$OUT/worker" ./ctest-junit
)
python3.12 -B "$R/history.py" reader "$OUT/history"
GOMODCACHE="$R1_CACHE" python3.12 -B "$R/history.py" prototype "$OUT/history"
R5_STAGE=1 WORKER_REV=1b0c3a0a5a4582ede876c89e70ad3ac91b2a6e60 \
  python3.12 -B "$R/offline.py" >"$OUT/offline.json"
python3.12 -B "$R/resources.py" >"$OUT/resources.json"
python3.12 -B "$R/resource_omissions.py" >"$OUT/resource-omissions.json"
python3.12 -B "$R/omissions.py" "$OUT/omissions.json"
python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$OUT/worker"
python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$OUT/worker"
R4_TEST_ROSETTA=1 R5_STAGE=1 python3.12 -B "$R/lifecycle.py" \
  "$GO_ARCHIVE" "$DISPOSABLE" "$FIXTURES" >"$OUT/lifecycle.json"
python3.12 -B "$S/preflight.py" >"$OUT/preflight.json"
python3.12 -B "$S/stages.py" "$OUT/stages-bare.json" "$OUT/worker"
python3.12 -B "$S/omit.py" >"$OUT/stage-omissions.json"
python3.12 -B "$S/session.py"
python3.12 -B "$S/measure.py"
```

From `tools` run `go test -mod=vendor -buildvcs=false -run '^$' -fuzz "^$target$" -fuzztime 15s -parallel 2 "$package"` once per target. Use `FuzzScanReport` and `FuzzMandatory` in `./ctest-junit`, `FuzzLift` and `FuzzConfiguredInventory` in `./internal/ctestadmission`, `FuzzAdmission` in `./internal/ctestreport`, `FuzzReceipt` in `./internal/ctestsession` and `FuzzCompletion` in `./internal/cteststage`. Repeat the [v2 container procedure](../tool-r4/validation.md#historical-controls) separately.

Run the following suite commands separately in `I`, `R4` and `W` with `label` set to `i`, `r4` and `r5` respectively. Keep the expected nonzero statuses visible. Repeat the last two commands under both launchers. The observer writes JSON to stdout and the original unittest diagnostics to stderr.

```sh
python3.12 -B tests/differential/test_coverage.py -v >"$OUT/$label.test_coverage.log" 2>&1
python3.12 -B tests/differential/test_qualification_evidence.py -v >"$OUT/$label.test_qualification_evidence.log" 2>&1
python3.12 -B tests/integration/test_process_inventory.py -v
python3.12 -B "$S/environment.py"
```

Run both qualification commands at clean `W`. Use the review branch for the assessment and repository checks with the pinned local LLVM 23.1.5 and Conan 2.34.0 cache.

```sh
base=137e807786a8c94cd017415fd80c4fbf3cadbdb3
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json) >"$OUT/r5.structural.json"
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json) >"$OUT/r5.historical.json"
python3.12 -B "$S/assessment.py" >"$OUT/qualification.json"
python3.12 -B tests/differential/test_coverage.py StageOrchestrationTests -v
python3.12 -B tests/differential/test_workspace.py -v
python3.12 -B tests/differential/test_workspace_reference.py -v
make format-check
CACHE_ONLY=1 make provision PRESET=lint
make lint
actionlint
```

The build fixture was selected through `runpy` with disposable build arguments, limiting the run to worker configuration. The evidence files are observations for review. They supply no trusted session capability.
