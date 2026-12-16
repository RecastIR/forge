# Q3b.1 review dispositions and decisions still required

## Maintainer acceptance

**December 14, 2026 · Accepted within its demonstrated scope.** The maintainer's decision: “Accept the private offline implementation within its demonstrated scope.”

| Item | Value |
| --- | --- |
| Measured revision | [`ee9d89036ab510ec8feef4126ee03a48e2023c45`](https://github.com/RecastIR/forge/commit/ee9d89036ab510ec8feef4126ee03a48e2023c45) |
| Tree | `41050eff2967d2501e2a7b92a266f37505d287bb` |
| Tools subtree | `420390d74adf0fa96dd39063a5c7e6bd32883368` |
| `.github` subtree | `ad956d65625cc4ece06e0277dc24081571e15ad3` |
| Evidence | Published in [`e2982904742d660f5f4e4eb1d11072d81c6ea733`](https://github.com/RecastIR/forge/commit/e2982904742d660f5f4e4eb1d11072d81c6ea733) |

The acceptance covers what the [offline campaign](verification.md) demonstrated, with scripted platforms and the recorded offline toolchain:
- the shared reserved-wait owner and the private BUILD and sealed CTest adapters;
- the hard enclosing boundary and the reserved retirement allowance;
- settlement before release, Make acknowledgement and admission;
- CTest stream routing, the drain and partial listings;
- the independent reader, omission controls and witnesses that verify those behaviors;
- the native workflow change as statically reconciled. It has not run.

It does not cover anything the campaign did not run or measure:
- live platform behavior: the Darwin campaign, live observers, Make, CTest, sealed bootstrap, the worker, guests and application suites;
- hosted or native workflow execution;
- end-to-end admission with a valid report, inventory, products, executable and policy;
- duration and intervention policies: the experimental five-second R7 allowance, BUILD's one-second policy and 1 ms polling (F3);
- race, sanitizer and whole package suites;
- activation of any prospective producer identity or observation successor;
- production authority, which the [responsibility matrix](../tool-r7/transition.md) still assigns to existing owners.

Q3c, Q4b enrollment and Q4a operational activation remain closed. A later revision needs a new review and an explicit binding, even if its tools bytes are identical.

## Review findings

| Finding | Disposition | Where |
| --- | --- | --- |
| F1 · Enclosing deadline left the CTest group unstopped and unreaped | **Corrected.** The enclosing deadline is a hard completion boundary. The required retirement allowance is reserved before it, and acquisition is refused when execution and that allowance cannot both fit. One retirement window opens at the cutoff and never extends the boundary. A cancelled execution context does not by itself prevent authorized retirement. Unresolved retirement keeps the claim and refuses success. | [Boundary contract](boundary.md), [witness](verification.md#f1-witness) |
| F2 · Relocated observer tests left the native BUILD workflow | **Corrected.** Path filter and separate test and vet steps were added to the existing workflow, and nothing else changed. | [Reconciliation](verification.md#native-workflow-reconciliation-f2) |
| F3 · CTest polls at 1 ms | **Documented, not changed.** A measured cost on the qualified Darwin host must precede any interval or wake-up change. That measurement belongs to the [platform amendment](platform-qualification.md). | — |
| F4 · `runCTest` hardcoded the native platform | **Corrected.** The operation carries its platform, the drain uses the owner's clock, and routing and partial files have tests. | [Routing controls](verification.md#implementation-omissions) |
| F5 · Independent replay accepted contradictory lifecycle evidence | **Corrected.** The reader reconciles the platform call log with the ordered trace, counts, recording cap and boundary clocks under a contract frozen first. It rejects the cited mutations, an extra wait before absence, and every family control. Adjacent identical polls are reported as indistinguishable. | [Lifecycle contract](lifecycle.md), [reconciliation](verification.md#lifecycle-reconciliation-f5) |
| F6 · The admission regression test could pass without its settlement guard | **Corrected.** The test reaches the guard with a real plan and lock, successful Make and a live context, and uses a downstream lock failure as its sentinel. Removing the guard now fails the test; at `d57e976` it did not. No production hook was added. | [F6 witness](verification.md#f6-witness-and-settlement-guard) |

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

The [acceptance](#maintainer-acceptance) settles the review of the private offline implementation. Within that scope, it settles item 1 of the [Q3b decisions](../tool-r7-q3b/decisions.md) and the offline part of item 2. Still open:
- Q3b item 2: its duration and intervention policies;
- Q3b items 3 to 5: the Darwin proposal, producer identity qualification and the remaining platform gaps.

F2 corrected the native workflow path coverage named in Q3b item 4. Its hosted use is item 4 below.

1. **End-to-end admission qualification.** F6 shows only that unresolved retirement prevents entry into downstream admission. Admission with a valid report, inventory, products, executable and policy remains a separate obligation.
2. **Q4 heavy-capacity retention.** Future Q4 operational integration must retain the corresponding heavy-capacity obligation while retirement is unresolved. It is not implemented in Q3b or Q3b.1.
3. **Darwin campaign.** Approve, revise or decline the [amended Darwin proposal](platform-qualification.md). It must be re-bound to an exact revision before any allocation.
4. **Hosted native workflow.** Decide whether and when it may run with the new steps. Hosted use requires its own authorization. No dispatch is requested here.

No final Q3b closure is proposed.
