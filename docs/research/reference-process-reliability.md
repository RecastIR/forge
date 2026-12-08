# Windows and Wine reference-process reliability (CI.4)

## Status and scope

**Status: blocked.** The required `regression-gate` cannot be shown green. Two things block it:
- An unresolved host-side stall of Windows reference processes is still in effect.
- GitHub stopped starting hosted jobs for this repository at 12:38 UTC on 2026-12-08 ("recent account payments have failed or your spending limit needs to be increased").

This investigation therefore has no complete qualification. Its pull request is left unmerged.

**What this change does.** It adds lifecycle observation that survives cleanup, removes three observer defects that the source demonstrates, and makes every reference-process failure attributable. It does not:
- retry;
- extend a deadline;
- make a job optional;
- change an expected output;
- accept a late exit.

Audited `main`: [`4726d08f9c27431ac1067423f9a8346ac30bc6c6`](https://github.com/RecastIR/forge/commit/4726d08f9c27431ac1067423f9a8346ac30bc6c6) (BUILD.0, #63). The branch later integrated `main` at [`20b0d8d984ec8a35e253c034d59194d252bf93bb`](https://github.com/RecastIR/forge/commit/20b0d8d984ec8a35e253c034d59194d252bf93bb). The hosted reproduction ran at [`eb987a5bb2475f5a8f10d3bd3553374485c31310`](https://github.com/RecastIR/forge/commit/eb987a5bb2475f5a8f10d3bd3553374485c31310) (run [48059787128](https://github.com/RecastIR/forge/actions/runs/48059787128)). It measured the producer artifacts of `main` run [48057348286](https://github.com/RecastIR/forge/actions/runs/48057348286) at [`c75ee7fdc8ca70f7236541d273f80a058785761b`](https://github.com/RecastIR/forge/commit/c75ee7fdc8ca70f7236541d273f80a058785761b).

**Result in brief.**

- **Windows stalls.** Seven incidents fall into two independent failure classes. The six Windows incidents (I1–I3, I5–I7) are one class: a guest process that has finished its observable work does not terminate. It involves different executables, both producers (MinGW and MSVC), and both harnesses (Python and the C observer). Every 2026-12-08 incident run, the passing run 47963705436, and the reproduction measured byte-identical executables (`SHA256SUMS` digest `6930c930…f5ed`). Input bytes are therefore not the variable.
- **Windows reproduction.** That class reproduced on hosted Windows Server 2022. Four of nine instrumented suite repetitions stalled. Every stalled guest had exactly one thread, waiting with reason `WrQueue` at `ntdll.dll+0xa3ec4`, and was still alive 30 s after its deadline. The host was idle, with no busy security process. The stall is indefinite, not a slow exit. The symbol at that offset was not resolved before hosted execution stopped.
- **Same-day CI rate.** With the unchanged launcher, 13 of 38 `windows-integer-reference` jobs stalled on 2026-12-08, up from 1 of 54 on 2026-12-07. The same image (`20261129.381.1`) shows 23 stall jobs in 770 since it appeared. That is consistent with a time-varying host condition. The cause is **unresolved**.
- **Wine (I4).** I4 is a separate class and also **reproduced**. The capture parent exited 1 within 8–9 ms, before readiness, in 1 of 14,334 Wine launches. That launch used the pre-CI.4 harness in a fresh container. Every other launch completed with its expected status. The capture parent now writes a `failure` record before every nonzero exit. A recurrence can therefore be attributed either to the parent or to Wine below it, which the old harness could not do.
- **Observer defects corrected.** Three were demonstrated in source:
  - `amsg-exit/capture.c` waited for exit before draining pipes.
  - The Python launcher owned no descendants and drained without bound after a kill.
  - Several harnesses lost or garbled their operational diagnostics.

  None of these is shown to cause an incident.

## Method

1. **CI record.** The GitHub API listed every attempt of the Windows reference jobs in runs created from 2026-11-15 to 2026-12-08 11:34 UTC: 925 attempts with a recorded runner image. Each failed attempt's log was scanned for timeout, observer and capture-parent signatures. [ci-scan.json](reference-process-reliability/ci-scan.json)
2. **Incident ledger.** Each incident records run, attempt, job, full head revision, runner image and the executable manifest it measured. It also records the expected completion, the actual and missing observations, candidate mechanisms, and its reproduction and root-cause status. The manifests were read from each run's retained `executable-reference-inputs` artifact. [incidents.json](reference-process-reliability/incidents.json)
3. **Source audit** of the four launch paths: CPython `subprocess.run`, `amsg-exit/capture.c`, the Wine capture parent and the `Windows*` integration classes. It establishes the six completion conditions [below](#lifecycle-and-ownership).
4. **Instrumentation and reproduction** on hosted runners. Every attempt is retained, including setup faults, with job durations against the agreed 300 runner-minute budget. [reproductions.json](reference-process-reliability/reproductions.json)

[`validate_evidence.py`](reference-process-reliability/validate_evidence.py) recomputes every count in the ledgers from the retained files. Its mutation tests run in CTest as `reference_reliability_evidence`.

## Incidents

| ID | Backend | Signature | Evidence the original run retained | Reproduction |
| --- | --- | --- | --- | --- |
| I1 | Windows, C observer | amsg `unused-console-pipe`: launcher exit 2 | The label took 12.15 s against about 0.15 s for every other label; 12 s is the observer's exit wait. No stderr. | Class |
| I2 | Windows, Python | CRT stream case 47 (pipe) timed out after 20 s, on PRs and on `main` push 47963032129 | `TimeoutExpired` from `_communicate`: neither pipe reached EOF. No bytes. | Class |
| I3 | Windows, Python | CRT stream case 11 (file) timed out after 20 s | All five 96-byte records and the final `#\|` marker. **The 4097 bytes msvcrt flushes at `DLL_PROCESS_DETACH` are absent.** | Class |
| I4 | Wine | Capture parent exit 1, empty stderr, before readiness (case 24 pipe; earlier cases 04 and 19) | 9 ms after case 23. Every exit-1 path in `capture.c` wrote to stderr. | Reproduced |
| I5 | Windows, Python (MSVC oracle) | Math oracle timed out after 20 s | None: `matherr.py` retained nothing. | Class |
| I6 | Windows, C observer | marker-control: `child did not terminate failed 0` | `launcher-stderr.bin`. The `0` is `GetLastError()` read after `WAIT_TIMEOUT` and carries no information. | Class |
| I7 | Windows, Python | `executable-dynamic-tls.exe` timed out after 10 s on `main` push 48049064852 | None. | Class |

"Class" means another executable in the same suite reproduced the same failure class. The specific executable was not repeated (see [Qualification](#qualification)).

**Correction to the earlier I3 description.** The BUILD.0 retention notes and the CI.4 plan called the case-11 output complete. It is not: the detach-time tail is missing. That places the stall inside process termination, after `_cexit()` and the final snapshot, and before msvcrt's detach flush.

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

1. The Windows incidents share one failure class: a guest that never completes termination. In the reproduction:
   - each stalled guest had one remaining thread, waiting (`WrQueue`) at `ntdll.dll+0xa3ec4`;
   - none terminated within 30 s after its deadline;
   - the host showed no CPU contention or busy security process.

   I3's missing detach flush places this inside process exit. The same failure class occurred with MinGW and MSVC producers and under both harnesses.
2. Fixture bytes are not the variable. The failing and passing runs and the reproduction measured the same executable manifest.
3. The instrumentation is not shown to cause the stall. Instrumented: 4 of 9 suite repetitions. Unchanged launcher on the same day: 13 of 38 jobs. With these counts the difference is not significant.
4. I4 is reproducible and independent of the Windows class.
5. The three observer defects in [Lifecycle and ownership](#lifecycle-and-ownership) existed and are corrected, each with a regression test.

**Unresolved:**

- What the remaining thread waits for. `WrQueue` is a kernel-queue wait: an I/O completion port or a worker-factory queue. Its symbol, the stack and a minidump are needed. The reproduction workflow now resolves offsets with `cdb` against Microsoft's public symbols and enables dumps. No run reached that step before hosted execution was refused.
- Why the rate rose on 2026-12-08, on an unchanged runner image.
- I4's origin. With the capture parent's `failure` record, the next occurrence will show whether the parent reported. A record means the parent reported; status 1 without one means a failure below it, in Wine.

No root cause is confirmed. No timeout change is justified: the measured stalls did not end. A host mitigation, such as excluding the workspace from Defender or changing the runner image, needs measured stall distributions under each configuration, and explicit approval for any security setting. None was applied.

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
| Timeout evidence lost in `matherr.py`, `dynamic_tls.py` and the `Windows*` classes | Shared lifecycle retention to `FORGE_LIFECYCLE_EVIDENCE`; attempt-specific artifacts | `Retention.*`; gate tests below |

The gate is unchanged. A new negative control shows that every Windows and Wine reference stage reported as `failure`, `cancelled` or `skipped` fails `regression-gate`, even when its job reports success (`test_coverage.py`). The existing fail-closed tests still cover jobs that are missing, failed or have incomplete stage outputs.

The Windows verification sequence moved unchanged into [`tools/verify-windows-references.sh`](../../tools/verify-windows-references.sh), so the reproduction workflow runs the CI stages rather than a copy.

**Qualification-contract transition.** CPU.3b binds the ADD and SHR ordinary observation contracts to exact digests of `tests/CMakeLists.txt` and the Wine capture parent, and this change modifies both. Following the [documented procedure](../instruction-qualification-implementation.md), `.v2` successors carry the new digests. The `.v1` contracts are retained unchanged and inactive. The transitions and their reasons are recorded in `qualification-baseline.json`, which requires code-owner review. A successful capture writes the same records and streams as before. Fresh ordinary evidence is still required for `.v2`.

**BUILD.0 evidence check.** At the start of CI.4, `main` failed `quality-linux` because the BUILD.0 capture revisions were not in its history. This branch fixed it in [`f9fc02f558ab7a5e9ebed51092726b6dc239b490`](https://github.com/RecastIR/forge/commit/f9fc02f558ab7a5e9ebed51092726b6dc239b490). `main` then fixed it independently in `c75ee7f` (#68) by fetching the four exact revisions. The merge keeps `main`'s fix, so this change carries no BUILD.0 edits.

## Qualification

[Reproduction workflow](../../.github/workflows/reference-reliability.yml). It uses Windows and Ubuntu runners only. Job timeouts bound a complete run at 295 runner-minutes, and the arms a push runs are selectable.

| Run / arm | Harness | Repetitions or launches | Failures | Notes |
| --- | --- | --- | --- | --- |
| 48059787128 `windows-suite` ×3 VMs | Instrumented | 9 suite repetitions (about 1,000 launches each) | 4 stalled repetitions | One lifecycle record each; same signature. Successful repetitions took 8–17 s. |
| 48059787128 `windows-isolated` ×7 | Baseline and instrumented | 0 | — | **Setup fault**: the CRLF Windows checkout of the input list failed verification before any launch (fixed in `5e0ffb9`) |
| 48059787128 `wine-isolated` baseline, fresh containers | Baseline | 1,908 (318 containers) | 1 | I4 class: case 19 (file), exit 1 after 8 ms |
| 48059787128 `wine-isolated` baseline, reused container | Baseline | 6,900 | 0 | |
| 48059787128 `wine-isolated` instrumented, fresh containers | Instrumented | 2,310 (385 containers) | 0 | |
| 48059787128 `wine-isolated` instrumented, reused container | Instrumented | 3,216 | 0 | |
| 48060607487 | — | 0 | — | **Not started**: GitHub billing refusal |

Two runs (48059995729 and 48060098479) were cancelled while pending and never started. The recorded hosted use is 53.25 runner-minutes of the 300 agreed.

Every completed Wine launch had its expected exit status: 42, or `0xC0000005` for case 24. Wine's page-fault text for case 24 differs on every launch, and CI normalizes it. The run-1 driver compared stream digests and so marked case 24 "unstable". The driver now compares statuses only and records stream variation separately. The retained run-1 summaries keep their original fields.

**Rates, with rule-of-three 95% bounds where nothing failed:**
- **Windows suite:** 4/9 repetitions with the instrumented harness.
- **Wine, by harness:** baseline 1/8,808 launches; instrumented 0/5,526 (≤ 5.4 × 10⁻⁴).
- **Wine, by container:** fresh 1/4,218 launches; reused 0/10,116 (≤ 3.0 × 10⁻⁴).

A zero is not evidence that a failure was eliminated.

**Not run:**
- the isolated Windows baseline-versus-instrumented comparison, including background load;
- symbol and minidump resolution;
- the complete PR CI, including `regression-gate`.

All three need hosted runners, which GitHub stopped starting.

## Limits

- No Windows stall was observed under the isolated arm. Its baseline-versus-instrumented rate comparison would test observer influence with far more launches than nine suite repetitions.
- The `ntdll.dll` offset is specific to the runner's build. Without symbols it names a location, not a function.
- `mmap_rnd_bits` was unreadable inside the Ubuntu job; the step recorded it empty. The ASLR hypothesis for Wine is untested. Changing that setting needs approval first.
- The CI scan covers jobs whose runner image the API recorded. Wine-backend jobs are not in its stall tables. Their incidents are cited individually.
- Per-launch logs, minidumps and stream bytes stay in the 30-day workflow artifacts. The repository retains summaries, suite logs, lifecycle records and identities.

## Memory and Resource Safety

The changed host-resource owners are Python and C test infrastructure. None is a Forge production component.

- **Lifecycle observer.**
  - The observer owns the process handle (CPython `Popen`), the Job object (Windows) or process group (POSIX), and the parent pipe ends.
  - Reader threads borrow a pipe descriptor until EOF.
  - `run()` releases pipe ends and closes the owner in one `finally`. Closing a Windows job kills members through `KILL_ON_JOB_CLOSE`; on POSIX, `close()` signals the group.
  - The job is published to the owner only after assignment succeeds.
  - Snapshot handles (`OpenProcess`, `OpenThread`, the dump file) are closed in `finally` blocks. A suspended thread is resumed before its handle closes.

  Tests: `test_lifecycle.py` on macOS (POSIX) and Windows CI (Job objects). The failed-assignment path is exercised only on Windows.
- **`amsg-exit/capture.c`.**
  - Drain threads borrow the read handles and are joined before the handles close.
  - The child is waited for after termination, with a bound.
  - Thread creation failure is an observer failure (status 2).
  - The amsg sweep exercises this only on Windows; it compiles under `-Wall -Wextra -Werror` with the pinned MinGW image.
- **Wine capture parent.** The `failure` file handle is closed after one bounded write. The record buffer is formatted with a checked `snprintf` length, and the detail is dropped if it would not fit. Tests: `wine_capture_contract.py` against the pinned image.

No sanitizer run covers these components: they are not built into instrumented Forge targets.

## Reproduction and sources

- **Evidence:**
  - Incidents: [incidents.json](reference-process-reliability/incidents.json)
  - CI scan: [ci-scan.json](reference-process-reliability/ci-scan.json)
  - Reproductions and retained summaries: [reproductions.json](reference-process-reliability/reproductions.json) and [reproductions/](reference-process-reliability/reproductions/)
- **Validate the ledgers:** `python3 -B docs/research/reference-process-reliability/validate_evidence.py`
- **Rerun the reproduction:**
  - On a push to the research branch, the arms in `PUSH_ARMS` run.
  - `workflow_dispatch` takes `arms` and `source_run` once the workflow is on the default branch.
  - Producer artifacts expire after seven days, so a source run must be recent.
- **Lifecycle records and artifact names:** [tests/differential/README.md](../../tests/differential/README.md#reference-process-failures-and-lifecycle-evidence)
