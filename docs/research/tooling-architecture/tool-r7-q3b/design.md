# Who owns the child

[Baseline](inventory.md) · [Policy comparison](parity.md) · [Accepted matrix](../tool-r7/transition.md)

The shared unit is **one direct child and its reserved process group**. Both callers need to retain the leader's identity until the last possible intervention. Neither a successful Wait nor the existence of an XML file answers whether other writers survived.

| Responsibility | Authority and boundary |
| --- | --- |
| Darwin and Linux observations, acquisition and exclusive wait | TOOL [reservedwait](../../../../tools/internal/reservedwait/owner.go). Its native functions are the only implementation of these operations for the two migrated call sites. |
| BUILD execution and retirement | BUILD [adapter](../../../../tools/compilation-units/owner.go) and capture. Own paths, argv, session choice, clock limits, acceptance, files and the next command. |
| BUILD interpretation | Existing [validator](../../../../tools/compilation-units/validate_owner.go), preparation and provenance readers. BUILD must review parity. |
| Sealed CTest invocation | TOOL/R7 [adapter](../../../../tools/internal/cteststage/retirement.go). Own cancellation sources, deadline cap, stream collection, report eligibility and private outcome. |
| Make, lock and publication | Existing handoff and stage. Make has its own command and goroutine waiting for Make alone. The last open file description, claim validation, readback and publication remain outside the common owner. |
| Scheduling and native semantics | CTest schedules tests. The existing Python authorities retain semantic verification, family reconstruction and independent evidence review. |
| Physical capacity and recovery | Q4 architecture, private Q4a synthetic writer and independent reader. No live reservation, recovery, grant or release here. |
| Delegated driver protocol and supported entry paths | Q3c and Q4b remain deferred. No new daemon, queue, scheduling interface, supported caller or CLI. |

## Lifetime and authority

1. Adapters supply a launch description, time limits and one set of operations. Only tests substitute the clock, launcher and observations. There is no global override. Cancellation before launch, ignored SIGCHLD or input construction failure leaves no acquired child. A failed launch is recorded separately. A successful start transfers PID and handle release to the acquiring goroutine. Parent-side close failure after that transfer enters retirement.
2. The owner polls with non-consuming waitid and WNOWAIT. Pending and stop/continue events cannot supply an exit. A cancellation request latches through context cancellation. Only this owner performs the final observation, so an exit racing the request can still be primary. Timeout, cancellation, observation error and ordinary or signaled exit remain distinct. The first **terminal** sample, even one seen during cleanup, is copied before another call can reuse storage. A changed or vanished observation is a conflict. An observation error cannot establish disappearance.
3. Retirement starts once. Check group evidence while the leader is still reserved. Darwin's two slots distinguish a singleton from additional membership without enumerating a family. Linux requires a usable procfs view. Before group intervention revalidate wait authority, recheck the group following a terminal sample and check remaining time. A cancellation goroutine never signals. Evidence of additional members rules out clean execution even if they go away. Loss of wait authority ends all further intervention and consumption.
4. Poll within the same window for terminal consistency and a lone leader. Seal permanently before the consuming wait. Retry interrupted or pending WNOHANG results only within budget. A pending consuming wait cannot erase a previous terminal sample. A conflicting consumed status remains evidence of consumption. Never consume again. Probe group absence after consumption, including on conflict. Only ESRCH confirms absence. Occupancy, possible reuse and denial remain unresolved.
5. Drop the handle even on an unresolved path. The returned owner has discarded its operations, context and release callback. Repeat Close returns the stored error without starting work. Late results may document consumption or absence but cannot confirm timely retirement. A missing wait, incomplete lookup, release error or budget overrun leaves an obligation. No background reaper, PID-based retry or automatic resource clearance is created.

## Memory and resource safety

The adapter borrows output files for launch. The owner closes its input and drops the parent copy of a listing writer on all construction paths. One reader owns writes into a bounded inventory buffer. At completion or timeout the stage freezes the prefix under a mutex, rejects later writes and closes its pollable read end. A one-slot result channel lets the reader report after the caller has returned. The reader has no process handle. BUILD owns and closes its two files, including partial construction, and hashes only stable streams. The Linux scan closes its directory. Go retains copied terminal and membership values through serialization.

[Tests](verification.md) cover the transfer, interruptions, repeated close, collisions, writer release and prefix isolation. No signal handler, system call, descriptor wakeup, kernel ABI, group containment or scheduler timing is qualified here. A blocked kernel call can exceed its deadline. The clock rejects a late result but cannot preempt the kernel. Group absence cannot resolve detached identities or prove all descendants were observable. Real application claims stay held.
