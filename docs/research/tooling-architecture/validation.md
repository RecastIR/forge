# Validation, observations and resource use

## Local observations

The baseline worktree was clean on macOS 26.7.3 (25G342), Darwin arm64. The developer shell's `python3` was 3.15.2. These checks used `python3.12` 3.12.16 and `go1.27.4 darwin/arm64`. Go used a private build cache, local toolchain, no proxy or workspace and `-p=2`. The [observation log](local-observations.json) contains all 30 measured commands, arguments, working directories, exits, unnormalized output hashes, wall/CPU seconds and maximum RSS. `{ROOT}` is the clean task checkout and `{TMP}` a fresh scratch directory. The successful history rerun used a separate checkout. Run the commands in order to reproduce the cache conditions.

For the duplicate-key control, create `{TMP}/bad/evidence.json` with these exact UTF-8 bytes and a final LF: `{"schema":"forge.shared-scalar.v2","schema":"contradiction"}`. Keep `{TMP}/missing` absent. Both launchers must diagnose `malformed evidence: duplicate or invalid JSON key schema` in the duplicate case. The binary's stderr is exactly that line plus LF.

The CONC.2a archive was verified at SHA-256 `3833ee364d011badef96ee21653110b4fc0d22471df6b63a6716876f05e6f5fa`, checked for regular-file/directory members and unpacked into a private directory using Python's data extraction filter. Replay read the recorded Linux evidence. The executable never ran the archived native binaries, the fixture compiler or a fresh capture. [Original producer and corpus](../shared-scalar-memory/evidence/README.md)

| Sequential local observation | Wall seconds in run order | Result and interpretation |
| --- | --- | --- |
| `go -C tools list -mod=readonly ./...` | 0.1711 | Five commands and one internal package. This primed discovery before the first compilation. |
| First `go -C tools build -mod=readonly -o … ./shared-scalar` | 2.7700 | 5,359,378-byte executable; 294,977,536 B reported maximum RSS. Build cost matters for one invocation. |
| Python 3.12 `-B -c pass` | 0.0147, 0.0183, 0.0178 | Interpreter launch only. |
| Python start, import and read/validate the lift inventory | 0.0231, 0.0250, 0.0271 | All three counted 27 cases. This measures the JSON inventory path, independently of native compilation and lift execution. |
| Prebuilt `shared-scalar validate` | 0.3610, 0.0361, 0.0374 | Identical report bytes; 500 records, evidence ACCEPTED, native BLOCKED, architecture CONDITIONAL. Peak 12,664,832 B across the three commands. |
| `go run ./shared-scalar validate`, interleaved after each binary run | 0.4332, 0.3111, 0.0986 | Identical successful stdout, empty stderr, exit 0. OS/file/cache state and background load were uncontrolled. These three pairs support a build-once experiment; they cannot establish CI savings or a Python-to-Go speedup. |
| Native requirement on Linux evidence; missing evidence; duplicate key | See raw commands | Both paths reject each case with exit 1. Native refusal prints the ordinary accepted/blocked JSON first. The direct binary emits its diagnostic; `go run` appends `exit status 1`. No output normalization was used to declare stderr equality. |

The 30 instrumented commands used **61.0190 summed wall seconds, 49.8582 user and 23.0988 system CPU seconds**. The largest command maximum RSS was **629,358,592 B** during the unsuccessful globally configured history trial. Darwin `wait4` supplied per-command resource usage, including what the OS attributes to waited children. This is not aggregate simultaneous memory. At the scratch checkpoint `du -sk cache capture output replay history.git` reported 85,104, 8,416, 5,236, 159,552 and 288 KiB respectively. These are local allocations, including caches and a disposable checkout. Source browsing, GitHub queries, indexing, review, publication and packaging are outside the 30-command aggregate. No new hosted allocation, qualification campaign, application build or prototype was used.

## Verification results

