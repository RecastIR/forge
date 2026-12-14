# TOOL.R7-Q2 · Differential process retirement

**Recommendation for independent review — ACCEPT the bounded correction.**
Disposition D stays in force. There is no authorization here to execute, lift a
restriction, activate a contract or change production authority.

[Reproduction](reproduction.md) · [Control matrix](controls.md) ·
[Checksums](SHA256SUMS) · [Reader](../../../../tests/differential/retirement.py) ·
[Operator guidance](../../../../tests/differential/README.md)

## Decision register

| Decision | Recommendation | Basis and open decision |
| --- | --- | --- |
| D-H | Unresolved historical cause | One post-wait EPERM is established. The prior group census, status and signal sequence cannot be reconstructed. Neither later success identifies the group or explains the denial. |
| D-I | Accept implementation assurance | One waiter, reserved destructive phase, terminal consistency, timed settlement, permanent seal, consuming wait, separate absence and ownership release are independently checkable within the supported model. Requires independent review and maintainer acceptance. |
| D-F | Continue withholding qualification | The implementation supplies a case for review. The previous diagnostic is spent, 29 observation contracts are stale, prior assertions remain red and there is no new authorization. A local pass grants no admission. |

The assessed target is **Darwin ARM64**, with trusted, cooperative build jobs,
a default SIGCHLD disposition, exclusive waiting, an initially private session
and descendants remaining in that group. A participating tool must not detach,
change credentials or delegate work to an independent service that outlives the
group. The writable tree must be private to the invocation. No evidence here
extends that model, certifies hostile containment or establishes a second host.

## Provenance

