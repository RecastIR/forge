# Guest entry-point return and process termination semantics (CI.4c)

**Architectural investigation and experimental qualification.** This change adds research
fixtures, a native observer, a manual research workflow, retained evidence, characterisation tests
and this report. It changes no production compiler or runtime code, no runtime ABI, no admission
rule for ordinary references and no required check. Every proposal below is **Proposed** until an
owner adopts it.

**Audited baseline:** `main` at
[`7cfd438`](https://github.com/RecastIR/forge/commit/7cfd438) (CI.4 #76), resolved on
December 8, 2026. Current-source statements refer to this baseline.

**Evidence status:** NATIVE-PENDING. The native Windows arms are defined and wired but have not
yet produced retained observations. Until [the ledger](entry-lifecycle/runs.json) records a run,
every Windows row below states a *hypothesis* taken from Microsoft documentation, not an
observation, and no scenario is qualified.

## 1. Findings

1. **Windows defines entry return as thread exit, not process exit.** A raw PE entry point is
   called by `kernel32!BaseThreadInitThunk`, which passes the returned EAX to
   `ntdll!RtlExitUserThread`. The process ends only when its last thread ends; its exit code is
   that thread's exit code. CI.4 observed the consequence: an idle loader worker
   (`ntdll!TppWorkerThread`) kept a returned reference alive indefinitely.
   [CI.4 findings](reference-process-reliability.md#findings)
2. **Forge models entry return as process exit.** The entry thunk publishes `FORGE_RT_RETURNED`.
   The managed runtime then drains streams and moves the process to `Exited`, and standalone
   startup exits the host. This matches Windows **only** under Forge's current invariant that the
   guest never has a second thread. It is correct today because thread creation is refused, not
   because Forge implements the Windows rule. (CI4C-G01)
3. **The managed entry result has the wrong width.** Windows retires the thread with the DWORD in
   EAX. Forge's managed result reports the full 64-bit RAX: L01 returns `0x1_0000_002A` and the
   managed harness prints `return 4294967338`. Standalone startup truncates to the low eight bits
   (42), so it is not affected. This is a confirmed defect at the entry boundary. (CI4C-G02)
4. **Every multi-thread, loader-notification and termination-request scenario is refused before
   execution.** The first refused import is `GetCurrentThreadId` for threaded fixtures,
   `ExitThread` for L05 and the DLL export for DLL hosts. Refusal is the correct current behaviour:
   Forge does not claim these semantics. (CI4C-G04, G05)
5. **CRT termination agrees on the single-thread paths Forge admits.** `exit(main())` runs `_onexit`
   handlers and flushes `stdout`. A raw return and `ExitProcess` run no handlers and leave buffered
   output to the host's stream drain. Whether native msvcrt's `DLL_PROCESS_DETACH` runs `_onexit`
   handlers or flushes on those two paths is the open question L09 answers; see §5.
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
| Development observation | Local runs while building the fixtures; not retained | Named as such where cited |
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
(`forge.entry-lifecycle-fixtures.v1`) is the only route around the wrapper.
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

Each row is one fixture built from [`lifecycle.c`](../../tests/fixtures/lifecycle/lifecycle.c).
The observer ([`observe.c`](../../tests/differential/reference/entry-lifecycle/observe.c)) creates
it suspended, keeps the initial thread handle, synchronises through named events
(`-ready`/`-proceed`/`-release`), waits for initial-thread retirement and then for the process up to
a per-case horizon. A survivor is terminated with `0xF1` and recorded as `survived-horizon`, never
as completion. Guests write fixed 16-byte records to an observer-owned file.

| ID | Scenario | Windows hypothesis (documented) | Native observation | Wine (comparative) |
| --- | --- | --- | --- | --- |
| L01 | Return `0x1_0000_002A`, no other thread | Process and initial thread exit 42 (DWORD 0x2A) | Pending | Matches (development) |
| L02 | Return while a worker writes heartbeats | Initial 2; worker sees 2 then `STILL_ACTIVE`; process 12 | Pending | Matches (development) |
| L03 | Return while a worker waits forever | `survived-horizon` at 5 s | Pending | Matches (development) |
| L04 | Return 7, then release worker returning 9 | Initial 7, process 9 | Pending | Matches (development) |
| L05/L05b | `ExitThread(5)`, alone / with a released worker (11) | 5 / initial 5, process 11 | Pending | Matches (development) |
| L06/L06b | `ExitProcess(6)`, alone / with a blocked worker | 6; worker 6 | Pending | Matches (development) |
| L07/L07b | msvcrt `exit(main())` returning 7, alone / blocked worker | 7, `_onexit` runs, `main\r\n` flushed; worker 7 | Pending | Matches (development) |
| L07u | MSVC/UCRT `wmain` oracle built in the job | 7, `atexit` runs, flushed | Pending | Not run (needs MSVC) |
| L08 | DLL host raw return | Environment-dependent: process-detach only once the loader worker ends | Pending | Development only |
| L08b | DLL host `ExitThread`, released worker | thread-detach on initial; process-detach (reserved) on worker; 10 | Pending | Matches (development) |
| L08c | DLL host `ExitProcess(8)` | process-detach (reserved); 8 | Pending | Matches (development) |
| L09/L09b | `_onexit` + `puts`, raw return / `ExitProcess(9)` | Environment-dependent / 9; whether msvcrt detach runs `_onexit` is the question | Pending | Handler not run; stdout flushed |
| L10 | msvcrt raw return (CI.4 scenario), idle/load/long arms | Environment-dependent; long arm 300 s | Pending | Exits 42, flushed |
| L11 | Observer `TerminateProcess(0xE1)` on a blocked DLL host | 225; no detach records | Pending | Matches (development) |
| L12 | Worker access violation while initial thread blocks | `0xC0000005` | Pending | Matches (development) |

"Matches (development)" means local runs with the pinned Wine image while building the fixtures
(36 launches, two per fixture). Those runs are not retained and do not count as evidence; the
retained Wine arm replaces them.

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
| CI4C-G09 | `_onexit`/flush on raw return and `ExitProcess` | Pending native L09 | Forge: no handlers, host drain flushes; Wine: no handlers, flushed | CRT |

## 7. Proposed lifecycle contract

| ID | Contract |
| --- | --- |
| CI4C-C01 | Seven operations stay distinct: function return; initial-entry return; thread retirement; process-termination request; natural retirement (last guest thread completes); termination completion; host return. No operation is implemented by another's mechanism. |
| CI4C-C02 | Under the Windows policy, initial-entry return is thread retirement with the DWORD in EAX, i.e. `ExitThread(EAX)` without the import. |
| CI4C-C03 | Natural retirement occurs when the last *guest* thread completes; the process status is that thread's DWORD. Runtime-internal host threads never count as guest threads, so Forge must not reproduce the loader-worker stall. |
| CI4C-C04 | A termination request (`ExitProcess`, `TerminateProcess`, CRT `exit`) follows the RTP phases 8–11 for its own procedure set; detach notifications run only where Windows runs them. |
| CI4C-C05 | Each guest-visible result is published once (EXEC one-shot); the published process status is a DWORD. Host width reduction happens only in startup policy (HOST-D11). |
| CI4C-C06 | Thread and process state follow CONC.1 (`Running → Exiting → Completed → Reclaimed`); the process owns the registry and exit policy. CI.4c adds no states. |
| CI4C-C07 | Embedded and managed hosts are never ended through host process exit; they observe a published result. |

| ID | Decision | Rejected alternative |
| --- | --- | --- |
| CI4C-D01 | Keep single-thread entry return as process exit until CONC.4a, but restate it as thread retirement followed by natural retirement | Change the observable model now: no consumer, and no thread support to make the difference visible |
| CI4C-D02 | Fix the managed result width independently (downstream 1) | Wait for threading: the defect is observable today |
| CI4C-D03 | Admit returning fixtures only through the manifest | A per-test opt-out flag: a general bypass of the ordinary gate |
| CI4C-D04 | Keep Wine comparative | Use Wine to fill missing native rows: it implements loader and CRT detach independently |

## 8. Portability

The contract is stated in guest terms (guest threads, DWORD status, RTP phases) and needs no Darwin
mechanism beyond those CONC.1 already requires. On a Windows host (HOST.0), Forge's runtime
threads are native threads in the same process, which is exactly the C03 hazard: a host mechanism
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

- The observer owns the fixture's process, initial-thread and opened worker handles and the three
  events; it closes them on every exit after the confirmed wait. A survivor is terminated and its
  termination confirmed within 10 s, otherwise the observer exits 3 and the driver fails.
- The driver runs the observer under `lifecycle.run`, which owns descendants through a job object
  and bounds drain and cleanup ([CI.4 corrections](reference-process-reliability.md#corrections)).
- The fixture uses a per-call event-name buffer; a shared static buffer raced between threads
  during development (Wine exit 112) and was removed.

## 12. Sources

- Microsoft Learn: `ExitThread`, `ExitProcess`, `TerminateProcess`, `GetExitCodeThread`,
  "Terminating a Process", "Terminating a Thread", `DllMain` (`DLL_PROCESS_DETACH` and
  `lpReserved`), `_onexit`, `exit`.
- [CI.4 reference-process reliability](reference-process-reliability.md);
  [CONC.1](concurrent-guest-execution-research.md);
  [EXEC.1](guest-execution-state-research.md);
  [HOST.0](host-platform-portability.md);
  [runtime-provider architecture](../runtime-provider-architecture.md).
- Retained evidence: [`entry-lifecycle/`](entry-lifecycle/), validated by
  `validate_evidence.py` (CTest `entry_lifecycle_evidence`).