| Status | Command or evidence | Observed result |
| --- | --- | --- |
| Passed | `python3.12 -B docs/research/tooling-architecture/reproduce.py.txt` from Forge root | Rebuilt tables from immutable Git objects. 3,085 paths, 2,753 source/line references, 936 workflow keys, 43 embedded witnesses, 79 directly bound source paths, 144 archive/container rows and 1,953 archived code members. All 388 tracked Python/Go/shell paths have a specific component. |
| Passed | Same replay, pinned CI.5 inputs | Verified both archive SHA-256 values and the complete 97/17 member sets and hashes, exact successor inventory identity, previous/replacement digest pairs for 18 transitions and all 23 affected form digests. Verified 18/1/8 cases and 90/117/37 subtests. CMake declares 75/55/50 s with `RESOURCE_LOCK lift_cli` across the groups. Their 180 s sum bounds scheduled group execution per configuration. `compilation_scalability_summary` is serial with its separate 30 s watchdog. |
| Passed | `go -C tools test -count=1 ./internal/research ./shared-scalar` and `go -C tools vet ./internal/research ./shared-scalar` | Both packages passed; vet exited 0. These checks exercised the existing Go foundation. |
| Passed | `python3.12 -B tests/differential/test_qualification.py` | 76 tests passed. Corrected structural invocation `python3.12 -B tests/differential/qualification.py --structural-only --format text --base-ref 67db398bc3939d45ea206eb7a12df852a5bb76f8` exited 0 with the expected limits on execution evidence. An earlier `--output` invocation was rejected by argparse with exit 2. |
| Passed | `python3.12 -B tests/differential/test_differential.py NativeTests.test_signal_precedes_reap_on_success_and_failure NativeTests.test_darwin_descendants_settle_before_leader_reap NativeTests.test_darwin_exit_observation_does_not_reap NativeTests.test_cancellation_racing_reap_cannot_signal_released_group` | Four focused existing checks passed. Their mocked and local controls do not qualify a Go process owner. |
| Passed | Source-selected summary discovery, exact argv in `summary-count` | Loaded the nine modules selected by `test_summary.py` and counted 257 controls, with zero loader errors. Their full execution was not repeated for TOOL.0. |
| Passed after restoring history | `python3.12 -B docs/research/test_evidence_revisions.py` | Initial checkout reported 28 tests and 13 historical skips. Retrieved the five exact missing producer commits into an isolated bare repository. A trial with a process-wide Git alternate exposed history inside the intentional empty-repo control and failed one test. Running the same suite in its own baseline checkout with repository-local object sharing passed **28/28 with zero skips**. |
| Not run / outside host scope | New Linux/Windows or hosted macOS native producers, CMake build/format/lint/sanitizer runs, a Go race campaign | TOOL.0 changes analytical documentation only. Portable controls and supplemental replay do not establish native replacement behavior. Windows Job and Linux wait semantics were inspected from their implementations; no new native Windows/Linux execution took place. |
| Passed | Relative link/fragment check, component schema and decision-register inspection, process-stream comparison | All 57 relative document links and anchors in the package and newly added index entry resolved. All 66 records have the required fields. D01–D12 each occur once in the register. The three adverse comparisons matched the documented launcher-only stderr difference byte for byte. |
| Independently reviewed | Separate read-only inspection of the catalogue, tables, scoped replay and platform/qualification recommendations | Reviewer reproduced the tables, identified incorrect backing-storage and historical owner attribution, verified the native-target/Unicorn split, and checked retained/selected bindings. Review also identified the exact shared-scalar source sweep and stdout-before-native-refusal behavior. Corrected the attribution, trigger descriptions and pre-signal Darwin explanation and specified a pinned, workspace-independent TOOL.1 build. |

To reproduce the full-history setup in a disposable directory, start with a shared bare clone of the task checkout, fetch the five commits below into that bare clone, then make a local shared checkout from it at the pinned baseline. Run the test there with no global Git alternates. Keep the negative fixture's deliberately empty repository isolated.

```sh
git clone --bare --shared . "$scratch/history.git"
git -C "$scratch/history.git" fetch --no-tags --no-write-fetch-head https://github.com/RecastIR/forge.git \
  01621140a4d6a30aeb546656389457ddf51ca5d1 4f9a4838dce24fb40eddad5dd710de7f9a42a9dc \
  3208f7dc577832e926859eddbbc4d194c8906471 f7ec58865cad3f25041d1421a034e3ed77d4c001 \
  201b06c1ec80319f66cbe53f87746c676b4471e2
git clone --shared --no-checkout "$scratch/history.git" "$scratch/replay"
git -C "$scratch/replay" checkout --detach 67db398bc3939d45ea206eb7a12df852a5bb76f8
(cd "$scratch/replay" && python3.12 -B docs/research/test_evidence_revisions.py)
```

## Historical cost and publication boundary