| Role | Git object |
| --- | --- |
| Consolidated candidate and branch point | `d2b5e9850d423aacb5df9c34719a29a76c9d3e6c` |
| Q1a publication | `f8845b7091416f3847f3f69785edf51ef4d439de` |
| Q1a measured producer | `9fc59a8f18ccfa56177639c173a68cb4b4faac10` |
| Separate main comparison | `827e96d753a96bbbc25a75735c802431c7b38947` |
| Failed A1.EXEC.1 producer | `28aba557c6a698d7d8940e580544a0a6fefa8b88` |
| Single diagnostic, verified through [GitHub](https://github.com/RecastIR/forge/commit/943f248d089060358c56ada3fb79ad63b4dccef5) and the original ZIP | `943f248d089060358c56ada3fb79ad63b4dccef5` |
| Bounded workspace producer | `4229677841f8036888e3594e48a7541e592ee59c` |
| First implementation | `efc67e2dec9d4a70926be8b64c0e3709d9c89787` |
| **Measured Q2 producer** including quarantine follow-up | `93cb27253d81787677b48e06f60c4bf9cf6ea442` |

The first two objects share tree `e1257bf558477e11075d40bb11733ca00eacf702`.
Q2 starts at the consolidated commit. No main changes were reconciled.
The final publication adds research evidence and adapts a synthetic A1.2 test
outside the measured selection. No frozen workload, active catalog, reference
or production compiler was changed. The diagnostic commit was unavailable in
the local object store. Its remote diff added the observer and one-off workflow.
The stored diagnostic remains evidence only for that producer.

## What failed

[Allocation four](../../application-workloads/a1-exec1/hosted-qualification-fourth.md),
run [48877853344](https://github.com/RecastIR/forge/actions/runs/48877853344)
attempt 1, ran on macOS ARM64 26.7.3 build 25G342, image 20261207.0551.1.
[Archive verification](history.py) reads
`artifacts/macos-arm64-differential-debug-a1/arithmetic/flag_sbb/result.json`
directly from the fourth archive. Its SHA-256 is
`665aaf6154805b4d093727b448a6842283dfc27dfa609f5fb4369a33f8ff9b6b`.
The Debug O2 row equals the failure retained in the aggregate. Compilation
passed, exit zero was observed, the direct child was reaped with zero and
the subsequent `killpg(83659, 0)` reported EPERM. The owner left
`group_empty=false`, marked retirement unconfirmed and reported infrastructure
failure. Comparison did not run. Ordinary and combined qualification failed.
The 19 ordinary validation failures reflect lost usable evidence.
They establish no arithmetic mismatch.

The [separate single-use diagnostic](../../application-workloads/a1-exec1/retirement-diagnostic.md)
ran once on the same OS build and runner image in run 48893306283. Its ZIP
and all three member hashes match. The SBB group there was 1456. The retained
59 events and successful cleanup show non-recurrence in that run. The grant
was consumed. [Workspace closure](../../application-workloads/a1-exec1/qualification-closure.md)
at run 48956426210 attempt 2 accepted the bounded workspace with the original
attempt-1 Debug and Release native records and refreshed reference and aggregate
evidence. The four baseline and O2 bindings were checked by re-creating
the producer's canonical JSON digest, distinct from the raw archived file hash.
No observation receives credit against a different producer.

### What the kernel evidence permits

The [retained investigation with pinned Apple sources](../../application-workloads/a1-exec1/retirement-investigation.md#darwin-evidence-and-hypotheses)
distinguishes process reaping, group lookup, iteration and permission to count
a target. In the inspected [XNU signal implementation](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c),
an explicit group lookup followed by no counted target can produce EPERM.
The [iteration logic](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c#L4266-L4347)
and [membership query](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/proc_info.c#L359-L485)
observe different things. Public source is a model, without proof of the exact
running kernel implementation or runner policy. A post-release number has no
proven lineage.

| Hypothesis | Support | Counterevidence or limit | Missing discriminator and value of further work | Confidence in historical cause |
| --- | --- | --- | --- | --- |
| Remaining descendant | Direct exit alone cannot rule one out. | Small scalar harness has no expected fork. An accessible live member would ordinarily give occupancy. | Pre-wait members and terminal states could narrow a recurrence. | Low |
| Zombie-only group | Visibility in the membership query can coexist with no countable signal target. | The known leader was already reaped. This needs another retained member or reference. | Pre-wait census plus kernel lifetime evidence could distinguish some cases. | Plausible mechanism, low attribution |
| Departure during group iteration | Lookup and target counting are separate. | No retained membership timeline. Adjacent successes do not resolve this interval. | Kernel ordering at the original call is unavailable. Future user-space traces can only bound the interval. | Low |
| Numeric reuse | Wait released the direct identity. | Reservation held up to release. No evidence of wrap, replacement or competing owner. | Historical attribution would require contemporaneous provenance. No reuse experiment or foreign lookup is warranted. | Low |
| Credentials or sandbox | EPERM is consistent with denial or no eligible target. | Same job had other successful probes and the later matched image succeeded. A blanket denial fits poorly. | Exact policy and credentials at the time are absent. An ordinary rerun cannot recover them. | Low |
| Visibility limit | The former bounded query was conditional and its observations were discarded. | Lack of visibility alone does not establish a denied probe's target. | Recording the bounded census distinguishes incomplete visibility from settlement. | High evidence limitation, unknown causal role |
| Ordering defect | The old owner could miss settlement or finish its budget and still confirm. | This was a natural exit and the actual final probe failed closed. No trace shows either defective path occurred. | A contemporaneous ordered trace could establish the path in a future event. | High current defect, unproven historical link |
| Insufficient evidence | The summary omits reservation, wait checks, group sequence, resource release and timing. | It does establish the original failure disposition. | The missing observations cannot be reconstructed retroactively. | Established limitation |

## Owner and caller inventory

Against the failing producer the consolidated `process_owner.py`, `native.py`,
`profile_ownership.py` and campaign tests match. The runner, evidence helpers,
coverage and qualification readers and differential tests differ. In particular
the runner and tool readers acquired build ownership and publication checks.
A diff of the owner alone would miss those changes. See the [original decision](../../compilation-validation/build0d/maintainer-decisions.md),
[compound outcomes](../../compilation-validation/build0d/compound-outcomes.md)
and [R7 transition restrictions](../tool-r7/transition.md).

| Caller or boundary | Commands and authority | Evidence and terminal consumer |
| --- | --- | --- |
| `differential.py` | `analyze` owns inspect and analysis through `native.command`. Lift uses `command_status` with diagnostics. Both variants use the same canonical lifted IR. | Case v3 and command history, indexed by the existing suite. `coverage_report` validates before the qualification evidence layer consumes derived observations. |
| `SuiteBuild`, `HarnessProjects` and standalone builds | One worker per private graph or a serial negative slot. CMake configuration and target build cover optimization, LLVM verification, object realization, runtime and harness compilation and link within their groups. | Configuration log, compilation log, IR and objects. Nested CMake tools are descendants, with no independent direct-child wait claim. A successful shared configuration is recorded where it ran. |
| Native harness and workspace | `native.execute` drains both bounded streams in a fresh directory. Workspace adds lifecycle and adverse controls, truncated and misaligned requests and terminal trap. | Exit and cleanup bind the variant. The four extra command traces bind both sidecar rejections, lifecycle controls and trap. `workspace.accept` and coverage check retirement before acceptance. |
| Negative suite, startup and diagnostics | `test_native_differential` collects nested command histories including expected failures. Startup records compiler, lipo, both otool checks and execution. Dispatch and lift helpers use owned capture. | Mandatory negative suite v2, standalone startup v2, retained diagnostics. A stale-reference rejection can precede every command. Compiler rejection, timeout, signal and semantic mismatch retain separate meanings. |
| Parallel selection and shutdown | `run_selection` partitions the catalog. Each worker installs its own graph and command context, sharing a single admission registry. Pool shutdown joins workers. | Command owners alone run cleanup. Cancellation asks them to stop. Finished and partial results remain diagnostic on uncertainty. |
| CPU.3f supplemental batches | `campaign_execution` owns only native batch commands. `capture_campaign` reserves output. Its separate preparation infrastructure and reference calculations remain separate owners. | Fresh experiment v4, batch replay in `campaign_evidence`. Incomplete or interrupted batches cannot supply a qualified prefix. No fresh production Linux capture is admitted here. |
| Prior A1 research | A1.EXEC.1 `local.py` is a historical Linux-only script. A1.2 preparation and capture call command, build and execution helpers and replay checks retirement and workspace lifecycle. | Use their pinned code and original bindings. Linux launch is closed without isolated visibility and the frozen A1.2 preflight rejects changed sources. No fresh A1 capture path is authorized. Only the synthetic Adler mock uses current evidence. |
| Other owners | Windows reference lifecycle, Docker/Wine, guest process owner, BUILD and Q1 trial ownership keep separate responsibilities. | Windows and Wine formats are unchanged. The differential owner imports only the existing Darwin waitid adapter and the reviewed bounded query. No generic supervisor or Go migration. |

## Current defects and correction

[Candidate witnesses](evidence/baseline.json) use intercepted operations. A running
leader reached both requests with no census. A zero-budget close and a malformed
singleton could both reach a successful summary after synthetic ESRCH. A summary
alone satisfied the old predicate. A failed cleanup could reach O2 and then
both variants again on reuse. The synthetic lost-wait witness replaces the
observation method, bypassing the original Linux ECHILD latch. It demonstrates
a reliance on that side effect, without showing that Linux lost identity in
the historical job. No observed real double reap, foreign signal, credential
change or PID reuse is asserted.

The old Darwin NOTE_EXIT and registration ESRCH paths supplied an exit hint,
without a signed terminal value or proof of continuing wait authority. Linux
used WNOWAIT but reduced the result to a boolean. Popen wait could consume
status, including the constructor's failed-exec path. Popen context exit,
poll, finalization and deferred cleanup also provided implicit wait surfaces.
The old cancellation method could observe and signal independently of the
normal waiter. The later close started its own cleanup interval. Membership
polling was limited to a previously detected Darwin descendant branch and
loop expiry had no permanent failure of its own.

The [new owner](../../../../tests/differential/process_owner.py) admits a
constructing owner into the registry before spawn. The [CPython POSIX constructor](https://github.com/python/cpython/blob/v3.12.0/Lib/subprocess.py)
can consume a failed exec before transfer. A known constructor reap is reported
separately. A transferred child belongs to exactly one owner even if the
constructor subsequently raises. Its private Popen disables implicit waits
and finalizer reaping. The supervisor defers main-thread stops through launch
and retirement. A stop only records a request. One serialized owner observes
with WNOWAIT, keeps the first visible exit, and gives a visible natural exit
priority at the wait boundary. A timeout, stream overflow or interrupted read
that already occurred remains the primary failure. Cancellation during a
blocking launch can spend the cleanup budget before control returns.

While the status is reserved, a terminal leader alone settles. A two-slot
membership observation can demonstrate additional members without enumerating
the host. The owner revalidates authority before a group request and rechecks
a terminal census that could have changed. A denied group request remains a
failure even if a freshly authorized direct fallback limits the damage.
Missing visibility, an invalid sole member, loss of wait authority, a changed
terminal value, unclosed resources and budget expiry are restrictive. Failure
can leave an outstanding child. No blind destructive recovery is authorized.

The owner seals permanently before the sole successful consuming wait.
Only bounded nonblocking wait attempts and a non-destructive final group check
remain. ESRCH is necessary. EPERM, EINTR returned to the caller and unavailable
observations fail immediately. Occupancy can be observed again inside the same
second, without signaling. Persistent occupancy or a late ESRCH fails. An
unrelated reuse could therefore cause conservative refusal. Repeated close
returns the cached record or refuses a failed reconstruction without repeating
operations. The main thread does not reap workers' children.

## Evidence contract and environmental integrity

`forge-differential-retirement-v2` stores ordered nanosecond offsets, operations
and values. Acquisition binds the group, argv digest, owned pipes and registry
participation. Primary disposition carries the initial status and cleanup
origin. Membership samples bind signed status and the bounded observation.
Authority, request and result precede settlement and seal. Reap, absence,
stream close and registration release follow. Failure remains latched.
The reader recomputes the original summary fields from this trace. It enforces
event order, types, terminal agreement, one second, release, and exact
summary agreement. There is no second mutable success flag. A correctly
recorded failure can be replayed as a failure. No-child launch failures are
outside the successful retirement contract.

Cases bind command order and digest, configuration when invoked, both builds
and executions and applicable controls. Negative tests bind histories and
startup checks its successful command sequence. The reader validates what
the trusted producer recorded. Hashes detect inconsistent binding, without
proving that a malicious producer reported every syscall. Exact previous
generations remain in Git and archived bytes. Replay old cases, startup,
negative and campaign evidence at its original revision. The pinned legacy
predicate in [observations.py](observations.py) recovers SBB failure and the
separate diagnostic and workspace successes. None of those six summaries
meets fresh admission. The unchanged suite index is a locator. No legacy
receipt is silently upgraded.

An unresolved retirement closes admission before another command, cancels
peers, stops variants and subsequent cases and keeps the invocation claim.
The same shared differential root covers ordinary Debug, Release, negative
and startup stages. Private output roots get their own reservation. The
existing build guard rejects reserved ancestry across invocations. Directory
locking serializes cooperating entrants. Only the creator can release the
same singly linked marker in the same root after registry drain. Lock release,
PID disappearance and elapsed time confer no reclamation authority. Missing
or replaced reservations fail closed. The trust boundary excludes hostile
filesystem races, a different writable alias outside the protected root and
arbitrary unrelated jobs.

Keep scratch, intermediates, logs and partial JSON for diagnosis. The follow-up
also prevents the negative harness from moving failed intermediates after
uncertainty. A settled nonzero command has no outstanding resource obligation.
A quarantined invocation cannot publish stage timing or upload products through
the differential action. Missing producer evidence fails the aggregate.
The gate also checks generation, run binding, index and command histories.
A consumer that copies bytes outside this boundary without the marker must
still validate evidence. Do not copy or reuse a quarantined tree. Preserve
it for operator review and use a separately provisioned isolated root only
after review. No automatic reclamation procedure is proposed.

## Memory and Resource Safety

The owner holds the child status, reservation deadline, trace and Popen pipe
objects. Selectors borrow pipe descriptors while reading. They leave scope
before the final close, and the owner records each close and registry release.
The caller owns file-backed logs, helper output and temporary input through
context managers. Workers borrow the shared registry until pool join. A
failed release keeps the claim. The invocation owns its directory descriptor,
lock and marker. Normal scope exit closes the descriptor even on refusal.
Context tokens are reset in finally blocks. No new inherited handle, process
list collector or background reaper is installed.

[Controls](controls.md) include constructor failure, implicit waits, pipe
failure, registration failure, concurrent stop, retained writers, repeated
close and descriptor checks. A failed wait or release cannot guarantee that
the kernel has no remaining obligation. The claim and diagnostic are the
remaining protection. A user-space deadline cannot preempt a stalled kernel
call. Expiry prevents acceptance. No guest lifetime, C++ memory or AOT
semantics changed.

## Remaining work

Independent review should challenge command completeness, exclusive reaping,
the Darwin membership premise, cancellation ordering, failed launch and
reclamation boundaries, then accept or reject D-I explicitly. D-H can remain
unresolved. Keep D-F closed until the maintainer decides Disposition D,
reviews producer and dependent form identities, handles inherited qualification
debt, and separately approves an exact producer, campaign scope, cost and
stop policy. No further incident diagnostic is requested. A changed absence
predicate would need its own platform-backed architecture decision.

All seven BUILD1-NATIVE and both BUILD1-INTEGRATION obligations remain open.
There is no full native qualification, managed or ordinary campaign,
production transition, successor activation, BUILD.2, R8, main reconciliation,
merge or change to PR #127. The proposed owner has focused local testing only.
Independent acceptance and future admission are outstanding. The draft PR
head and hosted-run check are external publication facts reported separately.
