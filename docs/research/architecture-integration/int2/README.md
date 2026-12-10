# INT.2 — Architectural convergence and decision reconciliation

## Integrated architecture and INT.3

The [INT.2c closeout](integration-readiness.md#acceptance-by-dimension) records
publication of both independent audits and INT.2 on December 10, 2026. The
[INT.3 roadmap](../int3/README.md) identifies the first real workload and the
qualification prerequisites. The review and readiness statements below retain
their INT.2b publication cutoff.

## Review status

**Architectural acceptance is recorded: 12 accepted decision scopes, 0 pending
within the offered scope, and all 15 canonical amendments finalized.** The
[explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
is dated **December 9, 2026 (EST)**, with receipt timestamp
`2026-12-10T02:29:49Z`. INT.2 remains the traceability package for the independent
investigations and existing component owners; it establishes no competing
architecture. Implementation/qualification obligations, empirical questions and
all separate merge permissions remain open where recorded. Production behavior
and qualification requirements are unchanged.

The production profile remains **Windows x64 to native macOS ARM64 AOT** with
immutable executable content, the existing single-chain managed execution
restriction, and independent fail-closed qualification. The assignment explicitly
authorizes application-driven delivery within architectural correctness
boundaries and a maximum of two active development tasks project-wide. The
current INT.2b finalization shares those two slots with BUILD.0d, which has
priority for hosted macOS qualification. Independent document and evidence
reviews within INT.2b do not launch additional development tracks.

The result comprises **30 original findings mapped to 23 reconciliation items,
12 decision entries, 15 owning-document amendments, 26 scenario walkthroughs,
and dispositions for all 132 capability-matrix entries**. Original findings
retain their severity and confidence: 14 High, 13 Medium and 3 Low; no Critical
finding was reported. Consolidation is not closure. Each original has a scoped
disposition, and implementation, qualification and empirical obligations remain
open where architectural acceptance alone cannot discharge them.

## INT.2a evidence-preservation update

The expiring evidence is now retained in existing owner locations. All eight
original comparison outputs survive unchanged; all eight replay offline with
40 matches and byte-identical results. Four complete native inventories and
historical source inputs preserve all required scenarios. The focused
[evidence-preservation report](evidence-preservation.md) records original artifact
metadata, derived-package identity, exact commands, eleven bounded negative
controls and the standalone comparator's historical-selection limitation.

At the INT.2a cutoff, the previously incomplete exact-main run 48426558754 had passed its sixteen
jobs and bounded ordinary/managed claim acceptance. The chronological addendum
keeps the earlier status and distinguishes PR #96's failed publication checks.
All twelve material decision scopes were still pending at that historical
checkpoint. The later approval below supersedes only their acceptance status.
Neither audit is changed, and the 132-capability handoff remains intact.
Integration and ordinary publication readiness stay separate from evidence success.

## INT.2b acceptance and integration checkpoint

The INT.2b assignment records that INT.2a's evidence-preservation correction
passed maintainer review and explicitly withholds architectural approval by
assignment. At the **December 9, 2026, 21:04:48 EST preparation checkpoint**, no
separate D01–D12 approval was present in the task or PR #97 discussion/reviews;
all twelve decisions were pending and zero canonical amendments were promoted.
That historical observation remains preserved.

The later [explicit approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts D01–D12 within their exact offered scopes, conditions and exclusions.
It applies to preparation `9d5c1b6a19c83015917cdc4da493b66acdd75c69` and authorizes
the fifteen corresponding owner-document finalizations now recorded here.
The complete broader BUILD1, ARCH3, PATCH and other prior registers are not
accepted by association. The
[acceptance record](decision-register.md#int2b-approval-checkpoint) supplies the
accepted scopes, approval reference/date, owners, conditions and separately retained obligations.
The [amendment finalization checklist](architecture-amendments.md#int2b-finalization-checklist)
records the completed in-place reconciliation of older requirements and status
statements, with historical rationale/provenance and unsupported restrictions retained.

The subsequent published finalization at
`b5e32e3fc3e512d07e6232c4e90c124755a95adb` (`2026-12-10T02:45:53Z`) remains a
preserved checkpoint. Its environment/check limitations stay attached to that
capture. This continuation reconciles the same accepted scopes in the available
checkout; the [validation report](coverage.md)
distinguishes those later local checks from earlier Git-object checks and replay.

The documented offline procedure was executed again: all eight historical EXEC
comparisons pass with 40 matches and byte-identical original/retained replay
results. All four package and 815 member identities, six checksum entries and
both reviewed audit trees pass; the seven retained evidence files are unchanged.
No current native qualification follows from this historical replay.

Recorded publication results remain distinct: main run 48426558754 passed;
#95 has no ordinary run; #96 run 48425406448 failed in Sanitize; and #97 run
48438425888 failed in Dev. Both failed native jobs timed out in
`compilation_scalability_summary`, with additional failed downstream publication
steps recorded in the [chronological addendum](qualification-reconciliation.md#int2b-current-publication-checkpoint).
BUILD.0d owns that correction. At the last inspection,
[PR #98](https://github.com/RecastIR/forge/pull/98) head
`fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` had
[run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159)
in progress at 22:02:19 EST / 03:02:19 UTC: presets succeeded, macOS Dev
failed and Sanitize was still running. BUILD owns assessment of this new failure;
its cause is not inferred from the historical timeouts.
No accepted BUILD.0d integration is recorded. Its actual completion
and applicable results remain required. This documentation publication uses
`[skip ci]` to reserve BUILD.0d's runner priority; it supplies no passing final-head check.

The [integration-readiness record](integration-readiness.md) distinguishes
architecture acceptance, publication, merge and INT.3 readiness and records the
eleven-step controlled sequence. Architectural acceptance and scoped canonical
finalization are complete. BUILD.0d validation/integration, applicable audit and
final-head checks, actual-main reconciliation and separate merge authorizations
remain outstanding. The handoff reflects accepted contracts; INT.3 has not begun.

## Inputs and authority

| Input | Immutable revision |
| --- | --- |
| Shared investigation baseline | `9f292d082051d93e8e5ef4d34335fce8ecc363fc` |
| [INT.1a, PR #95](https://github.com/RecastIR/forge/pull/95) | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` |
| [INT.1b, PR #96](https://github.com/RecastIR/forge/pull/96) | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` |
| INT.2 branch parent, including CI.4c | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` |

The independent audit directories are not copied or edited. Immutable links and
directory tree identities preserve their provenance while their PRs remain
unmerged. [Baseline reconciliation](baseline.md) accounts for every intervening
CI.4c file and distinguishes unchanged production source from changed observer,
build and evidence-applicability contracts.

The [decision register](decision-register.md) separates prior explicit
acceptance, prior proposals, assignment-authorized constraints, accepted INT.2 scopes,
empirical questions, deferrals and superseded alternatives. Neither merge status
nor implementation existence establishes architectural acceptance. This
directory is an analytical traceability record; the amended owning documents
remain the locations for canonical contracts.

<a id="recommended-architectural-direction"></a>

## Accepted architectural direction

| Area | Accepted resolution and remaining boundary |
| --- | --- |
| REC–BUILD–PATCH identity | Share source interpretation while qualifying native realization by incoming-state proofs, graph knowledge, invocation and native configuration. Give every native definition one owner. New roots, split blocks and changed negative knowledge invalidate affected semantic summaries even when bytes are unchanged. Preserve exact-snapshot artifact reuse. Initial serial units may retain exclusive-body admission. |
| Guest interpretation | Freeze image-admitted guest interpretation before decoding and pass it through every recovery construction path. Native target configuration and default guest fields cannot prove image admission. Guest-only recovery remains independent of a native TargetMachine. CPU advertisement must agree with admitted instructions, architectural state and provider requirements. |
| Shared memory | Establish one complete access-discipline obligation across direct and mediated accesses, backing, all aliases, native object lifetime, overlapping widths, copies, transitions, ordering, revocation and quiescence. No general representation is selected. Direct atomic, mediated and hybrid candidates still require discriminating experiments. Keep current managed concurrency restricted. |
| Execution and retirement | Preserve the trusted primary guest outcome separately from settlement/cleanup and environment integrity. Successful execution followed by failed cleanup is not ordinary success. Unknown outstanding native work cannot become public managed completion. The execution seal prohibits guest reentry; native finishing has bounded authority until settlement. Keep the existing public ABI. |
| Entry and continuation | Preserve full-width selected-function results. Raw PE entry, CRT termination, explicit process exit and standalone host status have distinct contracts. CI.4c C02–C04 remain empirical proposals. General SEH, foreign callbacks and resumable execution need concrete consumers and their own state/retirement obligations. |
| Providers and I/O | Select coherent guest-visible state domains, allowing several stateless services and compatible stateful services without contradictory occurrence-wide provider cardinality. Keep the frozen provider pair as the first two-image candidate. A bounded synchronous file profile can proceed with scoped memory/resource ownership, filesystem sharing and partial-effect guarantees; general asynchronous operations and a scheduler are not prerequisites. |
| Qualification and delivery | Preserve existing validators and historical stores. Report integrity, observed result, source/environment applicability, execution availability and qualification separately. Measure precise dependency boundaries before changing them. Use real application requirements to choose bounded implementation slices without weakening admission. |

The [amendment map](architecture-amendments.md) identifies every changed owner,
accepted scope, migration implication and remaining implementation and
qualification obligation. It also records the factual provider-loop and
snapshot-digest corrections. No registry, workflow, validator, public ABI or
production implementation changes in INT.2.

## Evidence reconciliation

The shared-baseline
[run 48412475259](https://github.com/RecastIR/forge/actions/runs/48412475259)
and CI.4c
[run 48413697546](https://github.com/RecastIR/forge/actions/runs/48413697546)
are independent successful executions with different source-contract
generations. Inspected retained gates establish thirteen named ordinary and
five named managed observation/sequence claims. The bounded MEM.G10 integrated
baseline wait is discharged. This does not qualify a full ISA, complete CPU.3f
randomized campaigns, specialized CONC research, cleanup-failure policy or new
application profiles.

The inspected EXEC.2b.2 v3 retirement artifacts cover successful direct,
indirect, runtime and initializer paths. The hosted reference stages captured
data without invoking their native comparator. INT.2 used that existing
comparator on retained data: eight Windows/Wine comparisons passed, each with
forty matched observations. No archived native executable was run. Both native
presets used Debug; generated guest objects were not sanitizer-instrumented.

CI.4c's retained research ledger contains **zero lifecycle experiments**. Its
ordinary input artifact and valid empty archive do not settle raw-entry return
semantics. The exact-main run is tracked separately in
[qualification reconciliation](qualification-reconciliation.md); tree equality
and source applicability do not turn an earlier execution into a later one.

Restored producer objects explain the difference between INT.1a's unavailable
history and INT.1b's successful historical validation. Retained failed resource,
I/O and filesystem observations remain failures. Historical integrity does not
restore changed current-source applicability.

## Application-driven input for INT.3

The planning principle is **architecture-driven design, application-driven
delivery**. The A0–A7 classes range from current fixtures through a real compiled
C component, CRT and filesystem utilities, bounded composition/concurrency,
graphical applications, small games and large applications. They are capability
classes, not a required total order.

A constrained driver around upstream zlib's `adler32_z` is the first workload
candidate to inventory. This is a recommendation for source/toolchain locking
and qualification design; no candidate was built or executed, and it is not a
claim of zlib application support. Exact source and binary identity, deterministic
inputs, independent references, externally visible results, rejection cases,
resource limits and repeated execution belong in its qualification contract.

The dependency analysis establishes six bounded possibilities: serial units
before shared-block recovery; synchronous files before general async I/O;
frozen provider composition before dynamic loading; real compiled-C qualification
before general CPU coverage; single-threaded applications while concurrency
remains restricted; and a selected graphical consumer before a general graphics
layer. Each affirmative conclusion retains explicit correctness and qualification
conditions. No final task sequence or speculative implementation task IDs are
assigned here.

## Reading guide

| Document | Purpose |
| --- | --- |
| [README.md](README.md) | Executive direction, review status and navigation |
| [baseline.md](baseline.md) | Exact inputs, CI.4c delta and audit preservation |
| [reconciliation.md](reconciliation.md) | All original findings, consolidated facts, uncertainty and dispositions |
| [reconciliation.json](reconciliation.json) | Machine-readable bidirectional register with original severity/confidence and scoped dependencies |
| [qualification-reconciliation.md](qualification-reconciliation.md) | Exact runs, artifact provenance, historical restoration, applicability and outstanding observations |
| [evidence-preservation.md](evidence-preservation.md) | Durable original inputs/results, offline replay, identity controls and retention limits |
| [integration-readiness.md](integration-readiness.md) | Current acceptance/publication/merge/INT.3 gates, BUILD.0d coordination and controlled integration sequence |
| [decision-register.md](decision-register.md) | Authority, recommendations, alternatives, consequences and acceptance status |
| [architecture-amendments.md](architecture-amendments.md) | Fifteen finalized owner amendments, historical supersession and remaining obligations |
| [simplification.md](simplification.md) | Retain, simplify or defer each proposed mechanism with its trigger and guarantees |
| [application-driven-delivery.md](application-driven-delivery.md) | A0–A7 classes, candidate criteria and application qualification principles |
| [dependency-analysis.md](dependency-analysis.md) | Typed, acyclic architectural dependencies and bounded implementation independence |
| [scenario-validation.md](scenario-validation.md) | Eighteen original and eight additional end-to-end walkthroughs |
| [int3-handoff.md](int3-handoff.md) | Structured roadmap input and complete capability-matrix disposition |
| [coverage.md](coverage.md) | Actual validation, limits, unresolved questions and resource accounting |

## Review and integration boundary

INT2-D01 through INT2-D12 are explicitly accepted within their documented scopes,
and the corresponding owner amendments are finalized. Unresolved empirical
questions remain open with their affected profiles restricted and experiment
prerequisites recorded. This package provides INT.3 input; it does not establish
a final implementation schedule, application compatibility or authorization to
start new tracks.

Follow the current [controlled sequence](integration-readiness.md#controlled-integration-sequence):
architectural approval and owner finalization are complete; next complete
BUILD.0d's validation and authorized integration before settling the
audit publication requirements. Obtain separate authorization before merging
either audit. Reconcile this branch against the actual resulting main, verify
both audit trees and final scope, complete applicable final-head checks and
obtain separate authorization before merging INT.2. All audit and #97 merge
authorizations remain outstanding. Leave #97 draft and unmerged until then.

INT.2 requests no dedicated workflow, rerun, native qualification or campaign.
Its original reviewed publication commit used `[skip ci]` to avoid new native execution under this
assignment's resource restriction. Skipped or pending publication checks are
not successful qualification. [Coverage](coverage.md) records the actual local
checks and original zero newly requested hosted runner consumption. INT.2a
ordinary publication and any resulting runner use are recorded separately in
coverage; a prior skipped publication does not satisfy its required checks.