- CI.5's retained paired Dev observation was 11.91 s original versus 11.87 s partitioned. Sanitize was 20.20 s versus 20.40 s. Both sides performed 528 direct launches. The groups preserved 244 subtest completions and their independent oracle calls. Those totals include interpreter start, instrumentation, native tools and cleanup. No basis emerges for trading away an oracle or increasing concurrency. [Original pairs and resource observations](../compilation-validation/ci5/README.md#paired-resource-observations)
- BUILD.0d retains each sample-specific performance decision. The original four summary samples were 26.7358, 13.8613, 16.0428 and 17.0148 s. The subsequent approved pair was 23.2187/26.5813 s. Later dispositions covered only 25.0718/15.3216 s and their 20.1967 s median for run 48565946312, and 20.9959/18.6750 s and 19.83545 s median for run 48582123207. Maintain the ≤15 s median target, <20 s individual target and mandatory 30 s watchdog. Retain historical timeouts and the unresolved runtime assertion within their original scopes. [Closure sample ledger](../compilation-validation/build0d/closure.md) · [Maintainer dispositions](../compilation-validation/build0d/maintainer-decisions.md) · [CI.5 historical failure](../compilation-validation/ci5/ordinary-48582123207.json)
- Run 48582123207 attempt 1 consumed 5,479 macOS and 6,427 all-platform job-seconds over 45m35s. It yielded incomplete Sanitize lift and missing producer evidence. For later run 48629001790, PR #99's original head was `754a5eafc2184eb171c93c915e2833afbe7a75ce`. Attempts 1 and 2 failed; attempt 3 completed successfully, including Dev, Sanitize and regression-gate. Those outcomes belong to #99's workflow. No producer identity or sample-specific allowance is transferred to TOOL.0. [Attempt 1](https://github.com/RecastIR/forge/actions/runs/48629001790/attempts/1) · [Attempt 2](https://github.com/RecastIR/forge/actions/runs/48629001790/attempts/2) · [Attempt 3](https://github.com/RecastIR/forge/actions/runs/48629001790/attempts/3)

## Acceptance publication

The original investigation and separate read-only review apply to the proposal at `517505191a05c2816062f45b5a479eb4cefcf1ed`. The acceptance update covers the documentation index, executive summary, decision register, BUILD.1-V reuse requirement and this publication record. The decision rows and numbered TOOL.1 requirements retain their reviewed wording. The acceptance check compared all 12 decision rows and five numbered TOOL.1 requirements byte for byte with the approved revision and resolved all 57 relative documentation links and anchors. Running `python3.12 -B docs/research/tooling-architecture/reproduce.py.txt` reproduced all seven tables and verified all 114 retained archive-member digests. PR #101 records the final publication identity. The documentation-scoped CI hold applies to this update. [Maintainer acceptance](https://github.com/RecastIR/forge/pull/101#issuecomment-7602064209) · [Documentation publication precedent](../architecture-integration/int2/integration-readiness.md#acceptance-by-dimension)

## TOOL.1 offline build and replay

