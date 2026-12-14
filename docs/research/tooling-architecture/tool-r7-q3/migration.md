# Choose the operational boundary before the language

[Overview](README.md) · [R1 decisions](../tool-r1/decisions.md) · [Maintainer decisions](decisions.md)

## Comparison

Each option must preserve the same caller limits, AOT semantics, watchdogs,
independent Python decisions and [controls](evidence.md). Implementation
effort below is estimated from the number of existing owner boundaries
crossed. No native performance treatment was measured.

| Criterion | A · Extend Python first | B · One Go operation layer | C · Shared contracts only |
| --- | --- | --- | --- |
| Correctness | Q2 already handles pipes and wait hazards. Must move work outside interrupted drivers and disentangle differential policy. | Explicit delegation lets one surviving owner serialize admission with stops. New descriptor, deadline and launch parity must be proven. | Good local proofs. A lost driver still needs an external waiter. Separate implementations must agree on disconnection and concurrent cancellation. |
| Resource safety | Can implement one physical grant and reuse Q1/Q2 patterns. Interpreter construction, unwind and signal scopes need special controls. | Single job lifetime can hold grant, queue, child registrations and durable outcomes while preserving the existing directory owners. Owner death remains a quarantine case. | Requires one common grant anyway. Disjoint registries do not close a job atomically. Cross-owner release needs equivalent coordination. |
| Performance potential | Minimal language crossing, possibly cheaper migration. Additional IPC and persistence still cost time. | Amortize service and provenance setup over an operation. IPC, stream copies and evidence can exceed the small margin. No inherent fresh-execution saving. | Lower local overhead but little leverage over concurrent launch bursts or end-to-end capacity. |
| Implementation and compatibility | Moderate near-term cost. Good fit for existing drivers and native verification. A later port repeats platform proof and deployment work. | Higher initial cost. Extract the existing BUILD mechanism with its provenance, qualify a private operation protocol, preserve Make, CTest and Python interfaces. | Lowest local change. Repeated process, queue, release and replay work grows with every caller. |
| Migration and maintenance | Longer-lived second orchestration path alongside accepted R7. Needs a credible retirement plan. | Fits R1's typed operation packages and R7 handoff. One mechanism per responsibility, separate semantic owners, explicit retirement gates. | Low cutover risk per owner, high ongoing cost to enforce global invariants and cross-version parity. |

**Recommend B for new operational work**, starting with admission.
The decisive property is a surviving owner with a single grant and bounded
delegated commands. Python could implement that too. Go is justified by
the existing sealed R7 operation, the second consumer for the accepted
BUILD lifecycle and avoidance of a second future orchestration port.
[Original R7 measurements](../tool-r7/performance.md) saved counted launches
but increased median wall time by about 155, 165 and 173 ms on controlled
Dev, Sanitize and Release fixtures. They predate F1 and cannot price the
proposed design. If the extraction, I/O parity or capacity case fails,
return A for explicit reassessment against the same gates. No automatic
fallback in a running job.

## Reuse and removal

- Extend the existing tools module with narrow internal operations.
  Neither a permanent host daemon nor a universal command dispatcher is
  required. One operation may serve many requests. Retain existing CLI,
  Make flags, environment precedence, provisioning, CTest scheduling and
  independent producer/aggregate interfaces.
