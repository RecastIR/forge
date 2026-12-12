# TOOL.R5 · Completed native CTest operations

**Opt-in Darwin arm64 shadow only.** [Validation and source applicability](validation.md) · [Cost and memory](performance.md) · [R1 decisions](../tool-r1/decisions.md) · [R4 acceptance](../tool-r4/README.md#maintainer-acceptance)

The [stage owner](../../../../tools/internal/cteststage/run.go) consumes completed observations. A caller identifies the run, supplies the original preflight capture and associates a newly completed report with it. One verified process sequences the applicable stages, calls [R4 admission](../../../../tools/internal/ctestadmission/admit.go) in process and publishes the results. Nothing from a report becomes a command. There is no worker pool, second gate, transfer of parsed facts or new operational Python dependency.

## Maintainer acceptance

On December 12, 2026, the maintainer accepted [TOOL.R5 at `d2c3433522781a109201f4e285bf4279c01e9ca3`](https://github.com/RecastIR/forge/commit/d2c3433522781a109201f4e285bf4279c01e9ca3) as the reviewed Go operation-owner candidate for **completed-stage replay only**. Acceptance covers typed configuration, evidence binding, sequential in-process R4 admission, shared publication, failure propagation and the protected lifetime of one sealed operation.

The maintainer accepted the [stage compatibility differences](validation.md#stage-evidence) and [measured performance and resource costs](performance.md). Preserve the [R4 XML and JSON ceilings](../tool-r4/README.md#maintainer-acceptance) and process one report at a time without carrying report facts into the next admission. The measured 756.59 MiB stress peak is a local observation. No further parser or launcher optimization is authorized.

Acceptance includes the [A2.1 reconciliation](validation.md#reviewed-revisions) and [377-path prospective assessment](validation.md#qualification-applicability). Preserve all 13 inherited assertion failures and their original assertions. Track [interpreter registration](validation.md#interpreter-registration-corrective-obligation) separately with exact lexical command binding.

Replay establishes neither live execution provenance nor guest-process settlement. It confers no production admission or qualification. Python and the independent verification owners retain authority. Keep [draft PR #120](https://github.com/RecastIR/forge/pull/120) unmerged. No authority transition, hosted allocation, successor activation or merge into main is authorized.

## Ownership today and in replay

| Responsibility | Active owner | R5 shadow and remaining handoff |
| --- | --- | --- |
| Job and preset selection | [CI](../../../../.github/workflows/ci.yml), [matched hosts](../../../../.github/workflows/bench-native.yml), [native](../../../../.github/actions/native-test/action.yml) and [presets](../../../../.github/actions/presets-quality/action.yml) actions, local [launcher](../../../../tools/test-forge.sh) | Validate one named scope. Local `--native` runs Dev then Sanitize after formatting and lint. Independent CI jobs retain their own scopes, provisioning, layout checks and artifact uploads |
| Root, workers and run | Shell resolves `BUILD_ROOT` against the repo, defaults to `build` and inherits `FORGE_TEST_RUN_ID` or calls Python for a UUID. Actions set worker defaults | [Config](../../../../tools/internal/cteststage/config.go) requires the original absolute root and explicit ID, checks shared identity and worker bounds. `RunIdentity` can inherit or generate a v4 UUID for fresh controls only |
| Environment and Make transport | Shell, setup actions and Make | Model preset gate, timing, local or supplied memory capture, matched timeout, Release cache and exact arguments. No local capture directory or child is created by replay |
| Lock, Conan, configure, build, CTest | Make and [cmake/workflow.py](../../../../cmake/workflow.py) | Consume observed outcomes and nested timings. The external owner still runs and settles every child |
| Registration | Workflow acquires CTest JSON and [native_oracles.py](../../../../tools/native_oracles.py) checks and retains it | Reuse `Selection.ValidateConfigured` with the producer directory, fixed suite, lift groups, process commands and fixture constraints. Keep the original bytes |
| Freshness | Shell refuses unsettled trees and removes previous XML before Make | Reject marker, absent binding or mismatched bytes. Work on private copies. Only the producer can establish that a capture preceded execution and that the report is new |
| Completion, admission and diagnostics | Shell invokes Python after Make, including diagnostic inspection of failed native runs | `Owner.Run` calls `Selection.AdmitBound` once per eligible report. [Shared publication](../../../../tools/internal/ctestpublish/publish.go) renders R4 notes and errors. Failed native runs have an inspection result and no oracle result |
| Timing and outcomes | Workflow writes nested timings. Shell `stage` records exit, summary and GitHub outputs | Replay the observed nested prefix, then publish the enclosing result and applicable oracle outcome. Keep independent stages in the caller |
| Release, Xcode and layout | Python creates the filter. The presets shell handles provisioning results, Release, Xcode Debug, Release build, conditional CTest and layout | Check the supplied filter against the reviewed order. Return one Release result to the outer aggregate. Leave all other branches and lint unchanged |
| Lifetime | R4 sealed job owner and caller for tooling. A1.EXEC.1 and BUILD.1-V for guest processes | Hold the verified session lock across the entire operation. Only the caller retires the session. No inference of guest settlement |
| Independent evidence | Python producer record and verification, references, matched-host checks, [trial owner](../../../../tools/qualify-native-ctest.py) and aggregate qualification | No role. Replay cannot authorize a producer or change an observation contract |

The candidate covers the completed-stage shell decisions, Python report processing and outcome rendering. **No active Python responsibility has been retired.** Existing run setup, Release filter, preflight, native and fixture execution, admission and all independent evidence paths keep their existing owners.

## Sealed invocation

Follow the [job protocol](../tool-r3/README.md#job-protocol) through establishment at the exact reviewed revision, using the [R4 trust boundary](../tool-r4/lifecycle.md). Keep the entry, job and capability in trusted caller storage. Run in the clean, physical, detached checkout. Use a new private area outside it for each replay. Never direct shadow output to an active workflow file.

The following replaces the example consumption and retirement commands. `DIR` is a physical directory of **copies**, `DEST` a separate empty directory and `COMPLETIONS` the caller's observation file. Set `RUN_ID` to the original identity. Choose `dev`, `sanitize`, `release` or `native`. The latter consumes the Dev and Sanitize observations in order.

```sh
rc=0
FORGE_TEST_RUN_ID="$RUN_ID" GITHUB_OUTPUT="$DEST/output" \
GITHUB_STEP_SUMMARY="$DEST/summary" FORGE_CI_TIMING_FILE="$DEST/presets.tsv" \
"$entry" run "$job" "$owner" "$session" "$receipt" -- \
  --replay-stage --scope "$SCOPE" --run-id "$RUN_ID" --evidence "$DIR" \
  < "$COMPLETIONS" || rc=$?
"$entry" retire "$job" "$owner" "$session" "$receipt" || exit "$?"
git worktree unlock "$WORKTREE" || exit "$?"
exit "$rc"
```

Wait for all consumers first. Record both statuses if retirement fails, preserve the reserved job and investigate before unlocking or removing it. Follow the job protocol for disposal. No compiler, Git or project Python interpreter is needed by the protected consumption command.

### Trusted inputs

* Supply one JSON array on stdin, at most 1 MiB. Unknown fields, duplicate members, malformed numbers and trailing documents fail. See [Completion](../../../../tools/internal/cteststage/config.go) and [observed arrays](evidence/stage-session.json) under `corpus[].input`. Wrap a single input object in an array. The [research fixture](stages.py) prepares standalone arrays from authenticated archives.
* Each row carries `preset`, `run_id`, `build_root`, `make_exit` (0–255) and `steps`. The steps are the observed configure, build and CTest prefix, each with numeric `seconds` and integer `exit`. Only the last observed step may fail. Successful Make requires all three observations. An incomplete failed run may omit steps. A single Dev row can describe a failed native prefix. A successful pair requires both rows.
* Place `required-tests.xml` and `inventory.json` under `DIR/<preset>/`. The lower-case SHA-256 fields `report_sha256` and `preflight_sha256` must come from the trusted completion and original capture respectively. Absence means unavailable. A new listing or a digest computed from leftover files cannot supply that provenance. Copy any `guest-process.active` marker too. The worker checks its bounded snapshots before using them and binds the configured fixtures to `build_root/preset`. Earlier failures retain R4's lazy inventory precedence.
* The caller must authenticate the observations separately. Someone able to replace both observations and files can describe another operation. A sealed executable authenticates code and policy only. Keep replay storage private, stable, free of aliases and separate from the checkout and sealed job.
* Optional `stdout` carries captured text. Optional `make_args` includes `make` itself and must exactly match the expected vector when present. The required Release-only `release_filter` comes from `python3 -B tools/native_oracles.py --suite release --ctest-regex`. Make consumes one doubled terminal dollar. Both output limits remain 1,048,576 bytes. Spaces and Unicode survive. Unsafe quoting in the modeled path is refused.
* An inherited run ID must agree. `CTEST_PARALLEL_LEVEL` defaults to 1 when empty and accepts canonical decimal 1–2147483647. The ordinary action uses its override or Dev 3 and Sanitize 2. `FORGE_MACOS_TOOLCHAIN=matched` adds the native 900-second timeout. Native inherits `FORGE_MEMORY_EVENT_EVIDENCE` and `FORGE_MEMORY_EVENT_CONFIGURATION` or models a local preset capture. Release clears both and scopes `FORGE_PRESET_CCACHE` to its launcher in `CMAKE_ARGS`. These are descriptions of the external invocation, never inputs to a command interpreter.
* Use distinct absolute destinations. Native creates a new `stages.tsv` in each preset's replay directory exclusively. Release appends to the caller's optional `FORGE_CI_TIMING_FILE`. `GITHUB_OUTPUT` and `GITHUB_STEP_SUMMARY` are optional. Unset them when unnecessary. Never reuse an old timing file as a native output.

### Results and failures

The nested rows preserve one decimal place, the stage rows whole seconds and the TSV columns `stage`, `seconds` and `exit_code`. Outer clocks measure replay. Native records `debug` then `dev_oracles`, followed where applicable by `sanitize` then `sanitize_oracles`. A failed Make keeps its own exit even if inspection passes, fails or cannot write. If Make reports success despite a failed terminal step, that step fails the operation. A negative signal status maps to 128 plus the signal. Processing stops at the first failed native stage.

Release returns immediately on Make failure and never runs diagnostic admission on that path. Otherwise its single `release` result includes admission. An outer presets caller converts a failure to aggregate 1 and continues eligible independent work. The [controlled replay](validation.md) checks this composition.

R4 policy rejection or failed summary publication returns 1, bad input 2, report access or limits 3, XML failure 4 and diagnostic I/O failure 5. The launcher rejects an incompatible operation with 70. The owner records the first stage publication error and returns 5 if otherwise successful. A prior failure survives. Partial output, including success records already accepted by a destination, can remain. Check the final status before consuming any output. Preserve input and diagnostic bytes on every exit.

Before a completed request arrives, normal signal disposition applies. During processing, interrupt or termination cancels the operation at stage boundaries and between XML tokens. Cancellation observed before oracle publication yields 130 absent an earlier failure. It cannot undo a completed stage or forcibly interrupt a blocked filesystem call. The external process owner remains responsible for waiting and cleanup.

## Proposed next review

Scope TOOL.R6 to the preflight and execution handoff. Keep the existing lock and provisioning owners until their own review. Under the lock, refuse unsettled roots, clear the prior report, capture the actual filtered CTest registration, call `ValidateConfigured`, retain and bind those exact bytes before execution, then observe the real argv, environment, completion and report under the same root and run. Test interruptions, ownership transfer and settlement independently of the tooling lock. Keep Release filter generation and independent gates separate.

Only after fresh qualification and an explicit cutover decision should a caller switch a complete responsibility and remove the corresponding Python path. Do not install concurrent authoritative gates. Review the [interpreter discrepancy](validation.md#sanitize-interpreter-identity) independently before attempting active conversion.
