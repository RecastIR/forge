# Windows and Wine reference-process reliability (CI.4)

## Status and scope

**Status: blocked on a fixture decision.** The Windows reference stall now has a **confirmed root cause, and it lies in Forge's reference programs, not in the host.** Removing it changes those programs and their reviewed qualification contracts, so it needs a separately reviewed change ([Remaining obligations](#remaining-obligations)). Until that lands, `regression-gate` stays exposed to the stall. Its pull request is left unmerged.

On the latest head, the gate was also red for an unrelated reason. The BUILD.0 test `compilation_scalability_summary` timed out at its 30 s limit on hosted macOS runners ([Limits](#limits)).

**CI.4a (observer correctness and evidence hardening).** A review found that the observer itself could report misleading results. CI.4a corrects that without changing the reference programs:
- expected outcomes come from the repository's pinned observations;
- cleanup must be confirmed before a launch counts;
- captured locations are bound to exact module builds;
- Wine attributions need positive evidence;
- expiring artifacts are preserved as text.

Statements that overreached are corrected in place below. Each correction quotes its original in [corrections.json](reference-process-reliability/corrections.json), and the historical ledgers are unchanged. See [CI.4a](#ci4a-observer-correctness-and-evidence).

**What this change does.** It adds lifecycle observation that survives cleanup, corrects five observer defects, and makes every reference-process failure attributable. It does not:
- retry;
- extend a deadline;
- make a job optional;
- change an expected output;
- accept a late exit.

**Revisions.**
- **Audited `main`:** [`4726d08f9c27431ac1067423f9a8346ac30bc6c6`](https://github.com/RecastIR/forge/commit/4726d08f9c27431ac1067423f9a8346ac30bc6c6) (BUILD.0, #63).
- **Integrated `main`:** the branch later merged [`20b0d8d984ec8a35e253c034d59194d252bf93bb`](https://github.com/RecastIR/forge/commit/20b0d8d984ec8a35e253c034d59194d252bf93bb).
- **Hosted reproduction runs:** [48059787128](https://github.com/RecastIR/forge/actions/runs/48059787128), [48067679308](https://github.com/RecastIR/forge/actions/runs/48067679308), [48071604566](https://github.com/RecastIR/forge/actions/runs/48071604566) and [48079750023](https://github.com/RecastIR/forge/actions/runs/48079750023). The revision of each run is recorded in [reproductions.json](reference-process-reliability/reproductions.json).
- **Measured executables:** every run measured the same executable manifest (`SHA256SUMS` digest `6930c930…f5ed`) as the 2026-12-08 incidents.

**Result in brief.**

- **Windows root cause (confirmed).** Every Windows incident executable (I1–I3, I5–I7) ends by **returning from a raw `/entry` point**, and each loads `msvcrt.dll`.
  - Returning from the entry point exits only the main thread (`BaseThreadInitThunk` → `RtlExitUserThread`). The process ends only when its last thread exits.
  - If a loader thread-pool worker is still alive at that moment, the process stays alive.
  - Every stalled guest shows exactly that state: the main thread is gone and one `ntdll!TppWorkerThread` waits idle in `ntdll!NtWaitForWorkViaWorkerFactory`. This holds for all 94 retained lifecycle snapshots and all 90 readable minidumps, on idle and loaded hosts, including those of the returning `msvcrt.dll` probe.
  - Process exit never starts, so msvcrt's detach-time flush never runs. That is I3's missing tail.
- **Controlled experiment.** The probes ran under four busy-loop processes, with both launchers:

  | Probe | How it ends | Stalled |
  | --- | --- | --- |
  | Imports `msvcrt.dll` | returns from its entry point | **29 of 29** |
  | Imports `msvcrt.dll` | `ExitProcess(42)` | 0 of 29 |
  | No imports | returns from its entry point | 0 of 29 |
- **Idle-host rate.** On six fresh idle VMs, 31 of 680,720 launches stalled (about 4.6 × 10⁻⁵), across seven of the eight fixture labels. The eighth, `stream-11-file`, stalled under load. The launcher makes no difference: 17 of 365,288 with the pre-CI.4 launcher, 14 of 315,432 instrumented. The instrumentation does not cause the stall.
- **Wine (I4).** A separate class, **reproduced** once in 14,334 launches. Its root cause is unresolved. The capture parent now publishes a checked `failure` record before every nonzero exit and reports on stderr when it cannot. A recurrence with a valid record or such a report is attributed to the parent. Without one it stays unresolved, and Wine is named only on independent positive evidence (C13).
- **Observer defects corrected.** Five were demonstrated, in source or on hosted Windows. None causes an incident:
  - `amsg-exit/capture.c` waited for exit before draining.
  - The Python launcher owned no descendants and drained without bound after a kill.
  - Several harnesses lost operational diagnostics.
  - Job cleanup trusted an emptied job list.
  - A failed minidump left an empty file.

## Method

1. **CI record.** The GitHub API listed every attempt of the Windows reference jobs in runs created from 2026-11-15 to 2026-12-08 11:34 UTC: 925 attempts with a recorded runner image. Each failed attempt's log was scanned for timeout, observer and capture-parent signatures. [ci-scan.json](reference-process-reliability/ci-scan.json)
2. **Incident ledger.** Each incident records run, attempt, job, full head revision, runner image and the executable manifest it measured. It also records the expected completion, the actual and missing observations, candidate mechanisms, and its reproduction and root-cause status. The manifests were read from each run's retained `executable-reference-inputs` artifact. [incidents.json](reference-process-reliability/incidents.json)
3. **Source audit** of the four launch paths: CPython `subprocess.run`, `amsg-exit/capture.c`, the Wine capture parent and the `Windows*` integration classes. It establishes the six completion conditions [below](#lifecycle-and-ownership).
4. **Instrumentation and reproduction** on hosted runners. Every attempt is retained, including setup faults, with job durations against the agreed 300 runner-minute budget. [reproductions.json](reference-process-reliability/reproductions.json)

[`validate_evidence.py`](reference-process-reliability/validate_evidence.py) recomputes every count in the ledgers from the retained files. Its mutation tests run in CTest as `reference_reliability_evidence`.

## Incidents

| ID | Backend | Signature | Evidence the original run retained | Reproduction |
| --- | --- | --- | --- | --- |
| I1 | Windows, C observer | amsg `unused-console-pipe`: launcher exit 2 | The label took 12.15 s against about 0.15 s for every other label; 12 s is the observer's exit wait. No stderr. | Reproduced |
| I2 | Windows, Python | CRT stream case 47 (pipe) timed out after 20 s, on PRs and on `main` push 47963032129 | `TimeoutExpired` from `_communicate`: neither pipe reached EOF. No bytes. | Reproduced |
| I3 | Windows, Python | CRT stream case 11 (file) timed out after 20 s | All five 96-byte records and the final `#\|` marker. **The 4097 bytes msvcrt flushes at `DLL_PROCESS_DETACH` are absent.** | Reproduced (under load) |
| I4 | Wine | Capture parent exit 1, empty stderr, before readiness (case 24 pipe; earlier cases 04 and 19) | 9 ms after case 23. Every exit-1 path in `capture.c` wrote to stderr. | Reproduced |
| I5 | Windows, Python (MSVC oracle) | Math oracle timed out after 20 s | None: `matherr.py` retained nothing. | Class |
| I6 | Windows, C observer | marker-control: `child did not terminate failed 0` | `launcher-stderr.bin`. The `0` is `GetLastError()` read after `WAIT_TIMEOUT` and carries no information. | Reproduced |
| I7 | Windows, Python | `executable-dynamic-tls.exe` timed out after 10 s on `main` push 48049064852 | None. | Reproduced |

- **Reproduced:** the incident's own executable, with its arguments and redirection, stalled with the same signature in a hosted reproduction arm. For I1 and I6 that arm used the Python launcher instead of the C observer.
- **Class:** only another executable with the same exit pattern was repeated (I5's MSVC oracle was not).
- **Root cause:** confirmed for all six Windows incidents ([Findings](#findings)) and unresolved for I4. Job IDs are in [incidents.json](reference-process-reliability/incidents.json).

**Correction to the earlier I3 description.** The BUILD.0 retention notes and the CI.4 plan called the case-11 output complete. It is not: the detach-time tail is missing. I3's own record holds no thread state. It shares the confirmed cause's exit pattern, and under that cause the stall lies before process termination: the entry point returned after `_cexit()` and a loader worker kept the process alive, so process exit and msvcrt's detach flush never started (C10).

**Correction to the I4 inference.** `CaptureParentFailure` quotes the stderr the launcher captured. In file mode that is always empty, because the stream goes to the file. I4's CI failure was the pipe run (traceback line 155, `capture_output=True`), so its empty stderr is genuine. The reproduced event was a file run, so its stderr is unknown. The reproduction driver now keeps the redirected stderr tail of a failed launch.

**Related, not reproduced:** `Windows loader startup failure (0x0000054f)` (`ERROR_INTERNAL_ERROR`) from the capture parent itself, in runs 47961851754 and 47995804738. It is recorded with I4 but is a capture-parent report, not a silent exit.

## Lifecycle and ownership

A reference observation is complete only when six conditions hold, in this order:

| Condition | Owner | Borrowers | Before CI.4 | After CI.4 |
| --- | --- | --- | --- | --- |
| 1. Guest execution | Guest process | — | Unobserved | Thread states, wait reasons and RIPs at the deadline |
| 2. Guest termination | Observer, through the process handle | — | `subprocess.run` / `WaitForSingleObject` | Timestamped `exited` observation, separate from EOF |
| 3. Stream drain | Observer, through the pipe read ends | Reader threads (descriptor), guest and descendants (inherited write ends) | `communicate()` after exit | Per-stream reader threads with EOF timestamps |
| 4. Exit-status collection | Observer, through the process handle | — | After drain | After both 2 and 3; absent status is recorded as absent |
| 5. Descendant cleanup | Python: no owner. C observer: none. Wine: `docker --init` | — | Only the direct child was killed | A Job object with `KILL_ON_JOB_CLOSE` (POSIX: a process group). Every exit path terminates and closes it. |
| 6. Capture publication | Harness | — | Observation files written after success | A lifecycle or capture-failure record is also written on failure |

What the audit established:

- **CPython on Windows.** On timeout, `subprocess.run` kills only the direct child and then calls `communicate()` again without a deadline. A descendant that kept an inherited pipe would hang the harness forever. In every Windows incident the second `communicate()` returned, so no descendant held a pipe there; the direct guest is the process that did not finish. The observer now bounds that drain and owns descendants.
- **`amsg-exit/capture.c`.** It waited 12 s for exit and only then read the pipes. A child that writes more than a pipe buffer blocks, and the observer reports it as "did not terminate". The amsg guests write only a few bytes, so this defect cannot explain I1 or I6. It is corrected because it is a demonstrated contract violation. After a timeout the observer also read `GetLastError()`, which `WAIT_TIMEOUT` does not set.
- **Wine capture parent.** Every failure path wrote only to stderr, which a lost stream or a file redirection hides. Wine's own failures below the parent also exit with status 1. The two were therefore indistinguishable.

The observer itself follows the [ownership guide](../cpp-style.md#ownership-and-borrowed-storage) for host resources:
- **Guest start.** The guest is created suspended and assigned to the job before it runs. If assignment fails, the job handle is closed before the process is killed directly; an empty job's termination would have left the suspended guest alive.
- **Pipe ends.** The parent pipe ends are closed on every exit, except one still used by a blocked reader. That one is recorded as `eof-unobserved-after-cleanup` and kept, because closing a descriptor under a blocked read would let its number be reused.

## Findings

**Confirmed:**

1. **The Windows incident class has one root cause: the reference programs end by returning from their entry point.** The full record is in [incidents.json](reference-process-reliability/incidents.json) (`root_cause_evidence`).
   - **Programs:** every incident executable is linked with `/nodefaultlib` and a custom `/entry`, loads `msvcrt.dll`, and returns 42 from its entry point:
     - `crt-amsg-exit.s`, `crt-matherr.s` and `executable-dynamic-tls.s` with `retq`;
     - `crt-stream-reference.c` after `_cexit()`;
     - the MSVC oracle `matherr.c`.
   - **Windows semantics:** returning from the entry point exits the main thread, not the process. The process ends when its last thread exits.
   - **Stalled state:** all 94 retained lifecycle snapshots and all 90 readable minidumps of stalled guests show the main thread gone and a single idle loader worker:
     - `ntdll!NtWaitForWorkViaWorkerFactory+0x14`
     - ← `ntdll!TppWorkerThread+0x2df`
     - ← `kernel32!BaseThreadInitThunk`
     - ← `ntdll!RtlUserThreadStart`

     Symbols were resolved from Microsoft's public PDB for `ntdll.dll` 10.0.20348.5866 ([symbols.json](reference-process-reliability/reproductions/48067679308/reliability-windows-isolated-instrumented-1-a1/symbols.json)).
   - **Causal test:** a paired probe that differs only in `return 42` versus `ExitProcess(42)` turns the stall on and off. Under load: 29 of 29 against 0 of 29, identical for both launchers. A probe with no DLL to load does not stall when it returns, which locates the condition in the loader's worker threads.
   - **Idle hosts:** attribution of the idle-host stalls rests on the identical signature and on the shared exit pattern. Load only raises their frequency, from about 4.6 × 10⁻⁵ to 1 per launch.
2. **The fixture observations are therefore timing-dependent on Windows.** A fixture's reference status of 42 is observed only when the main thread happens to be the last thread. The expected values themselves are not wrong. The reference program does not guarantee that the process terminates at all.
3. **Neither the input bytes nor the observer causes the stall.** Every run measured the same executable manifest, and the pre-CI.4 and instrumented launchers stall at the same rate: 17/365,288 and 14/315,432 on idle hosts, and 32/32 and 32/32 fixture launches under load.
4. **I4 is reproducible and independent of the Windows class.**
5. **The five observer defects existed and are corrected**, each with a regression test ([Corrections](#corrections)).

**Unresolved:**

- **Idle-worker lifetime.** Why an idle loader worker does not retire for at least 50 s after the entry point returns. This is internal to `ntdll` and does not affect the fix.
- **Day-to-day rate.** Why the CI rate varies from day to day (1 of 54 jobs on 2026-12-07; 13 of 38 on 2026-12-08). The suite arm stalled in 4 of 9 repetitions in the morning and 0 of 9 in the afternoon. The condition is a race, so host timing changes its frequency.
- **I4's origin.** A recurrence with the capture parent's `failure` record will show whether the parent reported the failure.

**Rejected responses.**
- **Raising a timeout:** no measured stall ended, through diagnostic windows that reached at least 50 s after the entry point returned. Whether a stall ever ends is not established (C14).
- **Accepting a guest whose main thread returned:** that would report an unterminated process as success.
- **Host security changes:** the stall reproduces with Defender real-time protection reported off, on an idle host.

## Remaining obligations

The fix belongs to the reference programs, and it needs review because it changes reviewed evidence. Two directions are available:

1. **End every reference program through process exit.** Replace a return from the entry point with `ExitProcess(status)` or msvcrt `exit(status)`. This applies to the fixtures under `tests/fixtures/` and the MSVC oracles (`matherr.c`, `dynamic-tls.c`, `critical-section.c`).
   - The change alters executable bytes and the manifest, and it requires CPU.3b observation-contract transitions for every affected case.
   - Cases that deliberately exercise a returning entry point keep that coverage only with a defined reference: for example, `crt-stream-reference.c` mode 17, and the amsg "control returns 42" path.
   - The `windows-load` arm is the acceptance test. With the program changed, the fixtures should complete under load as `probe-msvcrt` does.
2. **Keep the programs and make the reference process deterministic.** For example, prevent loader worker threads for these images. This is a host or registry configuration: it would need approval as a system-setting change, and its effect on observed semantics would need its own qualification. It has not been evaluated.

Forge's own runtime should also be checked for how it models a returning entry point. Windows exits only the thread, so modelling that return as process exit would diverge from the reference. [CI.4c](entry-lifecycle-semantics.md) takes up this obligation.

## Corrections

| Defect | Fix | Regression test (fails before, passes after) |
| --- | --- | --- |
| No descendant ownership; unbounded drain after a kill (Python) | [`lifecycle.py`](../../tests/differential/reference/lifecycle.py): Job object or process group, bounded cleanup and drain. `crt_streams.launch` and the `Windows*` classes use it. | `test_lifecycle.py`: `Deadlines.test_parent_exit_with_inherited_pipe_is_attributed`, `Deadlines.test_timeout_cleanup_terminates_surviving_descendants`, `Completion.test_descendants_left_after_completion_are_terminated` |
| A timeout collapsed exit, EOF and cleanup into one exception | Phases and timestamps in `forge.reference-lifecycle.v1`; `LifecycleTimeout` still raises `TimeoutExpired` | `Deadlines.*` (all three phases), `test_late_termination_stays_a_failure` |
| Failed job assignment left a suspended guest | Close the job before direct termination | `WindowsSnapshot.test_failed_job_assignment_kills_the_suspended_guest` (Windows CI) |
| Observer pipe ends were never closed | Release on every exit, except an end still in use | No dedicated regression test. Checked manually: the lifecycle tests under `python3 -X dev` report no `ResourceWarning` |
| amsg observer waited before draining | Concurrent drain threads; bounded post-exit stream wait | amsg sweep on Windows (the existing 294-launch stage) |
| amsg observer diagnostics were ambiguous | `lifecycle.txt` (wait, elapsed, termination, post-termination wait); statuses 2/3/64; retained | `test_amsg_exit.py` retention |
| Capture-parent failures were unattributable | A `failure` record plus categorized statuses. The loader report keeps exit 1 and its text. | `wine_capture_contract.py` under the pinned image (`test_wine.py`); `test_lifecycle.CaptureParentAttribution` |
| Job cleanup reported survivors from the job list, which drops a terminating member before its handle is signalled (found by the new tests on hosted Windows) | Wait on member handles opened before termination | `JobCleanup.test_an_emptied_job_list_does_not_confirm_termination` (every platform); `Completion.test_descendants_left_after_completion_are_terminated` and `Deadlines.test_parent_exit_with_inherited_pipe_is_attributed` (Windows CI) |
| A failed minidump left an empty `.dmp`, which the symbolizer then tried to load (15 of 45 in run 48067679308) | Remove the file and record the error | `WindowsSnapshot.test_failed_dump_leaves_no_file` (Windows CI) |
| Timeout evidence lost in `matherr.py`, `dynamic_tls.py` and the `Windows*` classes | Shared lifecycle retention to `FORGE_LIFECYCLE_EVIDENCE`; attempt-specific artifacts | `Retention.*`; gate tests below |

The gate is unchanged. A new negative control shows that every Windows and Wine reference stage reported as `failure`, `cancelled` or `skipped` fails `regression-gate`, even when its job reports success (`test_coverage.py`). The existing fail-closed tests still cover jobs that are missing, failed or have incomplete stage outputs.

The Windows verification sequence moved unchanged into [`tools/verify-windows-references.sh`](../../tools/verify-windows-references.sh), so the reproduction workflow runs the CI stages rather than a copy.

**Qualification-contract transition.** CPU.3b binds the ADD and SHR ordinary observation contracts to exact digests of `tests/CMakeLists.txt` and the Wine capture parent, and this change modifies both. Following the [documented procedure](../instruction-qualification-implementation.md), `.v2` successors carry the new digests. The `.v1` contracts are retained unchanged and inactive. The transitions and their reasons are recorded in `qualification-baseline.json`, which requires code-owner review. A successful capture writes the same records and streams as before. Fresh ordinary evidence is still required for `.v2`.

CI.4a changes the same two files again: the capture parent's failure-record publication and the symbolizer test registration. `.v3` successors carry the new digests, and `.v1` and `.v2` stay unchanged and inactive. The baseline records a `v2→v3` step and the net `v1→v3` transition that the validator compares against `main`, with matching per-form records. Only a capture-parent failure path changed. Native qualification of the changed parent (fresh Debug and Release ordinary evidence from the pinned Wine image) is **outstanding**.

**BUILD.0 evidence check.** At the start of CI.4, `main` failed `quality-linux` because the BUILD.0 capture revisions were not in its history. This branch fixed it in [`f9fc02f558ab7a5e9ebed51092726b6dc239b490`](https://github.com/RecastIR/forge/commit/f9fc02f558ab7a5e9ebed51092726b6dc239b490). `main` then fixed it independently in `c75ee7f` (#68) by fetching the four exact revisions. The merge keeps `main`'s fix, so this change carries no BUILD.0 edits.

## Qualification

[Reproduction workflow](../../.github/workflows/reference-reliability.yml). It uses Windows and Ubuntu runners only, and job timeouts bound each arm. Every run measured executable manifest `6930c930…f5ed`.

| Run / arm | Launcher | Launches or repetitions | Failures | Notes |
| --- | --- | --- | --- | --- |
| 48059787128 `windows-suite` ×3 VMs | Instrumented | 9 suite repetitions | 4 repetitions | One lifecycle record each, all with the same signature |
| 48059787128 `windows-isolated` ×7 | Both | 0 | — | **Setup fault:** the CRLF list comparison failed before any launch (fixed in `5e0ffb9`) |
| 48059787128 `wine-isolated` ×4 | Both | 14,334 (703 fresh containers) | 1 | I4 class: baseline, fresh container, case 19 (file), exit 1 after 8 ms |
| 48060607487 | — | 0 | — | **Not started:** GitHub billing refusal |
| 48067679308 `windows-isolated` ×3 VMs | Pre-CI.4 | 365,288 | 17 | Five labels: both amsg labels, matherr and case 47 (pipe and file) |
| 48067679308 `windows-isolated` ×3 VMs | Instrumented | 315,432 | 14 | Six labels, including `dynamic-tls` and case 11 (pipe); 14 lifecycle records and minidumps, all with the same signature |
| 48067679308 `windows-isolated` under load | Instrumented | 16 | 16 | Every launch stalled |
| 48067679308 `windows-suite` ×3 VMs | Instrumented | 9 suite repetitions | 0 | |
| 48071604566 `windows-load` | Pre-CI.4 / instrumented | 40 / 40 | 32 / 32 | All fixture launches stalled; the UCRT and CRT-free `ExitProcess` probes completed (8/8 each launcher) |
| 48079750023 `windows-load` | Pre-CI.4 / instrumented | 90 / 84 | 30 / 28 | Returning `msvcrt.dll` probe and fixture stalled every time; the exiting probes and the returning probe without imports never did |

Two runs (48059995729 and 48060098479) were cancelled while pending and never started. The recorded hosted use is 182.36 runner-minutes of the 300 agreed.

**Wine.** The 14,333 completed Wine launches all had the status pinned in `crt-stream-wine.json`: 42, or `0xC0000005` for case 24. The retained run-1 summaries could not show this; the archived launch records do, and `validate_evidence.py` recounts them (C7). Stream bytes were recorded only as digests, so stream correctness is not verified by these records. Wine's page-fault text for case 24 differs on every launch, and CI normalizes it. The run-1 driver compared stream digests and so marked case 24 "unstable". The driver now judges each launch against the observation pinned for it, streams included (C8). The retained run-1 summaries keep their original fields.

**Rates, with rule-of-three 95% bounds where nothing failed:**
- **Windows, idle hosts:** 31/680,720 launches (4.6 × 10⁻⁵).
- **Windows, under load:** 1 per launch for every program that returns from its entry point after loading `msvcrt.dll`; 0/132 (≤ 2.3 × 10⁻²) for the exiting and import-free probes.
- **Wine, by harness:** baseline 1/8,808; instrumented 0/5,526 (≤ 5.4 × 10⁻⁴).
- **Wine, by container:** fresh 1/4,218; reused 0/10,116 (≤ 3.0 × 10⁻⁴).

A zero is not evidence that a failure was eliminated.

**PR CI.** Attempts on this branch are retained in the PR history:
- **Lifecycle tests (`6084b6a`):** the new real-Windows tests found the job-cleanup defect, corrected in `70b3808`.
- **Dump test (`6d2b4c8`):** the failed-dump test passed a null handle that `MiniDumpWriteDump` accepts, corrected in `b7747cd`.
- **macOS:** `macos-dev` and `macos-sanitize` failed on `compilation_scalability_summary` ([Limits](#limits)). On `6d2b4c8`, `macos-sanitize` was also never acquired by a runner (capacity).

## Limits

- **Day-level variation.** The CI scan establishes it, but no arm explains it beyond the race itself.
- **Signature-based attribution.** The causal experiment runs under synthetic load. Attribution of the idle-host stalls rests on their identical signature and the shared exit pattern.
- **I5's MSVC oracle.** It was not repeated. The Forge fixture `crt-matherr-direct.exe`, which ends the same way, was.
- **Wine ASLR hypothesis.** `mmap_rnd_bits` was unreadable inside the Ubuntu job, so the ASLR hypothesis for Wine is untested. Changing that setting needs approval first.
- **CI scan coverage.** The scan covers jobs whose runner image the API recorded. Wine-backend jobs are not in its stall tables; their incidents are cited individually.
- **Retention.** Minidumps, executables and stream bytes stay in the workflow artifacts and expire with them. The repository retains the [preserved text evidence](#evidence-preservation) and:
  - summaries;
  - suite logs;
  - lifecycle records;
  - identities;
  - debugger symbol resolutions and stacks, reduced from the artifact's `symbols.json` with the source digest recorded.
- **macOS `compilation_scalability_summary` timeouts.** The test timed out at its 30 s limit in 3 of 5 macOS dev or sanitize runs on this branch. It is unrelated to this change:
  - **Same local runtime:** locally it takes 16 s both on `main` (`20b0d8d`) and on this branch.
  - **Slower hosted runners:** on hosted runners it took 21–28 s when it passed, against 14–16 s on `main` earlier.
  - **Host condition:** GitHub reported macOS arm64 capacity constraints at the time, and the runner reported `/bin/ps: Operation not permitted`.

  This is a BUILD.0 margin problem and needs its own change. Its limit was not raised here.

## CI.4a observer correctness and evidence

CI.4a hardens the observer and the evidence. It makes no Windows stall mitigation, adds no retry, extends no deadline, accepts no late exit and changes no production Forge semantics.

| Finding | Change | Tests |
| --- | --- | --- |
| F1. The reliability driver checked only that a label's status stayed the same, so a stable wrong status passed. `combine()` let any guest failure explain any nonzero container status. | [`reliability_expectations.py`](../../tests/differential/reference/reliability_expectations.py) resolves each label's expected outcome from its existing owner: `crt-stream-<backend>.json` through `crt_streams.stream_observation`; the Windows integration suite's `check_image` default for `crt-matherr-direct.exe` and `executable-dynamic-tls.exe`; and the amsg `pipe` observations. It binds each executable to its authoritative digest, or else to the producer manifest. A missing, ambiguous or wrong-backend expectation exits 2 before any launch. Each launch is classified as one of: expected or unexpected completion, timeout, launch failure, observer failure, infrastructure failure, or incomplete observation. A round must record every launch, and its container status must be the one its own records imply. Summaries are `forge.reference-reliability-run.v2`. | `test_reliability.py` (33) |
| F2. A failed membership query read as an empty job or group, and cleanup failures never reached the outcome. A snapshot or retention exception could replace the primary classification, and a dead reader counted as EOF. | `forge.reference-lifecycle.v2` adds `outcome`, `failure_kinds`, `termination` and a `cleanup` record. `cleanup.status` is `confirmed` only when every tracked handle is signalled and a post-cleanup membership query succeeded and was empty. A completed guest with unconfirmed cleanup is an `ObserverFailure`. On Windows, `OpenProcess` `ERROR_INVALID_PARAMETER` means the process is gone, while any other failure, `WAIT_FAILED` or a truncated job listing leaves cleanup unconfirmed. On POSIX, membership comes from `ps`, zombies are excluded, and a failed query is incomplete. A descendant that calls `setsid` or `setpgid` escapes the group, and this is documented, not hidden. | `test_lifecycle.py` (`JobCleanup`, `CleanupPostconditions`; Windows-only cases skip elsewhere) |
| F3. Captured locations were bare `module+0xoff` strings, and the symbolizer resolved them against whatever `System32` the host had. | Each v2 process entry carries a module table with the PE identity: COFF machine, `TimeDateStamp`, `SizeOfImage`, and CodeView GUID, age and PDB name. These are the symbol-store keys. `symbolize.py` writes `forge.reference-symbols.v2`, with per-location `authority` and a `status` of `resolved`, `symbols-unavailable`, `missing-identity` (every v1 record), `identity-mismatch`, `binary-unavailable`, `unsupported-capture` or `symbolization-failed`. Heuristic stack candidates are hints, never resolved frames. | `test_symbolize.py` (18) |
| F4. Termination and attribution statements overreached. `capture.c` ignored failed record creation, failed writes and short writes. | `termination` separates `deadline_expired`, the diagnostic window (`late-exit`, `persisted`, `not-observed`) and `ended_by`. `capture.c` publishes `failure.tmp` with checked writes, flush, close and an atomic rename, and reports a failed step on stderr. `forge.wine-capture-failure.v2` classifies the record as `valid`, `inconsistent`, `malformed`, `missing`, `incomplete-publication` or `publication-failed`. Its attribution is `capture-parent` only on positive evidence and `unresolved` otherwise. | `test_lifecycle.py` (`CaptureParentAttribution`); `wine_capture_contract.py` (pinned image; not run locally) |
| F5. Seven-day producer artifacts and job logs expire. | [Evidence preservation](#evidence-preservation) | `test_validate_evidence.py` (23) |

**Confirmed** (from source, tests or retained records):
- The F1 to F4 observer defects above. None of them causes an incident.
- The 14,333 completed Wine launches of run 48059787128 all had their pinned status (C7). Every fresh-container status is explained by its round's records.
- Each retained v1 stall record shows the guest alive at its deadline and through the 30 s window, after which the observer terminated it (C2, C12). This matches the confirmed cause: process exit never started ([Findings](#findings)).
- The reproduction's source run also failed the amsg observer with `child did not terminate` (C9).
- Every one of the 680,821 completed Windows launches in runs 48067679308, 48071604566 and 48079750023 had its pinned status. Every label with a complete pinned observation matched it by stream digest, and each crt-stream label kept one stream digest. The stall never produced a wrong observation, only a missing one (C15). This also confirms the load probes' expectations for the four probes that completed.

**Supported hypotheses** (consistent with the evidence, not established):
- The idle-host stalls have the same cause as the stalls under load. This attribution rests on their identical signature and the shared exit pattern ([Limits](#limits)).

**Unresolved:**
- Why an idle loader worker does not retire for at least 50 s, and whether a stalled guest would ever end (C14).
- The day-to-day rate variation.
- I4's origin (C13).
- The expected output of `probe-msvcrt-return.exe`. [`load-probes/expectations.json`](../../tests/differential/reference/load-probes/expectations.json) derives it from source; the probe never completed under load, so it has not been observed.

### Evidence preservation

[`build_archive.py`](reference-process-reliability/build_archive.py) preserved the text evidence of every artifact and cited job of the 20 runs before they expire. The seven-day producer artifacts expire on 2026-12-14/15 and the reproduction artifacts on 2027-01-07. The fetch time and the selection rules are recorded in [artifacts.json](reference-process-reliability/artifacts.json) (`forge.reference-process-artifact-inventory.v1`). It covers 396 artifacts, each identified by its API digest:
- 39 preserved;
- 155 excluded (no failure-relevant text member);
- 202 metadata-only (build, quality, coverage or timing products).

It also covers 53 job logs: 52 excerpts with the full log's SHA-256 and size, and one log that never existed because its job never started.

[archive/](reference-process-reliability/archive/), about 4.6 MB of text, holds:
- the Wine launch records, with fresh-container rounds consolidated verbatim;
- the Windows isolated and load launch records, reduced: every launch that did not complete is kept verbatim, and completions are counted by label, status and stream digest, with the source file's SHA-256 (the idle-host files are about 22 MB each);
- the remaining Windows lifecycle records of those runs;
- the amsg failure records and launcher stderr;
- I3's timeout record;
- the failed suite repetitions' logs;
- the two distinct `SHA256SUMS` manifests, including `6930c930…f5ed`;
- the log excerpts.

Files already under `reproductions/` are referenced, not copied. Executables, DLLs, minidumps, raw stream bytes and private-case material are never copied. Each artifact counts its excluded members by class.

[corrections.json](reference-process-reliability/corrections.json) (`forge.reference-process-corrections.v1`) records each corrected statement with its exact original, the revision that stated it, the correction and its evidence. C1, C10 and C11 are contradicted by the confirmed cause: process exit never started, so the stall is not inside process termination. Six statements of the reviewed head were already removed by the root-cause revision; their records name it in `removed_in`. `validate_evidence.py` checks:
- that the historical ledgers still hold each original and this document does not;
- that the archive manifest and inventory digests match;
- that every cited run and job is inventoried;
- that a `below-capture-parent` attribution cites positive evidence;
- the v1 and v2 lifecycle and summary readers.

It also recounts C7 and C15 from the archived records.

## Memory and Resource Safety

The changed host-resource owners are Python and C test infrastructure. None is a Forge production component.

- **Lifecycle observer.**
  - The observer owns the process handle (CPython `Popen`), the Job object (Windows) or process group (POSIX), and the parent pipe ends.
  - Reader threads borrow a pipe descriptor until EOF.
  - `run()` releases pipe ends and closes the owner in one `finally`. Closing a Windows job kills members through `KILL_ON_JOB_CLOSE`; on POSIX, `close()` signals the group.
  - The job is published to the owner only after assignment succeeds.
  - Snapshot handles (`OpenProcess`, `OpenThread`, the dump file) are closed in `finally` blocks. A suspended thread is resumed before its handle closes.

  - Cleanup opens a waitable handle to every job member before `TerminateJobObject`, confirms membership through that handle (`IsProcessInJob`, so a reused process ID is excluded), waits on each within the cleanup bound and closes them in a `finally`. An emptied job list alone is not confirmation: hosted Windows showed the job dropping a terminating member before its handle was signalled.
  - A failed `MiniDumpWriteDump` removes its file and records only the error.

  Tests:
  - `test_lifecycle.py` runs on macOS (POSIX) and on Windows CI (Job objects).
  - `JobCleanup` checks the confirmation rule with a fake job on every platform.
  - The failed-assignment and failed-dump paths are exercised only on Windows.
- **`amsg-exit/capture.c`.**
  - Drain threads borrow the read handles and are joined before the handles close.
  - The child is waited for after termination, with a bound.
  - Thread creation failure is an observer failure (status 2).
  - The amsg sweep exercises this only on Windows; it compiles under `-Wall -Wextra -Werror` with the pinned MinGW image.
- **Wine capture parent.** `publish_failure()` owns the `failure.tmp` handle. It writes in a loop that rejects zero progress, then flushes and closes, checking each step. `GetLastError()` is read before the handle closes, so the reported error is the failing step's. The handle is closed on every path, and only a closed, complete file is renamed. The record buffer is formatted with a checked `snprintf` length, and an invalid length is reported as `format` without writing. Tests: `wine_capture_contract.py` against the pinned image, including an unwritable working directory. Not run locally: the pinned image was unavailable.
- **CI.4a lifecycle changes.** `adopt()` closes the job and kills a guest it could not adopt, on any exception. `close()` is idempotent and never raises over a primary exception. `read_memory` reads only within the mapped module size. `module_identity` bounds every header, directory and CodeView read before use. Tests: the fault-injection classes in `test_lifecycle.py` on POSIX, and `test_symbolize.py` with malformed and truncated images. Windows Job-object paths beyond the fakes run only on Windows CI.

No sanitizer run covers these components: they are not built into instrumented Forge targets.

## Reproduction and sources

- **Evidence:**
  - Incidents: [incidents.json](reference-process-reliability/incidents.json)
  - CI scan: [ci-scan.json](reference-process-reliability/ci-scan.json)
  - Reproductions and retained summaries: [reproductions.json](reference-process-reliability/reproductions.json) and [reproductions/](reference-process-reliability/reproductions/)
  - Preserved artifacts and logs: [artifacts.json](reference-process-reliability/artifacts.json) and [archive/](reference-process-reliability/archive/)
  - Corrections: [corrections.json](reference-process-reliability/corrections.json)
- **Validate the ledgers:** `python3 -B docs/research/reference-process-reliability/validate_evidence.py`
- **Rerun the reproduction:**
  - On a push to the research branch, the arms in `PUSH_ARMS` run.
  - `workflow_dispatch` (`gh workflow run reference-reliability.yml --ref <branch> -f arms=... -f source_run=...`) selects arms and the producer run.
  - Producer artifacts expire after seven days, so a source run must be recent.
- **Lifecycle records and artifact names:** [tests/differential/README.md](../../tests/differential/README.md#reference-process-failures-and-lifecycle-evidence)