- [BUILD's owner](../../../../tools/compilation-units/owner.go) is in
  package main. Extract only the common platform observation and reserved
  lifetime mechanism with the first real second caller. Preserve distinct
  BUILD and native policy adapters. Its [snapshot](../../../../tools/compilation-units/provenance.go)
  currently selects top-level compilation-units and internal/research Go
  files, go.mod and LLVM inputs. Expand and independently validate the
  snapshot and sealed source sets with extraction. Never rely on unbound
  imports, copy the waiter or change the pinned old checkout.
- Reuse Q2's registry and invocation semantics as contracts. Preserve Q2
  as the actual differential waiter and Q1 as trial waiter. A delegated
  native driver must stop starting the delegated command itself. Route by
  reviewed operation identity before dispatch. No dual execution for
  shadow comparison. Compare readers against the same frozen records.
- R7's current full-application quarantine remains mandatory. Any change
  to it needs independent evidence and approval. A production transition
  removes one superseded decision path only after caller inventory,
  positive and negative equivalence, resource assurance and rollback
  review. Roll back only at a job boundary to a complete previously
  qualified bundle, preserving failed records and outstanding holds.

## Proposed independent work packages

The separate [Q3.0 roadmap amendment](https://github.com/RecastIR/forge/blob/509039bf41e3672747e4d80b63eb2f7263a0b1c7/docs/research/tooling-architecture/roadmap.md)
assigns Q3 interruption safety, Q4 host admission, Q5 budgets and evidence,
Q6 latency, Q7 scheduling, Q8 combined readiness and R8 transition.
Use those track names for planning. Q3.1–Q3.6 below are local review
references for this proposal. They map respectively to Q4, Q3, Q5,
Q6 then Q7, Q8, and R8. Preserve Q3.0's operational hold.

Review the interruption contract first. Build the Q4 synthetic reservation
fixture first so interruption tests can leave durable, inspectable holds.
This proposes overlapping offline preparation only. Obtain explicit
ordering approval before pulling that fixture forward. Complete Q3
lifetime review before accepting Q4 caller enrollment. No new authority
or parallel reservation implementation follows from this mapping.

Ranges are rough engineer-days for one implementer, excluding owner review,
queue time, native allocation, CI and resolution of newly discovered defects.
They indicate scope. Delivery dates remain open. Each row needs separate authorization.
A parent row can close only after all its named increments pass.

| Package | Scope and dependencies | Estimate and acceptance |
| --- | --- | --- |
| Q3.0 · Historical clearance | Separate resource-owner review of #132 and the older Dev guest claim. Independent of design and synthetic work. | No new native sample. Either documented hold or explicitly authorized clearance for future capacity. Never qualification. |
| **Q3.1a · First implementation** | One durable cooperative reservation and read-only replay in an isolated synthetic registry. No production callers. | 3–5 days. Two tasks, one heavy grant, competing roots, crash points, alias refusal, non-start and release controls C01–C03 and C13. |
| Q3.1b · Caller enrollment | After 1a and lifecycle review, inventory each heavy entry, prove nesting, cancellation and existing claim interaction. Opt-in private fixtures only. | 3–5 days. Demonstrate refusal of unsupported and unregistered paths in supported entry points, external holds and staged recovery. No blanket coverage claim. |
| Q3.2a · Platform lifecycle | After design review, extract BUILD mechanism and bind both provenance closures. Independent of enrollment until integration. | 4–7 days. Existing BUILD witnesses, terminal conflicts, sealed wait, absence and historical replay C05–C07, C14. Separate Darwin control permission. |
| Q3.2b · Delegation | Join 1b and 2a in one private fixture operation. Then review one native driver family at a time. | 6–10 days for first adapter. C03–C08, C13, forced driver loss at every boundary, output and scratch parity. Price other families after inventory. |
| Q3.3a · Obligations | Parallel offline definition and independent reader against frozen inputs. No workload execution. | 4–7 days for threatened suites and companions. Ordered discovery, omissions, conditional paths, downloads and negative twins C08, C10–C12, C14. |
| Q3.3b · Cumulative admission | Join 1a and 3a. Replay deadlines, pressure and costs. Integrate with 2b before any live test. | 3–5 days. Verify C09, overflow and clock errors. Price metadata, trace size, transport and refusal rate. |
| Q3.4 · Investigation | Require safe available capacity, approved caller coverage, settlement and complete comparison evidence. Diagnose before selecting treatment. | 3–5 days to prepare and analyze a block plus [separate experiment costs](launch-latency.md). Stop without a credible feasible treatment. |
| Q3.5 · Reconciliation and qualification | Audit main delta, attribution and observation impacts in parallel. Form and review the exact tooling integration only under new authority. | 5–10 days for initial reconciliation. Separately cost inherited repairs, replacements, real Darwin, matched hosts, archive replay and full gate campaigns. No fixed pass count guaranteed. |
| Q3.6 · Transition | After successful 3.5, individual owner sign-off and protected approval. Independent verifier migration remains a different decision. | 2–4 days per operational cutover plus full requalification and rollback rehearsal. C15 and caller removal evidence before retiring any verifier. |

The two-task limit applies across tracks. Parallel here means independent
dependencies, never simultaneous heavy allocations.

## Critical paths

```mermaid
flowchart TD
    H[Q3.0 or separately cleared resource] --> F[Authorized safety fixtures]
    A[Q3.1 admission and enrollment] --> F
    B[Q3.2 platform and delegation] --> F
    C[Q3.3 independent inventory and budgets] --> F
    F --> L[Q3.4 diagnosis and paired tests]
    L --> Q[Q3.5 tooling reconciliation and qualification]
    Q --> T[Q3.6 per-owner production transition]
    L --> E[Optional independently qualified infrastructure under Python]
    E --> P[Fresh authorized PR 129 qualification]
    T --> P
    P --> V[Parent integration then A2.REC.2c-V and successor review]
```

The two incoming paths to #129 are alternatives. **An earlier path is
possible in principle, unavailable today.** Complete migration of every
active Python responsibility is unnecessary if a separately reviewed,
main-compatible infrastructure slice can demonstrate admission, surviving
ownership, original workload completeness and reliable capacity under the
current Python gate. Reuse exactly the same reviewed mechanism. Do not
backport an independent owner, resume suspended #112, silently substitute
the consolidated candidate or weaken any active contract.

That slice needs its own exact producer, sealed installation where applicable,
source closure, approved affected contracts, independent controls, matched
comparisons, fresh full qualification and integration before it can support
fresh #129 qualification. Preserve every existing prerequisite applicable
to that path. The tooling candidate's unresolved obligations stay visible.
If isolation cannot be demonstrated or an applicable blocker remains,
use the full reconciliation route. Earlier focused diagnostics can never
replace aggregate qualification.

After explicit release of the freeze, obtain fresh #129 qualification on
its exact integration, including the unresolved four-worker differential
path. Close F2 only by independent acceptance. Require separate approval
for parent integration. Then refresh #133's delta and authorize
[focused A2.REC.2c-V](integration.md) before successor qualification.
No new compiler development, application execution or automatic merge
follows from this ordering.
