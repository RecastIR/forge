# BUILD.1 decision and invariant ledger

BUILD.1-V strengthens native evidence collection and replay without changing these
proposed decisions. [Native qualification status](compilation-units/README.md#explicit-qualification-obligations)
remains distinct from adopted architecture and downstream Forge integration.

## Authority and evidence

This ledger belongs to the [compilation-unit investigation](compilation-unit-architecture.md).
All **BUILD1-D** designs below are **Proposed**, awaiting review. The preserved
requirements in **BUILD1-I** identify their existing owner separately from the
new enforcement boundary. No identifier adopts an unresolved CPU, MEM, EXEC,
CONC, ARCH, RTP or recovery proposal. The source baseline and BUILD.0/0a/0b
dependency are recorded in the architecture; historical measurements retain
their original producer identities.

Evidence abbreviations:

| ID | Evidence or authoritative input |
| --- | --- |
| E1 | [BUILD.0 observations and limitations](compilation-scalability.md), [BUILD.0b validation](compilation-scalability/evidence-validation.md) |
| E2 | [Current source ownership audit](compilation-scalability-architecture.md), rechecked against the BUILD.1 baseline in the [resource model](compilation-resource-model.md) |
| E3 | [Program contracts](../program-architecture.md), [recovery](../../compiler/src/lift/recovery.cpp), [group analysis](../../compiler/src/lift/group_analysis.cpp), [call flow](../../compiler/src/lift/call_flow.cpp) |
| E4 | [Context layout](../../compiler/src/lift/execution_context.cpp), [call/tail emission](../../compiler/src/lift/lift.cpp), [runtime ownership](../runtime-architecture.md) |
| E5 | [MEM contracts](../guest-memory-architecture.md), [EXEC research](guest-execution-state-research.md), [terminal-effect observations](managed-fault-effect-qualification.md), [CONC research](concurrent-guest-execution-research.md) |
| E6 | [Publication](../../compiler/src/output/publication.cpp), [native output](../../compiler/src/output/executable.cpp), [publication regression sources](../../tests/integration/test_executable.py) |
| E7 | [LLVM investigation and explicit mechanism obligations](compilation-units/README.md), [historical LLVM audit](compilation-scalability-llvm.md) |
| E8 | [CPU qualification](../instruction-qualification.md), [ARCH audit](guest-architecture-extensibility.md), [RTP composition and status register](../runtime-provider-architecture.md) |

## Decisions

### BUILD1-D01 — One semantic domain, multiple native units

- **Problem:** recovery and interprocedural correctness require facts across
  bodies, while whole-module LLVM state limits physical compilation scale.
- **Alternatives:** retain monolithic compilation; analyze each partition
  independently; put each semantic SCC in one module; separate analysis and
  code-generation membership.
- **Recommendation:** publish one coherent analysis snapshot, then emit
  independently planned units. Keep the one-unit plan on the same path.
- **Evidence:** E1–E3; recursive symbol edges do not require IR co-residence
  (E7, with native qualification still required).
- **Tradeoffs:** global analysis/summaries remain; cross-unit inlining is lost
  initially; a new summary boundary needs correctness tests.
- **Dependencies:** current recovery closure and CPU/MEM/EXEC effect contracts.
- **Rejected:** independent per-unit inference of caller facts; indivisible
  SCCs as a correctness requirement; permanent duplicate lowering engines.
- **Qualification:** one-unit equivalence, split recursion, differing partition
  plans, mixed-snapshot rejection; BUILD.2 matrix.
- **Reversibility:** unit policy may change without changing guest admission;
  the coherent-snapshot requirement cannot be dropped.

### BUILD1-D02 — Separate identity domains

- **Problem:** path, RVA, preferred base, occurrence and generated symbol
  identify different objects.
- **Alternatives:** path-plus-RVA keys; whole-file identity everywhere;
  typed image/body/evidence/snapshot/plan/product identities.
- **Recommendation:** the typed domains in the [contracts](compilation-unit-contracts.md),
  canonical ordered contents and explicit version/configuration identity.
  Runtime occurrence identity is allocated by the owning runtime and is
  distinct from immutable image identity.
- **Evidence:** E3, E5, E6, E8; existing byte snapshots and publication aliases.
- **Tradeoffs:** more explicit records, but no dependence on native pointers,
  hash-map order, worker schedule or current directory.
- **Dependencies:** guest parser/address semantics; RTP occurrence model.
- **Rejected:** native symbol/native address as guest identity; an unchanged
  body byte hash as proof of unchanged interpretation.
- **Qualification:** identical bytes under different paths; same image in two
  occurrences; changed roots/relocation assumptions; deterministic ordering.
- **Reversibility:** encoding/schema may version; identity domains must remain
  separate. Cache-key bytes are BUILD.3 work.

### BUILD1-D03 — Coherent snapshots before generation

- **Problem:** individually reasonable facts can be mutually inconsistent
  when produced during different convergence or recovery epochs.
- **Alternatives:** read mutable analysis during emission; freeze each function
  independently; publish one complete immutable snapshot.
- **Recommendation:** one validated freeze barrier with roots, closure,
  contract versions, convergence/completeness and revoked-assumption state.
  First assembly requires exact snapshot agreement.
- **Evidence:** E3; incoming caller changes can revoke omitted branches.
- **Tradeoffs:** conservative barriers and invalidation reduce early parallel
  work and future cache hits.
- **Dependencies:** recovery and analysis owners define completeness.
- **Rejected:** accepting units merely because their output symbols link;
  merging incompatible snapshots by unioning summaries.
- **Qualification:** old/new caller-origin mutation, missing proof prerequisite,
  unresolved return effects, incompatible snapshots with matching signatures.
- **Reversibility:** future compatibility certificates may permit reuse across
  snapshots only with a sound dependency proof and owner-reviewed semantics.

### BUILD1-D04 — Owned summaries, local reconstruction

- **Problem:** current CFG, call-site, decoder, service and LLVM borrows prevent
  independent destruction and serialization.
- **Alternatives:** retain the entire program; copy pointer-bearing structs;
  introduce a new instruction IR; export owned semantic records and re-decode
  bounded bodies from immutable input.
- **Recommendation:** owned records and stable references; reconstruct the
  current MC/CFG representation locally and verify against published admission.
- **Evidence:** E2–E3 and the [summary inventory](compilation-unit-contracts.md).
- **Tradeoffs:** re-decoding costs CPU and read traffic; global summaries still
  consume memory. Full serialization/paging is not yet justified.
- **Dependencies:** complete instruction extents, proof records and decoder
  identity; catalogue bindings replaced by stable owned service identities.
- **Rejected:** persistent native pointers; re-running discovery as a unit's
  independent admission authority; a second instruction IR without a consumer.
- **Qualification:** destroy recovery owners before emission; local bytes/edges
  mismatch; unknown versus empty effects; ownership failure/sanitizer checks.
- **Reversibility:** retain bodies longer if measurement favors it, provided
  summary ownership and measured lifetime claims remain truthful.

### BUILD1-D05 — One artifact-level invocation descriptor

- **Problem:** current group-dependent layouts/signatures can disagree across
  separately generated modules.
- **Alternatives:** full fixed CPU struct for every guest; per-unit layouts
  with implicit compatibility; invocation adapters; one versioned profile
  selected for the full artifact.
- **Recommendation:** common exact signature/layout fingerprint, required
  architectural state and profile-selected optional fields; distinguish managed
  process and existing function-entry profiles.
- **Evidence:** E4; current ContextLayout and tail/common-origin signature logic.
- **Tradeoffs:** artifact-wide optional fields may cost more than local
  specialization; simple compatibility is easier to qualify.
- **Dependencies:** current EXEC activation/results, CPU definedness and
  runtime/MEM state ownership. Broader execution-state design remains with EXEC.
- **Rejected:** independently specializing a cross-unit interface; fabricating
  unsupported complete CPU state; forcing per-register native call arguments.
- **Qualification:** ABI mismatch rejection and translated register/flag,
  nonvolatile, callback, frame and terminal-outcome observations at O0/O2.
- **Reversibility:** later versioned variants/adapters require explicit
  compatibility and cost evidence. Tail sites still require exact legality.

### BUILD1-D06 — Direct symbols, preserved transfer classes

- **Problem:** partition boundaries could accidentally add dispatch or change
  a guest jump into a call.
- **Alternatives:** runtime lookup at every boundary; ordinary calls for tails;
  external direct declarations plus the existing admitted dispatch rules.
- **Recommendation:** link statically proved calls directly; preserve exact
  musttail transfers, original frame operands and recovery-defined incoming
  transfer-site provenance; keep admitted indirect target checks and callback
  origin validation.
- **Evidence:** E3–E4; E7 supplies mechanism requirements, not Forge correctness.
- **Tradeoffs:** external calls initially inhibit some optimization; exact tail
  signatures constrain adapters. Recursion still consumes native stack.
- **Dependencies:** current recovery restrictions, LLVM/native ABI, EXEC return
  and terminal propagation.
- **Rejected:** runtime compilation, speculative targets, interpreter fallback,
  or recursive-tail expansion to make a partition work.
- **Qualification:** direct and recursive cross-object calls, legal nonrecursive
  tail chains, target mismatch and terminal propagation; retain current rejected
  recursive-tail and unknown-target cases.
- **Reversibility:** optimized local calls may change after qualification;
  guest transfer semantics and target admission remain invariant.

### BUILD1-D07 — One shared support owner

- **Problem:** per-unit emission of image globals/process initialization would
  duplicate writable state and logical resources.
- **Alternatives:** copy image state per unit; implicit coalescing of globals;
  a dedicated support artifact and declared body dependencies.
- **Recommendation:** one support owner for templates/descriptors, entry and
  callback adapters, imports/relocations and initialization. Runtime occurrences
  own live writable bytes, address-space state and process/thread resources.
- **Evidence:** E3–E5 and current process-image isolation contracts.
- **Tradeoffs:** support itself can be large and remains a measured global
  stage. Separating it requires removing recovered-group borrows.
- **Dependencies:** MEM canonical backing/views, runtime lifecycle and RTP
  binding/occurrence identities.
- **Rejected:** linker coalescing as an ownership proof; compilation units as
  guest memory-isolation or initialization boundaries.
- **Qualification:** cross-unit write/read/alias, repeated calls, two process
  occurrences, rebasing, imports, callback availability and failed initialization.
- **Reversibility:** support may later be split internally under a manifest
  with unique ownership; never create multiple logical owners by partitioning.

### BUILD1-D08 — Deterministic simple packing and explicit oversize

- **Problem:** instruction count alone misses topology/IR amplification, while
  sophisticated clustering adds complexity before a working baseline.
- **Alternatives:** monolithic, one-body, instruction-only fixed-size,
  dependency/SCC grouping, fitted cost budgets, hybrid clustering.
- **Recommendation:** stable body ordering and sequential packing under
  explicit instruction plus shape ceilings, as detailed in the resource model.
  Never split an admitted body in this initial policy.
- **Evidence:** E1–E2; dense amplification and topology differences motivate
  shape inputs, not a calibrated memory-bound formula.
- **Tradeoffs:** small changes can shift later memberships; many tiny units add
  tool/link overhead; no numeric production ceiling is qualified yet.
- **Dependencies:** stable body identities, measured shape counters and
  separately stated planning versus execution resource policy.
- **Rejected:** SCCs as indivisible units; undocumented budget overflow;
  interpreting a resource refusal as unsupported guest semantics.
- **Qualification:** permuted enumeration produces identical plans; exact
  coverage/no duplicates; oversized function and group; thresholds at boundaries.
- **Reversibility:** version the policy when changing packing. BUILD.3 identity
  must include membership and policy rather than assuming ordinal stability.

### BUILD1-D09 — Estimates with explicit uncertainty

- **Problem:** a predictor or sampled RSS value is easily mistaken for a
  guaranteed resource ceiling.
- **Alternatives:** one bytes-per-instruction constant; materialize all LLVM
  before estimating; use pre-IR shape/features and later measured feedback.
- **Recommendation:** typed estimate records with feature availability,
  provenance, configuration, uncertainty and unknown components.
- **Evidence:** E1; sampled process-group RSS, parent high-water marks and
  independently sampled process maxima have different meanings.
- **Tradeoffs:** conservative plans may underutilize hardware; no safe automatic
  scheduler limit follows from these observations alone.
- **Dependencies:** phase/resource instrumentation and representative actual
  units; BUILD.4 admission/underestimate handling.
- **Rejected:** claiming a bound from regression fit or summing non-overlapping
  opt/llc/link peaks.
- **Qualification:** compare predictions and observed ranges by topology,
  optimization and unit; retain underestimates and missing observations.
- **Reversibility:** replace the estimator freely if its version/provenance
  changes; never reinterpret historical estimates as measured guarantees.

### BUILD1-D10 — Lifetime release before concurrency

- **Problem:** current parent input/module residency overlaps external tools,
  and parallelism would multiply several working sets.
- **Alternatives:** parallelize the current path immediately; release owners
  after verified staging; use process isolation for every stage.
- **Recommendation:** independently review release-before-backend and owned
  summaries, then qualify serial units before introducing workers.
- **Evidence:** E1–E2 and E6; actual source lifetimes establish overlap but do
  not attribute allocator/RSS savings.
- **Tradeoffs:** staged disk traffic and extra decoding may increase wall time;
  allocator release need not reduce resident pages immediately.
- **Dependencies:** publication input-identity preservation and detached
  diagnostics; no borrowed IR across context destruction.
- **Rejected:** a per-unit cap as an end-to-end bound; worker count derived
  solely from installed RAM.
- **Qualification:** lifetime/destruction controls, measured phase overlap,
  backend failures, support/link peaks and temporary-disk growth.
- **Reversibility:** in-process versus subprocess backend remains selectable
  after measurement; explicit ownership and full accounting remain required.

### BUILD1-D11 — Validate assembly semantics before publication

- **Problem:** native linkers do not know guest snapshots, body ownership,
  runtime effect contracts or shared image identity.
- **Alternatives:** trust successful linking; inspect only object headers;
  validate a complete plan/manifests before and after native linking.
- **Recommendation:** exact expected unit/body/support inventory, validated
  content identities, ABI/target/runtime compatibility and required dependencies,
  followed by final output verification.
- **Evidence:** E3–E7; the [assembly contract](compilation-unit-contracts.md).
- **Tradeoffs:** sidecar/embedded metadata must be bound to object bytes;
  validation adds I/O and cannot prove all guest semantics by itself.
- **Dependencies:** body/summary/ABI identities, native symbol model and
  existing runtime/startup linkage.
- **Rejected:** tolerating missing units because dead stripping hid a reference;
  accepting weak duplicate bodies; unsupported or unknown schema defaults.
- **Qualification:** every negative row in BUILD.2, including linkable mixed
  snapshots and same-name incompatible context layouts.
- **Reversibility:** metadata encoding can version; complete fail-closed
  validation cannot be replaced by a linker exit code.

### BUILD1-D12 — Preserve atomic visibility and source protection

- **Problem:** multiple intermediate successes must not expose an incomplete
  application or overwrite admitted input.
- **Alternatives:** write destination incrementally; publish each object as
  application progress; private complete assembly followed by atomic replacement.
- **Recommendation:** retain existing publisher ownership, captured input
  identity and final alias checks; publish only a complete validated artifact.
- **Evidence:** E6; present sibling-temporary and replacement failure tests.
- **Tradeoffs:** staging needs disk space, and atomic rename alone supplies no
  crash-durability promise for a future multi-file result.
- **Dependencies:** existing output owner; BUILD.3 for immutable multi-artifact
  commit records and filesystem durability.
- **Rejected:** filename/nonzero length as completion; partial replacement after
  a failed unit, link or manifest validation.
- **Qualification:** existing-output preservation, hard-link/symlink/path
  replacement races, disk/write/close/link failure and interrupted staging.
- **Reversibility:** a future container/manifest commit point is possible only
  with equivalent visibility and stronger explicitly qualified guarantees.

### BUILD1-D13 — Conservative reuse before fine-grained invalidation

- **Problem:** unchanged bytes can acquire different semantics through callers,
  loader facts, contracts or compiler fixes.
- **Alternatives:** body hash or modification time; mnemonic/lowering hashes;
  exact whole-toolchain and complete semantic-input invalidation.
- **Recommendation:** BUILD.3 starts conservatively, with exact snapshot/
  membership/configuration/toolchain identities and verified completion
  records. Record positive and negative dependencies now for later study.
- **Evidence:** E3, E7–E8; caller-origin revocation and service-effect contracts.
- **Tradeoffs:** low hit rate after unrelated toolchain or snapshot changes.
- **Dependencies:** complete dependency inventory and owner-reviewed
  compatibility evidence before any narrower reuse.
- **Rejected:** treating LLVM ThinLTO cache keys as Forge semantic keys;
  recursive hashing of a cyclic call graph without a finite snapshot identity.
- **Qualification:** independently mutate bytes, roots, summaries, negative
  evidence, lowering, CPU/MEM/EXEC/runtime contracts, LLVM, target and policy;
  resume only complete matching products.
- **Reversibility:** narrower compatibility is a later optimization, with
  current conservative invalidation retained as a correctness fallback.

### BUILD1-D14 — Reuse LLVM mechanisms without delegating guest authority

- **Problem:** native summaries and optimizers cannot establish missing guest
  recovery or invocation facts.
- **Alternatives:** LLVM metadata as the sole semantic source; merge all bitcode;
  independent modules/native objects first, bounded ThinLTO later.
- **Recommendation:** independent contexts, exact declarations, verified
  baseline/O2 modules and ordinary native linking for BUILD.2; BUILD.5 owns
  importing, native summary indices and LLVM cache integration.
- **Evidence:** E7; hand-authored mechanism experiments have a narrower claim
  than translated guest qualification.
- **Tradeoffs:** delayed cross-unit optimization; later imports grow working sets
  and add dependency/retention obligations.
- **Dependencies:** target musttail/codegen/link qualification, exact tool
  identity and guest-contract compatibility.
- **Rejected:** llvm-link before every optimization as a bounded-unit solution;
  unjustified readnone/noalias/nounwind attributes.
- **Qualification:** separate contexts/bitcode and object tests, native O0/O2
  execution, then actual translated comparisons.
- **Reversibility:** change backend mechanisms behind the same manifest and
  semantic contracts after requalification.

### BUILD1-D15 — Investigate global analysis independently

- **Problem:** observed wide-graph analysis growth precedes LLVM emission.
- **Alternatives:** assume partitioning fixes it; claim an asymptotic defect
  from two scales; instrument the actual convergence work.
- **Recommendation:** BUILD.A1 measures return/input/address worklists,
  caller-driven revisits, branch-proof revocations and retained state, then
  proposes an independently reviewed change if the attribution supports it.
- **Evidence:** E1–E3 and the source hypotheses in the resource model.
- **Tradeoffs:** extra investigation does not immediately accelerate emission.
- **Dependencies:** immutable observable summary equivalence and representative
  bounded topologies; recovery owns semantic changes.
- **Rejected:** production worklist optimization bundled into BUILD.1 or a
  claim that compact summaries alone reduce asymptotic complexity.
- **Qualification:** counters and repeated controls, unchanged recovery/effects,
  explicit instrumentation overhead and convergence termination.
- **Reversibility:** abandon an unsupported performance hypothesis; preserve
  semantic convergence and diagnostics.

### BUILD1-D16 — Reusable unit bookkeeping, explicit platform policy

- **Problem:** reusable planning can accidentally encode PE widths, x64 state
  or Mach-O linker details.
- **Alternatives:** specialize all unit records to Windows/Darwin; build a
  speculative platform framework; isolate existing real responsibilities.
- **Recommendation:** guest-independent unit/dependency/resource records;
  guest-owned recovery/semantics; host-independent summaries where feasible;
  host-specific ABI realization, object/link/publication.
- **Evidence:** E3, E5, E8 and the architecture's platform matrix.
- **Tradeoffs:** no proof of second-platform compatibility until a real input,
  ABI and oracle exist.
- **Dependencies:** ARCH address distinctions and CPU/RTP guest identities.
- **Rejected:** native pointer width as guest width; speculative guest/plugin
  registries and extra implementation targets.
- **Qualification:** inspect identity/schema fields for guest/native
  conflation; future x86-32/other-format/other-host consumers qualify separately.
- **Reversibility:** concrete second-platform requirements may refactor
  interfaces; they must not silently reinterpret existing identities.

## Proposed invariant enforcement

The **preserved rule** column points to existing authority. The BUILD-specific
boundary and identifiers are proposed. Their implementation is not claimed.

| Invariant | Preserved rule or new requirement | BUILD enforcement and rejecting condition |
| --- | --- | --- |
| **BUILD1-I01 — Immutable input** | Existing snapshot and input-publication identity (E3/E6) | Bind every source reference to immutable content and guest interpretation; reject changed/missing bytes or an output alias. |
| **BUILD1-I02 — Coherent analysis** | Existing convergence/revocation meaning; new explicit snapshot (E3) | Every unit/support record names one complete compatible snapshot; reject mismatched or incomplete epochs. |
| **BUILD1-I03 — Owned summaries** | Existing explicit ownership discipline; new detachment requirement (E2/E3) | No parser/decoder/CFG/call-site/LLVM/worklist borrows survive publication; fail validation or lifetime tests on an unresolved reference. |
| **BUILD1-I04 — Complete admitted dependencies** | Existing admission and unsupported semantics (E3/E8) | Complete roots, reachable transfers, callback origins and proof dependencies; reject a missing/unresolved required edge even if the linker does not reference it. |
| **BUILD1-I05 — Invocation agreement** | Existing guest call/frame/state behavior; new artifact ABI descriptor (E4/E5) | Exact required signature, layout, attributes and outcome contract; reject incompatible unit specialization. |
| **BUILD1-I06 — Unique image ownership** | Existing process-owned image/backing authority (E3/E5) | One support/template ownership inventory, one live owner per occurrence; reject duplicate logical writable storage/init responsibilities. |
| **BUILD1-I07 — Deterministic plan** | New unit-plan requirement, consistent with existing deterministic tooling | Canonical memberships/configuration/policy; enumeration or worker scheduling cannot change the same plan. |
| **BUILD1-I08 — Explicit oversized body** | Guest semantic admission remains authoritative; new resource-policy distinction | Never silently overflow a hard resource limit or split body semantics; return a named resource refusal or an explicitly selected valid policy. |
| **BUILD1-I09 — Compatible products** | Existing target/runtime contracts; new manifest enforcement (E4/E6) | Verify object hashes, definition inventory, target/configuration/runtime and body ABI before native assembly. |
| **BUILD1-I10 — Fail-closed assembly** | Existing no-partial-success rule; new multi-unit gate | Missing/duplicate/unresolved/incompatible/invalid input prevents successful assembly regardless of linker success. |
| **BUILD1-I11 — Atomic result** | Existing final publication/source protections (E6) | Private complete candidate only; prior output survives ordinary failure; no incomplete application marker. |
| **BUILD1-I12 — Conservative reuse** | New BUILD.3 reuse prerequisite, preserving E3/E8 meaning | Reuse requires complete dependency and producer compatibility; unchanged instruction bytes alone never authorize it. |
| **BUILD1-I13 — Complete resource accounting** | Historical measurement limits (E1), new accounting requirement | Include actual global, support, unit/backend, linker, staging and headroom overlap; unknown terms prevent a bound claim. |
| **BUILD1-I14 — Guest/host separation** | Existing platform/ownership boundaries (E3/E5/E8) | Guest identity/state/policy and native layout/mechanisms remain distinct; reject a mismatched guest or host profile rather than reinterpret it. |

## Review and adoption

Review acceptance should name decisions or exceptions explicitly and retain
unresolved prerequisites with their owner. An implementation PR cites affected
BUILD1-D/BUILD1-I identifiers and the corresponding qualification rows; it
reports which observations actually ran. Changes to another track's meaning
require that owner's review and contract version, not an additional BUILD
interpretation. A future accepted specification may adopt these identifiers
without rewriting this historical investigation as implemented behavior.
