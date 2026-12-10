# INT.2 consolidated reconciliation register

This is an analytical traceability record, not another normative architecture.
All 30 original findings retain their IDs, severity, confidence and immutable
reviewed sources. They map bidirectionally to 23 reconciliation items.
A disposition applies only to its stated scope; an accepted architectural amendment does
not close implementation or qualification. No new production defect was
demonstrated by this documentation/evidence reconciliation.

Inputs: [baseline.md](baseline.md). Exact evidence and applicability:
[qualification-reconciliation.md](qualification-reconciliation.md). Material
acceptance: [decision-register.md](decision-register.md). Machine-readable
peer: [reconciliation.json](reconciliation.json).

## INT.2b disposition checkpoint

All 30 original findings and all 23 reconciliation items remain. Explicit
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576) on **2026-12-09 (EST)** accepts the offered
D01–D12 scopes. The current analytical disposition `Canonical correction
accepted` replaces `Canonical correction proposed` only for those approved
contracts. It closes no implementation, qualification or empirical obligation.
Original IDs, severity/confidence, source conclusions, audit snapshots and
scoped original-specific evidence limitations remain intact. Earlier INT.2a
and INT.2b preparation checkpoints remain historical in the JSON register.

## Original finding coverage

| Original finding | Original severity / confidence | Consolidated items |
| --- | --- | --- |
| [INT-A-F001](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f001) | High / High | [INT-R001](#int-r001) |
| [INT-A-F002](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f002) | Medium / High | [INT-R003](#int-r003) |
| [INT-A-F003](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f003) | High / High | [INT-R004](#int-r004) |
| [INT-A-F004](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f004) | Medium / High | [INT-R005](#int-r005), [INT-R009](#int-r009) |
| [INT-A-F005](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f005) | Medium / High | [INT-R007](#int-r007) |
| [INT-A-F006](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f006) | Medium / Medium | [INT-R002](#int-r002) |
| [INT-A-F007](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f007) | Medium / High | [INT-R010](#int-r010) |
| [INT-A-F008](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f008) | Medium / High | [INT-R011](#int-r011) |
| [INT-A-F009](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f009) | Low / High | [INT-R023](#int-r023) |
| [INT-A-F010](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f010) | Low / High | [INT-R022](#int-r022) |
| [INT-B-F001](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f001) | High / High | [INT-R009](#int-r009) |
| [INT-B-F002](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f002) | High / High | [INT-R001](#int-r001), [INT-R012](#int-r012) |
| [INT-B-F003](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f003) | High / High | [INT-R013](#int-r013), [INT-R015](#int-r015) |
| [INT-B-F004](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f004) | High / High | [INT-R014](#int-r014) |
| [INT-B-F005](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f005) | High / High | [INT-R004](#int-r004), [INT-R009](#int-r009) |
| [INT-B-F006](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f006) | High / High | [INT-R015](#int-r015) |
| [INT-B-F007](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f007) | High / High | [INT-R007](#int-r007), [INT-R020](#int-r020) |
| [INT-B-F008](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f008) | High / High | [INT-R008](#int-r008) |
| [INT-B-F009](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f009) | High / High | [INT-R017](#int-r017) |
| [INT-B-F010](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f010) | High / High | [INT-R001](#int-r001), [INT-R016](#int-r016) |
| [INT-B-F011](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f011) | Medium / High | [INT-R011](#int-r011) |
| [INT-B-F012](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f012) | Medium / High | [INT-R018](#int-r018) |
| [INT-B-F013](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f013) | Medium / High | [INT-R003](#int-r003), [INT-R013](#int-r013) |
| [INT-B-F014](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f014) | Medium / Medium | [INT-R006](#int-r006) |
| [INT-B-F015](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f015) | Medium / High | [INT-R001](#int-r001), [INT-R019](#int-r019) |
| [INT-B-F016](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f016) | Low / High | [INT-R010](#int-r010) |
| [INT-B-F017](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f017) | High / High | [INT-R009](#int-r009), [INT-R011](#int-r011) |
| [INT-B-F018](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f018) | Medium / High | [INT-R005](#int-r005) |
| [INT-B-F019](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f019) | Medium / High | [INT-R020](#int-r020) |
| [INT-B-F020](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f020) | High / High | [INT-R021](#int-r021) |

Original totals: 0 Critical, 14 High, 13 Medium, 3 Low. The two Medium
confidence findings are INT-A-F006 and INT-B-F014; neither is promoted
to High confidence by consolidation. High severity is not synonymous
with an observed current production defect.

## Disposition summary

| Item | Concern | Dispositions |
| --- | --- | --- |
| [INT-R001](#int-r001) | Shared source interpretation and context-qualified native ownership | Canonical correction accepted; Implementation required; Qualification required |
| [INT-R002](#int-r002) | Guest-visible executable naming as startup dependency | Canonical correction accepted; Qualification required |
| [INT-R003](#int-r003) | Image-admitted guest interpretation and feature policy | Canonical correction accepted; Implementation required; Qualification required |
| [INT-R004](#int-r004) | All-participant shared-memory discipline | Canonical correction accepted; Targeted research required; Qualification required |
| [INT-R005](#int-r005) | Primary execution outcome, cleanup and environment integrity | Canonical correction accepted; Implementation required; Qualification required |
| [INT-R006](#int-r006) | Selected function, raw entry and process termination | Canonical correction accepted; Targeted research required |
| [INT-R007](#int-r007) | Provider cardinality and frozen two-image composition | Canonical correction accepted; Implementation required; Qualification required |
| [INT-R008](#int-r008) | Bounded synchronous file readiness and separate networking | Canonical correction accepted; Implementation required; Qualification required |
| [INT-R009](#int-r009) | Bounded current qualification and integrated retirement | Resolved by existing applicable evidence; Qualification required |
| [INT-R010](#int-r010) | Historical integrity, restoration and cross-owner result vocabulary | Resolved by existing applicable evidence; Canonical correction accepted |
| [INT-R011](#int-r011) | Observation-contract dependency precision and renewal cost | Targeted research required; Canonical correction accepted |
| [INT-R012](#int-r012) | Recovery completeness and indirect control transfer | Implementation required; Qualification required; Targeted research required |
| [INT-R013](#int-r013) | FP/vector architectural state and feature effects | Targeted research required; Implementation required; Qualification required; Deferred with justification |
| [INT-R014](#int-r014) | Commitment, stack growth, scalar crossing and native exhaustion | Implementation required; Targeted research required; Qualification required |
| [INT-R015](#int-r015) | Exceptions, unwinding and concrete continuation consumers | Targeted research required; Implementation required; Qualification required; Deferred with justification |
| [INT-R016](#int-r016) | Serial units and whole-pipeline compilation scalability | Implementation required; Qualification required; Targeted research required |
| [INT-R017](#int-r017) | Window, event, graphics and audio consumer boundary | Targeted research required; Deferred with justification |
| [INT-R018](#int-r018) | Resource exhaustion and long-duration correctness | Qualification required; Targeted research required |
| [INT-R019](#int-r019) | Optional precompilation transformations | Canonical correction accepted; Deferred with justification |
| [INT-R020](#int-r020) | Runtime closure, startup, TLS and demanded OS services | Implementation required; Targeted research required; Deferred with justification |
| [INT-R021](#int-r021) | Executable immutability as explicit compatibility boundary | Resolved by architectural clarification; Qualification required; Deferred with justification |
| [INT-R022](#int-r022) | Snapshot digest representation status | Resolved by architectural clarification |
| [INT-R023](#int-r023) | Provider dispatch stops on terminal, not pending result | Resolved by architectural clarification |

## Detailed items

### INT-R001

**Shared source interpretation and context-qualified native ownership.**

**Original findings:** [INT-A-F001](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f001) (High; High confidence), [INT-B-F002](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f002) (High; High confidence), [INT-B-F010](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f010) (High; High confidence), [INT-B-F015](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f015) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** REC, BUILD, PATCH, ARCH, CPU, EXEC.

**Classification:** Architectural contradiction; Missing architectural contract.
**Disposition:** Canonical correction accepted; Implementation required; Qualification required.
**Scope of disposition:** The architectural identity contradiction has an accepted canonical replacement; missing production shared recovery, scalable compilation and qualification remain open.

**Confirmed facts:**

- REC accepts shared source instruction views; BUILD still proposes body-qualified source keys and unique complete-body unit ownership.
- Current production recovery/emission is exclusive-body and monolithic; no production cache demonstrating stale reuse exists.
- Changed incoming-state knowledge can invalidate semantic proofs without changing instruction bytes.

**Remaining uncertainty:** Whether a particular shared tail can use one native realization depends on its incoming-state and continuation proof; no general deduplication is established.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current pipeline remains bounded and coherent; proposed future consumers need the mapping before using shared graphs or reuse. |
| Applicable future profile | Shared recovery, serial units, transformed inputs and later dependency-safe reuse. |
| Architectural impact | Separate source interpretation, graph/view revision, proof context, native realization, definition owner and artifact dependency. |
| Implementation impact | Adapt existing REC/analysis/BUILD owners only when their consumer arrives; preserve one native definition owner. |
| Qualification impact | Require source/graph/proof invalidation controls and native one-/two-unit calls, recursion, tails, effects and mixed-snapshot refusal. |
| Application relevance | Shared compiler-emitted tails and larger compilations; not a universal prerequisite for the first fixed-buffer workload. |
| Authoritative owner | REC owns source/graph; analysis owns proofs; BUILD owns realizations, units and artifacts; PATCH owns transformation provenance. |

**Resolution and remaining scope:** Use the accepted BUILD owner mapping. Keep exact-snapshot assembly; serial complete-body units may retain exclusive-body admission before shared recovery.

**Dependencies:** [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R002](#int-r002) — Conditional dependency: Only support/startup artifacts consuming the guest-visible name; no persistent cache prerequisite.

**Acceptance:** INT2-D01/D02 accepted within recorded scopes; implementation and qualification remain required.

**Decision links:** INT2-D01, INT2-D02.

**Required follow-up:** Implement only a selected REC or unit consumer under accepted D01; qualify its actual translated behavior.

**Existing contract/source scope:** [docs/research/compilation-unit-contracts.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/compilation-unit-contracts.md), [docs/research/block-oriented-code-recovery.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/block-oriented-code-recovery.md), [docs/program-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/program-architecture.md), [docs/binary-transformation.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/binary-transformation.md).

### INT-R002

**Guest-visible executable naming as startup dependency.**

**Original findings:** [INT-A-F006](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f006) (Medium; Medium confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** BUILD, RTP, PATCH, HOST.

**Classification:** Missing architectural contract; Documentation inconsistency.
**Disposition:** Canonical correction accepted; Qualification required.
**Scope of disposition:** Future-key ambiguity is resolved by the accepted semantic-naming contract; no current output defect or cache implementation is claimed.

**Confirmed facts:**

- The compiler emits the source basename; Win32 selects startup.executablePath or its named-artifact fallback.
- The selected name influences guest command-line/argv/startup inputs; physical source and output identities have separate publication duties.

**Remaining uncertainty:** A006 retains Medium confidence about completeness of prior broad initialization-dependency prose; the current naming dataflow itself is confirmed.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current compilation has no reuse cache and emits its selected name normally. |
| Applicable future profile | Support-artifact reuse, packaging and transformed-input compilation. |
| Architectural impact | Distinguish content, physical identity, semantic name and output publication. |
| Implementation impact | Bind the consumed fallback/override at support/startup boundaries when artifacts are reused. |
| Qualification impact | Later compare equal bytes with different basenames and explicit overrides; unchanged bytes alone cannot establish startup equivalence. |
| Application relevance | Command-line utilities observing argv[0], command line or startup data. |
| Authoritative owner | BUILD support dependencies; RTP/Win32 process inputs; HOST publication. |

**Resolution and remaining scope:** Keep current defaults and overrides; bind semantic projections where consumed rather than every physical path.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** INT2-D02 accepted; current defaults/overrides unchanged and consumer qualification remains required.

**Decision links:** INT2-D02.

**Required follow-up:** Preserve accepted D02 dependencies in the first support/cache consumer and qualify its consumed naming behavior.

**Existing contract/source scope:** [docs/research/compilation-unit-contracts.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/compilation-unit-contracts.md), [docs/host-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/host-architecture.md), [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md).

### INT-R003

**Image-admitted guest interpretation and feature policy.**

**Original findings:** [INT-A-F002](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f002) (Medium; High confidence), [INT-B-F013](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f013) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** ARCH, HOST, CPU, REC, RTP, BUILD.

**Classification:** Missing architectural contract; Missing implementation; Deliberate compatibility limitation.
**Disposition:** Canonical correction accepted; Implementation required; Qualification required.
**Scope of disposition:** Configuration provenance repair is not blocked on a second guest or host; feature support remains absent.

**Confirmed facts:**

- resolveNativeTarget exposes a default guest tuple without image validation; recovery constructs a fixed x64 decoder separately.
- Both agree for the sole current target; no current mismatched-target miscompilation was established.
- HOST and detached BUILD lifetimes have landed; ARCH.4 handoff and coherent guest feature-query services have not.

**Remaining uncertainty:** No concrete CPUID/XGETBV/FP-state profile is selected or qualified; provider requirements depend on the actual consumer.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current internal provenance weakness; guest feature queries remain unsupported. |
| Applicable future profile | Every recovery path now, plus future feature-probing providers within Windows x64. |
| Architectural impact | Guest admission owns immutable image interpretation; native target/ABI/deployment cannot attest it. |
| Implementation impact | Implement one factory-restricted view of the existing tuple, explicit absence for native-only results, and all recovery consumers without TargetMachine dependence. |
| Qualification impact | Negative default/native-only/mismatched-input tests; lifetime/entry-mode preservation; independent feature-dispatch evidence only when implemented. |
| Application relevance | Useful current integrity correction; probing runtime libraries are conditional future consumers. |
| Authoritative owner | Compiler guest admission and ARCH; CPU state/features; RTP compatibility; HOST native composition. |

**Resolution and remaining scope:** Use the accepted narrow ARCH.4 Alternative D handoff; defer complete profile objects and new feature services until a concrete requirement.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Narrow INT2-D03 accepted; no blanket ARCH3 or new feature-profile acceptance.

**Decision links:** INT2-D03.

**Required follow-up:** Implement the accepted current decoder handoff; separately select feature/state semantics if demanded.

**Existing contract/source scope:** [docs/guest-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-architecture.md), [docs/host-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/host-architecture.md), [docs/program-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/program-architecture.md).

### INT-R004

**All-participant shared-memory discipline.**

**Original findings:** [INT-A-F003](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f003) (High; High confidence), [INT-B-F005](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f005) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** MEM, CPU, CONC, EXEC, IO, HOST, RTP.

**Classification:** Missing architectural contract; Qualification deficiency; Unresolved empirical question.
**Disposition:** Canonical correction accepted; Targeted research required; Qualification required.
**Scope of disposition:** Neither the homogeneous experiment nor the baseline successful CI closes this finding.

**Confirmed facts:**

- CONC scalar research assumes homogeneous aligned populations; current ordinary generated accesses and runtime copies remain unchanged.
- Ordinary CI does not execute the specialized CONC candidate, nor cover arbitrary byte-storage lifetime, mixed widths or external aliases.
- Current managed execution stays one chain.

**Remaining uncertainty:** Which complete direct, mediated or hybrid mechanism preserves all guest events, native object lifetime and all-alias participation at acceptable cost. How to enforce private-to-shared transitions and revocation with every external participant.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Future sharing gate, not an allegation of a current single-chain race. |
| Applicable future profile | Multiple guest threads, shared mappings, retained native access and other independently active participants. |
| Architectural impact | Define the invariant and each owner while leaving general representation undecided. |
| Implementation impact | No thread enablement; a future mechanism must include direct LLVM, helpers, copies, metadata and aliases. |
| Qualification impact | If the homogeneous direct-atomic candidate is selected, its native scalar evidence is only one prerequisite; every selected mechanism needs applicable alias/copy/transition/revocation, event and storage-lifetime controls. An unused scalar candidate is not a prerequisite for full mediation. |
| Application relevance | Concurrent and retained-operation applications; single-threaded workloads can proceed. |
| Authoritative owner | MEM authority and storage; CONC discipline; CPU events; EXEC quiescence; IO/RTP participation; HOST/lender physical facts. |

**Resolution and remaining scope:** Retain restriction; compare narrowly defined candidates through the MEM amendment experiments before selecting a general mechanism.

**Dependencies:** [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D04 invariants and ownership accepted; single-chain restriction retained; general representation remains unselected and empirically unresolved.

**Decision links:** INT2-D04.

**Required follow-up:** Select any concrete shared-access mechanism and separately authorize its exact experiment/budget; retain rejection until applicable implementation and evidence exist.

**Existing contract/source scope:** [docs/guest-memory-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-memory-architecture.md), [docs/research/shared-scalar-memory/semantics.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/shared-scalar-memory/semantics.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md).

### INT-R005

**Primary execution outcome, cleanup and environment integrity.**

**Original findings:** [INT-A-F004](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f004) (Medium; High confidence), [INT-B-F018](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f018) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** EXEC, MEM, CONC, IO, RTP, HOST, CPU.

**Classification:** Missing architectural contract; Missing implementation; Qualification deficiency.
**Disposition:** Canonical correction accepted; Implementation required; Qualification required.
**Scope of disposition:** Completion and settlement ownership is accepted; current implementation behavior and compound-failure qualification remain unresolved.

**Confirmed facts:**

- Root-leave failure can replace the prior result; stream finishing failure replaces returned/exited results.
- Fault paths skip normal CRT finishing; no safe root-leave corruption producer was demonstrated.
- Existing internal seal, activation returns and ordinary retirement are distinct from future retained operation settlement.

**Remaining uncertainty:** Safe injectable owner-failure seams, diagnostic/public observation surface, and integrity scope after uncertain native release.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current diagnostic/representation limitation; no ordinary successful-path memory-safety defect demonstrated. |
| Applicable future profile | Compound cleanup failures, retained I/O and any safe reuse of affected environment/carrier. |
| Architectural impact | One terminal authority preserves trustworthy primary observation; cleanup, integrity and readmission are distinct facts. |
| Implementation impact | Future internal owned completion/diagnostic snapshot; preserve current ABI and failure projection; no automatic carrier repair. |
| Qualification impact | Successful ordinary retirement does not test success-plus-cleanup-failure or fault-plus-cleanup-failure. |
| Application relevance | Every application benefits from causal diagnostics; retained-work expansions cannot ignore the gap. |
| Authoritative owner | EXEC primary result and admission; process owner aggregates facts; MEM/IO/RTP/HOST own retirement facts. |

**Resolution and remaining scope:** Apply accepted INT2-D05: retain primary cause, report secondary failure, block unsafe/unknown reuse, preserve no guest reentry and owner-specific finishing.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** INT2-D05 accepted as design obligations; public ABI unchanged; implementation and compound-failure qualification remain open.

**Decision links:** INT2-D05.

**Required follow-up:** Identify a safe failure seam; choose an additive/versioned diagnostic API only for a real consumer; qualify both compound outcomes under accepted D05.

**Existing contract/source scope:** [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md), [docs/guest-io-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-io-architecture.md), [docs/research/managed-fault-retirement-qualification.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/managed-fault-retirement-qualification.md).

### INT-R006

**Selected function, raw entry and process termination.**

**Original findings:** [INT-B-F014](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f014) (Medium; Medium confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** EXEC, RTP, HOST, CI, CONC.

**Classification:** Missing architectural contract; Unresolved empirical question; Documentation inconsistency.
**Disposition:** Canonical correction accepted; Targeted research required.
**Scope of disposition:** Profile boundaries and full-width selected-function preservation are accepted; CI.4c C02–C04 remain empirically unresolved and original Medium confidence is retained.

**Confirmed facts:**

- Selected-function RETURNED values are full-width; explicit ExitProcess and host exit-status mapping have distinct meanings.
- CI.4c is merged, with observer/manifests/archive tooling and successful ordinary CI; retained research runs and interpretations remain empty.
- CI.4c labels C02–C04 provisional; ordinary input production is not a process-lifecycle experiment.

**Remaining uncertainty:** Native Windows raw-entry/thread/loader/CRT outcomes, Wine comparison and loader-worker participation policy. B014 confidence remains Medium.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current selected-root ABI preserved; no universal Windows process-status mismatch inferred from full RAX. |
| Applicable future profile | CRT-dependent command-line and future multi-thread/loader process lifecycle profiles. |
| Architectural impact | Separate entry mode, guest process/thread termination and HOST presentation; no global narrowing. |
| Implementation impact | No production termination change until its profile and evidence justify it. |
| Qualification impact | Run existing CI.4c exact manifest under authorized Windows/Wine budget; retain actual UCRT arm, all failures and producer identities. |
| Application relevance | Necessary profile clarification for A2; A1 can use a clearly specified selected-function boundary. |
| Authoritative owner | EXEC/Win32 lifecycle; RTP CRT semantics; HOST host exit mapping; CI observer. |

**Resolution and remaining scope:** Treat documented Windows hypotheses as provisional empirical inputs. Reject applying raw-entry width-defect prose to arbitrary selected functions; correct canonical wording.

**Dependencies:** [INT-R005](#int-r005) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D06 profile boundaries accepted; empirical CI.4c C02–C04 interpretations remain provisional and unresolved.

**Decision links:** INT2-D06.

**Required follow-up:** Authorize and execute the existing bounded experiment separately; review profile-specific conclusions before implementation.

**Existing contract/source scope:** [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md), [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md), [docs/lifting.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/lifting.md), [docs/research/entry-lifecycle-semantics.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/entry-lifecycle-semantics.md).

### INT-R007

**Provider cardinality and frozen two-image composition.**

**Original findings:** [INT-A-F005](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f005) (Medium; High confidence), [INT-B-F007](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f007) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** RTP, ARCH, BUILD, HOST, EXEC, MEM, IO, REC.

**Classification:** Architectural contradiction; Missing implementation; Qualification deficiency.
**Disposition:** Canonical correction accepted; Implementation required; Qualification required.
**Scope of disposition:** The domain-cardinality contradiction has an accepted canonical replacement; production multi-image support and native qualification remain open.

**Confirmed facts:**

- Occurrence-wide one-provider prose conflicts with the same document's coherent-domain selection rule.
- Current fixed native catalogue does not expose this selection conflict.
- provider-pair has retained independent reference observations, while production cross-image binding and DLL execution remain unsupported.

**Remaining uncertainty:** Exact future artifact representation/version and consumer-qualified ownership/ABI for the pair; no general loader policy selected.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current single-image/native catalogue behavior unchanged. |
| Applicable future profile | Frozen application plus one entry-free/import-free/TLS-free provider; later stateful compositions independently gated. |
| Architectural impact | One provider per coherent state/effect closure; runtime occurrence, implementation and provider instance remain distinct. |
| Implementation impact | Small static two-image composition values, callable/data bindings and one process owner; no package/Blueprint/registry prerequisite. |
| Qualification impact | Translate and compare the pair on macOS ARM64 baseline/O2, preserve reference identities, rebasing/data/address controls, rollback and retirement. |
| Application relevance | A bounded A4 branch and future CRT reuse; not required for first single-image A1. |
| Authoritative owner | RTP selection/domain contract; compiler closure/binding; managed composition; MEM/EXEC core authorities. |

**Resolution and remaining scope:** Apply accepted domain-level cardinality and the frozen pair; its prerequisites are the actual access/sealing/lifetime guarantees it must demonstrate, replacing the blanket MEM.4 wait only in that scope.

**Dependencies:** [INT-R001](#int-r001) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R005](#int-r005) — Architectural decision dependency: Preserve applicable seal, settlement and integrity invariants; do not require a general completion-envelope implementation before a bounded consumer using existing safe lifetimes. [INT-R021](#int-r021) — Hard correctness dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D07 domain/frozen-pair scope accepted; general loader/provider framework excluded; implementation and qualification remain open.

**Decision links:** INT2-D07.

**Required follow-up:** Implement only the accepted bounded image-qualified binding/ownership; retain all unsupported lifecycle and dynamic-loading gates.

**Existing contract/source scope:** [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md), [docs/program-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/program-architecture.md).

### INT-R008

**Bounded synchronous file readiness and separate networking.**

**Original findings:** [INT-B-F008](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f008) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** IO, FS, NET, MEM, EXEC, RTP, HOST, CPU.

**Classification:** Missing implementation; Qualification deficiency; Missing architectural contract.
**Disposition:** Canonical correction accepted; Implementation required; Qualification required.
**Scope of disposition:** The bounded first-file architecture is accepted; implementation and target qualification remain required, and historical model validation is not file support.

**Confirmed facts:**

- IO.2a MD01–MD13 remain pending; existing architecture specifies a scoped first file profile and memory stability A/B distinction.
- Resource/IO historical inventories validate after exact producer restoration, including failed observations.
- Current runtime has standard streams, not general file open/read/seek or Winsock services.

**Remaining uncertainty:** Consumer-specific proof of A across host/lender aliases and output accesses; precise translated API outcomes and applicable IO gates.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Existing streams preserved; new file/socket behavior not enabled. |
| Applicable future profile | First read-only OPEN_EXISTING/ReadFile/CloseHandle on explicit local roots; networking remains a separate conditional consumer. |
| Architectural impact | Scope maintainer acceptance to required MD choices; do not make asynchronous architecture an artificial file dependency. |
| Implementation impact | Concrete typed resources, native acquisition, FS object/share/cursor/domain state and narrow service adapters. |
| Qualification impact | Independent Windows and translated native success/EOF/error/partial-effect/alias/late-publication/cleanup evidence. |
| Application relevance | A3 filesystem utility; A1/A2 need not wait for it. |
| Authoritative owner | IO/FS semantics; MEM authority; HOST native owners; EXEC invocation; RTP finish dependencies. |

**Resolution and remaining scope:** Apply accepted FS-P1 and applicable first-file MD01–07/11–13 portions. Require full sharing/ownership and memory A, or B/reject if A cannot be proved. General concurrency/scheduler/retained async/cancellation/provider framework is not a prerequisite.

**Dependencies:** [INT-R005](#int-r005) — Architectural decision dependency: Preserve applicable seal, settlement and integrity invariants; do not require a general completion-envelope implementation before a bounded consumer using existing safe lifetimes. [INT-R021](#int-r021) — Hard correctness dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D08 first-file portions of MD01–07/11–13 accepted; MD08–10 and unrelated broader IO decisions remain pending.

**Decision links:** INT2-D08.

**Required follow-up:** Implement accepted first-file IO.2a portions with the consumer and qualify IO-G02–G10 plus applicable integration gates; keep networking and broader choices pending.

**Existing contract/source scope:** [docs/guest-io-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-io-architecture.md), [docs/research/guest-io-reconciliation/readiness-and-handoffs.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/guest-io-reconciliation/readiness-and-handoffs.md).

### INT-R009

**Bounded current qualification and integrated retirement.**

**Original findings:** [INT-B-F001](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f001) (High; High confidence), [INT-B-F017](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f017) (High; High confidence), [INT-A-F004](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f004) (Medium; High confidence), [INT-B-F005](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f005) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** CPU, MEM, EXEC, CI, CONC.

**Classification:** Qualification deficiency; Evidence applicability issue.
**Disposition:** Resolved by existing applicable evidence; Qualification required.
**Scope of disposition:** Resolved only for exact named bounded observations and successful-path comparison. Broad ISA/campaign/shared-access/compound-failure obligations remain independent requirements and are not discharged by these runs.

**Confirmed facts:**

- Baseline run 48412475259 passed the thirteen named ordinary and five named managed selections and ordinary retirement stages at its exact producer.
- CI.4c run 48413697546 passed separately at synthetic merge 39dd33d1e32ea6fbf4d25c3a33ba5f219325f858; its full tree equals current main.
- Existing EXEC comparator replays of retained Dev/Sanitize observations against Windows/Wine pass within their ordinary-success scope.
- Broader instruction-form obligations, CPU.3f randomized campaigns, specialized CONC, cleanup failures and missing environment/hosted-context gates remain separate.

**Remaining uncertainty:** Current-main hosted result is captured separately in qualification-reconciliation.md; source-tree equality is not permission to rebind run IDs or hosted acceptance context.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Discharges the earlier absence of named ordinary/managed CI evidence at the actual observed revisions, subject to each owner's source/environment rules. |
| Applicable future profile | No blanket CPU/EXEC/MEM/CONC or application qualification inferred. |
| Architectural impact | Use exact dimensions and existing owners; separate historical finding status from current-source and hosted qualification. |
| Implementation impact | No production change; no claimed form expansion from observation counts. |
| Qualification impact | Retain failed/refused historical applicability and hosted replay outcomes. Required native/reference inventory and every gate selection remain exact. |
| Application relevance | Establishes honest A0 planning input and leaves demanded missing obligations visible for A1 onward. |
| Authoritative owner | Existing CPU/MEM/EXEC validators and CI receipts; CONC retains specialized obligations. |

**Resolution and remaining scope:** Record claim-level results, producer/artifact identities, six applicability dimensions and limits in qualification-reconciliation.md; do not close whole B001/B005/A004 from bounded success.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Factual evidence reconciliation; broader gates remain open and material policy unchanged.

**Decision links:** INT2-D09.

**Required follow-up:** Use current-main exact hosted result when available; refresh only actual changed/absent requirements; do not launch campaigns in INT.2.

**Existing contract/source scope:** [docs/instruction-qualification.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/instruction-qualification.md), [docs/research/managed-fault-retirement-qualification.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/managed-fault-retirement-qualification.md), [docs/research/mem-g10-executable-coherence.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/mem-g10-executable-coherence.md).

### INT-R010

**Historical integrity, restoration and cross-owner result vocabulary.**

**Original findings:** [INT-A-F007](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f007) (Medium; High confidence), [INT-B-F016](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f016) (Low; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** CI, IO, FS, NET, BUILD, HOST, PATCH, CPU, MEM, EXEC, RTP.

**Classification:** Operational or maintenance concern; Documentation inconsistency; Evidence applicability issue.
**Disposition:** Resolved by existing applicable evidence; Canonical correction accepted.
**Scope of disposition:** A's incomplete local history is explained and replayed; original failures and current unqualification are not erased.

**Confirmed facts:**

- A resource/IO replay was incomplete because exact producer objects were absent; B restored them and validated complete registered inventories.
- INT.2 replay preserves historically failed captures; missing history was not invalid evidence or a failed guest semantic result.
- IO/FS expose missing-history/applicability distinctions; NET's generic exit and absent target-applicability operation cannot be interpreted identically.

**Remaining uncertainty:** Whether any real aggregate consumer needs a small adapter; a fresh-clone restoration convenience manifest is optional, not implemented here.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current evidence reporting/portability issue; no demonstrated false native pass. |
| Applicable future profile | Cross-track reports and reproducible fresh-clone historical validation. |
| Architectural impact | Shared vocabulary is sufficient; semantic validation remains with each owner and existing History mechanism. |
| Implementation impact | Prefer documentation and a derived restoration inventory if needed; no second store/framework. |
| Qualification impact | Distinguish historical validity, original pass/fail, missing producer, changed source/environment applicability and current qualification. |
| Application relevance | Reliable planning and review without unnecessarily repeating native experiments. |
| Authoritative owner | Existing historical evidence contract with each validator's owner. |

**Resolution and remaining scope:** Document exact restoration and owner-result mapping. Represent unavailable applicability as unsupported/unknown, never implicit qualified.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Historical missing-object discrepancy reconciled factually; INT2-D09 reporting/restoration scope accepted; owner gates unchanged.

**Decision links:** INT2-D09.

**Required follow-up:** Keep exact history available; add only a minimal existing-mechanism adapter/manifest for an actual consumer.

**Existing contract/source scope:** [docs/research/evidence-revisions.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/evidence-revisions.md), [docs/research/guest-io-qualification/README.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/guest-io-qualification/README.md), [docs/research/guest-resource-qualification/README.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/guest-resource-qualification/README.md).

### INT-R011

**Observation-contract dependency precision and renewal cost.**

**Original findings:** [INT-A-F008](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f008) (Medium; High confidence), [INT-B-F011](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f011) (Medium; High confidence), [INT-B-F017](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f017) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** CPU, CI, BUILD, EXEC, MEM, HOST.

**Classification:** Scalability concern; Operational or maintenance concern; Evidence applicability issue.
**Disposition:** Targeted research required; Canonical correction accepted.
**Scope of disposition:** Metadata size is historical/current measured inventory, not a measured cost forecast or permission to shrink scopes.

**Confirmed facts:**

- Historical baseline had207 retained contracts/18 active/6685 digest entries/2493249 registry bytes.
- CI.4c retains all207 unchanged, adds13 historical branch contracts and18 successors; current238 retained/18 active/7682 entries/2802236 bytes.
- tests/CMakeLists.txt changes affect all18 active successors; shared generator changes affect five managed scopes.

**Remaining uncertainty:** Actual review time, renewal/runner cost and complete safe narrower consumer dependency boundaries.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Current conservative invalidation cost; no weakened provenance justified. |
| Applicable future profile | Larger claim/application inventories and simultaneous track changes. |
| Architectural impact | Consider owner-specific recipes, fixture dependency scopes, explicit consumer inventories and shared immutable source identity. |
| Implementation impact | No registry/validator/workflow changes; derived indexing is optional only with measured benefit. |
| Qualification impact | Relevant semantics, observer, compiler, configuration and build edits must still invalidate; historical contracts remain immutable. |
| Application relevance | Improves sustainability without using runner limits to weaken requirements. |
| Authoritative owner | Observation owners and CI; BUILD recipe identity. |

**Resolution and remaining scope:** Measure fan-out/bytes/time/RSS/review/native minutes and adversarial dependency controls before choosing an extraction or normalization.

**Dependencies:** [INT-R010](#int-r010) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D10 investigation boundary accepted; no dependency narrowing or qualification mechanism change authorized.

**Decision links:** INT2-D10.

**Required follow-up:** Collect bounded cost/dependency measurements; review candidate scope with relevant/unrelated edits; retain conservative scopes meanwhile.

**Existing contract/source scope:** [docs/instruction-qualification.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/instruction-qualification.md), [docs/research/evidence-revisions.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/evidence-revisions.md).

### INT-R012

**Recovery completeness and indirect control transfer.**

**Original findings:** [INT-B-F002](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f002) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** REC, CPU, EXEC, RTP, BUILD.

**Classification:** Missing implementation; Deliberate compatibility limitation.
**Disposition:** Implementation required; Qualification required; Targeted research required.
**Scope of disposition:** Known limitation remains, with no artificial requirement to solve all recovery before bounded delivery.

**Confirmed facts:**

- Current selected roots, inferred leaves and finite indirect proofs have bounded admission; arbitrary targets and production shared-tail ownership reject.
- REC graph/model results neither emit LLVM nor prove all targets; DLL composition remains separate.

**Remaining uncertainty:** Exact reachable control shapes of the first selected application; policy for any demanded indirect transfer outside current finite proofs.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Explicit closed-world rejection retained. |
| Applicable future profile | Concrete compiler-emitted shared tails, new roots and admitted finite indirect dispatch. |
| Architectural impact | Existing recovery direction is adequate for some bounded slices; general completeness is not established. |
| Implementation impact | Implement only demanded shared/context or finite-target extension with owning proofs. |
| Qualification impact | Real compiler specimen, both discovery orders, unknown/out-of-set targets, optimized native and independent reference observations. |
| Application relevance | A1 may expose the first useful recovery gap; does not require general arbitrary-binary recovery upfront. |
| Authoritative owner | REC with CPU/EXEC and RTP for cross-image closure. |

**Resolution and remaining scope:** Use exact application root/import inventory and D01 mapping; retain unresolved remainder, never derive completeness from traces.

**Dependencies:** [INT-R001](#int-r001) — Conditional dependency: Only a shared-source or new realization consumer; existing exclusive recovery remains usable. [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** Existing admission retained; consumer-specific expansion proposed and unimplemented.

**Decision links:** INT2-D01, INT2-D11.

**Required follow-up:** Select demanded recovery slice after candidate inventory; separate implementation from unresolved general-dispatch research.

**Existing contract/source scope:** [docs/program-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/program-architecture.md), [docs/research/block-oriented-code-recovery.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/block-oriented-code-recovery.md).

### INT-R013

**FP/vector architectural state and feature effects.**

**Original findings:** [INT-B-F003](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f003) (High; High confidence), [INT-B-F013](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f013) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** CPU, EXEC, RTP, MEM, ARCH.

**Classification:** Missing architectural contract; Missing implementation; Qualification deficiency.
**Disposition:** Targeted research required; Implementation required; Qualification required; Deferred with justification.
**Scope of disposition:** No complete FP/vector design or qualification is claimed.

**Confirmed facts:**

- Current execution state/lowering is bounded integer/scalar, without complete x87/XMM/YMM/FP control and exception state.
- Retained musl fmax evidence shows equal result bits can coexist with different FP exception effects.

**Remaining uncertainty:** The smallest state/ABI/rounding/flag/lane/memory-fault profile needed by a chosen application/provider.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Unsupported forms and feature queries remain rejected. |
| Applicable future profile | A selected scalar FP or vector consumer within Windows x64. |
| Architectural impact | CPU state/effects, provider ABI and feature advertisement must agree; exceptions/continuation remain distinct. |
| Implementation impact | No isolated opcode extension that silently assumes absent control state. |
| Qualification impact | Independent rounding/status/NaN/signed-zero/lane/preservation/fault observations at baseline/O2; per-form CPU-D9. |
| Application relevance | Conditional for numerical, media, runtime or graphical applications; fixed integer A1 can avoid it honestly. |
| Authoritative owner | CPU semantics/state; ARCH selection; EXEC faults; RTP adapter effects. |

**Resolution and remaining scope:** Select consumer before designing all state; defer unused x87/wider vectors while preserving explicit exclusions.

**Dependencies:** [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R015](#int-r015) — Conditional dependency: Only when the selected FP/vector profile needs exceptions, unwind or continuation; terminal-only FP does not wait for general SEH.

**Acceptance:** Consumer-specific decision/research pending; unused profiles deliberately deferred.

**Decision links:** INT2-D03, INT2-D06, INT2-D11.

**Required follow-up:** Inventory actual reachable forms and required effects; research and qualify only that coherent slice.

**Existing contract/source scope:** [docs/research/guest-cpu-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/guest-cpu-architecture.md), [docs/guest-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-architecture.md), [docs/instruction-qualification.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/instruction-qualification.md).

### INT-R014

**Commitment, stack growth, scalar crossing and native exhaustion.**

**Original findings:** [INT-B-F004](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f004) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** MEM, EXEC, CPU, BUILD.

**Classification:** Missing implementation; Missing architectural contract; Qualification deficiency; Documentation inconsistency.
**Disposition:** Implementation required; Targeted research required; Qualification required.
**Scope of disposition:** No ordinary production fault demonstrated; capability-row contradiction corrected by current source, not rewritten in the original audit.

**Confirmed facts:**

- Current guest stack is fixed4KiB; guest-visible reserve/commit/decommit and VirtualAlloc/VirtualFree are absent; CRT heap has explicit bounds.
- Native sparse reservation does not itself provide accessible guest memory, growth or probing.
- CPU-19's crossing-load implementation wording conflicts with MEM-08 and actual scalar resolver: an accessible cross-row scalar rejects unsupported. The selected claim qualifies that rejection.

**Remaining uncertainty:** Selected stack probe/guard retry/commit effect policy and exact workload demand; native stack-exhaustion policy is separately unresolved.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Existing bounded memory profile remains valid within its limits. |
| Applicable future profile | Ordinary C needing larger/probed stack or dynamic commitment; positive crossing loads if demanded. |
| Architectural impact | Use MEM existing allocation/backing/page-state ownership; consumer-specific retry/effect and native-stack boundaries still require decisions. |
| Implementation impact | Bounded commitment/stack implementation can proceed after applicable owner decisions; no new memory core or full VM redesign implied. |
| Qualification impact | Guest reference probes, target baseline/O2/sanitizer, failure/partial-effect/revocation and stack-exhaustion negatives; rejection evidence is not positive crossing support. |
| Application relevance | First workload may fit current buffers/stack, or reveal a precise prerequisite; no universal A1 blocker asserted. |
| Authoritative owner | MEM backing/commitment; EXEC activation/native recursion policy; CPU access/probe effects. |

**Resolution and remaining scope:** Map to existing MEM obligations, preserve checked failure, explicitly distinguish guest stack from native stack. Correct CPU-19 in reconciliation only, retaining audit snapshot.

**Dependencies:** [INT-R005](#int-r005) — Conditional dependency: Only when the chosen memory/stack consumer introduces new retirement or continuation semantics.

**Acceptance:** Existing bounded admission retained; selected expansion decisions/implementation/evidence pending.

**Decision links:** INT2-D06, INT2-D11.

**Required follow-up:** Choose real stack/commit consumer; determine safe guard retry and native exhaustion policy; qualify positive crossing only if implemented.

**Existing contract/source scope:** [docs/guest-memory-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-memory-architecture.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md).

### INT-R015

**Exceptions, unwinding and concrete continuation consumers.**

**Original findings:** [INT-B-F006](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f006) (High; High confidence), [INT-B-F003](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f003) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** EXEC, CPU, REC, RTP, MEM.

**Classification:** Missing architectural contract; Missing implementation; Deliberate compatibility limitation.
**Disposition:** Targeted research required; Implementation required; Qualification required; Deferred with justification.
**Scope of disposition:** The profile-specific continuation boundary is accepted; no full continuation mechanism, implementation or target qualification is supplied.

**Confirmed facts:**

- Parsed exception metadata and stored filter VA do not implement dispatch/unwind; reachable unsupported handlers reject publication.
- Current terminal propagation and bounded synchronous callbacks do not require a universal resumable context.

**Remaining uncertainty:** Concrete guest/native state reconstruction, abandoned-borrow cleanup and continuation admission for a selected SEH/callback consumer.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Terminal managed execution remains current; new continuation paths excluded. |
| Applicable future profile | SEH/unwind, guard retry, retained/foreign-thread callback and pause/resume profiles. |
| Architectural impact | Each consumer must specify state, frame mapping, effects, cleanup and admission; one terminal authority cannot be reopened. |
| Implementation impact | No universal continuation framework before a consumer. |
| Qualification impact | Independent handler/order/state/effect observations and native optimized execution; invalid target, stale state and cleanup controls. |
| Application relevance | C++/GUI/runtime consumers may require it; console integer workloads need not wait. |
| Authoritative owner | EXEC transitions/cleanup; CPU guest state; REC handler/target evidence; RTP callback policy. |

**Resolution and remaining scope:** Preserve ordinary native calls; defer each broader mechanism until its consumer-specific contract and references exist.

**Dependencies:** [INT-R005](#int-r005) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R003](#int-r003) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D06 boundary and D12 deferral direction accepted; consumer-specific continuation decisions and evidence remain required.

**Decision links:** INT2-D06, INT2-D12.

**Required follow-up:** Choose minimum concrete continuation consumer and reference observation; retain terminal/no-reentry restrictions.

**Existing contract/source scope:** [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md), [docs/research/guest-execution-state-research.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/guest-execution-state-research.md).

### INT-R016

**Serial units and whole-pipeline compilation scalability.**

**Original findings:** [INT-B-F010](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f010) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** BUILD, REC, CPU, HOST.

**Classification:** Missing implementation; Scalability concern; Unresolved empirical question.
**Disposition:** Implementation required; Qualification required; Targeted research required.
**Scope of disposition:** Serial units can precede shared-block recovery; large-application feasibility remains unestablished.

**Confirmed facts:**

- Compilation remains one LLVM module; detached backend ownership is implemented but no partition planner/cache/scheduler.
- Historical synthetic limits and BUILD native compilation results do not establish ordinary-application execution or commercial-scale capacity.

**Remaining uncertainty:** Attribution of actual candidate input/recovery/analysis/summaries/support/backend/link costs and useful unit size.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Monolithic production path retained. |
| Applicable future profile | Bounded serial complete-body compilation units within current exclusive admission. |
| Architectural impact | Owned coherent summaries and one invocation/support ABI before partition; semantic SCCs need not share LLVM storage. |
| Implementation impact | Use smallest one-/two-unit boundary; defer parallel scheduling, ThinLTO and persistent cache until measured bottleneck. |
| Qualification impact | Native equivalence including calls/tails/alias/faults, owner destruction and invalid snapshots; compilation-only cells stay separate from executed cells. |
| Application relevance | Useful when selected workload costs justify it; not necessary before a small A1 run. |
| Authoritative owner | BUILD compilation and HOST publication; REC/CPU semantic producers. |

**Resolution and remaining scope:** Apply accepted D01 mapping and only the bounded BUILD recommendations needed by a selected consumer; measure global costs, not just module RSS.

**Dependencies:** [INT-R001](#int-r001) — Architectural decision dependency: Accept the source/proof/native ownership mapping for the exclusive-body subset and coherent summaries; shared-block production recovery is not required for serial units.

**Acceptance:** INT2-D01 identity mapping and D11/D12 delivery boundaries accepted; actual unit consumer design, implementation and qualification remain open.

**Decision links:** INT2-D01, INT2-D12.

**Required follow-up:** Measure selected workload; implement serial units only if warranted; keep exact snapshot and current admission.

**Existing contract/source scope:** [docs/research/compilation-unit-contracts.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/compilation-unit-contracts.md), [docs/research/compilation-unit-decisions.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/compilation-unit-decisions.md), [docs/program-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/program-architecture.md).

### INT-R017

**Window, event, graphics and audio consumer boundary.**

**Original findings:** [INT-B-F009](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f009) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** RTP, EXEC, HOST, IO.

**Classification:** Missing architectural contract; Missing implementation.
**Disposition:** Targeted research required; Deferred with justification.
**Scope of disposition:** No requirement to complete a general graphics layer before a bounded pilot; necessary event/ownership guarantees remain.

**Confirmed facts:**

- No production window/input/event/graphics/audio system exists; CRT synchronous callbacks do not establish foreign-thread/event delivery.

**Remaining uncertainty:** Selected API/provider, guest callback/thread policy, resource lifetime, native deployment and exact render/audio observations.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Console/controlled profile unaffected; graphical applications unsupported. |
| Applicable future profile | One selected A5 graphical pilot before any general compatibility layer. |
| Architectural impact | Define concrete event/provider and shutdown boundary; graphics translation alone cannot supply application lifecycle. |
| Implementation impact | Narrow adapter only after consumer choice; no broad graphics abstraction now. |
| Qualification impact | Deterministic event traces, render/readback or audio observations, callback/reentry negatives and teardown. |
| Application relevance | A5/A6 conditional path; avoid scheduling general graphics before a runnable consumer. |
| Authoritative owner | RTP application/provider integration; EXEC callbacks; HOST event facilities; IO resources. |

**Resolution and remaining scope:** Assign application-facing integration responsibility to RTP with EXEC/HOST/IO co-owners; choose a small observable consumer in INT.3 or later.

**Dependencies:** [INT-R015](#int-r015) — Conditional dependency: Only required new callback/foreign-thread/continuation behavior of the chosen graphical pilot.

**Acceptance:** Deferred pending actual application and consumer-specific decisions.

**Decision links:** INT2-D11, INT2-D12.

**Required follow-up:** Specify selected graphical API/workload/provider and smallest event bridge; qualify concrete behavior before broadening.

**Existing contract/source scope:** [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md), [docs/host-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/host-architecture.md).

### INT-R018

**Resource exhaustion and long-duration correctness.**

**Original findings:** [INT-B-F012](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f012) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** MEM, EXEC, BUILD, IO, HOST.

**Classification:** Scalability concern; Qualification deficiency; Unresolved empirical question.
**Disposition:** Qualification required; Targeted research required.
**Scope of disposition:** Unmeasured long-run risk remains; no forecast from synthetic or component-only evidence.

**Confirmed facts:**

- Explicit stack/heap/metadata bounds exist; one-shot fixtures and commit/extent counters do not establish host RSS or long-run stability.
- No selected long-duration application observation supports late-execution correctness.

**Remaining uncertainty:** Real host RSS/fragmentation/resource counts, cleanup-to-baseline, repeated/late failures and resource budgets for a chosen workload.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Existing bounded rejection retained. |
| Applicable future profile | Repeated application runs, resource exhaustion, deterministic checkpoints and save/resume where supported. |
| Architectural impact | Reuse existing owner diagnostics/counters; avoid a generic walkthrough framework before a consumer. |
| Implementation impact | Add only consumer-demanded instrumentation with independent observation identity and bounded cost. |
| Qualification impact | Reference checkpoints/side effects, controlled exhaustion, repeated cleanup and late failure detection; no success inferred from startup. |
| Application relevance | A1 begins finite repeat/resource accounting; richer A6/A7 obligations grow with runnable consumers. |
| Authoritative owner | Application qualification with MEM/EXEC/BUILD/IO owners. |

**Resolution and remaining scope:** Require exact input/scenario identities and observe correctness with resources over time; keep unknown future cost explicit.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Application evidence principles authorized; concrete measurement/implementation not performed.

**Decision links:** INT2-D11, INT2-D12.

**Required follow-up:** Set candidate-specific time/RSS/resource/late-state bounds in INT.3; no general game automation now.

**Existing contract/source scope:** [docs/testing.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/testing.md), [docs/guest-memory-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-memory-architecture.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md).

### INT-R019

**Optional precompilation transformations.**

**Original findings:** [INT-B-F015](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f015) (Medium; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** PATCH, REC, MEM, BUILD.

**Classification:** Missing implementation; Qualification deficiency; Deliberate compatibility limitation.
**Disposition:** Canonical correction accepted; Deferred with justification.
**Scope of disposition:** The bounded identity/provenance/invalidation/deferral scope is accepted; a model or G10 pass is not production transformation support.

**Confirmed facts:**

- PATCH.1/1a are proposed contracts and retained models, without production PATCH.2 or native transformed-equivalence pipeline.
- The older writable-callee status is historical; current G10 enforcement is not undone by that table.

**Remaining uncertainty:** Actual transformation consumer and independently intended/preserved effects.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | No production transformation support; unmodified application admission unaffected. |
| Applicable future profile | One explicit static data/whole-instruction edit before compilation. |
| Architectural impact | Keep original/derived/plan provenance and normal admission; no general framework or mutation waiver. |
| Implementation impact | Implement only on concrete demand; separate owned derived-input path retains original publication protection. |
| Qualification impact | Independent original/modified observations, unaffected effects, stale plan/input and failed publication controls. |
| Application relevance | Optional compatibility path, not required for first real workload. |
| Authoritative owner | PATCH with PE input, REC, BUILD and MEM owner gates. |

**Resolution and remaining scope:** Apply the accepted narrow identity/provenance amendment; defer production implementation and broad substitution/instrumentation until justified.

**Dependencies:** [INT-R001](#int-r001) — Architectural decision dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation. [INT-R002](#int-r002) — Conditional dependency: Only transformed support/startup products that consume a semantic executable name. [INT-R021](#int-r021) — Hard correctness dependency: Acceptance and preservation of the referenced applicable owner contract; not completion of the entire track or all its implementation.

**Acceptance:** INT2-D01/D02/D12 bounded PATCH identity/provenance/deferral scope accepted; remaining PATCH choices pending and implementation deferred.

**Decision links:** INT2-D01, INT2-D12.

**Required follow-up:** Choose a concrete static transformation consumer before implementation; obtain any additional consumer-specific acceptance and actual target evidence.

**Existing contract/source scope:** [docs/binary-transformation.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/binary-transformation.md), [docs/research/compilation-unit-contracts.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/compilation-unit-contracts.md).

### INT-R020

**Runtime closure, startup, TLS and demanded OS services.**

**Original findings:** [INT-B-F019](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f019) (Medium; High confidence), [INT-B-F007](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f007) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** RTP, IO, HOST, EXEC, MEM, CPU.

**Classification:** Missing implementation; Missing architectural contract; Deliberate compatibility limitation.
**Disposition:** Implementation required; Targeted research required; Deferred with justification.
**Scope of disposition:** Missing runtime families do not automatically demand new architecture or an immediately scheduled task.

**Confirmed facts:**

- Current native service catalogue and primary-thread dynamic TLS are bounded; general stdin/Unicode environment/clocks/timers/randomness/registry/COM/thread creation and static loader TLS remain absent or uninvestigated.
- A matching provider export name does not establish state, ABI, lifecycle or complete dependency closure.

**Remaining uncertainty:** Actual imports plus reachable embedded runtime/startup/termination/TLS requirements of the chosen binary.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Existing native CRT and dynamic TLS scopes preserved. |
| Applicable future profile | A2 CRT CLI; later static TLS, multi-image startup and service families selected by workload. |
| Architectural impact | Keep dynamic slot/payload ownership separate from static image TLS/loader callbacks; core guest-thread identity remains authoritative. |
| Implementation impact | Use existing catalogue and specific native/translated provider owners; no complete CRT or general provider framework upfront. |
| Qualification impact | Independent exact API outputs/state/errors/effects, all required startup/termination roots and negative unsupported neighbors. |
| Application relevance | Application inventory drives first needed family; avoid assuming every command-line workload needs the same runtime. |
| Authoritative owner | RTP runtime closure and provider state; Win32 platform; EXEC lifecycle; MEM storage; HOST mechanisms. |

**Resolution and remaining scope:** Freeze candidate binary/build/dependencies and classify each required closure element as implemented, implementable, research or excluded.

**Dependencies:** [INT-R003](#int-r003) — Conditional dependency: Only provider feature/guest-profile consumers beyond existing fixed agreement. [INT-R006](#int-r006) — Conditional dependency: Only startup/termination profiles beyond the preserved selected-function result. [INT-R007](#int-r007) — Conditional dependency: Only multi-image or selected provider composition; a new catalogue service need not wait.

**Acceptance:** Consumer-driven recommendation; individual missing service decisions remain pending.

**Decision links:** INT2-D07, INT2-D11.

**Required follow-up:** Inventory exact application closure; implement qualified bounded families and explicit rejection for excluded features.

**Existing contract/source scope:** [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md), [docs/guest-io-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-io-architecture.md).

### INT-R021

**Executable immutability as explicit compatibility boundary.**

**Original findings:** [INT-B-F020](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/findings.md#int-b-f020) (High; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** MEM, REC, EXEC, CPU, RTP, PATCH.

**Classification:** Deliberate compatibility limitation; Qualification deficiency.
**Disposition:** Resolved by architectural clarification; Qualification required; Deferred with justification.
**Scope of disposition:** Compatibility limit is clarified and the inspected G10 integrated baseline wait is discharged; future/application-specific qualification and unknown mutation-dependent feasibility remain independent.

**Confirmed facts:**

- MEM.G10 enforces immutable admitted executable backing within its current ownership/trusted-host scope.
- No runtime executable mutation/recompilation exists; arbitrary external physical aliases remain a trusted-host obligation.
- No selected real application has been inspected to establish whether mutation is actually required.
- Run 48412475259 discharges the corrected bounded G10 integrated baseline workflow wait; CI.4c supplies independently produced observations at its source-current tree, with hosted-context boundaries retained.

**Remaining uncertainty:** Application-specific JIT/unpacking/self-modification requirement and any future strategic alternative, if a priority consumer cannot satisfy immutability.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Authoritative immutable executable-content admission preserved across every enabled path. |
| Applicable future profile | Static immutable AOT only; mutation-dependent applications rejected unless separately authorized architecture exists. |
| Architectural impact | Explicit refusal is a deliberate limit; no permissive loader/PATCH exception. |
| Implementation impact | No alternative execution mode or dynamic recompilation in this task. |
| Qualification impact | The integrated baseline wait for the inspected immutable-executable G10 controls is discharged. Future consumers need their own applicable source/environment/path evidence; excluded mutation gains no support. |
| Application relevance | Candidate selection must inventory code mutation; a static build variant may be viable without promising the original application. |
| Authoritative owner | MEM/REC executable admission; EXEC lifetime; maintainer strategic profile. |

**Resolution and remaining scope:** Preserve requirement as explicitly authorized; record incompatibility and strategic decision boundary rather than silently weaken admission.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Restriction explicitly authorized by assignment; wider modes deferred and unaccepted.

**Decision links:** INT2-D11, INT2-D12.

**Required follow-up:** Assess actual candidate executable behavior; keep unsupported applications rejected; record scoped G10 evidence per owner.

**Existing contract/source scope:** [docs/guest-memory-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/guest-memory-architecture.md), [docs/research/mem-g10-executable-coherence.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/research/mem-g10-executable-coherence.md), [docs/binary-transformation.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/binary-transformation.md).

### INT-R022

**Snapshot digest representation status.**

**Original findings:** [INT-A-F010](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f010) (Low; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** RTP, BUILD, PATCH, ARCH.

**Classification:** Documentation inconsistency.
**Disposition:** Resolved by architectural clarification.
**Scope of disposition:** Entire A010 documentation issue corrected; future digest capability is not implemented.

**Confirmed facts:**

- PE input owns immutable bytes and physical file identity; no stored content-digest identity exists despite RTP's old Current label.

**Remaining uncertainty:** Future concrete digest consumer and encoding are intentionally not selected.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Factual documentation correction only. |
| Applicable future profile | Future plan/artifact identity may require a digest. |
| Architectural impact | Distinguish owned bytes, content digest, physical identity, semantic naming and live occurrence. |
| Implementation impact | No digest implementation or registry added. |
| Qualification impact | Source inspection establishes representation status; no native experiment required. |
| Application relevance | Avoids false readiness assumptions for provider/reuse work. |
| Authoritative owner | PE input source truth; RTP documentation; BUILD future artifact consumer. |

**Resolution and remaining scope:** Correct RTP Current representation and retain digest as proposed when needed.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Factual correction completed; no new material architectural acceptance.

**Decision links:** No new material decision; factual correction..

**Required follow-up:** None for the correction itself.

**Existing contract/source scope:** [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md).

### INT-R023

**Provider dispatch stops on terminal, not pending result.**

**Original findings:** [INT-A-F009](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/findings.md#int-a-f009) (Low; High confidence).

**Revisions:** common baseline [9f292d082051](https://github.com/RecastIR/forge/commit/9f292d082051d93e8e5ef4d34335fce8ecc363fc); current reconciliation input [cc591629aa86](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).
**Tracks:** RTP, EXEC.

**Classification:** Documentation inconsistency.
**Disposition:** Resolved by architectural clarification.
**Scope of disposition:** Entire A009 wording issue corrected, without changing entry/process semantics.

**Confirmed facts:**

- Existing initializer/termination loops test nonzero result.kind and stop; RTP prose had reversed the meaning of the zero pending state.

**Remaining uncertainty:** None for this factual correction; broader implementation remains outside its scope.

| Dimension | Reconciled assessment |
| --- | --- |
| Current production applicability | Source-consistent wording correction; production behavior already follows terminal propagation. |
| Applicable future profile | Any provider callback loop must follow existing pending/admitted dispatch and seal authority. |
| Architectural impact | Preserve one result authority and no guest reentry after terminal seal. |
| Implementation impact | No loop code changed. |
| Qualification impact | Source review of both current loops; existing bounded CI evidence does not need another native run for wording. |
| Application relevance | Prevents an incorrect future provider adaptation. |
| Authoritative owner | EXEC terminal predicate; RTP provider contract. |

**Resolution and remaining scope:** State directly: stop on nonzero terminal kind; continue only while pending and next dispatch is admitted.

**Dependencies:** No separate reconciliation decision prerequisite; existing owner invariants still apply.

**Acceptance:** Factual correction completed; existing execution contract unchanged.

**Decision links:** No new material decision; factual correction..

**Required follow-up:** None for the correction itself.

**Existing contract/source scope:** [docs/runtime-provider-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-provider-architecture.md), [docs/runtime-architecture.md](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/docs/runtime-architecture.md).

## Differences retained rather than erased

INT-A-F004 describes a diagnostic/lifecycle contract gap; INT-B-F017
describes missing applicable integrated evidence. Successful bounded
retirement observations address only the latter evidence scope. Neither
establishes compound cleanup-failure semantics. INT-B-F001 is a warning
about claim scope and applicability, not a claim that the selected hosted
observations failed. INT-A-F003 and INT-B-F005 overlap but retain the
difference between a missing complete mechanism and an unqualified narrow
candidate. Both restrictions survive ordinary CI success.

INT-A-F007 recorded incomplete local resource/IO history; INT-B-F016
recorded successful restoration and historical validation. These are
compatible observations under different object availability, not opposite
claims about the validity of the retained evidence. Failed historical
experiments remain failed; changed current applicability remains changed.

Supplemental capability-row and CI.4c interpretation corrections are
explicitly preserved in reconciliation.json: CPU-19 vs MEM-08 (R014),
BIN-02 current provenance priority (R003), and raw-entry versus
selected-function width (R006). The original audit directories and CI.4c
research observations are not rewritten.

## Reading dependencies

Item cross-references identify related decisions, not a task schedule.
For example R002 naming is a required semantic input to R001 artifact identity;
it has no reverse prerequisite on implementing a unit or cache. The typed acyclic implementation/prerequisite graph is
[dependency-analysis.md](dependency-analysis.md); it eliminates such
artificial cycles while retaining actual correctness conditions.

## INT.2a evidence and acceptance addendum

**Historical INT.2a checkpoint.** Its original evidence and review cutoff remain
preserved; the later INT.2b approval changes only the current acceptance-dependent
dispositions recorded above and in `int2b_finalization`.

The original thirty finding records, twenty-three item IDs and their scoped
dispositions above are preserved. INT.2a addresses the durability of the later
evidence used by INT-R009/INT-R010/INT-R011/INT-R021 without reopening settled
research or treating a combined item as blanket closure of its original findings.

[Evidence preservation](evidence-preservation.md) retains all eight original
retirement comparisons and complete native/reference/source inputs; replay gives
40 matching observations per cell and byte-identical outputs. The existing
comparator's standalone historical-identity limit and mandatory pinned-input/
original-result checks are explicit. CPU/MEM supporting evidence has narrower
inspection/integrity capability than this complete retirement replay closure.

The chronological qualification addendum separately records successful exact-main
run 48426558754 and unsuccessful INT.1b publication run 48425406448. Earlier
publication-time observations remain history. Only the exact-main ordinary-gate
wait is discharged; no general capability or compound-failure finding is closed.

At the INT.2a checkpoint all twelve material architectural scopes had explicit
**pending** acceptance dispositions; no approval reference/date was invented and
no canonical pending scope was promoted. The JSON peer's unchanged `int2a`
section retains that readiness/provenance record. Original finding and item
objects were unchanged from reviewed `e4edf297` at that cutoff. INT.2b's later
scoped acceptance does not rewrite the historical finding conclusions or evidence.
