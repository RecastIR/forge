# Q3b.1 review dispositions and decisions still required

## Review findings

| Finding | Disposition | Where |
| --- | --- | --- |
| F1 · Enclosing deadline left the CTest group unstopped and unreaped | **Corrected.** The enclosing deadline is a hard completion boundary. The required retirement allowance is reserved before it, and acquisition is refused when execution and that allowance cannot both fit. One retirement window opens at the cutoff and never extends the boundary. A cancelled execution context does not by itself prevent authorized retirement. Unresolved retirement keeps the claim and refuses success. | [Boundary contract](boundary.md), [witness](verification.md#f1-witness) |
| F2 · Relocated observer tests left the native BUILD workflow | **Corrected.** Path filter and separate test and vet steps were added to the existing workflow, and nothing else changed. | [Reconciliation](verification.md#native-workflow-reconciliation-f2) |
| F3 · CTest polls at 1 ms | **Documented, not changed.** A measured cost on the qualified Darwin host must precede any interval or wake-up change. That measurement belongs to the [platform amendment](platform-qualification.md). | — |
| F4 · `runCTest` hardcoded the native platform | **Corrected.** The operation carries its platform, the drain uses the owner's clock, and routing and partial files have tests. | [Routing controls](verification.md#implementation-omissions) |

## Decisions settled by the maintainer

- **Hard boundary.** The enclosing deadline is a hard completion boundary.
  - No grace period, second waiter or background reaper.
  - No authority for cleanup after the deadline is ever inferred.
  - A caller cancellation deadline may be followed by separately bounded cleanup only when an explicit enclosing allocation permits it. R7 has no such allocation, so its context deadline is the boundary.
- **Release means settlement.** The prohibited release is logical settlement and relinquishment of resource claims. It is not ordinary handle or descriptor cleanup.
  - The shared mechanism reports unresolved retirement.
  - The R7 adapter keeps `.ctest-unsettled`, quarantines the build root, refuses reuse, refuses successful acknowledgement and refuses qualification admission.
  - Handle release and configuration-lock closure continue through the existing bounded path. Neither constitutes retirement or permission to reuse.
- **Make acknowledgement on an uncertain zero exit.** Q3b asked whether Make may be acknowledged when the exit is zero but uncertain. It may not. Unconfirmed retirement prevents successful acknowledgement.
  - The acknowledgement helper also requires a settled registration listing for registration-only success. This adds no new reachable outcome: preflight always runs registration, and an unsettled run already returns an error.
- **Unchanged policies.** The experimental five-second R7 allowance and BUILD's one-second policy are unchanged. So are the CTest watchdogs, Make's independent ownership and the configuration-lock closure.

## Decisions still required

1. **Independent review of Q3b.1.** It must cover:
   - the boundary contract and its frozen expectations;
   - the owner and adapter corrections;
   - the workflow change;
   - this campaign and the superseded record's status.

   No acceptance follows from the author's own review. The open items in [Q3b decisions](../tool-r7-q3b/decisions.md) remain open, except those resolved above.
2. **Q4 heavy-capacity retention.** Future Q4 operational integration must retain the corresponding heavy-capacity obligation while retirement is unresolved. It is not implemented in Q3b or Q3b.1.
3. **Darwin campaign.** Approve, revise or decline the [amended Darwin proposal](platform-qualification.md). It must be re-bound to an exact revision before any allocation.
4. **Hosted native workflow.** Decide whether and when it may run with the new steps. Hosted use requires its own authorization. No dispatch is requested here.

No final Q3b closure is proposed.