The implementation started at `26a1a5cf0860b71ebe5c26213e073cd1571e7efa`,
tree `20c868f5664aab563207d02935b6e3525c357dc4`, with TOOL.0 integrated. Checks
used native Linux x86-64, Go `go1.27.4 linux/amd64`, GNU Make 4.4.1, Python
3.12.14, and CMake 3.31.6. The Go installation archive matched the release
checksum. The executable was a static Linux x86-64 ELF. Its inspected Go build
information recorded the existing module and command, `CGO_ENABLED=0`, and the
default `GOAMD64=v1`. The Darwin configurations and Linux arm64 remain untested
for this implementation. [Developer invocation](../../building.md#offline-shared-scalar-validation)

### Build and validation controls

`python3 -B tests/integration/test_tools_shared_scalar.py -v` covers first and
repeat builds, relative and absolute roots with spaces, inherited Go settings,
two concurrent native builds, and cleanup. Disposable source edits showed that
the target rebuilt a changed command, a compiler error preserved the previous
product, and the documented `&&` chain skipped that product after the failure.
Separate simulated failures exercised an unavailable compiler, wrong version,
partial output on compiler failure, and a reported success with an invalid
product. Path controls rejected tracked source paths, a symlink into a scanned
source directory, symlinks at the output directory or executable path, and an
unrelated existing file.

A separate build used an empty tool cache under a Linux seccomp filter inherited
by the build and its descendants. The filter denied socket creation, connection,
and `io_uring` setup. IPv4 and IPv6 probes confirmed denial before the pinned
build succeeded. An earlier traced build also succeeded with socket and
connection calls blocked. Ordinary `make`,
`make build`, and `make test` reached their existing missing-provisioning
diagnostic without invoking a Go sentinel. A runtime-only Debug configure,
build, and all eight CTest cases also passed without invoking it.

The two relevant Go packages passed `go test -mod=readonly -count=1` and
`go vet -mod=readonly`. `gofmt -l` over both packages reported no files. The
qualification suite passed 76 controls, and `qualification.py --structural-only`
passed against the inspected base. The structural run covered case definitions.
Full compiler builds and hosted checks remain separate from these local checks.

### Retained corpus comparison

The test checks the published hashes for the complete and incomplete Linux v2
archives before extraction. Both launchers reproduced the retained 500-record
JSON byte for byte (SHA-256
`a32411b1752b7bd6792027e56e59a1e5848f02227ad39501de6f9c6d849e3ca2`), with
evidence `ACCEPTED`, native `BLOCKED`, and architecture `CONDITIONAL`. Success
exited 0 with empty stderr. Native refusal printed the same report before the
diagnostic and exited 1. The merged-stream check confirmed the ordering.
Validation left the selected source inputs and evidence trees byte-identical.
[Original capture and expected report](../shared-scalar-memory/evidence/README.md#validate-current-v2-evidence)

| Control | Validator stderr, followed by LF |
| --- | --- |
| Missing evidence | `open <test directory>/missing/evidence.json: no such file or directory` |
| Malformed JSON | `malformed evidence: invalid character '!' looking for beginning of value` |
| Duplicate key | `malformed evidence: duplicate or invalid JSON key schema` |
| Changed source | `source inventory/digests differ from current experiment; historical evidence is inapplicable` |
| Changed artifact | `artifact inventory/digests differ; missing, changed, duplicate or unexpected artifacts` |
| Incomplete capture | `failed, incomplete or incompatible capture metadata` |
| Contradictory successful receipt | `missing, duplicate, failed or malformed command revision` |
| Native refusal | `native macOS ARM64 qualification is BLOCKED: native macOS ARM64 execution unavailable; these are supplemental host observations and cross-target lowering only` |

Each rejection exited 1. The incumbent stderr was exactly the application
stderr plus `exit status 1` and LF. The native-refusal case retained stdout,
and the other rejections had empty stdout. Set `FORGE_SHARED_SCALAR_TEST_LOGS`
to a new directory outside the evidence and source trees to retain raw streams
and exit statuses from a run.

### Local cost and qualification scope

| Observation | Wall seconds | CPU seconds | Peak RSS KiB |
| --- | ---: | ---: | ---: |
| First Make build, fresh Go cache | 11.8591 | 37.0323 | 247,264 |
| Repeat Make build, same cache | 0.3681 | 0.6117 | 97,952 |
| Warm direct validation, five samples | 0.0669 | 0.0729 | 9,564 |
| Warm incumbent validation, five samples | 0.1351 | 0.2281 | 26,816 |
| Direct startup with a missing `--evidence` argument, five samples | 0.0028 | 0.0025 | 8,576 |
| Offline build under seccomp, fresh Go cache | 9.9046 | 31.7520 | 262,264 |
| Six integration tests with their child commands | 49.6490 | 132.0591 | 276,940 |

The first and repeat builds produced identical 5,673,484-byte executables.
The tool cache occupied 56,232 KiB after the repeat. A separate cold `go build -x`
trace showed 121 compiler calls and one linker call. The warm trace showed
neither. Warm validation samples alternated launchers after one warm-up each.
The table gives medians for sampled wall and CPU times and the maximum
per-command RSS from `wait4`. CPU includes user and system time. Filesystem
cache state and background load were uncontrolled. The startup control ends
before evidence parsing, and the full direct run includes parsing, digest
checks, and validation.

The dynamic shared-scalar inventory matched all 21 base and captured paths,
sizes, and digests. The five changed paths are outside the retained source
inventories and the declared ordinary observation bindings. CI's existing
Make calls retain their recipes. Workflow and producer inputs, the CI.5 test
groups and watchdogs, and the regression gate retain their existing definitions.
The added test is a standalone local integration check. No observation
successor or new native producer campaign is required by this change.
[Observation bindings](contract-bindings.tsv) · [CI.5 budgets](../compilation-validation/ci5/README.md#budget-and-scheduling-review)

Opening a draft against `main` starts ordinary Forge CI, including its macOS
Dev, Sanitize, and presets jobs and `regression-gate`. Reserve that allocation
with the maintainer alongside A1.1 before opening the draft. The next bounded
tooling task is TOOL.2a's native JUnit reader corpus. Freeze its positive and
adverse inputs with the Python reader as the authority.
[TOOL.2a scope](roadmap.md#dependency-aware-roadmap-and-delivery-slots)
