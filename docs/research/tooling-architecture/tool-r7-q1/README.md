# TOOL.R7-Q1 · Qualification-trial ownership and retirement

**Recommendation for independent review — ACCEPT the focused correction.**
The local evidence supports the ownership and refusal boundaries below.
Independent acceptance, native qualification and a production changeover
remain open. Two regression suites still fail with the same 13 assertions.
No measurements here select a worker count.

| Role | Git object |
| --- | --- |
| Parent, `codex/tool-r2-r3-base` | `86b87ea4d9213d15642877f60084ea251d3ad29c` |
| Accepted [BUILD.1-V.2 publication](../../compilation-units/integration/README.md), same tree as parent | `172649b09e79f57fd53728083913bbcf54266f6d` |
| Its combined producer | `935fdc641b03f3afeccabfa1ceb7d7275a1bf589` |
| Standalone correction, [PR #127](https://github.com/RecastIR/forge/pull/127) | `18756d4e9f2d261aeaa7f3592bcf92881977cc7e` |
| Separate main comparison only | `827e96d753a96bbbc25a75735c802431c7b38947` |
| **Q1 implementation and measurement producer** | `b9b3e34d7f3163df70af11668155b84691cb4193` |

The follow-up publication contains documentation and replay material outside
the production selections. Use the implementation object above for measured
identities. [Offline reproduction](reproduction.md) · [SHA-256 manifest](SHA256SUMS)

## 1. Who could affect a trial

The [original runner](https://github.com/RecastIR/forge/blob/86b87ea4d9213d15642877f60084ea251d3ad29c/tools/qualify-native-ctest.py)
was already a distinct Python authority. The [transition](../tool-r7/transition.md)
and [quarantine correction](../tool-r7/f1.md) preserve that role.

| Boundary on the parent | Finding from source inspection |
| --- | --- |
| [Manual workflow](../../../../.github/workflows/bench-native.yml), [round action](../../../../.github/actions/native-qualification-round/action.yml), CLI | Validation parses limits. Setup builds once, records inventory, binaries, environment and schedule. Each measure invocation reopens the plan, checks registration, removes Debug fixtures and Last logs, then iterates worker counts. Local mode iterates rounds in one process. Hosted rounds use separate processes. Upload conditions could include interrupted work. |
| Launch and normal completion | `Popen(start_new_session=True)` sends output to an ordinary file. `wait(timeout=1500)` can consume the direct child's status. The owner stopped and joined its sampler and only then ran `observe_cleanup`. A reported surviving group could trigger `reap_trial` with a released number. |
| Timeout, interruption and Python unwind | `reap_trial` sent TERM, waited five seconds, sent KILL even after success and waited again. Later Python waits can return a cached result. The timeout flag survived but the recorded CTest exit could be a cleanup exit. Exceptions inside the wait took the same cleanup path. Thread creation/start, stop, join, observation and context exit were outside some or all of that protection. SIGINT can unwind Python. Default SIGTERM can bypass it entirely. |
| Implicit operations | In the installed CPython 3.12.16 `Lib/subprocess.py`, failed exec can wait, `poll` and POSIX `_wait` use consuming `waitpid`, `send_signal` polls, `__exit__` waits, and `__del__` can poll or enqueue a process for later `_cleanup`. Naming one explicit waiter would leave those paths. |
| Sampling | The worker used `ps`, vm statistics and swap probes. Group, parent closure and saved PID plus second-resolution `lstart` could link unrelated snapshots after release. Sampling could run past the consuming wait. An unconditional join lacked an overall bound. The ordinary join preceded final observation, so concurrent post-join mutation by that thread was not demonstrated. |
| Evidence and reuse | `measure` copied Last logs before checking cleanup. A reported survivor then blocked the next worker in that call, before fixture hashes. An empty later snapshot or a fresh invocation had no durable trial obligation. Combined mode could call `compare` on interruption and separate compare skipped the build guard. `read_trial`, `summarize_trial` and `trial_passed` relied on summary fields without a reconstructable retirement. |

The remaining trial readers are the comparison code and its
[tests](../../../../tests/integration/test_qualify_native_ctest.py), invoked
also by `BuildConfig.test_native_qualification_evidence`. The workflow archives
outputs. The [testing guide](../../../testing.md#qualifying-native-ctest-concurrency)
and [CI.1b audit](../../ci-performance-audit.md#ci1b-native-qualification)
consume the resulting decisions. Other reference-execution records with
similar filenames, native JUnit policy, guest receipts, host producers and
differential qualification have separate contracts.

## 2. Original defect witnesses

[Witness source](witness.py) ran against the pinned parent before the change.
[Recorded sequences](evidence/baseline.json) distinguish real child waits and
file writes from injected deadlines, cleanup snapshots and intercepted
`killpg` requests. The intercept releases a rendezvous file. No destructive
request from these witnesses reached the kernel.

| Case | Observed ordering | Consequence |
| --- | --- | --- |
| Natural | One consuming exit 0, simulated survivor, TERM and KILL both unreserved | Even the first destructive request could be too late. |
| TERM | Injected timeout, reserved TERM, one consuming exit 0, unreserved KILL | Graceful completion failed to inhibit escalation. |
| Timeout | Same ordering with exit 7 after release | Timeout recorded alongside 7 as the alleged CTest result. |
| Writer | Real inherited descriptor, one consuming exit 0, survivor, both requests unreserved, late bytes confirmed | A successful leader wait did not close the output. |
| Downstream | Injected unsettled result, no real wait or signal, Last log copied, second worker blocked, next round admitted by a separate call | A local exception could not protect a later invocation. |

These are ordering and admission defects. Neither PID reuse, an actual
wrong-target delivery, nor a historical false qualification was demonstrated.

## 3. One wait authority

[TrialOwner](../../../../tools/trial_owner.py) runs under a single main-thread
`Stops` scope. SIGINT and SIGTERM only latch a request. The owner requires
default SIGCHLD and uses `os.posix_spawn` with `setsid`, explicit log
duplication and closure of inheritable extra descriptors. It restores cwd
from a saved directory descriptor, even on a launch error. No trial Popen,
context exit, callback waiter, new dependency or native helper exists.
A sampler startup failure after acquisition enters bounded retirement.

Darwin's SDK `sys/wait.h` specifies `WNOWAIT`. The code calls libc `waitid`
through a typed 104-byte arm64 `siginfo_t` buffer, selecting just the child
with `P_PID` and the flags `WEXITED`, `WNOHANG` and `WNOWAIT`. Only exit, killed and dumped statuses
are terminal. The first result binds immutably, including zero. A changed or
disappearing terminal result latches failure. A lost waiter ends even the
attempt to consume. Other failed observations permit only sealed,
non-destructive finalization.

The [differential owner](../../../../tests/differential/process_owner.py)
and [profiling owner](../../../../tests/benchmarks/compilation/profile_ownership.py)
inform the design. Q1 reuses the latter's two-slot Darwin group census.
One exited, still waitable leader alone proves pre-reap drain. Two entries
establish additional membership even if the leader is absent from that
truncated list. Empty, invalid or inaccessible results fail closed.
The [BUILD.1-V.1a precedent](../../compilation-units/retirement-f1/README.md)
informs the independent replay and permanent seal.

Before each destructive request the owner checks its state, child status and
census, re-observes wait authority and repeats the census for a terminal
leader. A drained group cancels the request. Dispatch errors, contradictory
observations and expired budgets inhibit further requests. **Seal precedes
every consuming wait.** Nonblocking pending returns do not consume a status.
Only one successful `waitpid` may consume it. Its result must agree with any
bound status. A subsequent signal-zero probe requires ESRCH. Presence, EPERM
and uncertainty cannot establish absence. A recycled number can cause a
conservative refusal at that point. It can never receive TERM or KILL from
this owner. A second `retire` returns the original result without operations.

## 4. Time and outcome contract

| Path | Clock and upper policy limit |
| --- | --- |
| Execution | 1,500 seconds from launch attempt to primary decision. A final non-consuming check at a stop boundary prefers an already observable terminal status. |
| Natural exit or signal | Up to five seconds to drain independently, up to five after TERM, up to five after KILL. One 15-second deadline also covers seal, reap and absence. |
| Timeout | TERM immediately if needed, five seconds of grace, up to five of post-escalation settlement. Only the remainder of the former 5 + 5 + 5 seconds is available to finish. |
| Cancellation or exception | The prior exception path had two five-second waits. One ten-second deadline covers the entire retirement. A stop during retirement cannot start another grace interval. |
| Observation or authority failure | No further destructive request. Use the remaining deadline for permitted finalization only. Expiry or an outstanding child leaves the trial unconfirmed. |

This preserves the approved opportunities without adding a fresh settlement
window after each phase. The one-second BUILD.1-V budget is specific to its
workload. Deadlines bound policy, sleeps and retries. They cannot preempt a
stalled syscall, a paused process or filesystem I/O. A late finish fails.

Execution is exit (zero or nonzero), signal, timeout, cancellation, launch
failure, observation failure or exception. Retirement has its own result.
Cleanup-induced exits appear in the trace. Only a natural terminal observation
populates `ctest_exit`. `seconds` rounds execution alone. `retirement_ns` and
sampler `shutdown_ns` are separate. Old timeout timings included cleanup and
normal timings stopped before the join. No speedup is inferred.

## 5. Memory and Resource Safety

[Sampler](../../../../tools/trial_sampling.py) borrows a PID only during
execution. The main loop advances it between non-consuming observations.
There is no observer thread to race with publication or hold a waiter open.
Only fixed system probes use Popen, each owning its own process and temporary
file, with a four-second limit, no inherited output pipe and bounded stop.
The owner may retire while a probe is in flight. No further family sample is
taken once execution ends. Shutdown discards pending results, closes the
probe and gzip trace once and checks retained outside identities before
publication. Shutdown failure cannot count as complete.

The nominal cadence remains 250 ms for process rows and ten seconds for
memory, with memory snapshots before and after. Each complete row records
elapsed nanoseconds, per-process RSS in KiB and the sum. Process counts are
the number of distinct rows. The reader replays the gzip stream, clock,
leader, sums, sample count, peak and memory results. Missing, corrupt,
ambiguous, empty or errored measurements cannot qualify. RSS remains an
estimate that can double count shared pages and miss peaks.

The current group and parent closure seed attribution. A detached member
must also match the Darwin `proc_bsdinfo` PID, group and microsecond start
identity across retained observations. The 136-byte query checks size and
PID before reading fields. Earlier PID and coarse start strings cannot seed
a sample. A surviving or indeterminate retained outside process vetoes final
publication. Samples never grant signal authority or prove group absence.
A process that escapes between samples can evade attribution. This runner
does not supervise arbitrary daemonization.

Real controls exercised normal, failed and signalled exit, a late writer,
cancellation, escalation and exception. Twelve repetitions left four observed
descriptors and zero deferred Popen objects both before and after. Failed
startup, delayed shutdown and ambiguous identity also have injected controls.
No native sanitizer campaign ran. Go race instrumentation covered the local
Go test packages only.

## 6. Refusal survives the process

[The runner](../../../../tools/qualify-native-ctest.py) applies
[build_guard](../../../../cmake/build_guard.py) to requested and resolved
roots and checks publication destinations. Setup requires a fresh evidence
directory and uses the ordinary build workflow. Measurement and comparison
lock both physical directories with nonblocking exclusive flock, check for
replacement and recheck markers. A contender stops before changing fixtures.
An [exclusive claim](../../../../tools/trial_reservation.py) creates and syncs
`.ctest-unsettled` in **both** roots before destructive preparation. It binds
the directories and single-link regular files by device, inode and a random
per-trial token. Claims cannot be adopted on restart. Only their creator
verifies and removes them. No cleanup handler removes them on exception.
The file token is absent from published records.

1. Validate the plan, requested order and registration. Start in a new trial
   directory and verify claims before resetting fixtures or logs. Existing
   trials cannot be overwritten. A failed preflight may conservatively leave
   a claim even before launch.
2. Write owner observations and partial resources. The direct log, trace and
   JUnit can exist while still mutable. Failed retirement, uncertain family,
   trace or observer closure, or another owner's outstanding marker stops
   collection. Preserve both roots. A proved non-launch with closed probes
   releases its own claims and ends the invocation.
3. After independent reconstruction and marker verification, copy Last logs,
   scan sanitizer output, digest fixtures and binaries and inspect behavior.
   Recheck claims before marking evidence settled and releasing. A partial
   write or interrupted release can leave restrictive state. Use a new
   build root and evidence directory. No stale-marker reclamation is implied.
4. `guest-process.active` belongs to [the guest owner](../../../../tests/integration/process_execution.py).
   Marker absence only permits inspection. Guest command, run and result
   evidence must still pass `process_policy.results`. The trial does not
   remove or satisfy guest or managed-session markers.
5. A settled nonzero, failed test, timeout or incomplete resource observation
   can supply diagnostic artifacts and allow another worker if the safety
   checks passed. An interruption or exception stops the invocation.
   A new measure, setup or compare cannot bypass an outstanding claim.
   Actions only uploads successful setup, each explicitly released
   `trial_N` and an explicitly written `comparison`. No partial trial
   upload or automatic compare-on-interruption remains.

The existing guarded workflow checks inherited memory-event destinations.
[CTest configuration](../../../../tests/CMakeLists.txt) now also clears those
two variables for nested `build_config`, `build_provisioning` and `cpp_style`
under qualification setup. A [miniature registration check](controls.py)
verified the exact block for ordinary, managed and trial configurations,
including preservation for the guest test. It did not build Forge.

## 7. Versioned independent replay

`forge-ctest-trial-v2` applies to the setup plan, `retirement.json`,
`resources.json` and comparison. The plan binds the preset, absolute build,
rotated schedule and digests of the inventory, build identity and environment.
Both records must match the expected plan digest, preset, absolute trial path
digest (run), round, workers and exact command. Replaying a capture requires
its original paths. These checks establish internal consistency within a
trusted job. They do not authenticate an adversarial replacement of the
entire evidence set.

[The independent reader](../../../../tools/trial_evidence.py) imports no
live owner. It validates types, keys, nondecreasing integer clock offsets and
the event grammar. The owner trace contains `[offset_ns, operation, value]`
triples. Pending execution polls are coalesced. A stop-boundary pending
observation is explicit. The ordered facts for a started trial are

- `acquire`, `observe` or an attributed failure/exception, then `primary`
  with the latched stop. Launch failure or cancellation before spawn has
  no acquired identity.
- Applicable `drain`, `before_term`, `grace`, `before_kill` and `settle`
  observations paired with `members`. Requests require `authority` and
  a terminal `recheck` with a new census when applicable. `term` and
  `kill` record requests. Errors include the operation, diagnostic and
  lost-waiter flag. Grace and deadline checks constrain escalation.
- `seal`, a single `reap` and `absent` or accurately attributed failures,
  followed by `release`. A lost waiter precludes reap. Replay derives
  retirement and checks the reported flag, immutable status, cancellation
  and both durations. A marked contradiction is readable as failure.
  An unmarked contradiction, invalid authority or additional operation
  cannot pass.

`read_trial` reconstructs before reading final artifacts. It distinguishes
partial failures from malformed evidence and reopens the process trace,
JUnit, guest records and oracles. `summarize_trial` separates retirement,
execution, completeness and per-artifact checks. `trial_passed` requires
a natural zero with no forced cleanup, stop, timeout, measurement gaps,
evidence errors or failed checks. `compare` reconstructs every scheduled
row from inputs. All rows require confirmed retirement, and all serial
rounds must pass before a worker level can qualify. A missing row fails
that gate. A published comparison is a derived result, never input authority.

Historical cleanup summaries cannot enter v2. [Historical replay](attribution.py)
checks the immutable [CI.1b summary](../../ci1b-native-qualification.json)
using the exact original level calculation from
`4b0658ca20e12774665a96f63397b774a5b49e3d`. Both presets reproduce
their recorded levels. The retained aggregate lacks raw per-trial XML and
resource traces, so this check stops at the retained rows. The parent's
six historical synthetic reader tests also pass at their own revision.

## 8. Observed controls on Darwin arm64

macOS 26.7.3, CPython 3.12.16, CMake/CTest 4.5.1. All **19**
[owner tests](../../../../tests/integration/test_trial_owner.py) and **14**
[orchestration and comparison tests](../../../../tests/integration/test_qualify_native_ctest.py)
passed. Each row identifies the principal control, including simulated
boundaries where exercising a real failure would be unsafe.

| Controls | Observed result |
| --- | --- |
| Q01–Q02 | Real zero, 7 and signal retained. Script verified one consumption and no destructive request. |
| Q03 | Real forked writer produced late bytes before finalization. A persistent scripted member required TERM while reserved. |
| Q04–Q05 | Child rendezvous advanced the execution clock only. Real TERM yielded exit 0 or, after actual grace for an ignoring child, KILL yielded −9. Both primary outcomes remained timeout. A scripted exit at escalation prevented KILL. |
| Q06–Q07 | SIGINT during execution and SIGTERM during retirement produced a single cancellation path and one TERM. |
| Q08–Q09 | Real post-launch exception, injected startup/tick failures and failed spawn. Started children retired. A failed spawn created no authority. |
| Q10–Q12 | Lost authority at observation or immediately before TERM/KILL, permission failures on membership, signal, reap or absence, changed and disappearing statuses and conflicting final wait all restricted retirement. |
| Q13–Q14 | Virtual 15-second exhaustion, inert repeated retirement and denied late requests. Real repeated launch and descriptor control passed. |
| Q15–Q16 | Probe shutdown timeout, post-stop tick, damaged trace, resource errors and same-second identity ambiguity failed safely. |
| Q17–Q19 | First failure inhibited collection, worker two, another invocation, separate CLI processes, setup and compare. Snapshot of inodes, mtimes and bytes was unchanged. Contention, replaced claim and guest-marker cases preserved foreign state. |
| Q20–Q22 | Missing events, multiple waits, post-reap signals, conflicting status, invented success, wrong binding, partial artifacts and legacy substitution rejected. Truthful failed receipts remained readable and unqualified. |
| Q23 | Original six tests and both historical aggregate decisions reproduced as described above. |

The orchestration fixture used real CTest and `/bin/sleep` under `/usr/bin/env`
with simulated registration and metadata. Both trials closed, collected and
released, but their deliberately inadequate JUnit could not qualify. A
[separate control](evidence/controls.json) used the actual offline sandbox
and a single sleeping test. Replay verified the execution and trace before
scratch disposal. The retained run has two complete samples and remains
partial without guest or artifact collection. It includes five failed owner
traces and the diagnostics of 19 rejected alterations. The earlier exploratory
run yielded three samples. Counts vary with scheduling.

[Ten omissions](evidence/omissions.json) each reached the intended assertion.
[The harness](omissions.py) compiles one in-memory substitution, runs a
selected passing test and the altered version in isolated interpreters,
intercepts real signal primitives and requires exit 1 with the targeted
failure. The ledger retains expected messages, observed diagnostic lines,
return codes and source digests. It covers exclusive wait, reservation,
escalation recheck, seal, terminal consistency, failure latch, observer
shutdown, artifact inhibition, restart refusal and independent reconstruction.
An initial relative launch fixture needed an absolute wrapper. An initial
terminal mutation stopped at a reader rejection. The retained controls
exercise the intended live assertion after those fixture corrections.

## 9. Binding and qualification reassessment

[Assessment](assessment.go.txt) applies the original BUILD.1-V.2 functions
to Git objects, public sealed receipts, worker selections and both validator
modes. It first reconstructs the previous membership exactly. In the inherited
[map fields](evidence/bindings.json), `candidate` means parent and `combined`
means Q1 producer. The [28 full selections](evidence/membership.json.gz)
use sorted path-to-digest maps. Directory keys end in `/` with empty values.
Application and runner source IDs use the accepted path, NUL, digest and LF
encoding.

| Selection | Parent → producer | Finding |
| --- | --- | --- |
| Reviewed | 1,929 → 1,934 | Five edited paths and five additions. All 119 outside-guard files preserved. |
| Sealed guard | 1,810 → 1,815 files, 264 directories each | Same ten paths. Replayed live guard matched the sealed receipt. |
| Application | 1,808 → 1,813 | Source ID `23210781764eb2810190c7b9e59923ffec419ecfda47c46a8be931a0428132ab`. |
| Worker, Darwin/Linux × arm64/amd64 | 54 → 54 each | Identical input maps including embedded files. Local worker SHA-256 `9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e`. |
| BUILD.1-V inventory and ARM64 runner selections | 30 → 30 and 14 → 14 per OS | No compiler input change. Bootstrap, launcher, module and vendor maps unchanged. |
| Ordinary applicability, pilot | 1,026 → 1,031 and 845 → 846 | Pilot sees CMake and both test paths. Five memory lists, native differential and three capture/verification scopes see only the CMake edit. Shared scalar and block recovery unchanged. |

The changes are the trial CLI, round action, workflow, CMake registration
and existing test, plus the owner, sampler, reservation, reader and new
owner tests. No Go source changed. [Expanded review](evidence/review.json)
includes the prior 25 supplemental controls and ten Q1 programs, 1,969
files in total. Protected identities and the original catalog projections
are unchanged.

[Direct contracts](evidence/qualification.json) still comprise **29 active**
observations, 36 form links and 134 distinct selected paths among 459
retained contracts. Three direct inputs changed for each active observation
relative to the parent. CMake and the trial CLI already differed from the
reviewed sources. The comparison test adds one new difference. For each of 19 ordinary observations the difference grows from 16 to 17
paths. For each of ten managed observations it grows from 13 to 14. No additional active contract exists to become
stale. The supplemental ledger also counts historical references to the
edited paths separately.

The inherited [prospective selector](evidence/prospective.json) grows from
311 to 315 shared files. All 29 prospective identities change by five edits
and four added tools. It omits the new standalone owner test. [Wider review](review.py)
adds it explicitly in a separate 316-file shared projection and records
each expanded prospective identity. No accepted map, association or
qualification successor was changed.

| Check | Separate main | Parent and corrected producer |
| --- | --- | --- |
| Coverage, 59 methods | Pass | **9 failures in 8 methods**, exit 1 |
| Qualification evidence, 66 methods | Pass | **4 failures in 4 methods**, exit 1 |
| Qualification, 78 methods | Pass | Pass |
| Changed active observations | 0 | 29 |
| Structural forms, stale / unqualified / unknown | 0 / 31 / 1 | 29 / 2 / 1 |
| Historical forms, same order | 7 / 24 / 1 | 31 / 0 / 1 |

[Exact assertion comparison](evidence/regression.json) matches the accepted
logs by ordered method, subtest, expression, result and full verbose
diagnostic after normalizing only elapsed suite time and traceback checkout
prefixes. No additional, removed or rewritten failures. Both validator modes
completed with zero validation errors and no pending contract edit. Historical
pilot readback validated. The stale observations remain stale.

## 10. Reproduction and preservation

[Commands and prerequisites](reproduction.md) cover both clean replay
and fresh observations. [The archive](evidence/checks.tar.gz) contains
the logs, full validator JSON, selected public sealed fields, closure
lists and tooling observations used for the comparison. No live capability
or runnable worker is required for readback. The [checksum manifest](SHA256SUMS)
also covers the separate machine-readable ledgers and scripts.

| Local check | Result and archive member |
| --- | --- |
| Guard, process inventory, differential, workspace and style | 9, 17, 74, 14 and 18 tests passed. Worker selection and the nested qualification-evidence entry point passed separately. `checks/test_*.log`, `checks/worker-selection.log` and `checks/native-qualification-evidence.log` |
| Go tools | Vendored build, vet, formatting, ordinary and race tests passed. Each run had 213 top-level cases and 774 passing results including subtests and seeds, zero skips. `checks/{go,race,regression}.log` |
| Sealed job and publication | 97 lifecycle observations. All 43 competing calls preserved protected state. Miniature external and standard Dev, Sanitize and Release routes, serial and refusal paths exercised. `tool/{live,live-guard,reuse,lifecycle}.json` |
| Offline and protected comparison | 100 diagnostics, 40 shared decoding checks, 128 matching admissions with two expected summary failures and all 35 stage rows matching. `checks/{tooling,session}.log`, `checks/stage-session.json` and `tool/{bare,protected,stages}.json` |
| History | Identical before/after logs for 45 R7, nine local F1, six retirement, nine retirement correction and 28 integration entries. 17 protected hashes agree across parent, producer and comparison main. `checks/{before,after}.history.log` |
| Quality | `make format-check`, offline lint provisioning, `make lint`, actionlint, shell syntax, ShellCheck on Q1 scripts and whitespace checks passed. Existing clang-tidy diagnostics include header guard and ignored cleanup-result warnings in unchanged C++. `checks/quality.log` |

## 11. Limits and independent obligations

The claim is about trusted, stable local job paths, cooperating lock users,
a single Python main thread and a waitable direct child on Darwin arm64.
It excludes hostile concurrent path replacement, foreign native waiters,
arbitrary escaping processes, power-loss durability and uncatchable
termination. A hard stop can leave partial data or live work. A retained
reservation is a refusal to proceed, never proof of safe reclamation.
The independent reader verifies recorded facts and consistency. It cannot
prove that a dishonest producer reported every syscall.

These controls support criteria 1–10 within that scope. Criterion 11 is
a publication-time check of the draft, remote head and held workflows.
Independent review must judge the evidence and any future producer
qualification. No hosted job, full native trial, production application,
full LLVM mechanism or new performance campaign was used. The separate
owner suite runs explicitly in [checks.sh](checks.sh). No new CTest
registration or concurrency defaults were introduced.

[The outstanding prerequisites](../tool-r7/transition.md#independent-prerequisite-matrix)
remain in force, including BUILD1-NATIVE-1 through 7, BUILD1-INTEGRATION-1
and 2, A1.EXEC.1 Disposition D, ordinary and managed producer evidence,
independent reconciliation and successor approval. No guest redesign,
BUILD.2, TOOL.R8, main reconciliation, Python authority transfer or strict
AOT contract change is implied.
