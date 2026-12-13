# R7 validation record

[Ownership and trust](README.md) · [Qualification](qualification.md) · [Operation cost](performance.md) · [Independent blockers](transition.md)

This review uses local Darwin arm64. The tested implementation is `0014d157241911dc6d6cdfbc2c086740317f889f`. The executable SHA-256 is `ce0d8e7eebf4934536f4cdce90a1fb4b83e2158fe6b21d6ffc3c81763d5b5cd7`. Compare the [sealed source map](evidence/live-guard.json), [authenticated build](evidence/offline.json), [actual registration](evidence/registration.json) and [completed-stage session](evidence/stage-session.json). The candidate was never installed as the production gate. No production test body, translated workload, matched-host qualification trial or hosted campaign ran for R7.

## Production graph

The [registration driver](registration.py) exports the approved source paths from Git, invokes tracked cache-only provisioning and enters the sealed Build → Make → workflow → CTest listing path. The Go source and executable comparison uses independent Git objects and a separate approved distribution. The application tree uses actual build sources, including A2.REC.2a. The historical R6 patch remains outside that tree. Production registration has no dependency on the miniature test generator.

| Root in its own source projection | Dev, Debug | Sanitize, Debug | Release, Release |
| --- | ---: | ---: | ---: |
| External with exact BUILD_DIR | 89 registered | 89 registered | 88 registered, 7 selected |
| Standard private build | 89 registered | 89 registered | 88 registered, 7 selected |

The independently declared native policy has 57 mandatory tests and 32 additional configured rows. The Release graph excludes only the managed group. Its existing Python filter selects `cli`, `execution_observation`, `fixtures`, `guest_process`, `native_executable`, `runtime_contract` and `runtime_process_admission`. The filtered inventory must agree with the unfiltered graph on command vectors and properties. Exact fixture setup and required relationships include CTest's generated dependencies. The 95/65-second process watchdogs, mutual exclusion, process/managed identities, 75/55/50-second lift budgets and constrained scheduler slots are checked. The plan preserves the 1 MiB passed and failed output limits and matched native 900-second timeout. The actual execution vectors and expansion were exercised on controlled tests only.

* Each real configuration bound 99 distinct product and command paths. These include the compiler CLI and core archive, runtime and startup archives, native tests, helper executables, harness objects, registered Python and scripts, CMake, Conan toolchain and LLVM programs. CTest itself has a separate binding. The worker checks generated-file identity and product hashes before the operation can complete. Only OS tools under `/usr/bin` allow hard links. [CMake input readback](build_inputs.py) independently reopens generated make dependencies, checks project files against the sealed hashes and records CMake module, generated input and selected host tool identities in [the dependency ledger](evidence/dependencies.json.gz). The Dev cache after the deliberately failed explicit reconfigure is labeled separately. Its old registration is never used as a new authorization.
* The R6.1 probe and both dependencies remain in the configuration inputs. [Compatibility replay](interpreter.py) uses the [unchanged R6.1 observer](../tool-r6-1/registration.py) with the implementation revision supplied explicitly. Its negative view removes just the reviewed probe block, preserving R7's nested test settings. [Three cached controls and 26 cases](evidence/interpreter.json) cover both lexical launchers, venv discovery and explicit choice, spaces and Unicode, malformed and missing output, a real five-second timeout, wrong executable, environment and launcher interference, cache changes, recovery and omission. Only inert command observers ran. The original process command digest and independent consumer are unchanged.
* An explicit Dev [reconfigure](evidence/repeat.json) succeeded. The [incompatible framework](evidence/reconfiguration.txt) reported a different `sys.executable` even though the probe exited zero. CMake failed, Make exited 2, the endpoint closed without transferring authority and neither CTest process started. An old generated registration remained byte-identical. The tooling claim survived. The [retry](evidence/retry.txt) exited 2 before opening a stage. The independent [capture tests](graph_test.go) exercise 38 adverse changes in memory against all six listings, including loss of both fixture properties and substitution of a filtered command.
* [Index of originals and published copies](evidence/index.json) · [Checksums](evidence/SHA256SUMS). Each inventory was captured before any execution. The original transport is preserved privately with its exact SHA-256. The committed compressed copies replace only host and private job prefixes. The original digests in the outcome records apply before redaction. Text log copies also normalize terminal whitespace. The published session ledger omits its private owner field. No second CTest listing was used to recover a missing preflight. No private key, live capability, raw environment or shell trace is needed for review.

## Live owner and adverse controls

[Uninstrumented sealed suite](evidence/live.json) · [R6 controls on the tracked owner](evidence/controls.json) · [Independent R7 omissions](evidence/r7-omissions.json) · [Process and diagnostic stream hashes](evidence/streams.json)

