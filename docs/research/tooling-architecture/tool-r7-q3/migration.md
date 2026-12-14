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

**The maintainer accepted B for new operational work**, starting with admission.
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

Use [the tooling roadmap](../roadmap.md) for prerequisites and the
[R7 matrix](../tool-r7/transition.md) for assignment, reuse and retirement.
Their [preview amendments](readiness.md#reproduce-the-preview) extend the
[accepted #134 foundation](https://github.com/RecastIR/forge/blob/116b412630bb2e2c623538c56f4952b28a230b15/docs/research/tooling-architecture/roadmap.md#native-qualification-prerequisites).
The [decision register](decisions.md) distinguishes acceptance from authority
to start. The original work-package table and graph remain at the
[reviewed pin](https://github.com/RecastIR/forge/blob/d631527753f1c3b1f5802366b5d93568787e38d0/docs/research/tooling-architecture/tool-r7-q3/migration.md#canonical-work-packages).

Estimates are engineer-days for one implementer, excluding review,
queues, native allocations, CI and newly discovered defects. The
[revised Q4a estimate](q4a.md#effort-and-offline-limits) replaces 3–5 days.
The other planning allowances retain their reviewed scope.

| Work | Estimate and evidence to budget |
| --- | --- |
| Q3b | 4–7 days, including BUILD witnesses, C05–C07 and C14. |
| Q3c and the first Q4b adapter | 6–10 days **once** across both. Repeat C03–C08 and C13 against the adapter. |
| Q4b enrollment | 3–5 additional days for entry inventory, refusals and staged recovery. |
| Q5a and Q5b | 4–7 days for C08, C10–C12 and C14, then 3–5 days for C09 and cumulative limits. These estimates imply no dependency on live enrollment for offline work. |
| Q6 and Q7 | 3–5 days to prepare and analyze one Q6 block plus [experiment costs](launch-latency.md). Price each Q7 paired design separately. |
| Q8 | 5–10 days for initial reconciliation. Price repairs, replacements, platform proof, matched hosts, archive replay and full gates separately. |
| TOOL.R8 | 2–4 days per operational cutover plus requalification and rollback rehearsal. Verifier retirement needs C15. |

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

## Application prerequisites

All native work requires separately cleared resources and explicit allocation.
The full TOOL.R8 route and the conditional Python route to #129 are alternatives.

**An earlier path is possible in principle, unavailable today.**
Complete migration of every
active Python responsibility is unnecessary if a separately reviewed,
main-compatible infrastructure slice can demonstrate admission, surviving
ownership, original workload completeness and reliable capacity under the
current Python gate, including the applicable Q6 and Q7 evidence.
Reuse exactly the same reviewed mechanism. Do not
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
