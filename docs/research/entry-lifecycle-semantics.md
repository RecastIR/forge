# Guest entry-point return and process termination semantics (CI.4c)

**Architectural investigation and experimental qualification.** This change adds research
fixtures, a native observer, a manual research workflow, retained evidence, characterisation tests
and this report. It changes no production compiler or runtime code, no runtime ABI, no admission
rule for ordinary references and no required check. Every proposal below is **Proposed** until an
owner adopts it.

**Audited baseline:** `main` at
[`7cfd438`](https://github.com/RecastIR/forge/commit/7cfd438) (CI.4 #76), resolved on
December 8, 2026. Current-source statements refer to this baseline.

**Evidence status:** NATIVE-PENDING and WINE-PENDING. No research run has been executed: the
[ledger](entry-lifecycle/runs.json) records none, and 0 of the 60 agreed runner-minutes are used.
Every Windows row below states a *hypothesis* taken from Microsoft documentation, not an
observation. No scenario is qualified, and the contracts that depend on native results (C02–C04)
are **Provisional**.

**CI.4c.1 (experiment integrity).** Before any native run, the research tooling was corrected so
that a run can be trusted. Each run is bound to its producer artifact and research revision. It
follows one authoritative launch plan, classifies observer failures apart from guest behaviour,
and retains raw evidence immutably (§12). §7 now separates guest-visible threads from Forge-internal
host workers. The budget and the plan for the first native run are in §13. CI.4c.1 completion does
not establish native qualification.

## 1. Findings

1. **Windows defines entry return as thread exit, not process exit.** A raw PE entry point is
   called by `kernel32!BaseThreadInitThunk`, which passes the returned EAX to
   `ntdll!RtlExitUserThread`. The process ends only when its last thread ends; its exit code is
   that thread's exit code. This is *documented* behaviour. CI.4 observed a consequence: an
   idle loader worker (`ntdll!TppWorkerThread`) kept a returned reference alive until CI.4's
   deadline ended it. How long such a worker survives is not established; the L10 long arm
   measures it up to 300 s. [CI.4 findings](reference-process-reliability.md#findings)
2. **Forge models entry return as process exit.** The entry thunk publishes `FORGE_RT_RETURNED`.
   The managed runtime then drains streams and moves the process to `Exited`, and standalone
   startup exits the host. This matches Windows **only** under Forge's current invariant that the
   guest never has a second thread. It is correct today because thread creation is refused, not
   because Forge implements the Windows rule. (CI4C-G01)
3. **The managed entry result has the wrong width.** *Forge-observed:* L01 returns
   `0x1_0000_002A`, and the managed harness prints `return 4294967338`, the full 64-bit RAX.
   Standalone startup truncates to the low eight bits (42), so it is not affected. *Documented,
   not yet natively observed:* Windows retires the thread with the DWORD in EAX, so L01 should
   exit 42. The defect classification rests on the documented DWORD exit status, which no Windows
   interpretation reconciles with a 64-bit result. Native L01 will confirm the expected value.
   (CI4C-G02)
4. **Every multi-thread, loader-notification and termination-request scenario is refused before
   execution.** The first refused import is `GetCurrentThreadId` for threaded fixtures,
   `ExitThread` for L05 and the DLL export for DLL hosts. Refusal is the correct current behaviour:
   Forge does not claim these semantics. (CI4C-G04, G05)
5. **Forge's CRT termination is consistent with the documented msvcrt sequence on the
   single-thread paths it admits.** `exit(main())` runs `_onexit` handlers and flushes `stdout`. A
   raw return and `ExitProcess` run no handlers and leave buffered output to the host's stream
   drain. L07 and L09 are SDK-free reproductions of the msvcrt startup sequence
   (`__getmainargs`, `main`, `exit`), not the real CRT startup code. L07u is a real MSVC/UCRT
   program built in the research job. Whether native msvcrt's `DLL_PROCESS_DETACH` runs `_onexit`
   handlers or flushes on the raw-return and `ExitProcess` paths is the open question L09 answers;
   see §5.
6. **A narrow admission mechanism now exists for fixtures whose entry intentionally returns.** It
   is a versioned manifest, enforced by the generator and by `reference_process_exit`. Ordinary
   references are byte-identical and still end through process exit. (§3)

## 2. Evidence classes and reconciliation

| Class | Meaning here | Where |
| --- | --- | --- |
| Documented | Microsoft Learn and Windows SDK statements about the APIs | §4 sources |
| Native observation (authoritative) | Hosted `windows-2022` runs of the observer, bound to producer digests | [`entry-lifecycle/`](entry-lifecycle/) Windows reports |
| Wine observation (comparative) | The same observer under the pinned Wine reference image | Wine reports; never used to settle native behaviour |
| Forge observation | Current-`main` behaviour, asserted by CTest | `native_executable` (`EntryLifecycle`) |
| Simulated | The unchanged observer built for the host against scripted Win32 results (`observe_fake.c`, CTest `entry_lifecycle_observer`); exercises the observer's own decisions only | Never evidence of Windows or Wine behaviour |
| Development run | Local pinned-Wine runs while building the tooling; not retained | Never cited as a result |
| Proposed | Contract and decisions in §7–§8 | This report |

| Track | Relationship |
| --- | --- |
| CI.4 / #76 | Raised the question and fixed the *fixtures* by wrapping them in `forge_process_entry`. CI.4c answers its remaining obligation about Forge's own model and does not reopen #76. |
| CONC.1 | Owns guest thread objects, the process thread registry and process-exit policy (§4.1, §4.3). CI.4c adds the entry-return and last-thread rules as inputs to that state machine; it defines no new thread model. |
| EXEC.1 | Owns one-shot result publication and the execution cutoff (§7.1). CI.4c states which result is published for each operation. |
| RTP | Owns termination phases 8–11 and loader notification order ([runtime-provider-architecture.md](../runtime-provider-architecture.md)). CI.4c names the observations a detach implementation must reproduce. |
| IO.1a/1b | Own handle and retained-operation lifetime at process completion (IO.1a §10, IO-EV04/EV09). Unchanged. |
| MEM | Owns mapping and backing retirement. Unchanged. |
| HOST.0 | HOST-D11 keeps host process termination in startup policy; HOST-Q06 is this question. CI.4c proposes the answer and leaves HOST-D11 as is. |

## 3. Fixture admission

The ordinary reference gate is unchanged: every image named in the three ordinary lists is linked
through `forge_process_entry`, and `reference_process_exit` decodes each entry to prove it.

[`entry-lifecycle/manifest.json`](../../tests/differential/reference/entry-lifecycle/manifest.json)
(`forge.entry-lifecycle-fixtures.v2`) is the only route around the wrapper.
[`generate.py`](../../tests/fixtures/generate.py) refuses to build when:

- an admitted name does not start with `lifecycle-`;
- an admitted name is also an ordinary reference, or an ordinary list names a `lifecycle-*` image;
- names repeat or the schema differs.

`reference_process_exit` then checks the built images: the observer carries the wrapper; every
generated fixture does not, and its imports match its declared disposition (`returns`,
`exit-thread`, `exit-process`, `crt-exit`); the DLL has a real entry point. Negative controls cover
each refusal. Lifecycle images are packaged as a separate `entry-lifecycle-inputs` artifact and
are consumed only by the manual research workflow.

## 4. Native semantics by mechanism

| Mechanism | Thread effect | Process effect | Loader notifications | Status |
| --- | --- | --- | --- | --- |
| Raw entry return | Initial thread exits with EAX (`RtlExitUserThread`) | Ends only if it was the last thread | `DLL_THREAD_DETACH` for the initial thread; `DLL_PROCESS_DETACH` (lpReserved non-null) if last | Thread: EAX. Process: last thread's code |
| `ExitThread(c)` | Calling thread exits with `c` | Same as above | Same as above | Same as above |
| `ExitProcess(c)` | Other threads terminated without `DLL_THREAD_DETACH`; caller continues to detach | Ends | `DLL_PROCESS_DETACH` (lpReserved non-null) on the calling thread | All threads and process: `c` |
| CRT `main` return | — | `exit(main())`: `atexit`/`_onexit`, stream flush, then `ExitProcess` | As `ExitProcess` | `main`'s int |
| Last thread ends | — | Process ends with that thread's code | As raw return | Last thread's code |
| `TerminateProcess(h, c)` | All threads terminated | Ends | **None** | `c` |
| Unhandled fault | UEF/WER handling | Ends | None after the fault | Exception code (e.g. `0xC0000005`) |

### Experiments and hypotheses

Each row is one fixture built from [`lifecycle.c`](../../tests/fixtures/lifecycle/lifecycle.c)
(L07u: [`ucrt-main.c`](../../tests/differential/reference/entry-lifecycle/ucrt-main.c)). The
observer ([`observe.c`](../../tests/differential/reference/entry-lifecycle/observe.c)) creates the
fixture suspended and keeps the initial-thread handle. It synchronises through named events
(`-ready`/`-proceed`/`-release`), waits for initial-thread retirement, and then waits for the process
up to a per-case horizon. Only a genuine `WAIT_TIMEOUT` at the horizon is `survived-horizon`. The
observer then terminates the survivor with `0xF1` and records that cleanup separately; a survivor
never counts as a completion. Guests write fixed 16-byte records, sequenced per writer, to an
observer-owned file (§12.3).

| ID | Scenario | Windows hypothesis (documented) | Horizon | Native | Wine (comparative) |
| --- | --- | --- | --- | --- | --- |
| L01 | Return `0x1_0000_002A`, no other thread | Process and initial thread exit 42 (DWORD 0x2A) | 8 s | Pending | Pending |
| L02 | Return while a worker writes heartbeats | Initial 2; worker sees 2 then `STILL_ACTIVE`; process 12 | 8 s | Pending | Pending |
| L03 | Return while a worker waits forever | Survives the 5 s horizon | 5 s | Pending | Pending |
| L04 | Return 7, then release worker returning 9 | Initial 7, process 9 | 8 s | Pending | Pending |
| L05/L05b | `ExitThread(5)`, alone / with a released worker (11) | 5 / initial 5, process 11 | 8 s | Pending | Pending |
| L06/L06b | `ExitProcess(6)`, alone / with a blocked worker | 6; worker 6 | 8 s | Pending | Pending |
| L07/L07b | SDK-free msvcrt `exit(main())` returning 7, alone / blocked worker | 7, `_onexit` runs, `main\r\n` flushed; worker 7 | 8 s | Pending | Pending |
| L07u | MSVC/UCRT `wmain` returning 7 with a blocked worker, built in the job | 7, `atexit` runs, flushed; worker 7 | 8 s | Pending | Inapplicable (no MSVC under Wine) |
| L08 | DLL host raw return | Environment-dependent: process-detach only once the loader worker ends | 20 s | Pending | Pending |
| L08b | DLL host `ExitThread`, released worker | thread-detach on initial; process-detach (reserved) on worker; 10 | 8 s | Pending | Pending |
| L08c | DLL host `ExitProcess(8)` | process-detach (reserved); 8 | 8 s | Pending | Pending |
| L09/L09b | SDK-free msvcrt `_onexit` + `puts`, raw return / `ExitProcess(9)` | Environment-dependent / 9; whether msvcrt detach runs `_onexit` is the question | 20 s / 8 s | Pending | Pending |
| L10 | msvcrt raw return (CI.4 scenario), idle/load/long arms | Environment-dependent; the long arm observes up to 300 s | 20 s; 300 s | Pending | Pending |
| L11 | Observer `TerminateProcess(0xE1)` on a blocked DLL host | 225; no detach records | 8 s | Pending | Pending |
| L12 | Worker access violation while initial thread blocks | `0xC0000005` | 8 s | Pending | Pending |

Local pinned-Wine runs during development exercised the tooling only. They are not retained and
are not results; the retained Wine arm of CI.4c.2 replaces them.

## 5. Forge trace (current `main`)

| Step | Source | Behaviour |
| --- | --- | --- |
| Entry thunk | `compiler/src/lift/execution_context.cpp:308-337`, `execution_checks.cpp:210` | Checks the outer return, then publishes `FORGE_RT_RETURNED` with RAX |
| Managed completion | `runtime/src/managed_process.cpp:355-405` | Drains streams; `Running → Exited`; result payload is the 64-bit RAX |
| Standalone startup | `runtime/src/startup.cpp:21-27` | Exits with `(uint32_t)value & 0xff`; 125 for any startup or execution failure |
| Imports | `runtime/include/forge/service_signature.h`, `compiler/src/lift/executable.cpp:238-291` | Thread, termination-request and exit-code services are absent; refused as unsupported eager imports |
| CRT | `runtime/src/crt` termination table ([runtime-architecture.md](../runtime-architecture.md)) | `exit` runs handlers newest first, then `EXIT_PROCESS`; entry return and `ExitProcess` run none |

The characterisation tests (`EntryLifecycle` in
[`test_executable.py`](../../tests/integration/test_executable.py)) translate the admitted
single-thread fixtures and assert today's results, including the 64-bit managed result. They
describe current behaviour; they do not assert that it is correct.

## 6. Gap inventory

| ID | Gap | Classification | Evidence | Owner |
| --- | --- | --- | --- | --- |
| CI4C-G01 | Entry return is process exit | Missing contract (correct under the single-thread invariant) | §1.1–1.2; L02–L04 native | EXEC + CONC.4a |
| CI4C-G02 | Managed `RETURNED` carries 64-bit RAX; Windows retires with EAX | **Confirmed defect** | L01 managed `4294967338`; documented EAX | EXEC/runtime |
| CI4C-G03 | Standalone keeps the low 8 bits; 125 collides with a guest status of 125 | Intentional host limitation (HOST-D11) | `startup.cpp`; L01 standalone 42 | Startup policy |
| CI4C-G04 | `CreateThread`, `ExitThread`, `TerminateProcess`, `GetExitCode*`, `GetCurrentThreadId` refused | Unsupported guest behaviour | `EntryLifecycle.test_thread_and_loader_services_are_refused` | CONC.4a |
| CI4C-G05 | No DLL attach/detach, TLS callbacks or lifted DLLs | Future requirement | L08* refusal | RTP.4a second slice |
| CI4C-G06 | Outer-return ABI checks are stricter than Windows | Intentional limitation | EXEC entry checks | EXEC |
| CI4C-G07 | Entry RCX is 0, not the PEB | Intentional limitation | `forge_rt_entry_inputs` | EXEC/RTP |
| CI4C-G08 | No thread exit status and no "initial thread retired, process alive" state | Future requirement | CONC.1 §4.3 | CONC.4a |
| CI4C-G09 | `_onexit`/flush on raw return and `ExitProcess` | Pending native L09 | Forge: no handlers, host drain flushes; native and Wine pending | CRT |

## 7. Proposed lifecycle contract

Contracts marked **Provisional** depend on native observations that CI.4c.2 has not yet
produced; a contradicting native result reopens them rather than being explained away.

### 7.1 Thread categories

Lifetime rules depend on who created a thread and whether the guest can see it. Five categories
are distinct; each existing owner keeps its role, and CI.4c adds no second registry or authority.

| Category | Example | Guest-visible identity | Counts towards natural retirement | Owner |
| --- | --- | --- | --- | --- |
| Application-created guest thread | `CreateThread` from guest code | Yes: registered in the CONC.1 process thread registry | Yes | CONC (registry, exit policy) |
| Guest-visible loader-created thread | A Windows loader or thread-pool worker that a guest could enumerate or wait on (`TppWorkerThread`) | Yes, if the profile exposes it: registered by the process like any guest thread | Yes, while registered | CONC registry |
| Guest-visible provider-created thread | A thread a compatibility provider starts on the guest's behalf with a guest-visible handle or ID | Yes, once the process registers it; the provider never owns guest thread identity | Yes, while registered | CONC registry; provider limits in RTP |
| Forge-internal host worker | A runtime or Darwin worker (I/O completion, timers, signal handling) | No | **Never** | Runtime core / Darwin mechanism |
| Host operation on behalf of a guest thread | A blocking host call or retained I/O operation started by a guest thread | No: it belongs to the requesting guest thread | No; it retains resources, not lifetime | IO.1a/1b and EXEC (retained operations) |

A category is decided by guest-visible identity, not by the host mechanism: the same host
thread primitive can back an application thread or an internal worker. The guest process owns
the thread registry and exit policy ([CONC.1 §4.1](concurrent-guest-execution-research.md#41-initial-relationship)).
Runtime providers never own guest thread identity
([RTP ownership](../runtime-provider-architecture.md)). Termination coordinates through RTP
phases 8–11 and HOST-D11.

### 7.2 Contract

| ID | Contract |
| --- | --- |
| CI4C-C01 | Seven operations stay distinct: function return; initial-entry return; thread retirement; process-termination request; natural retirement (last guest thread completes); termination completion; host return. No operation is implemented by another's mechanism. |
| CI4C-C02 | **Provisional.** Under the Windows policy, initial-entry return is thread retirement with the DWORD in EAX, i.e. `ExitThread(EAX)` without the import. |
| CI4C-C03 | **Provisional.** Natural retirement occurs when the last thread *registered in the CONC.1 process thread registry* completes; the process status is that thread's DWORD. Forge-internal host workers (§7.1) never extend process lifetime and are never registered. Pending host operations retain resources under IO.1a/1b and EXEC; they do not keep a thread alive. Whether any loader-created thread is registered is a profile decision that waits for native evidence (§7.3). |
| CI4C-C04 | **Provisional.** A termination request (`ExitProcess`, `TerminateProcess`, CRT `exit`) follows the RTP phases 8–11 for its own procedure set; detach notifications run only where Windows runs them. |
| CI4C-C05 | Each guest-visible result is published once (EXEC one-shot); the published process status is a DWORD. Host width reduction happens only in startup policy (HOST-D11). |
| CI4C-C06 | Thread and process state follow CONC.1 (`Running → Exiting → Completed → Reclaimed`); the process owns the registry and exit policy. CI.4c adds no states. |
| CI4C-C07 | Embedded and managed hosts are never ended through host process exit; they observe a published result. |

### 7.3 The loader-worker stall

CI.4 observed a returned process kept alive by an idle `TppWorkerThread`. CI.4c does not decide
how Forge should treat this. The question has four separate parts:

| Part | Status |
| --- | --- |
| **Required semantics** | The last-guest-thread rule (C03): a registered guest thread keeps the process alive, and the process ends with the last one's DWORD. |
| **Environment-dependent behaviour** | Whether a loader or thread-pool worker exists after entry return, how long it stays idle, and whether it is guest-visible. L08, L09 and L10 (idle and load arms) and the L10 long arm (CI4C-Q06) observe this; no result is retained yet. |
| **Freely implementable internals** | Forge's own host workers, which by §7.1 never count. |
| **Unresolved** | Whether a translated program that returns from a raw entry should stay alive while a worker would have kept the native process alive. This depends on the native L08/L10 observations and on whether any guest-visible profile exposes loader workers. Until then, Forge neither reproduces nor rules out the stall. |

### 7.4 Decisions

| ID | Decision | Rejected alternative |
| --- | --- | --- |
| CI4C-D01 | Keep single-thread entry return as process exit until CONC.4a, but restate it as thread retirement followed by natural retirement | Change the observable model now: no consumer, and no thread support to make the difference visible |
| CI4C-D02 | Fix the managed result width independently (downstream 1) | Wait for threading: the defect is observable today |
| CI4C-D03 | Admit returning fixtures only through the manifest | A per-test opt-out flag: a general bypass of the ordinary gate |
| CI4C-D04 | Keep Wine comparative | Use Wine to fill missing native rows: it implements loader and CRT detach independently |

## 8. Portability

The contract is stated in guest terms (guest threads, DWORD status, RTP phases) and needs no Darwin
mechanism beyond those CONC.1 already requires. On a Windows host (HOST.0), Forge's runtime
threads are native threads in the same process, which is exactly the C03 hazard: a host worker
(§7.1)
must not keep the guest's natural retirement from occurring, and a host thread's exit must not be
mistaken for a guest thread's. HOST-D11 keeps host termination in startup on both hosts.

## 9. Qualification matrix

| Row | Claim | Required evidence | State |
| --- | --- | --- | --- |
| CI4C-Q01 | Entry return is thread exit (L01–L04) | Native observations, three idle repeats | Pending |
| CI4C-Q02 | `ExitThread` and last-thread status (L05, L05b, L08b) | Native | Pending |
| CI4C-Q03 | `ExitProcess` kills workers with its code (L06b, L07b) | Native | Pending |
| CI4C-Q04 | CRT `main` return (L07, L07u) | Native, both CRTs | Pending |
| CI4C-Q05 | msvcrt detach behaviour (L09, L09b) | Native | Pending |
| CI4C-Q06 | Loader-worker lifetime (L10 long arm) | Native, 300 s | Pending |
| CI4C-Q07 | `TerminateProcess` and fatal fault (L11, L12) | Native | Pending |
| CI4C-Q08 | Forge current behaviour | `EntryLifecycle` CTest | Observed |

No row qualifies Forge behaviour. A native row qualifies only the reference semantics.

## 10. Downstream tasks

1. **Entry-result width** (CI4C-G02): publish the EAX DWORD for the PE-entry outcome in managed
   results; add a managed regression on L01. Production change.
2. **Single-thread restatement** (G01): model entry return as initial-thread retirement followed
   by natural retirement, with no observable change in the single-thread profile. Couple to CONC.4a.
3. **Thread exit status** (G04, G08): `ExitThread`, `GetExitCodeThread`/`Process` after CONC.4a.
4. **Termination procedures** (C04): `TerminateProcess` and `ExitProcess` with other threads.
5. **Loader notifications** (G05): DLL attach/detach order, matched against L08*.
6. **CRT detach** (G09): fix any `_onexit`/flush divergence once L09 is native-observed.
7. **Promotion**: move stable lifecycle observations into an ordinary gated contract.

## 11. Memory and resource safety

No production memory or resource ownership changes. In the research tooling:

- **Observer handles.** The observer owns the fixture's process and initial-thread handles,
  every opened worker handle, the two output files and the three events. `close_all` releases
  each one exactly once on every path, including setup failures and injected faults. Each
  toolhelp snapshot is closed by the function that created it. The host harness counts open handles after every scenario and injected
  fault; the `entry_lifecycle_observer` CTest requires zero.
- **Bounded cleanup.** A process that has not been confirmed ended is terminated with `0xF1`,
  and the observer waits at most 10 s. If termination cannot be confirmed, `cleanup_confirmed=0`
  and exit status 3 make the launch `unconfirmed-cleanup`, never an observation.
- **Ownership reuse.** The driver runs the observer under CI.4's `lifecycle.run`, unchanged. That
  function owns descendants through a job object and bounds drain and cleanup
  ([CI.4 corrections](reference-process-reliability.md#corrections)). An observer timeout or
  crash is an `infrastructure-failure` whose CI.4 lifecycle record is retained with the launch.
- **Guest records.** Each record stream has one writer, so the sequence counters need no
  atomics: the initial thread, the DLL (serialised by the loader lock) and the one worker. The
  fixture uses a per-call event-name buffer. A shared static buffer raced between threads during
  development (Wine exit 112) and was removed.
- **Not verified.** Handle release on Windows is exercised only by the CI.4c.2 runs. Under
  Wine it was exercised by a local, non-retained development run of the idle arm and the
  24-operation fault matrix. The host harness, also built with AddressSanitizer and UBSan in the
  sanitize preset, proves the observer's own bookkeeping.

## 12. Experiment integrity (CI.4c.1)

### 12.1 Identity

| Identity | Bound by | Rejected when |
| --- | --- | --- |
| Producer run | `identity.json` written in the producer job (`entry_lifecycle.py producer-identity`). It records the run, attempt, merge, head and base commits, the runner image, the pinned clang/lld/llvm-mc/llvm-dlltool versions and digests, every experiment-source digest, and the `SHA256SUMS` digest with per-file digests. | Missing, wrong schema, another run or head than GitHub reports |
| Producer artifact | GitHub's own `sha256:` digest of the `entry-lifecycle-inputs` zip, taken from the API by the research workflow's source job. The zip is downloaded and verified before its contents are trusted, and only then is `identity.json` read. | No digest, digest differs, members that are not plain names or not listed |
| Producer images | `SHA256SUMS` against `identity.json`, and each image against `SHA256SUMS` | A substituted, missing or unlisted image, or regenerated sums |
| Research revision | The experiment-source digests of the research checkout (manifest, `lifecycle.c`, `observe.c`, `ucrt-main.c`, `generate.py`, the driver, `lifecycle.py`, the research workflow, the LLVM pin and `ci_host.py`). These must equal the producer's. The revisions may differ only then (`identical-experiment-sources`); dispatching at the producer head is the default (`same-revision`). | Any differing source: rejected before any launch |
| L07u (job-built) | `job-built.json`: the source digest, the `cl` and `link` banners, `VCToolsVersion`, the Windows SDK version, the exact arguments, the exe digest, the `dumpbin /imports` DLL set (`VCRUNTIME140.dll` and the UCRT) and the run and attempt | A missing or invalid record makes L07u `unavailable-required` and the idle arm incomplete. L07u is never silently excluded. |
| Experiment | `experiment.json`: run and attempt, environment, authority, arm, research commit and source digests, the producer identity, `SHA256SUMS`, artifact digest and compatibility, and the plan and host digests | Any field that does not reproduce |

The Windows research job disables Git's `core.autocrlf` before checkout so its
experiment-source bytes match the macOS producer. Local reproductions must also
preserve the committed bytes: line-ending conversion changes the source digests
and correctly fails admission before any guest launches.

### 12.2 Plan

`entry_lifecycle.plan(manifest, environment, arm)` is the single inventory. The driver, the
in-driver validator (`check_experiment`) and the archive validator all use it. Arms, repeats,
horizons and per-environment applicability live in the manifest. Launch IDs are deterministic
(`<environment>/<arm>/<fixture>/r<n>`). An empty plan is an error. Inapplicable rows stay in the
plan with their reason (L07u under Wine). A diagnostic subset (`--only`) is marked `partial` and
is never complete. Validation re-derives every launch from its raw evidence. It rejects missing,
duplicate, unexpected or substituted launches, a changed repeat, horizon or action, a narrowed
plan, and a stored result, count or comparison that the raw evidence does not reproduce. Each
fixture's verdict is recomputed and distinguishes six cases: `consistent`, `contradicting`,
`incomplete`, `observer-failure`, `infrastructure-failure` and `inapplicable`. A valid
contradiction is evidence, not a failed package.

### 12.3 Observation contract (`forge.entry-lifecycle-observation.v2`)

- **Waits.** Every wait reports its raw result. Only `WAIT_TIMEOUT` at the horizon is survival.
  `WAIT_FAILED`, an abandoned wait or an unexpected result is an `observer_failure` with its
  operation and `GetLastError`, and makes the outcome `observer-failure`.
- **Operation failures.** Process creation, resume, event creation and `SetEvent`, worker opening,
  snapshot creation and walk, every exit-code read, the termination request, cleanup termination,
  the cleanup wait and publication each fail explicitly.
- **Cleanup facts.** Facts observed before cleanup are separate from `cleanup.*` facts.
  `cleanup_confirmed` is always explicit; nothing is inferred from an absent field.
- **Termination statuses.** The observer-requested statuses `0xE1` (request) and `0xF1`
  (cleanup) are never natural results.
- **Framing.** The observation ends with `observer_status` and `observer_complete=1`. The parser
  requires both, and the status must equal the observer's actual exit status. A publication
  failure (exit 4) is an infrastructure failure.
- **Strict parser.** A registry declares every fact, its value type and range. The parser
  rejects unknown or duplicate facts, malformed numbers, truncation and contradictions: an exit
  code on a survivor, a live thread after retirement, a thread count that disagrees with its
  IDs, a missing worker exit code, or termination without the action.
- **Guest records.** Each record carries `{tag, stream, sequence}`. Missing required tags,
  sequence gaps, torn tails or unknown tags make the launch `incomplete-records`.
- **Fault injection.** `fault=<operation>` fails one operation deterministically, and an
  injected launch is never evidence. Each injected operation is classified `fault-injected`,
  with two exceptions:
  - A publication fault is an `infrastructure-failure` (exit 4).
  - A faulted cleanup termination leaves a guest that still holds the observer's inherited
    output, so CI.4's `lifecycle.run` ends it at its deadline. That is an
    `infrastructure-failure`, accepted by the matrix only when the observer reported the fault
    and `cleanup_confirmed=0` itself, and `lifecycle.run` confirms that it terminated the tree.

  The matrix runs in the host harness (CTest) and under the local pinned Wine image.

### 12.4 Retention

[`entry-lifecycle/`](entry-lifecycle/) keeps original evidence separate from interpretation.

- **Experiments.** `experiments/<run>-a<attempt>-<environment>-<arm>/` holds exactly what the
  driver wrote: producer records, the job-built record, host, plan, every launch (planned row,
  image identity, raw facts, guest records and stdout as hex, the CI.4 lifecycle record and
  derived classification), the report and an `INVENTORY`.
- **Imports** (`build_archive.py`). Each experiment is re-derived at its research revision
  before anything is written. Identical re-imports are no-ops. Conflicting content or producer
  identities are rejected. Nothing is overwritten, and failed or incomplete experiments are kept.
- **Derived files.** `producers.json` and `findings.json` are recomputed from the experiments.
  `runs.json` is the run and minute ledger. `interpretations.json` holds reviewed conclusions
  citing experiments: Wine conclusions name Wine, and authoritative ones cite only Windows.
  `corrections.json` records later corrections without editing originals.
- **Validation** (`validate_evidence.py`, CTest `entry_lifecycle_evidence`). The driver, manifest
  and sources are read from Git at each experiment's research revision. The exit status is 0
  when valid, 1 when contradictory and 2 when evidence or history is missing.

## 13. Research budget and CI.4c.2 plan

Each launch is bounded by its horizon, 10 s of confirmed cleanup and 3 s of launch overhead,
plus per-job setup. `entry_lifecycle.py budget` computes these bounds from the manifest, and the
`windows_entry_lifecycle` CTest checks them against the workflow timeouts.

| Job | Arms (required launches) | Bound | Timeout |
| --- | --- | --- | --- |
| source | producer selection, digest lookup | 3 min | 3 min |
| windows | idle (19 fixtures × 3 = 57), load (L08, L09, L10 × 3 = 9), long (L10 × 1, 300 s) | 1906 s + 240 s setup = 36 min | 36 min |
| wine | idle (18 fixtures × 2 = 36; L07u inapplicable) | 822 s + 300 s setup = 19 min | 19 min |
| **Total** | 103 launches | **58 min** | **58 of 60** |

Used so far: **0 of 60** runner-minutes. No step or arm is retried automatically. The CI.4c.2
procedure:

1. Push the final CI.4c.1 head. PR CI produces `entry-lifecycle-inputs` with `identity.json`.
2. Push the same commit to `research/ci-4c-dispatch`. The source job selects the producer run at
   that commit, so the compatibility is `same-revision`.
3. Run one attempt, without retries. Record its jobs and minutes in `runs.json`.
4. Download both evidence artifacts (retained 30 days) and import them with `build_archive.py`.
   Validate, then write interpretations.
5. Re-assess C02–C04 and §7.3 against the native results.

## 14. Sources

- Microsoft Learn: `ExitThread`, `ExitProcess`, `TerminateProcess`, `GetExitCodeThread`,
  "Terminating a Process", "Terminating a Thread", `DllMain` (`DLL_PROCESS_DETACH` and
  `lpReserved`), `_onexit`, `exit`.
- [CI.4 reference-process reliability](reference-process-reliability.md);
  [CONC.1](concurrent-guest-execution-research.md);
  [EXEC.1](guest-execution-state-research.md);
  [HOST.0](host-platform-portability.md);
  [runtime-provider architecture](../runtime-provider-architecture.md).
- Retained evidence: [`entry-lifecycle/`](entry-lifecycle/), validated by
  `validate_evidence.py` (CTest `entry_lifecycle_evidence`); observer harness
  [`observe_fake.c`](../../tests/differential/reference/entry-lifecycle/observe_fake.c) (CTest
  `entry_lifecycle_observer`).