* Both layouts completed controlled Dev, Sanitize and Release. Serial native execution used the same run identity across two stages, one report at a time. A separately compiled miniature logged every executed name and fixture setup recorded the run ID. Native and Release failures preserved CTest 8 and Make 2. A missing terminal receipt after successful execution preserved both successful external outcomes alongside failed admission. Seven invalid registrations prevented all execution and 12 incompatible requests were refused. Fixture process and lift receipts are synthetic.
* All [43 competing calls](evidence/reuse.json) preserved the protected filesystem snapshots. The [driver](reuse.py) checks all three presets, cleanup, reprovisioning, ordinary and managed use, physical replacement, role separation, wrong owner, guest and tooling markers, exact selectors, output borrowing and aliases. [Ordinary caller tests](../../../../tests/integration/test_build_guard.py) cover additional shell, native action, hosted packaging, trial, producer and differential paths with inert downstream commands. They compare inode, time and content before and after refusal.
* Six cancellations before execution, inside inventory acquisition, between preflight and execution, after Make, during admission and during publication returned 130. Four real interruptions covered a signal and loss of Python, worker or CTest. The observer checked the surviving synthetic descendant and its later exit. The failed build remained quarantined and every managed retry was rejected. No claim was reclaimed by a test timeout.
* Seven substitutions covered inventory, generated registration, missing preflight, same-byte report replacement, directory replacement, timing and summary outputs. The latter two returned 5 and 1. Three failed CTest runs retained diagnostic statuses 0, 3 and 4 for valid, missing and incomplete reports while preserving failure 2. Late Release owner loss after CTest success still failed Make, skipped the parse and published Release failure.
* [Retirement, descriptors and continuation](evidence/boundaries.json) used real reader and writer exclusion. A competing retirement waited, received TERM and left the reader intact. A bad receipt returned 70 and left the reservation for valid retirement. The shell status accumulator preserved Release failure while four independent inert successors completed. The [sealed descriptor observer](descriptors.py) saw one session lock, one configuration descriptor and a socket in the worker. Neither CTest nor the paused fixture held any of those. The unsealed overlay observer also checked the sending workflow. This samples actual processes at the stop points and does not establish arbitrary descendant settlement.
* Eight separate [R6 overlays](../tool-r6/controls.py) exposed skipped preflight, execution after invalid validation, substituted postflight, stale XML, lost status, bypassed admission, premature success and early unlock. The [five additional overlays](omissions.py) reopened the same inode instead of retaining the description, consumed a changed generated registration, executed stale commands following failed configure, allowed a failed build to be retried, and ran the real Python report CLI after Go rejection. The second diagnostic and summary expose fallback even when status is identical. Comparisons require successful compilation and arrival at the affected branch. Independent nonblocking contenders checked exclusion before acknowledgment, after Make, inside admission and at publication.

## Preserved regressions

[Check records](evidence/checks.json) · [Command driver](checks.sh) · [Qualification attribution](qualification.md)

| Area | Observations |
| --- | --- |
| Module | [Vendored Go tests](evidence/go-all.txt), vet, gofmt and [race run](evidence/race.txt) passed. [Eight fuzz targets](evidence/fuzz.txt) ran for 15 seconds each with two workers. |
| Authentication and history | Four target input listings, two matching native builds, 100 diagnostic controls and 40 shared selection checks. Both pinned [v2 suites](evidence/history/v2.txt) passed 31 tests each on local Linux arm64 with networking disabled. [Historical comparisons](evidence/history/historical.json) retain 53 frozen, 87 policy, three retained, 34 inventory and 14 lazy controls. [Input changes](evidence/history/inputs.json), [omissions](evidence/history/omissions.json) and [R1 lifetime and omission probes](evidence/history/r1.json) passed. |
| Admission and replay | [128 direct observations](evidence/bare.json) matched sealed results exactly. Both summary-write failures behaved as required. All 35 R5 stage comparisons and the three-preset [transport control](evidence/preflight.json) passed. [23 R4 omissions](evidence/omissions.json) and [five R5 omissions](evidence/stage-omissions.json) were detected. |
| Ownership and limits | [97 lifecycle observations](evidence/lifecycle.json), [31 resource samples](evidence/resources.json) and [24 resource omissions](evidence/resource-omissions.json) passed. The highest recorded stress peak here was 716.36 MiB. This and the earlier 716–757 MiB observations are samples, with no process RSS guarantee. |
| Integration | Seventeen process-inventory tests on each of venv and direct CPython 3.12 and direct 3.15. Nine orchestration tests, five guard tests, six trial-owner tests, twelve workspace and two reference workspace tests and focused worker validation. |
| Repository | Format check and cache-only lint provision followed by full clang-tidy on 157 translation units passed. Actionlint, shell syntax, local links and whitespace checks passed. Clang-tidy reported existing warnings, including cleanup return values in target.cpp. The explicit root emitted a CMake warning about an absent default build directory. Compilation reported an existing signedness conversion warning in operands.cpp. |
| Applicability | Main passes. Both candidate suites retain their 13 inherited failures. The exact assertions, source deltas, protected evidence, structural and historical results are in the [assessment](evidence/qualification.json). No protected record or assertion was rewritten. |

