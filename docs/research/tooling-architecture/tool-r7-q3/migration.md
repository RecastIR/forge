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

## Canonical work packages

Follow the [Q3.0 roadmap amendment](https://github.com/RecastIR/forge/blob/509039bf41e3672747e4d80b63eb2f7263a0b1c7/docs/research/tooling-architecture/roadmap.md#native-qualification-prerequisites).
The identifiers below abbreviate TOOL.R7-Q3 through TOOL.R7-Q8 and
TOOL.R8. Lettered steps subdivide the existing responsibilities. Q3a is
this architecture review. It implements none of them.

**Order of authorization.** Accept the Q3 interruption contract and Q3a
corrections first. Separately authorize Q4a as the first implementation
so offline interruption fixtures have inspectable holds. Complete the
applicable Q3b and Q3c lifetime work before Q4b enrolls callers. Q3c
proves ownership against a synthetic caller. The first real adapter joins
that mechanism to enrollment in Q4b. Numbering alone grants no exception
to any dependency. Q3.0 remains independent of synthetic work.

Ranges are rough engineer-days for one implementer, excluding owner review,
queue time, native allocation, CI and newly discovered defects. Preserve
the original combined estimates where work spans multiple steps. Each
step needs separate authorization. Parent acceptance requires all applicable
increments. At most two development tasks and one heavy allocation may
coexist. The affected host remains unavailable for heavy work.

| Package | Scope and dependencies | Estimate and acceptance |
| --- | --- | --- |
| Q3.0 · Host clearance | Separate operator review of both unresolved claims. | No new sample. Hold pending verified recovery and explicit acceptance for future capacity only. |
| **Q4a · Synthetic host reservation and independent replay** | After Q3 contract and Q3a acceptance, model one grant across competing roots, two tasks, distinct stores and independent Python replay. No production callers. | 3–5 days originally, re-estimate for [anchored history](history-integrity.md) before authorization. Require C01–C03, C13 and [C16–C30](evidence.md#reservation-history-witnesses), including every interruption cut. |
| Q3b · Platform lifecycle extraction | After Q4a, extract the BUILD reserved-wait mechanism with its actual second consumer and bind both provenance closures. | 4–7 days. Existing BUILD witnesses, terminal conflicts, sealed wait, absence and historical replay C05–C07, C14. Separate Darwin permission. |
| Q3c · Delegated operation ownership | After Q3b, use a private fixture caller under the Q4a grant. Prove single-waiter operation, refusal, driver loss at every boundary, pipe and scratch parity before supported enrollment. | C03–C08, C13. The original 6–10 days covers delegation through first adapter integration across Q3c and Q4b, counted once. |
| Q4b · Supported caller enrollment and ownership integration | After Q4a and applicable Q3b/Q3c proof, inventory heavy entries, verify nesting, cancellation, existing claims and external holds. Integrate one driver family at a time under opt-in controls. | 3–5 days for enrollment plus the shared first-adapter estimate above. Refuse unsupported paths, verify staged recovery, repeat ownership controls on the adapter. No blanket coverage. |
| Q5a · Obligations and independent receipts | Offline definition against frozen inputs can proceed independently under separate authority. | 4–7 days for threatened suites and companions. Ordered discovery, omissions, conditional paths, downloads and negative twins C08, C10–C12, C14. |
| Q5b · Cumulative admission | Join Q4a and Q5a for offline replay. Require Q4b and its ownership integration before live use. | 3–5 days. C09, overflow, clock errors, pressure, trace size, transport and refusal cost. |
| Q6 · Fresh launch attribution | Require authorized, cleared capacity, Q3–Q5 proof and complete comparison evidence. | 3–5 days to prepare and analyze a block plus [separate experiment costs](launch-latency.md). Diagnose before selecting treatment. |
| Q7 · Scheduling and scalability | Use Q6 evidence to evaluate treatments against companion demand, suite and job limits. | Cost each paired design separately. Stop without a credible feasible treatment. No scheduling change without repeatable evidence. |
| Q8 · Combined acceptance and readiness | Audit main delta and observation impacts offline. Require the preceding proofs for integrated acceptance and separate approval for any campaign. | 5–10 days for initial reconciliation. Separately cost inherited repairs, replacements, real Darwin, matched hosts, archive replay and full gates. |
| TOOL.R8 · Production transition | After Q8, successful qualification, individual owner sign-off and protected approval. Independent verifier migration is a different decision. | 2–4 days per operational cutover plus full requalification and rollback rehearsal. C15 and removal evidence before retiring any verifier. |

### Historical labels only

The [reviewed proposal](https://github.com/RecastIR/forge/blob/88767f4f1b98e3ef2923a67fb9671c24db515886/docs/research/tooling-architecture/tool-r7-q3/migration.md)
used local labels. Read references at that pin using this crosswalk.

| Original label | Canonical responsibility |
| --- | --- |
| Q3.1a / Q3.1b | Q4a / Q4b |
| Q3.2a / Q3.2b | Q3b / Q3c, with the supported adapter joined in Q4b |
| Q3.3a / Q3.3b | Q5a / Q5b |
| Q3.4 | Q6 then Q7 |
| Q3.5 | Q8 |
| Q3.6 | TOOL.R8 |

## Critical paths

```mermaid
flowchart TD
    A[Q3 contract and Q3a acceptance] --> B[Q4a synthetic reservation]
    B --> C[Q3b lifecycle extraction]
    C --> D[Q3c delegated operation fixture]
    D --> E1[Q4b enrollment and adapter integration]
    B --> E1
    B --> I[Q5b cumulative budgets]
    J[Q5a independent inventory] --> I
    I --> F[Authorized integrated safety fixtures]
    E1 --> F
    H[Q3.0 clearance or separately cleared resource] --> F
    F --> L[Q6 attribution]
    L --> S[Q7 scheduling and paired tests]
    S --> Q[Q8 combined acceptance and readiness]
    Q --> T[Qualified and authorized TOOL.R8 cutover]
    S --> E[Optional independently qualified infrastructure under Python]
    E --> P[Fresh authorized PR 129 qualification]
    T --> P
    P --> V[Parent integration then A2.REC.2c-V and successor review]
```

All native work, including earlier platform controls, requires a separately
cleared resource and explicit allocation. The graph shows dependencies,
not permission to run those controls.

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
