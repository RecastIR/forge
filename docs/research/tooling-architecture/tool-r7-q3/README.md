# TOOL.R7-Q3 · Native qualification ownership and capacity

**Architecture accepted on December 14, 2026.** The maintainer accepted
the Q3 contract and [Q3a corrections](decisions.md#q3a-review-findings) at
`d631527753f1c3b1f5802366b5d93568787e38d0`. Give each admitted native job
one surviving operational owner for explicitly delegated commands. Preserve
Python production and independent semantic authority, CTest scheduling
and the original observation owners. This decision establishes a design.
Platform guarantees, admission safety, performance and qualification
remain unproven. Later amendments for the #134 clearance are [listed
separately](readiness.md#changes-after-architectural-acceptance) and await
the consolidated review.

[Consolidated decisions](decisions.md) · [Integration preview and reproduction](readiness.md) · [Q4a specification](q4a.md)

The [shared roadmap](../roadmap.md) governs sequencing and the
[R7 matrix](../tool-r7/transition.md) governs authority. On the standalone
architecture branch, use the [preview](readiness.md#reproduce-the-preview)
to read their reconciled amendments. No implementation is authorized.

## Historical settlement and current clearance

[PR #132](https://github.com/RecastIR/forge/pull/132) recorded three Dev
watchdog failures and CTest exit 8. The [earlier Dev guest claim](settlement.md#separate-host-clearance-finding)
belongs to a different producer. Retirement remains **UNCONFIRMED**.
Preserve both claims and exclude both roots, aliases and former scratch.
The [accepted clearance](decisions.md#operational-clearance) settles future
host eligibility within the inspected scope. It grants no allocation.
Neither waiting longer nor rerunning the suite can recover lost evidence.

## Design and limits

Three distinct problems require different tests.

| Problem | Proposed change | What would disprove its adequacy |
| --- | --- | --- |
| Driver interruption loses the waiter | Move only delegated launches outside the driver. Reuse the reviewed reserved-wait lifecycle. | An untracked launch, a second waiter, unresolved writer or loss of primary status. |
| Independent tasks can spend the same host capacity | One cooperative grant across worktrees. Preserve two development tasks and serialize heavy allocations. | An unguarded supported caller, duplicate physical domain or automatic release after owner loss. |
| Mandatory work has insufficient demonstrated headroom | Account for whole suites and jobs. Measure fresh publication and companion costs before changing scheduling. | Savings disappear when queues, settlement, evidence, companions or first-use semantics are included. |

The isolated Dev console used **179.646 of 180 seconds**. Sanitize
executable used **161.110 of 180**. They miss 144 s by 35.646 and
17.110 s. Across 20 Sanitize deployments the median paired first-use
penalty was 401.912 ms. This is a reason to investigate publication and
launch behavior. There are zero matched treatment pairs and no demonstrated
speedup from Go, partitioning or concurrency changes.

**Withhold a blanket launch lock.** In the [command-order model](scheduling.md),
one permit spanning publication through first use would cover 171.660 s
of Dev console work alone, leaving just 8.340 s in a common 180 s window
for both companions' protected work. Actual overlap costs are unknown.

## Accepted design boundaries

```mermaid
flowchart TD
    H[Cooperative host grant] --> J[Existing job or stage owner]
    J --> C[CTest selection and watchdogs]
    C --> P[Python test drivers]
    J --> O[Surviving operation owner]
    P -->|Delegated occurrence| O
    O -->|Sole consuming wait| N[Owned native commands]
    J --> L[Existing independent owners]
    L --> E[Original receipts]
    O --> E
    P --> E
    C --> E
    E --> V[Independent Python verification]
    R[Reviewed obligations and references] --> V
    V --> Q[Qualification decision]
    V --> S[Separate safety finding]
```

Prefer a narrow Go operation layer because it can share the accepted
R7 lifetime and BUILD mechanisms. Its value depends on survival, exclusive
ownership and verifiable delegation. It gains no authority to certify its
own results. Keep strict AOT, fresh process behavior, existing worker counts,
watchdogs and independent references.

**Earlier application validation is possible in principle.** A separately
qualified shared infrastructure slice under Python could precede full Go
migration. It still needs demonstrated capacity, safe admission, settlement,
independent receipts, reviewed contracts and new authorization. No such
path is ready today. Keep #129 and #133 frozen, application F2 open and Disposition D
in force.

## Review guide

| Question | Record |
| --- | --- |
| What already exists and who waits? | [Authority inventory](authorities.md) |
| What can be concluded after interruption? | [Settlement, limits and recovery](settlement.md) |
| How are multiple jobs excluded after interruption or restore? | [Shared admission](admission.md) and [history integrity](history-integrity.md) |
| How do we avoid displacing failures? | [Scheduling](scheduling.md) and [cumulative budgets](budgets.md) |
| What evidence would distinguish causes? | [Bounded launch investigation](launch-latency.md) |
| How is missing or contradictory work rejected? | [Independent receipts and control matrix](evidence.md) |
| What determines sequence and cost? | [Shared roadmap](../roadmap.md), [preview](readiness.md) and [estimates](migration.md) |
| What still requires approval? | [Decision register](decisions.md) |
| Which revisions, checks and debts apply? | [Integration ledger and offline reproduction](integration.md) |

This publication contains research only. No process or scheduler changes,
new allocation, native experiment, hosted workflow, contract activation,
production switch or application integration.
