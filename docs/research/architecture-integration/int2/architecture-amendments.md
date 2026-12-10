# Canonical architectural amendments

## Status and method

The fifteen amendments are finalized in their existing owners under D01–D12 (December 9, 2026 (EST), [maintainer approval record](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)). This map is analytical navigation, not a new normative authority. Only the accepted scopes are promoted; historical rationale and other proposals retain their original status. INT.2b changes no production implementation, ABI, qualification registry, validator or workflow.

Amendment keys below are traceability labels, **not implementation task IDs**.
The [decision register](decision-register.md) records alternatives, rationale
and acceptance; [reconciliation.json](reconciliation.json) preserves original
finding provenance and scoped dispositions.

## Amendment map

| Key | Reconciliation | Existing owner and prepared location | Authority/status |
| --- | --- | --- | --- |
| AM01 | INT-R001/R002/R016/R019 | [BUILD identities](../../compilation-unit-contracts.md#int2-source-and-native-identity-amendment), with review-status notice at §2.2 | Accepted INT2-D01/D02; original body-qualified proposal explicitly scoped as prior unaccepted alternative |
| AM02 | INT-R001/R012 | [REC BUILD handoff](../../block-oriented-code-recovery.md#int2-build-handoff) | Accepted mapping into BUILD; accepted REC shared-source direction and original evidence unchanged |
| AM03 | INT-R001/R002/R003/R007 | [Program integration](../../../program-architecture.md#int2-integration-boundaries) | Accepted owner handoffs, no alternate identity schema |
| AM04 | INT-R003/R013 | [Guest admission](../../../guest-architecture.md#int2-admitted-guest-handoff) | Accepted narrow ARCH.4 Alternative D; no blanket ARCH3 acceptance |
| AM05 | INT-R002 | [HOST artifact identity](../../../host-architecture.md) paragraph on persistent identity/provenance | Accepted semantic-name exception to physical-path provenance; current publication unchanged |
| AM06 | INT-R004 | [MEM shared access](../../../guest-memory-architecture.md#int2-shared-access-boundary) and adjacent coverage statement | Accepted invariant/ownership; mechanism unresolved; single-chain restriction preserved |
| AM07 | INT-R005/R006/R015 | [Runtime completion](../../../runtime-architecture.md#int2-completion-and-retirement-contract) and selected-root description | Accepted lifecycle/continuation boundary; full-width ABI and no reentry preserved |
| AM08 | INT-R007/R020/R022/R023/R006 | [RTP composition](../../../runtime-provider-architecture.md#int2-provider-and-frozen-composition-amendment), Relationships, Image content and provider loop | Accepted domain/pair contract plus factual source-consistent corrections |
| AM09 | INT-R008 | [IO first-file scope](../../../guest-io-architecture.md#int2-first-file-acceptance-scope) | Accepted applicable MD01–07/11–13; networking MD08–10 independently pending |
| AM10 | INT-R019/R001/R002/R021 | [PATCH status/identity](../../../binary-transformation.md#int2-identity-and-adoption-clarification) | Accepted bounded separation; no production transformation or runtime mutation |
| AM11 | INT-R009/R010/R011 | [Existing history contract](../../evidence-revisions.md#int2-cross-owner-reporting-and-restoration-contract) | Accepted reporting/restoration vocabulary; owner validators unchanged |
| AM12 | INT-R009/R011 | [CPU qualification reporting](../../../instruction-qualification.md#int2-reporting-precision) | Accepted terminology/dependency investigation; CPU-D9 and gates unchanged |
| AM13 | INT-R006 | [Lifting completion description](../../../lifting.md#standalone-executables) | Factual scope correction: standalone result projection is not universal process semantics |
| AM14 | Delivery principle and related findings | [Design guide](../../../design-guide.md#architecture-driven-design-application-driven-delivery) | Explicitly authorized application-driven principle and two-task limit; no new target/behavior |
| AM15 | INT-R009/R021 | [MEM.G10 report status addendum](../../mem-g10-executable-coherence.md) | Factual later evidence pointer; original report chronology and all observations preserved |

## INT.2b finalization checklist

**Applied within all twelve approved scopes.** The table records the earlier requirements and the scoped owner action. Original proposal text is recoverable at the [preparation revision](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/research/architecture-integration/int2/architecture-amendments.md). Implementation, empirical and qualification gates remain; final consistency against actual post-BUILD.0d integrated main is a later gate.

| Amendment / approval | Earlier requirement or status to reconcile | Accepted owner action and boundary to preserve |
| --- | --- | --- |
| AM01 / D01, D02 | BUILD §2.2 Instruction/Region body-qualified source rows; §2.4 complete-body membership; original BUILD.1 proposal status. | Supersede body membership as general source identity; scope complete exclusive bodies to the initial serial profile, with complete admitted native realizations as the general ownership unit. Preserve exact-snapshot assembly, graph/negative dependencies, one definition owner and no byte-only deduplication; bind consumed startup naming. |
| AM02 / D01 | REC §4.3 unresolved BUILD handoff and its instruction not to treat the amendment as accepted; the BUILD interaction row. | Replace pending handoff language with the exact D01 approval and BUILD owner link. Retain accepted REC D1–D11, source sharing, pilot evidence and missing production/qualification work. |
| AM03 / D01, D02, D03, D07 | Program integration amendment's global proposed status. | Promote only approved subparagraphs and link to existing identity/admission/domain owners. Preserve current single-image/exclusive-body implementation observations and future qualification requirements. |
| AM04 / D03 | ARCH opening status/executive direction, §9 Alternative D disposition and prerequisite 1, and appended guest-handoff status. | Record narrow Alternative D/current admitted-guest acceptance; keep the complete ARCH3 register pending outside it. Preserve original HOST/BUILD cutoff provenance, inspect actual owner interfaces, and leave the decoder connection unimplemented. |
| AM05 / D02 | HOST persistent-identity paragraph describing paths as provenance and the proposed semantic-name exception. | Make consumed guest-visible names an explicit accepted exception in that same paragraph. Preserve physical publication protection, independent byte identity, current defaults/overrides and absent caching. |
| AM06 / D04 | MEM shared-access amendment and adjacent CONC coverage statement. | Promote invariants/ownership only; retain mechanism/empirical gaps, all aliases/routes/copies/lifetimes/transitions and the single-chain gate. Direct, mediated, hybrid and compiler-specific representations remain candidates; original CONC research stays unchanged. |
| AM07 / D05, D06 | Runtime completion amendment, selected-function result description and current failure-projection description. | Separate accepted future obligations from current implemented behavior. Preserve primary/settlement/integrity ownership, no unsettled public completion, no reentry, no normal CRT finish on faults, full-width selected results and the versioned ABI. Keep CI.4c C02–C04 provisional. |
| AM08 / D07; D05/D06 links | RTP Relationships cardinality, initial implementation boundary, global P-decision status, P12, U5, staged roadmap and RTP.4a first-composition table. | Apply coherent-domain cardinality consistently. Supersede every blanket MEM.4 prerequisite only for the frozen first pair; retain actual stack/probe needs of later consumers and historical P12/U5 rationale. Keep all other P choices pending, current factual loop/digest corrections, one EXE plus an import-/entry-/TLS-free provider, exact bindings, rollback and retirement. |
| AM09 / D08; D05 link | IO opening/global all-pending status, evidence-authority row, decision-ledger introduction and first-file amendment. | Record partial acceptance of first-file portions of MD01–07/11–13 and corresponding IO-A contracts. Keep MD08–10 and unrelated uses pending. Preserve FS-P1 read-only OPEN_EXISTING/ReadFile/CloseHandle, 64 KiB bounds, sharing/cursor/actor limits, memory A or B/reject, partial effects and settlement; no general async/cancellation or filesystem support. |
| AM10 / D01, D02, D12 | PATCH opening “adopts” wording, §2 Adopt explanation, identity-domain/BUILD consumption wording and appended status. | Distinguish accepted identity/provenance/invalidation/deferral scope from all remaining PATCH.1 proposals; no blanket PATCH-D01–D16 acceptance. Preserve original/derived/plan identities, exact-snapshot regeneration, original physical protection and executable immutability. |
| AM11 / D09, D10 | Existing history/applicability contracts and appended reporting/restoration proposal. | Promote vocabulary and investigation boundaries; keep existing History/stores/bundles, exit meanings, failures, source/environment distinctions and complete dependencies. Reconcile any BUILD.0d changes after accepted integration; D10 authorizes no narrowing. |
| AM12 / D09, D10 | CPU reporting-precision amendment and its references to existing gates. | Promote reporting/measurement direction only. Preserve CPU-D9, form/obligation/case associations, original/predecessor contracts, transition review, required observations and current acceptance predicates. |
| AM13 / D06 factual boundary | Lifting's standalone-result projection and owner links. | Preserve the already-correct full-width/profile-specific distinction. Update a changed owner fragment if needed; do not infer Windows lifecycle qualification or select another mechanism. |
| AM14 / D11, D12 | Design-guide delivery principle, original INT.2 no-parallel-phase statement and pending-recommendation reference. | Cite the exact accepted principle/deferral scope, distinguish original INT.2 from current INT.2b plus BUILD.0d, and retain the two-task limit. Candidate inventory, implementation and qualification stay outstanding. |
| AM15 / factual evidence pointer | MEM.G10 original status and chronological later-evidence addendum. | Preserve every historical observation and producer; only add a later pointer if verified evidence warrants it. Architectural approval does not change qualification or rebind evidence. |

Cross-owner review must include related FS and CONC contracts without rewriting
their research snapshots. In particular, synchronous staging and one guest chain
alone do not prove whole-call stability, and an EXEC diagnostic record does not
permit early completion or release of RTP finish-only grants. D09's vocabulary
does not replace owner validators. No current-source applicability metadata is
regenerated during this documentation finalization.

## Rationale, consumers and remaining work

### AM01–AM03: source, proofs, realizations and compilation units

**Change/reason.** Shared source instruction identity is independent of
function membership; graph/view revisions and semantic proof contexts track
new roots, splits, incoming states, missing edges and dependencies. A native
realization binds those facts plus invocation and native configuration, and one
unit owns each native definition. Semantic executable naming is a support/
startup dependency distinct from physical input/output protection.

**Affected consumers.** REC graph discovery; call-flow/address/effect analysis;
BUILD summaries, units, shared support and assembly; PATCH derived input; RTP
image-qualified binding; HOST publication.

**Acceptance.** D01/D02 accepted. BUILD's earlier body-qualified source identity and general complete-body membership rule are superseded within the accepted mapping; initial serial exclusive-body admission remains. No unrelated BUILD1 decisions are adopted.

**Migration.** Adapt existing owners at the first consumer, without persistent
registries, duplicate recovery, native deduplication or one module per block.
Initial serial units may retain exclusive-body admission. Preserve exact
semantic-snapshot assembly; no retagging old objects.

**Implementation remains.** Production shared graph/proof integration, or a
bounded owned-summary/serial-unit implementation; optional future reuse only
with its complete dependency contract. No new implementation in this PR.

**Qualification remains.** Distinct incoming proofs for shared source, split and
new-root invalidation, negative dependencies, conflict rejection, one-/two-unit
call/recursion/tail/fault equivalence, and stale/mixed-snapshot controls.

### AM04–AM05: admitted guest configuration and native composition

**Change/reason.** Image-admitted interpretation becomes immutable before the
decoder; every construction route consumes it. Native-only/default tuples cannot
attest guest admission. Physical path provenance excludes no derived semantic
startup name. Guest state/features, provider requirements, native target/ABI and
deployment remain separately owned.

**Consumers.** Current guest-only recovery, all IR/executable entry modes,
HOST resolver, future CPU feature query and RTP provider closure, support
artifact reuse.

**Acceptance/migration.** Narrow INT2-D03 and D02, not all ARCH3 decisions.
Reuse the existing small tuple and explicit admitted state; copy it where
lifetime independence requires, with no native TargetMachine dependency.

**Implementation/qualification remains.** Connect the actual decoder paths,
test default/native/mismatched-image refusals, lifetime and entry preservation,
then existing native/differential gates. Feature advertisement needs a concrete
coherent state profile and independent query/dispatch observations later.

### AM06: complete shared-access discipline

**Change/reason.** A chosen mechanism must cover all conflicting physical
access routes, native object lifetime, alignment/mixed widths/copies, alias
membership, guest event/order semantics, transitions, revocation and quiescence.
The older statement that all remaining concurrency gaps were implementation
gaps is corrected: mechanism and empirical questions are still open.

**Consumers.** CPU direct LLVM accesses, MEM aliases/page authority, CONC
coordination, EXEC activation/quiescence, IO/RTP copies and HOST/lender storage.

**Acceptance.** D04's invariant/authority contract is accepted. The single-chain
restriction is explicitly authorized and remains. No direct/mediated/hybrid
general representation is selected.

**Migration/implementation.** Any future change must cut off incompatible
admission, drain outstanding borrowers, invalidate proofs and establish the next
population before publication. No persistent population object is mandated.

**Qualification.** Candidate-specific storage/event/copy/alias/transition
experiments and native/reference evidence; the homogeneous candidate's scalar
capture is a prerequisite only if that candidate is used. No experiment ran here.

### AM07 and AM13: completion, retirement and entry semantics

**Change/reason.** Preserve the trusted primary guest observation while
separately retaining cleanup/settlement, environment integrity and readmission
facts. Known-consumed cleanup errors may be reported after obligations settle;
unknown outstanding work cannot escape through an early public EXITED/FAULTED
completion. No guest reentry follows the seal. Entry, CRT, explicit process exit,
selected-function result and host status remain distinct.

**Consumers.** EXEC frame/invocation retirement; IO settlement; RTP native
finishing; MEM backing release; HOST/embedding integrity and diagnostic access.

**Acceptance.** D05/D06 accepted. Current public ABI stays unchanged; no public
query implementation or universal continuation representation is selected.
CI.4c C02–C04 remain provisional, awaiting evidence review and explicit acceptance.

**Migration/implementation.** A future internal owned diagnostic can preserve
both causes with the existing legacy failure projection. Any additional public
fields require a compatible versioned decision. Native provider finishing keeps
its own endpoint grants until it settles; faults still skip normal CRT finishing.

**Qualification.** Safe controlled success+cleanup and fault+cleanup cases,
unknown/unsafe reuse refusal, no late guest effects, and the existing CI.4c
native/Wine experiment for its raw-entry questions. Current ordinary retirement
success does not substitute for these. General SEH/unwind/continuation waits for
consumer-specific state/cleanup/target observations.

### AM08: provider/domain cardinality and frozen composition

**Change/reason.** Replace contradictory occurrence-wide cardinality with
selection of coherent state/effect domains. Distinguish implementation,
selection, instance, occurrence, state domain, process and thread. Explicit
examples preserve shared allocator/stream/error state and independent domains;
incompatible partial overrides reject. Correct the pending-kind loop and the
nonexistent current snapshot-digest label directly from source.

**Consumers.** RTP plan/binding, REC image-qualified roots, MEM data/sealing,
managed composition initialization/rollback/retirement, BUILD native inputs.

**Acceptance.** D07 accepted; source-truth loop/digest corrections are factual.
All previous blanket MEM.4 prerequisites for the frozen pair are superseded by the accepted consumer-specific replacement, not silently deleted.

**Migration/implementation.** Begin with the existing provider-pair shape: one
EXE plus one import-/entry-/TLS-free guest provider, explicit callable/data
bindings, one address space and chain, no mirrored data. General dynamic loading,
packages, Blueprints, registries and loader lifecycle stay excluded.

**Qualification.** Actual translated pair against references; relocations once,
data/function addresses, effect/fault propagation, admission sensitivity controls,
late registration rollback and retirement. New artifact versioning, if required
by implementation, must follow its owner; none changes here.

### AM09: sufficient first-file contract

**Change/reason.** Record exactly which IO.2a choices support FS-P1 and which
remain networking decisions. A synchronous caller may block until settlement;
whole-call A must be proved or MEM B is required. Typed resource ownership,
sharing, cursor, captured-stream overlap and partial effects cannot be postponed.

**Consumers.** First ordinary file and translated CreateFileW/ReadFile/CloseHandle,
existing stream/provider cleanup, MEM checked access and HOST native owners.

**Acceptance/migration.** D08's scoped MD01–07/11–13 acceptance; no implicit
approval of MD08–10, broader paths, writes/creation, hard cancellation or retained
operations. Existing standard streams need no forced namespace migration.

**Implementation/qualification.** Concrete owners/bindings/path/domain/adapters
and all applicable IO-G gates with actual Windows/native effects. A scheduler,
general async/cancellation engine and general provider framework are not
prerequisites. Failure after native progress preserves the effect.

### AM10: optional PATCH consumer

**Change/reason.** Clarify adoption status and align original/derived content,
plan provenance, semantics and name/publication dependencies with D01/D02.

**Consumers.** PE owned derived-input path, REC/CPU reanalysis, MEM sealing,
BUILD exact snapshot and native publication.

**Acceptance/migration.** Narrow bounded separation accepted; original PATCH
alternatives and observations retained. No transformation task scheduled.

**Implementation/qualification.** A selected static consumer and production
path still need intended/preserved-effect observations and admission/rollback
controls. Unmodified A1 has no PATCH dependency; runtime mutation stays excluded.

### AM11–AM12: evidence interpretation and dependency precision

**Change/reason.** Distinguish historical validity/result, missing producer,
source/environment applicability, required execution availability, completeness,
contradiction and current qualification. Document minimum restoration through
existing objects/bundles. Measure source-scope renewal cost before narrowing.

**Consumers.** Existing CPU/MEM/EXEC/IO/FS/NET/BUILD/HOST/PATCH validators and
future aggregate reports.

**Acceptance/migration.** D09/D10 accepted terminology/measurement boundary.
No historical schema migration, new ledger, validator replacement or reduced
source scope. An adapter is justified only by a concrete reporting consumer.

**Implementation/qualification.** Optional small adapters/restoration inventory;
relevant/unrelated edit controls and historical replay for any later scope
change. Old failures remain failures even when historical validation succeeds.
Current exact-run gates retain run/revision/environment binding.

### AM14–AM15: authorized delivery and factual later evidence

**Change/reason.** The design guide records the explicitly authorized planning
principle and maximum-two-task limit. MEM.G10 receives a later status pointer
that distinguishes its earlier outstanding wait from subsequently available
bounded CI observations.

**Consumers.** INT.3 planning and current qualification readers.

**Acceptance.** The principle/restrictions and demand-driven direction are accepted under D11/D12. The G10
pointer reports evidence rather than a new strategic decision.

**Migration/remaining work.** No code or historical receipt changes. INT.3 still
selects workload, estimates and sequence after material review. Future
application or changed-source qualification remains required. No new native
execution was requested to make these documentation updates.

## Integration after explicit approval

D01–D12 acceptance and all fifteen amendments are complete at the documentation level. Preserve the independently reviewed audit directories and retained evidence. BUILD.0d validation/authorized integration, audit publication disposition and separate merge authorization, actual-main reconciliation, final scope/identity checks, applicable publication checks and separate #97 merge authorization remain required. INT.3 starts only after the agreed integration boundary. See [integration readiness](integration-readiness.md). Historical INT.2a and INT.2b-preparation readiness records remain available at their immutable revisions.
