# TOOL.R7-Q3 · Native qualification ownership and capacity

**Recommendation for independent review.** Give each admitted native job
one surviving operational owner for explicitly delegated commands.
After acceptance of the interruption contract, start with **TOOL.R7-Q4a**,
an isolated cooperative host reservation and independent replay using
synthetic records. Keep Python in production, CTest in
charge of test scheduling and the original owners in charge of their
semantic observations. No qualification policy changes here.

[Q3a review dispositions](decisions.md#q3a-review-findings) cover rollback,
roadmap dependencies and timing attribution. A valid older history can
hide a grant. Require an [independently retained commitment](history-integrity.md)
before considering new work. No fixture or platform qualification has run.

## What must change first

[PR #132](https://github.com/RecastIR/forge/pull/132) recorded three Dev
watchdog failures after fixture setup. CTest returned 8. No retained
record establishes retirement of every descendant. **Keep the interrupted
allocation and root quarantined.** [Q3.0 also found an earlier unresolved
Dev guest claim](settlement.md#separate-host-clearance-finding). Keep both
roots protected and heavy work on the affected host on hold.
A later operator decision can address
host availability without completing that producer. Neither waiting
longer nor rerunning the suite can recover the lost evidence.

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

## Proposed boundaries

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
path is ready today. Keep #129 and #133 frozen, F2 open and Disposition D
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
| What should be implemented, in what order and at what cost? | [Migration alternatives and stages](migration.md) |
| What still requires approval? | [Decision register](decisions.md) |
| Which revisions, checks and debts apply? | [Integration ledger and offline reproduction](integration.md) |

This publication contains research only. No process or scheduler changes,
new allocation, native experiment, hosted workflow, contract activation,
production switch or application integration.
