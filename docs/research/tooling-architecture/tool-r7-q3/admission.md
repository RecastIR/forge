# One cooperative reservation per physical host

[Overview](README.md) · [Settlement](settlement.md) · [Scheduling inside a grant](scheduling.md)

## Boundary and authority

The accepted design uses one admission protocol for supported Forge tasks. Limit
active development tasks to two, including lightweight sessions. At most
one task holds a heavy allocation. Releasing a task slot cannot release
an allocation. A native job may use its normal internal workers under
one grant. This preserves concurrency inside the job and excludes a second
independent build, benchmark, suite or campaign on the same resource.
The enrollment and hold rules for the two historical claims bind the
accepted Q3.0a clearance. They are [later amendments](readiness.md#changes-after-architectural-acceptance)
awaiting consolidated review.

Start with a trusted Darwin host. All cooperating worktrees, shells and
sessions share one operator-provisioned local registry and independent
anchor. Bind the configured resource ID to the physical machine or
operator-declared contention domain, registry directory identity,
ownership, filesystem and current incarnation.
Keep the stable domain key across restarts. Treat a changed incarnation as
a recovery input. A different account, VM, mounted alias or container sharing
that machine must use the same authority or be excluded from supported
heavy execution. Separate runner names do not prove physical separation.

No per-checkout registry, caller-selected namespace, temporary-directory
fallback or implicit bootstrap. Inventory #132 and the earlier Dev guest
claim without touching their files. Bind both continuing exclusions and
the [accepted administrative clearance](decisions.md#operational-clearance)
as separate inputs. The two historical markers alone no longer veto future
capacity on this host within that scope. Never treat them as settled,
reuse their resources or generalize CUST-01. Unknown or changed obligations,
missing clearance evidence or an inability to isolate either quarantine
block admission. Require fresh owner checks and an explicit operator record
of exclusive coverage before first use. Missing or split configuration,
unknown physical sharing, inaccessible state or unsupported storage denies
admission. This is cooperative exclusion. Unregistered processes and
arbitrary same-user tools cannot be confined by this protocol.

## One serialized decision

Use one stable registry lock file for **transitions**, never child waits.
The [history integrity contract](history-integrity.md) binds the single
decision history to a separate latest commitment. Neither a lock nor a
valid history alone grants capacity. A pending or uncertain transaction
blocks admission from every state below.
Open relative to a verified directory handle, refuse links, unexpected
owners, replacement and multiple names for the lock, and recheck physical
identity under the lock. Existing R7, trial and differential directory
locks protect different resources. Do not add a second lock on any of them.

```mermaid
stateDiagram-v2
    [*] --> Free: verified enrollment without blocking holds
    [*] --> Held: blocking external obligations
    Free --> Reserved: durable exclusive grant
    Reserved --> Running: bound caller and local claims
    Reserved --> Closing: refused before launch
    Running --> Closing: completion or stop
    Closing --> Free: verified close and release commit
    Reserved --> Held: uncertain construction
    Running --> Held: owner loss or ambiguous work
    Closing --> Held: missing proof or failed commit
    Held --> Free: reviewed clearance and verified new commitment
```

1. Require independent replay of the complete history and anchor. Under
   the registry lock recheck the exact verified heads, enrollment, storage
   identities and obligations. Register a unique task before work. Two
   registered tasks may read and design concurrently. Old task slots need
   explicit closure or administrative review on loss. Reconcile any
   externally tracked active tasks at deployment. An idle chat is no proof.
2. A heavy request names task, immutable producer and plan, physical
   source/build/output roots or verified parents for new leaves, requested
   work, authorization, cancellation state and deadline. Check conflict,
   queued precedence, outstanding capacity obligations and remaining budget.
   Refuse any unknown, new or changed obligation as in [Boundary and authority](#boundary-and-authority).
   Reserve the entire resource in one transaction before any heavy side effect.
3. Record ordered events with generation, predecessor digest, monotonic
   offsets within a clock domain, request digest, disposition, reason,
   affected owner and outstanding obligations. Apply the
   [commit sequence](history-integrity.md#one-transaction-under-the-existing-lock)
   to every decision. Never issue a grant from a prepared record, a
   restored prefix or a commitment lacking verified readback.
4. Supply a private capability through a protected channel. Retain only
   its binding in evidence. Validate the live grant, generation, narrower
   purpose, path ancestry and remaining limits on each delegation. Register
   each borrow before handing off. A nested caller cannot extend, transfer
   to a peer, release or reacquire its parent. No uncontrolled descriptor
   or capability inheritance by tested programs.
5. Serialize cancellation with issue of launch permits. Persist an in-flight
   obligation before dispatch. Stop wins over any unissued permit. Already
   issued work must return a proven non-start or a settlement trace, even
   if its caller dies. Cancellation removes pending queue entries and
   wakes waiters. A stop during host reservation closes a zero-child
   attempt only after verifying no side effect or borrow remains.

Use FIFO among eligible heavy requests, one outstanding request per task.
Fail fast for non-waiting callers. Waiting is bounded by the caller's
allocation and job limits. Record enqueue, refusal, withdrawal and grant.
Never reclaim based on age, PID reuse, loss of a lock, disconnection or
an expired heartbeat. A dead owner leaves durable non-free state even if
nobody can append a `Held` event. Availability loss is intentional.

## Supported entry points and order

| Heavy boundary to enroll | Delegate under the same grant | Keep local authority |
| --- | --- | --- |
| Make, provisioning involving builds, configure, compile, sanitize, lint and nested build tests | Selected presets, fixed worker policy, local heavy subprocesses and private scratch | Original configuration lock, cache and R7 handoff. Nested independent roots retain their own guards. |
| Native shell, sealed live worker, ordinary CI job and trial or benchmark entry | Fixtures, CTest, driver operations, diagnostics and actual compilation by quality tools | Existing CTest scheduling, guest locks, stage ownership and trial reservations. Round processes must prove handoff or close before a new grant. |
| Differential, mandatory negatives, startup, campaigns and native references | Partitioned workers, configuration, build, execution and collection | Q2 root and nested claims, cancellation registry, products and reference producers. No extra grant per worker. |
| Direct developer or research invocation | Enter through a reviewed admission-aware wrapper for heavy work, including manual CMake/CTest on ordinary roots | Raw tools cannot participate automatically. They cannot touch managed roots or supply evidence of cooperative exclusion. |

Acquire host capacity first, then local claims in their established order,
then internal permits. Never wait for capacity while holding a conflicting
directory lock. Release local borrows in reverse dependency order. Do not
hold the registry transition lock across local acquisition, workload publication,
I/O on child streams or independent verification. On local acquisition
failure close the host attempt with evidence of what was and was not
acquired. Leave ambiguous partial acquisitions quarantined.

### Release and independent readback

Close admission, revoke unused permits and join all known borrowers.
Freeze immutable execution evidence and local dispositions. Require the
independent reader to reconstruct a complete grant-to-close history,
all start/non-start decisions, terminal consistency, drain and absence,
no outstanding writers or delegated work, and checked storage isolation.
The original holder then rechecks generation and evidence digests under
the lock and commits release through the same anchored protocol. Require
[reconstruction of that exact transaction](history-integrity.md#recovery-without-execution)
on interruption or lost acknowledgment. Keep reuse blocked until the
independent reader verifies release and settlement together.

A failed assertion with confirmed settlement may return host capacity.
A missing mandatory observation still fails qualification. A quarantined
root can remain excluded after host clearance only if its owner contract
allows isolation and inactivity is independently established. Any
uncertainty about current safety or settlement needed for ordinary release
keeps the host held. Keep [exceptional recovery](settlement.md) outside ordinary release.

Retain accepted and denied decisions in a separately readable archive,
including the close witness and release record. The reader checks unique
issuance, task and heavy limits, nesting, clock domains and non-overlap
across worktrees. Archived copies support historical review. Only the
current independently retained anchor can establish agreement for live
admission within the [specified trust limits](history-integrity.md#choice-and-failure-boundary).
If either store is unavailable, refuse locally and retain the failed
request for review.
