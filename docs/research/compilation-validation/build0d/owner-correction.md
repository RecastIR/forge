# BUILD.0d.3 — Differential owner correction awaiting qualification

The maintainer approved D01–D04 on December 10, 2026 in the task reply
“Approve”, with the [recorded scopes](maintainer-decisions.md). D04 is a blocking
correction, not a deferral or merge authorization. The correction below is
implemented locally; **exact successor review and native qualification remain
outstanding**. The earlier [finding](differential-owner-handoff.md) remains an
accurate description of the reviewed `7f860127` implementation.

## Owner, borrowing and retirement

`tests/differential/process_owner.py` now owns each differential command's
`Popen`, process-group identity and pipe streams. `native.supervised` and its
consumers borrow this narrow interface (`pid`, streams, `returncode`, `wait`).
It creates no persistent worker, alternate compiler or general process service.

Normal waiting observes exit without reaping: Darwin uses Python's kqueue
process-exit event; Linux controls use `waitid` with `WNOWAIT`. On Darwin an
already-exited unreaped child can reject knote registration with ESRCH; that
indicates exit only under the explicit exclusive-reaping/default-SIGCHLD
precondition. No process is polled/reaped to determine that condition. Unsupported
observation backends fail before launch. Native Darwin behavior still requires
the final ordinary run; Linux mocks are not native evidence.

Once exit is observed, cleanup sends any required destructive group signal
while the unreaped leader still reserves the identity. It reuses the existing
bounded `profile_ownership._darwin_group_members` query and cleanup budget.
Only a positively observed sole exited Darwin leader permits omitting the
unnecessary group signal. The module import does not activate profiler worker
guards or change their restricted contract. Both dependencies are bound in
the new ordinary contracts.

The owner then finishes destructive signalling, reaps the direct leader and
performs only nondestructive group-absence probes. Cancellation and close share
one lock; cancellation after signal completion does nothing. Repeated close
returns the original result. The original exit code, cleanup errors, direct
reaping and group absence remain separate facts. Success requires confirmed
cleanup; timeout/overflow/exception retains its original classification with
attached cleanup facts and an explicit cleanup diagnostic if needed.

Constructor rollback retains a spawned handle even when construction raises.
The same bounded cleanup settles failed registration, worker cancellation and
exceptions. Owned pipes close once. On the main thread, repeated SIGINT/SIGTERM
is ignored only during bounded cleanup and previous handlers are restored.
Execution deadlines and both qualification watchdogs are unchanged; cleanup
uses the existing one-second ownership budget, not a new retry allowance.

The boundary is a process group, not a sandbox for descendants that deliberately
detach. External reaping is unsupported. Group probe denial or occupied groups,
including unreaped orphan zombies, remain unconfirmed. No `ps` fallback or
signals to discovered unrelated PIDs are introduced. In particular, an EPERM
never causes a reap followed by another destructive group signal.

## Exact observation transitions

[owner-contract-transitions.json](owner-contract-transitions.json) records all
thirteen old/new IDs and digests, plus the eighteen affected form digests.
The thirteen active `ordinary.arithmetic.*.ci4c1.v1` contracts receive
`ordinary.arithmetic.*.build0d3.v1` successors. Every historical contract object
and transition is retained byte-for-byte at the JSON-value level. The five
managed active contracts remain unchanged. No inputs, fixtures, selected cases,
expectations, observation scope, comparison policy, independent reference or
required configuration changes. Source bindings include the corrected native
helper, the new owner and its reused profiler membership/budget dependency.

The repository's [instruction qualification contract](../../../instruction-qualification.md#reviewed-ordinary-observation-contracts)
requires explicit review of these successors: the D04 approval preceded their
exact identities and cannot be represented as that review. Structural validation
checks the transition records, not whether a maintainer approved them. Ordinary
evidence from `5369a7a6` remains valid historical evidence of the old observer;
it does not qualify the new observer. D01–D03 preserve the original scopes and
do not accept new performance deviations from a future run.

## Validation and remaining publication gates

Retained local results are in [owner-validation.json](owner-validation.json) and
its linked logs. Tests cover signal-before-reap, late/concurrent cancellation,
post-spawn constructor failure, exceptional cleanup, original failure plus
cleanup failure, Darwin membership/exit-observation controls, denied probes,
normal/nonzero descendants and timeout/overflow. The two earlier Darwin adverse
controls now enforce the corrected ordering and explicit cleanup failure;
their unsafe retry-after-reap expectation is intentionally replaced.

This container does not promptly reap adopted orphan zombies. Direct local
NativeTests therefore failed the new group-absence requirement for the normal
orphan-writer cases. This failure is retained. The disposable Linux test reaper
then supplied the missing host reaping service and reaped only its own adopted
descendants; it never reaps a leader still owned by the live test process.
That test harness is not part of the product or native owner. No failure was
reclassified, and no group-absence assertion was weakened.

No new F1, lift or summary experiment was dispatched. One final ordinary CI
run follows final changes; exact contract review remains a separate merge gate. Until it
passes and publication is complete, D04 remains blocking, the correction remains unpublished,
INT.2b has no accepted final BUILD revision, and self-hosted macOS expansion and
INT.3 remain prohibited. Merge still requires separate authorization.

## Publication blocker: external merge

A fresh GitHub REST read before publication showed PR #98 was merged by `ziflex`
on **2026-12-10 at 13:51:31 UTC**, at original head
`7f8601270e6b475f408456155b251c8c3323566e`, producing merge commit
`14c470735f4421f6de1149c8076a51a7138435c7`. This agent did not merge it, push
the correction, or dispatch ordinary CI. The original draft/unmerged publication
requirement can no longer be fulfilled through that PR. The corrected owner,
integrated receipts and approval records remain local pending a successor
publication target in the same BUILD slot. No third active task was created.
The external merge does not qualify the new owner or satisfy D04.

The publication-target blocker was subsequently resolved by the maintainer
authorizing a new draft PR and one final ordinary run; see [publication.md](publication.md).