## Corrections and limitations

The [initial Dev observation](evidence/first-rejection.json) failed because Apple's multi-link system compiler was checked as a private product. Its inventory was retained and the root left quarantined. The [next complete registration](evidence/prior-registration.json.gz) passed at `4693415`. Inspection found the ordinary nested test builds would inherit a reserved scratch path. The final implementation changes only the workflow and test registration from that revision. It uses separate physical job scratch and removes inherited memory-event destinations from those nested tests. All six registrations were repeated. The module, race, fuzz, direct admission and resource campaigns used `46934158c758522e03d2a5743c1ec3f656cba073`. Its Go inputs and worker bytes match the tested implementation exactly. Lint covered the same C++ sources at `a28b050`. The earlier historical readers use their own pinned revisions. The check ledger names the final worker and hashes the logs across these campaigns. The regression driver exits zero only for the expected failing suite exits followed by successful validators. The assessment separately checks every assertion.

The historical interpreter driver rejected a different revision as designed. Early review driver runs also encountered Python module name collisions, a job named like a quarantine marker and an edited shell driver during stage replay. Those attempts are excluded from positive counts. Rechecks use distinct job directories and pinned observer imports. Failures and raw digests are retained in the [records](evidence/checks.json). None of the controlled successes grants authority to execute or qualify a real application.

## Reproduction

1. Follow the [R6 offline preparation](../tool-r6/validation.md#reproduction). Keep Go 1.27.4, CMake/CTest 4.5.1, LLVM 23.1.5, Conan 2.34.0, the fixed Python environment and a private populated Conan cache. Use physical paths for fresh job-private `OUT` and `TMPDIR`. Export the R6 role paths, except `CURRENT` at `c2d0bf9`, `BASE` at `356a631`, and `W` and `DISPOSABLE` at the full tested commit above. Keep both detached and clean with a space in the disposable path. Only the latter may be mutated by the lifecycle campaign. Set `WORKER_REV` to the full tested SHA. Use the review checkout for the drivers and set `P=$D/tool-r7`. Keep Go offline, GOMAXPROCS and CMake build parallelism at two and yield to application work.
2. Run the comparison suites in the main and base checkouts with `python3.12 -B tests/differential/test_coverage.py -v` and `python3.12 -B tests/differential/test_qualification_evidence.py -v`. Save both streams using the names in [qualification](qualification.md). Use the original pinned role and cache inputs for the historical controls. For [the historical host replay](historical.sh), export `INPUT` as the R4 local directory with the verified Linux archive and denial script. The pinned image must already be local. Choose an ordinary `BUILD_ROOT` for lint and keep that variable local to the lint command. Keep independent trials serial within each workspace.
3. The following local commands use a fresh directory for each campaign and no hosted network or runner. Record the exit of each named campaign in the corresponding `$OUT/<name>.status` and its streams in `$OUT/<name>.log`. The regression step checks the expected failing suite exits separately.

```sh
set -eu
record_check() {
  label=$1
  shift
  code=0
  "$@" >"$OUT/$label.log" 2>&1 || code=$?
  echo "$code" >"$OUT/$label.status"
  return "$code"
}
export D="$PWD/docs/research/tooling-architecture"
export P="$D/tool-r7" R="$D/tool-r4" S="$D/tool-r5" L="$D/tool-r6" U="$D/tool-r6-1"
export HISTORY="$OUT/history/historical.json" A="$GO_ARCHIVE"
export PYTHONDONTWRITEBYTECODE=1 CMAKE_BUILD_PARALLEL_LEVEL=2 FORGE_LINT_JOBS=2
export R5_STAGE=1 R4_TEST_ROSETTA=1 GOMAXPROCS=2 CGO_ENABLED=0
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOPROXY=off GOSUMDB=off
mkdir "$OUT/history"
python3.12 -B "$R/history.py" reader "$OUT/history"
GOMODCACHE="$R1_CACHE" python3.12 -B "$R/history.py" prototype "$OUT/history"
record_check v2 sh "$P/historical.sh"
record_check graph "$VIRTUAL_ENV/bin/python" -B "$P/registration.py"
for check in go offline admission resource lifecycle stage session regression interpreter focused captures reuse live controls omissions boundaries measure
do
  record_check "$check" sh "$P/checks.sh" "$check"
done
record_check lint sh -ec 'make format-check && CACHE_ONLY=1 make provision PRESET=lint && make lint'
python3.12 -B "$P/assessment.py" >"$OUT/qualification.json"
python3.12 -B "$P/costs.py" >"$P/performance.md"
python3.12 -B "$P/records.py"
```

Run `shasum -a 256 -c SHA256SUMS` inside the published evidence directory. Original job-specific paths, file identities, clocks and run IDs will differ on replay.
