# What survives a driver timeout?

[Overview](README.md) · [Owners](authorities.md) · [Resource release](admission.md) · [Control matrix](evidence.md)

## Decision on the stopped allocation

These findings address the original producer. For later host eligibility
see [operational clearance](decisions.md#operational-clearance).

Quarantine allocation `b933973e-4a81-4da0-8bfd-cb0a88faa048`. Preserve the
original private `build/tmp/rec2b1c` including `cohorts/dev`, marker,
scratch and logs. This judgment uses only the
[retained #132 export](https://github.com/RecastIR/forge/tree/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence)
and [execution record](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/experiments.md).
The separate settlement investigation reviewed additional records.
No live root or process inspection was used here.

| Question | Finding for this producer | What would be needed |
| --- | --- | --- |
| Did the direct command complete? | Yes at the outer CTest boundary. `dev.ctest.time` records 185.834 s and exit 8, corroborated by `halted`, `watchdog` and `end.json`. CTest reported three timed-out test processes. | Do not infer each driver's terminal status, consumption of its child waits or a Q1 trial from those reports. |
| Did all descendants retire? | Unconfirmed. No matching command ownership chain, reserved wait observations, group drain, final absence and outstanding-family resolution. | Contemporaneous evidence from the actual owners. Aggregate load samples, checksums and a later empty observation cannot reconstruct it. |
| Is execution evidence complete? | No. After the 5.70534 s fixture, `native_console`, `guest_stack` and `guest_image` each timed out at 180.104 s. Console exposes 25 of 53 successes. The other two streams are empty. | Fresh complete executions under separate authorization. These right-censored observations stay failed even if the machine later becomes available. |
| Can the physical allocation be released? | No release follows. The original owner reports preserved, descendants unconfirmed. The export records 540.422 of 3,600 s through stop confirmation. | Either valid owner settlement plus explicit release or separately authorized administrative recovery below. No leftover time is transferable. |
| May the interrupted root be reused? | No. The owner recorded an active start marker. Preserve it even after host recovery. | New authorized work uses a fresh root and new run identity. Any archival or disposal decision is separate. |

The earlier `stopped` record concerns the prefix-check refusal before
`dev-probe`. The two already observed calls were preserved. The later
watchdog halt ended the allocation. Q2's two earlier retired records
in `start.json` refer to different work. No production-equivalent
retirement record can be attached retrospectively.

### Separate host-clearance finding

After this assessment, the [Q3.0 incident ledger](https://github.com/RecastIR/forge/blob/509039bf41e3672747e4d80b63eb2f7263a0b1c7/docs/research/tooling-architecture/tool-r7-q3-0/incident.md)
reported another unresolved Dev guest claim on the same host. The
[original #129 progress summary](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/old-progress.json)
shows guest operation 558 pending at 94.451423 s. This earlier
`guest-process.active` claim belongs to a different producer from
the three #132 timeouts. Q3.0 found no supported adoption procedure
or verified intervening recovery. Neither marker proves a process is
currently alive. The original [clearance predicate](https://github.com/RecastIR/forge/blob/509039bf41e3672747e4d80b63eb2f7263a0b1c7/docs/research/tooling-architecture/tool-r7-q3-0/README.md#clearance-predicate)
applied to both claims.

The [independent review accepted in #134](decisions.md#operational-clearance)
established environmental integrity within scope after a verified restart.
No further recovery is required. Neither original owner supplied missing
retirement proof. Keep both historical allocations excluded and require
fresh authorization and checks for any new allocation.

### Exceptional recovery, requiring a separate owner decision

For an enrolled resource, first follow [transaction reconstruction](history-integrity.md#recovery-without-execution).
A restored registry, a missing anchor or a changed incarnation cannot
start a fresh available generation. The historical incidents predate
this proposal. Never invent anchor records for those producers.

1. Keep admission closed. Inventory only authorized original records by
   allocation, producer, host incarnation and storage identity. Preserve
   unmodified originals and record hashes and gaps. A missing record is
   an unresolved obligation.
2. Have the responsible maintainer and resource operator review any
   contemporaneous owner proof against the original contract. If it
   cannot settle, leave that generation quarantined. A replacement,
   independently isolated resource can be considered separately.
3. For the same physical resource, request explicit operator approval
   for a controlled lifecycle boundary such as retirement and reprovisioning
   of the whole isolated runner or a separately coordinated full host
   restart with affected users' consent. Require positive independent
   records of the old and new incarnations, no automatic resumption,
   verified custody of protected evidence copies, termination of the entire
   authorized execution domain, exclusion of persistent delegated work
   and continued isolation of old storage. A changed timestamp, reboot
   claim alone or process-group probe is insufficient. If the boundary
   cannot be established, continue the hold.
4. Record an independently reviewed **administrative clearance** for
   future capacity only, linked to the old unresolved allocation. Require
   reviewed continuity or replacement enrollment and a new explicit
   admission decision. Never convert that clearance into
   successful retirement, remove historical markers or resume an attempt.

This procedure describes future enrolled resources. The separate Q3.0a
clearance predates enrollment and creates no registry transaction.

## Alternatives for future work

All alternatives must meet the same [evidence requirements](evidence.md).
Trusted Darwin ARM64 jobs, default child status handling, private stable
paths, no competing waiter and cooperative group-contained tools are the
initial supported boundary. Tools that detach, change credentials, move
groups or outsource work beyond the job need a separately verified owner
or isolation boundary. Reject unsupported paths before dispatch.

| Arrangement | Who waits and what survives | Failure, evidence and release |
| --- | --- | --- |
| Leave commands inside Python with earlier cancellation | CTest waits for the driver. Driver requests bounded stop, drains, seals and waits before the outer limit if still alive. | Useful early warning. A hard watchdog or blocked driver can destroy the only waiter before final absence. Preserve the partial journal and hold resources. Insufficient alone. |
| External Python service using existing Q2 mechanisms | Existing stage retains CTest. A separate operation process outside its interruption scope launches and exclusively waits for delegated commands. Reuse registry, pipe handling and retirement checks. | Viable under the same deadline, durable journal and disconnect protocol below. Needs separation of differential plans, signal scope and scratch rules from native command semantics. Never transplant differential success receipts. |
| **Operation-scoped Go owner** | Existing R7 worker hosts the delegated operation above CTest on that path. An ordinary Python stage could start the same reviewed service outside CTest while retaining its CTest wait. CTest alone waits for drivers. Only the service spawns and consumes accepted native command waits. | Reuse the BUILD mechanism after extraction and parity review. Survives driver loss, can close admission across suites and preserve partial bytes. Requires new pipe and delegation controls. Owner loss still quarantines. Preferred. |
| Wrap only CTest with Q1 | Trial owner reserves CTest's status, handles bounded cancellation, seals, waits and confirms group absence within its contract. Drivers retain their waits. | Preserve trial v3 replay. The outer owner cannot take over lost waits, establish delegated operation identity or certify all separately grouped descendants. Useful only for its existing scope. |

## Proposed lifetime

`A` below is whichever single stage already owns CTest. The trial path
keeps Q1. R7 keeps its own live path. Never nest two CTest waiters.

```mermaid
sequenceDiagram
    participant A as Stage and host holder
    participant O as Surviving operation owner
    participant C as CTest
    participant D as Python driver
    participant N as Native command
    participant V as Independent reader
    A->>O: Bind operation, private channel and limits
    A->>C: Start registered selection
    C->>D: Start driver under original watchdog
    D->>O: Request reviewed occurrence and stream mapping
    O->>O: Persist intent and reserve before spawn
    O->>N: Launch as sole direct parent
    alt Driver remains
        N-->>O: Bytes and terminal observation
    else Driver interrupted
        C-->>A: Timeout or cancellation
        O->>O: Latch disconnect or deadline and close admission
        O->>N: Bounded stop only while authority holds
    end
    O->>O: Settle, seal, consume once, confirm absence
    O-->>V: Trace, disposition and retained output
    A-->>V: Plan, CTest result and allocation history
    V-->>A: Separate settlement and qualification findings
```

The operation owner can be in the stage process. A separate service is a
single child of the stage for the operation, never one helper per command.
It must not live in the driver's timeout domain. Its parent owns its
direct wait. Validate the actual watchdog and job cancellation boundaries
before claiming survival. A whole-job kill may take both. Keep independent
storage outside test scratch and write intent before crossing the launch
boundary. A durable pending intent without a conclusive disposition blocks
release even when no acquisition acknowledgement arrived.

### Launch and retirement protocol

1. Bind the reviewed occurrence, run and private driver connection to the
   [host grant](admission.md). The driver retains assertions and supplies
   exact argv, cwd, environment projection, input and descriptor roles.
   The owner checks the planned operation and acquires a borrow on all
   referenced workspaces. No generic remote shell, PID transfer, driver
   fallback launch or second attempt on lost acknowledgement.
2. Serialize registration with cancellation. Record constructing before
   spawn, acquired identity immediately after. A definitive failed launch
   with no outstanding child can close as failed. Ambiguous construction
   remains pending. If cancellation races a successful launch, transition
   straight to retirement. Never let a canceled request silently disappear.
3. Preserve the original command deadline and an earlier enclosing
   [admission cutoff](budgets.md). A deadline, driver disconnect, parent
   loss, failed stream, stop request or missing heartbeat under the
   approved protocol closes dispatch. Explicit normal group close must
   precede clean disconnect. Record the first failure and later events.
   Do not depend on receiving CTest's final XML before reacting.
4. Observe terminal status without consuming it. Freeze the first terminal
   code or signal by value, including zero, and compare every later sample
   and final wait. A later pending result, conflicting status or lost wait
   authority invalidates settlement. Preserve the original primary outcome.
   Cleanup success cannot turn a timeout into an exit.
5. While status is reserved, use the reviewed bounded membership check.
   A waitable terminal leader alone is the pre-reap drain witness. Extra
   members, including surviving writers, require the approved bounded
   cleanup path. Revalidate authority and relevant membership immediately
   before every destructive request. Stop on uncertainty or expired budget.
   Family sampling never grants destructive authority.
6. **Seal permanently before consuming.** Exactly one waiter may consume
   the bound status. Pending polls consume nothing. On loss of authority
   cease requests and do not compete for a wait. After consumption require
   a separate non-destructive absence observation within the same bound.
   Only confirmed absence counts. Presence, denial, ambiguity or timeout
   fails closed. Repeated close returns the original record without action.
7. Finish pipe collection, close descriptors, settle every separately
   registered obligation and persist the final trace. Require independent
   replay. Return the original result to a surviving driver only through
   its bound connection. Preserve partial evidence on every failed path.
   No workspace cleanup or product transfer while borrowed. A dead driver
   cannot supply a successful method or missing teardown.

For pipe operations reuse Q2's bounded, concurrent drain principles. A
short read, intentional broken pipe, merged stderr, inherited or redirected
file, stdin delivery and closure order are semantic inputs. Preserve
backpressure and exact output. Do not insert an extra reader, keep a pipe
end alive or silently replace a descriptor with a regular file. If parity
is unavailable, leave the operation unsupported for delegation. A driver
must relinquish automatic scratch deletion before lending it. Any operation
that can still spawn outside the approved owner blocks a blanket settlement
claim, including fixtures, compiler helpers, nested builds and benchmarks.
