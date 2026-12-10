# INT.2 decision register

## Authority and review status

This is an analytical acceptance register, not another normative architecture.
The amendments reside in the existing owning contracts listed in
[architecture-amendments.md](architecture-amendments.md). **INT2-D01–D12 are accepted within the exact scopes, conditions and
exclusions recorded below.** The explicit maintainer approval is linked at the
INT.2b checkpoint; it is distinct from assignment-authorized constraints. Publication, merge state, implementation and a
successful test do not establish architectural acceptance. The acceptance field
is deliberately not inferred from any of them.

| Authority class | Evidence and treatment |
| --- | --- |
| Previously accepted direction | ARCH.1 D-A1–D-A8 and ARCH.2 ARCH2-D01–D18 have an explicit maintainer-assignment acceptance record in [guest composition](../../../guest-architecture.md#status-and-scope). REC D1–D11 have the explicit REC.1a follow-up acceptance record in [REC](../../block-oriented-code-recovery.md#status-scope-and-recommendation). RTP A1–A11 cite the RTP.3 assignment in [accepted direction](../../../runtime-provider-architecture.md#accepted-direction). Their original scope and limitations persist. |
| Existing enforcement with named owner | MEM executable sealing, EXEC one-shot terminal authority, the managed execution restriction, HOST native configuration/ABI admission and CPU-D9 retain their owner contracts. Current code is evidence of behavior, not independent approval of every future proposal in those documents. |
| Previously proposed, not accepted | ARCH3-D01–D12/ARCH.4 integration, BUILD1-D designs, RTP P recommendations, PATCH.1 dispositions and IO.2a IO-A/MD decisions retain their explicit review status. INT.2b accepts only the narrower scopes specified below; the remainder of each prior register retains its original status. |
| Authorized by this assignment | Windows x64 → macOS ARM64 only; immutable executable admission; managed concurrency restrictions until prerequisites qualify; independent fail-closed qualification; no unnecessary abstraction; application-driven delivery within correctness boundaries; maximum two active development tasks project-wide; no weakening correctness or evidence to save cost. The original INT.2 phase had no parallel track; INT.2b and BUILD.0d now occupy the two authorized task slots, with BUILD.0d native priority. |
| Empirical and unresolved | No decision or document can supply an unobserved Windows/Wine lifecycle result, a complete all-alias shared-access mechanism, safe cleanup-failure evidence, or application-scale feasibility. See the experiment table below. |
| Deferred | A deferred capability remains unsupported under its current gate. Deferral removes an artificial planning prerequisite, never an admission check. |
| Superseded | Historical observations remain intact. Only a specifically identified status or proposal is superseded; the specifically approved INT.2b replacements are normative within their recorded scopes, while the earlier rationale remains historical. |

## INT.2b approval checkpoint

**Current disposition: 12 accepted, 0 pending within the offered D01–D12
scopes.** The maintainer explicitly approved the published preparation at
`9d5c1b6a19c83015917cdc4da493b66acdd75c69`. The [durable approval record](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576) quotes:

> I explicitly approve INT2-D01 through INT2-D12 within their documented acceptance scopes, conditions and exclusions.

**Acceptance date: December 9, 2026 (America/New_York, EST).** The GitHub
receipt was created at `2026-12-10T02:29:49Z`. This reference and date apply
individually to every accepted row below. The original INT.2a and INT.2b
preparation checkpoints remain unchanged in `reconciliation.json`; the current
acceptance records are under `int2b_finalization`.

The earlier December 9, 21:04:48 EST observation of no approval was accurate
at that cutoff and is superseded only as current acceptance status. Approval
is supplied by the explicit maintainer response, not inferred from assignment,
evidence review, publication, CI or merge state.

Approval authorizes scoped canonical documentation finalization of all fifteen
mapped amendments. Implementation, qualification and empirical obligations
remain separate. It authorizes no PR merge, production capability, new research
execution, qualification-mechanism change, application build or INT.3 start.
BUILD.0d retains hosted macOS priority.

## Explicit acceptance dispositions

Each of the twelve scopes below is **accepted**, with approval reference
[maintainer acceptance](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576) and approval date **2026-12-09 (EST)**.
Its accepted scope equals the exact scope in this table. Every exclusion and
remaining obligation continues to apply; no unselected mechanism or broader
prior decision register is accepted by association.

| Decision | Exact accepted scope | Explicit exclusions | Remaining implementation / qualification conditions |
| --- | --- | --- | --- |
| INT2-D01 | Shared source identity, proof contexts, native realization and unique definition ownership | No persistent identity registry, byte-only native deduplication, mandatory shared-block implementation or cross-snapshot reuse. | Owner handoffs and bounded serial/shared consumers remain unimplemented; require proof invalidation, unit equivalence and mixed-snapshot rejection. |
| INT2-D02 | Guest-visible startup naming as a semantic artifact dependency | No cache implementation or change to current default/override behavior. | Bind consumed naming in future support dependencies; qualify renamed identical inputs and explicit overrides. |
| INT2-D03 | Authoritative image-admitted guest interpretation | No new guest/native target or blanket ARCH3 acceptance. | Connect every decoder/recovery path to admitted guest state; qualify native/default/mismatched-image refusal and lifetime independence. |
| INT2-D04 | Complete shared-access invariants and ownership | No additional guest concurrency and no selection of direct, mediated or hybrid implementation. | Keep the single-chain gate; owner-specific all-alias, mixed-width, transition, lifetime and ordering experiments remain necessary. |
| INT2-D05 | Primary guest outcome, settlement, cleanup and environment integrity | No unversioned ABI change, early completion with unsettled work, or guest reentry. | Design/implement the owned internal record and compatible public access separately; qualify success/fault plus cleanup failure and unsafe/unknown reuse refusal. |
| INT2-D06 | Profile-specific entry, termination and continuation boundaries | No settlement of unobserved Windows lifecycle semantics and no narrowing of arbitrary selected-function results. | Keep full-width selected-function ABI; CI.4c C02–C04 and any consumer-specific continuation/state/retirement evidence remain outstanding. |
| INT2-D07 | Provider state-domain coherence and frozen two-image composition | No general dynamic loader, unload/discovery, provider registry, cross-image callback or guest concurrency. | Implement/qualify the frozen EXE plus import-/entry-/TLS-free provider consumer, exact callable/data bindings, failure rollback and retirement. |
| INT2-D08 | Bounded synchronous filesystem profile | No general asynchronous I/O, unrestricted filesystem compatibility or hard cancellation guarantee. | FS-P1 and applicable IO.2a MD01–07/11–13 only; prove whole-call memory stability A or require B/reject, then qualify sharing, partial effects and settlement. |
| INT2-D09 | Common qualification vocabulary and existing evidence authorities | No replacement qualification framework, parallel authority, retrospective outcome change or applicability waiver. | Document mappings; add only a consumer-required owner adapter. Hosted-context and complete-inventory requirements remain. |
| INT2-D10 | Investigation of qualification dependency precision | No narrowing of source/build/observer/compiler/configuration dependencies. | Measure cost and relevant/unrelated invalidation; any later narrowing requires separate complete-scope review and negative controls. |
| INT2-D11 | Architecture-driven design, application-driven delivery and two-task scheduling | No application compatibility claim, candidate build or roadmap launch during INT.2b. | INT.3 still selects and inventories the actual binary, bounded slices and qualification obligations; current correctness/admission gates remain. |
| INT2-D12 | Demand-driven architectural expansion and simplification | No waiver of any correctness obligation or unsupported-profile admission. | Each deferred mechanism remains excluded until a concrete consumer and its owner acceptance, implementation and qualification justify expansion. |

### INT.2b obligation and ownership record

These are remaining obligations, not new investigations or assignments. The
finalized [owner amendments](architecture-amendments.md) contain the complete
contracts; this table records what acceptance leaves open. Original findings,
severity, confidence and provenance remain intact; only acceptance-dependent
dispositions change. Both earlier JSON checkpoints remain historical.

| Decision | Authoritative owning documents | Implementation obligation | Qualification obligation | Unresolved empirical question |
| --- | --- | --- | --- | --- |
| INT2-D01 | [REC](../../block-oriented-code-recovery.md), [BUILD](../../compilation-unit-contracts.md), [program](../../../program-architecture.md), [PATCH](../../../binary-transformation.md) | Connect source/graph/proof/native ownership at the selected serial or shared consumer. | One-/two-unit call, return, fault and effect equivalence; root/proof invalidation and mixed-snapshot refusal. | Which shared tails admit interchangeable native realizations; actual unit and whole-pipeline resource cost. |
| INT2-D02 | [BUILD](../../compilation-unit-contracts.md), [HOST](../../../host-architecture.md), [program](../../../program-architecture.md), [PATCH](../../../binary-transformation.md) | Bind consumed fallback/effective startup names in future support dependencies. | Identical bytes under renamed basenames and explicit startup overrides, including argv/command line. | Completeness of the selected consumer's semantic naming dependencies; no measured reuse behavior yet. |
| INT2-D03 | [ARCH](../../../guest-architecture.md), [program](../../../program-architecture.md), [HOST](../../../host-architecture.md) | Pass immutable image-admitted interpretation through every decoder/recovery route. | Reject default/native-only/mismatched-image attestations and preserve entry modes and detached lifetimes. | Any future feature-query/state/provider profile needs its own independent observations. |
| INT2-D04 | [MEM](../../../guest-memory-architecture.md), [CONC](../../concurrent-guest-execution-research.md), [runtime](../../../runtime-architecture.md) | Select a complete mechanism only for a justified consumer; current single-chain restriction remains. | All participants, aliases, overlapping widths, copies, transitions, lifetime, ordering and revocation. | Direct, mediated or hybrid representation and its complete native lifetime/order behavior remain unselected. |
| INT2-D05 | [runtime](../../../runtime-architecture.md), [RTP](../../../runtime-provider-architecture.md), [IO](../../../guest-io-architecture.md) | Add owned primary/settlement/integrity facts with compatible public projection; separate any versioned ABI decision. | Success/fault plus cleanup failure, settled versus unknown work, no late guest effects and unsafe reuse refusal. | Safe compound-failure and environment-integrity observations remain absent. |
| INT2-D06 | [runtime](../../../runtime-architecture.md), [lifting](../../../lifting.md), [RTP](../../../runtime-provider-architecture.md), [CI.4c](../../entry-lifecycle-semantics.md) | Preserve full-width selected functions and implement only a separately selected entry/continuation consumer. | Consumer-specific state, retirement, callback and independent lifecycle observations. | CI.4c C02–C04 raw-entry, process/thread and loader-worker questions remain unobserved. |
| INT2-D07 | [RTP](../../../runtime-provider-architecture.md), [program](../../../program-architecture.md), [MEM](../../../guest-memory-architecture.md) | Frozen EXE/provider bindings, coherent state domains, transactional construction and retirement. | Translate the exact provider pair; shared data/callable identity, rebase, refusal, rollback and retirement. | Exact binary closure, future artifact-version needs and applicable composition limits remain to be demonstrated. |
| INT2-D08 | [IO](../../../guest-io-architecture.md), [FS](../../guest-filesystem-architecture.md), [MEM](../../../guest-memory-architecture.md) | Implement FS-P1 with scoped resources, sharing/cursor semantics and applicable MD01–07/11–13. | Whole-call stability A or B/reject; independent translated file bytes/counts/errors, partial effects and settlement. | Whether option A's complete embedding/alias proof holds for the selected consumer. |
| INT2-D09 | [evidence](../../evidence-revisions.md), [CPU qualification](../../../instruction-qualification.md) and existing owner validators | Document owner result mappings; add an adapter only for a real aggregate consumer. | Preserve failed histories, completeness, applicability and execution availability under unchanged owner gates. | Which consumer, if any, requires an adapter beyond the documented vocabulary. |
| INT2-D10 | [evidence](../../evidence-revisions.md), [CPU qualification](../../../instruction-qualification.md), [BUILD](../../compilation-unit-contracts.md) | No dependency narrowing; any later mechanism requires separate owner review after measurement. | Relevant/unrelated mutation controls and unchanged historical replay before any separately approved scope change. | Actual validation cost, fan-out, omission sensitivity and review/native renewal cost; BUILD.0d owns the current timeout. |
| INT2-D11 | [design guide](../../../design-guide.md) | INT.3 selects and inventories the actual binary and independently deliverable slices after integration. | Exact component/build/driver/corpus and independent application observations before a compatibility claim. | Reachable instructions, imports, stack and resource demands of upstream zlib `adler32_z` remain unbuilt/uninventoried. |
| INT2-D12 | [design guide](../../../design-guide.md), [PATCH](../../../binary-transformation.md), and the existing owners of each deferred component | Add deferred mechanisms only for an identified accepted consumer; no speculative framework. | Keep all existing admission and correctness obligations; qualify any later expansion. | Which future consumer justifies a deferred mechanism and its measured cost. |

All fifteen finalized amendments remain mapped in
[architecture-amendments.md](architecture-amendments.md). The explicit approval
discharges architectural acceptance only. Evidence applicability, implementation,
publication and merge authorization remain separately governed. Original
alternatives, their rationale and remaining obligations follow.

## Accepted decisions and retained rationale

### INT2-D01 — Shared source interpretation, qualified native realization

**Items:** INT-R001, INT-R012, INT-R016, INT-R019. **Status:** accepted within D01’s recorded scope. **Owners:** REC source/graph facts; analysis proof
contexts; BUILD native ownership, dependencies and assembly; PATCH transformed
input provenance; ARCH admitted interpretation.

The accepted mapping is in [BUILD's owning contract](../../compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment).
One source instruction is identified by admitted image interpretation, location,
extent/bytes and decoding/semantic interpretation profile (not incoming-state
proof assumptions). Roots and function membership do not
rename it. Graph revisions and proof contexts do change when new roots, incoming
states, omitted-edge assumptions or loader facts change. A native realization
binds the source view, proof context, entry/effect contract and native
configuration. Each emitted native definition has one compilation-unit owner.
Different realizations of shared bytes remain distinct unless semantic
interchangeability is independently established.

The alternatives are exclusive source ownership indefinitely, or native
deduplication from byte identity. The first remains a sound bounded admission
policy but cannot express REC's accepted shared-source direction. The second
loses caller-dependent proof and continuation guarantees. Choose the separation,
without requiring a registry or stored identifier for every concept.

Consequences: block splitting preserves instructions but invalidates graph
consumers; new roots invalidate positive and negative proof dependencies;
conflicting decodes remain explicit rejected admission, not last-writer wins;
recursion and tail transfers retain whole-closure analysis but do not force one
LLVM module. Keep exact-snapshot assembly/reuse. A serial complete-body unit
implementation may precede shared-block production recovery while retaining
exclusive-body admission. Required later evidence: one-/two-unit equivalence,
shared-tail distinct incoming-state controls, changed-root stale-proof refusal,
cross-unit fault/return behavior, and mixed-snapshot rejection.

### INT2-D02 — Guest executable naming is semantic startup input

**Item:** INT-R002. **Status:** accepted semantic-dependency contract; the underlying dataflow
is a confirmed current fact. **Owners:** Win32 process-input semantics, BUILD support dependency,
HOST publication, PATCH original/derived provenance.

The accepted contract explicitly binds the emitted fallback name and effective startup
selection wherever consumed. The current compiler embeds the input basename;
Win32 uses the explicit `startup.executablePath` when supplied, otherwise the
named-artifact fallback. Content identity remains independent of the physical
path. A move that preserves basename can leave semantic naming unchanged; a
rename from a.exe to b.exe changes the fallback even with identical bytes.
Publication identity still protects the physical source and output transaction.

The alternative of supplying every name at runtime could improve reuse but
changes packaging/default behavior and is unnecessary now. Keying all source
paths would overinvalidate; ignoring the selected name would permit incorrect
future support reuse. Keep current defaults and overrides. Required later
evidence compares identical bytes under changed basenames and explicit
overrides, including command line/argv/startup data. No cache is implemented.

### INT2-D03 — One image-admitted guest interpretation

**Item:** INT-R003; related INT-R013. **Status:** accepted narrow scope of ARCH.4's existing representation
direction; the full ARCH3 register remains outside this acceptance.
**Owners:** compiler guest admission; REC consumes; CPU owns guest feature/state
semantics; RTP provider compatibility; HOST owns native target/ABI/deployment.

Use the existing request tuple and a factory-restricted immutable admitted
value, bound to the parsed image. All recovery routes receive that value or call
the same guest-only admission operation. A native-only result supplies no guest
admission, and a default request cannot attest an image. Freeze interpretation
before decoding; later discovery may invalidate proofs or reject requirements
but cannot mutate the interpretation in place. Recovery-only inspection requires
no native TargetMachine. The final HOST seam and BUILD detached lifetime are
implemented at this baseline; the guest-to-decoder connection remains missing.

Reject a parallel profile registry and a complete configurable ISA/platform
framework now. They duplicate selection or force unneeded state. Guest-visible
CPU advertisement must be a coherent promise over actual architectural state,
OS enablement, instruction admission and provider/module requirements. It must
not pass through native ARM capabilities. CPUID/XGETBV and FP/vector state await
a concrete consumer and qualified profile; none is implemented here.

Required later tests reject native/default/mismatched-image admission, preserve
all current entry modes, prove lifetimes independent of TargetMachine, and
exercise both positive and negative feature-dispatch paths when a feature-query
consumer exists.

### INT2-D04 — Complete shared-access discipline before concurrency

**Item:** INT-R004. **Status:** restriction retained and ownership/invariant amendment accepted;
**general representation not selected**.
**Owners:** MEM canonical backing, aliases, storage lifetime and mutation;
CPU generated events; CONC access/order/progress discipline; EXEC admission and
quiescence; IO/RTP native accesses; HOST native facilities.

Every potentially conflicting participant must obey one compatible discipline
throughout each admitted population/access interval, including every transition
and outstanding borrower, generated direct loads, runtime copies,
aliases, mixed widths, overlapping ranges and external native participation.
Private-to-shared transitions require admission cutoff, drain and publication
under that authority. Logical backing identity alone cannot prove physical
nonaliasing or native object lifetime.

Homogeneous direct atomic populations are credible only within their exact
width/alignment/storage/participant restrictions. Fully mediated accesses offer
a clearer all-participant boundary but need semantic/order and cost evidence.
A hybrid is credible only with a complete transition/fallback protocol; mixed
access cannot be made safe by locking just the runtime helper. A narrowly pinned
compiler/storage mechanism remains a candidate, not an adopted shortcut.

The [MEM amendment](../../../guest-memory-architecture.md#int2-accepted-shared-access-boundary)
defines the owner obligations and smallest distinguishing experiments. Neither
ordinary CI nor successful scalar research admits additional guest threads.
The current single-chain production restriction remains.

### INT2-D05 — Preserve primary outcome and report settlement separately

**Item:** INT-R005. **Status:** accepted design contract; public ABI unchanged.
**Owners:** EXEC sole primary terminal outcome; resource/provider owners submit
settlement facts; HOST/embedding owner determines environment integrity and
whether a carrier can be reused, under EXEC admission.

The accepted contract requires preserving an owned immutable copy of the first primary guest
outcome, with separately owned cleanup/settlement diagnostics and explicit
integrity/readmission facts. These are facts attached to the existing lifecycle,
not independent terminal authorities or mandatory state machines. Unknown
retirement is not successful cleanup. No new admission may reuse resources whose
safety depends on unresolved retirement.

The current single-discriminant result can replace a return/exit with finishing
failure, and root-leave failure can replace the earlier outcome. INT.2 changes
none of that code and does not claim a safely reproduced compound failure.
The preferred future representation starts with an internal owned record;
retained diagnostic access must survive terminal publication without reviving
guest authority. Any public query/accessor or envelope must receive a separate
compatible API/version decision; do not extend `forge_rt_process_result` in
place. The current public failure channel must continue to expose infrastructure
failure rather than falsely reporting overall success.

Success plus failed cleanup retains guest success as the primary fact and
reports overall infrastructure failure after settlement. Failure diagnostics do
not authorize an ordinary public EXITED/FAULTED completion while Forge-owned
native work or ownership remains unsettled. A known-consumed release error may
be reported after its obligations settle; unknown outstanding work remains gated.
Any different public completion guarantee requires explicit EXEC/RTP/embedding
acceptance. Fault plus failed cleanup retains the
fault and secondary cleanup failure. Unsafe or unknown environment integrity
blocks reuse; ordinary guest faults alone are not proof of host corruption.
The [runtime amendment](../../../runtime-architecture.md#int2-accepted-completion-and-retirement-contract)
specifies observability, native finishing, no guest reentry and ownership under
failed settlement. Safe injected failure controls remain required before
implementation acceptance.

### INT2-D06 — Entry results and future continuation stay profile-specific

**Items:** INT-R006, INT-R015; related INT-R013, INT-R017.
**Status:** preserve existing full-width selected-function ABI; the profile boundary is accepted, while raw PE/thread/process
interpretations remain empirically open.
**Owners:** EXEC transition authority; Win32 process/thread policy; CRT startup
and termination; HOST standalone exit mapping; CPU/REC state reconstruction.

A selected function's 64-bit RAX result, raw PE-entry return, CRT `main` result,
explicit `ExitProcess` DWORD, thread retirement and Darwin process status are
different observations. CI.4c's documented Windows hypotheses and
Forge-observed full-width return do not authorize global result narrowing.
Applying CI4C-G02's width-defect wording to arbitrary selected-function embedding
is rejected by the existing ABI contract; its raw-entry comparison still needs
the retained Windows experiment. C02–C04 remain provisional. Host workers do not
become guest process threads; the classification of any guest-visible loader/
provider thread needs the selected profile and observations.

Current checked native returns and terminal propagation need no universal
continuation representation. SEH/unwinding, fault retry, retained/foreign-thread
callbacks and resumable execution require concrete consumers: reconstructed
guest state, frame/cleanup ownership, abandoned-borrow handling, admission,
thread affiliation and target-qualified continuation evidence. Defer those
mechanisms; retain existing callback-specific contracts. This is neither a claim
that all continuation mechanisms can share one representation nor a requirement
to design them before single-threaded applications.

### INT2-D07 — Select coherent domains; begin with a frozen pair

**Item:** INT-R007; related INT-R020, INT-R001.
**Status:** accepted replacement of contradictory occurrence-wide cardinality
and bounded adoption of existing RTP composition concepts.
**Owners:** RTP selection/domain relationships; compiler binding/closure;
managed process composition initialization/retirement; MEM and EXEC authorities
unchanged.

Select one implementation per coherent state/effect domain within the original
guest runtime occurrence. Independent stateless services may differ. Multiple
stateful operations sharing a domain must use its same owner; calling another
domain through its owner does not transfer ownership. A provider instance is
materialized only when initialization, state or cleanup requires one. Selection
never splits originally shared state or merges independent domains.

Reject occurrence-wide uniformity as unnecessarily restrictive, and per-import
overrides without closure as unsound. The amended owner contract includes mixed
stateless/stateful services, independent domains, incompatible overrides,
initialization failure and retirement examples.

The first composition recommendation remains the existing `provider-pair`:
one frozen application and one import-free, entry-free, TLS-free guest provider,
explicit callable/data bindings and guest bases, one address space and managed
chain, one copy of mutable exported data, ordinary sealing and current fault/
return behavior. No general provider package, Blueprint, global registry,
dynamic loader, unload, discovery, cross-image callback or guest concurrency is
required. A new artifact version may be necessary in the future implementation;
it is not implemented here. Replace blanket whole-track MEM.4 dependency with
the actual admitted access, ownership, sealing and retirement requirements.
Current mechanisms must be qualified for the composed consumer before it runs.

### INT2-D08 — First synchronous file profile can be implemented narrowly

**Item:** INT-R008. **Status:** accepted scoped IO.2a contract; implementation and qualification gates remain open.
**Owners:** IO/FS semantic resources and sharing; MEM operands; HOST native
owners; EXEC invocation; RTP finishing dependencies.

The accepted first-file scope is the existing FS-P1 `CreateFileW(OPEN_EXISTING)` /
`ReadFile` / `CloseHandle` profile: local case-insensitive APFS roots, explicit
bounded drive-absolute ASCII paths, ordinary read-only files and the existing
64 KiB transfer bound. Full bidirectional sharing, original object/cursor
identity, captured-stream overlap exclusion, scoped acquisition and failure
settlement are required from the first open.

The [IO amendment](../../../guest-io-architecture.md#int2-accepted-first-file-scope)
maps all MD01–MD13 choices. First-file acceptance needs applicable MD01–07,
MD11–13; MD08–10 networking choices remain independently pending. Retain
whole-call memory stability A with owned staging only where the complete
embedding/alias/no-reentry proof qualifies. If A fails, require MEM B or reject.
Staging is not proof of valid copyback; late output failure preserves real file
effects and never permits blind retry.

Synchronous operations may block the initiating carrier; close stays BUSY until
settlement. No hard cancellation promise is made. General guest concurrency,
scheduler, retained async records, cancellation engine and provider framework are
not prerequisites. New ordinary resource implementations, translated API
observations, partial-effect/rollback/terminal tests and applicable IO-G gates
remain hard requirements.

### INT2-D09 — Common evidence vocabulary, existing validators

**Items:** INT-R009, INT-R010. **Status:** accepted reporting contract; factual
historical reconciliation does not require a new architectural authority.
**Owner:** existing evidence contract, with each CPU/MEM/EXEC/IO/FS/NET/BUILD/
HOST/PATCH validator retaining its semantic decisions.

Keep historical integrity, original observed result, source applicability,
execution environment applicability, required execution availability, completeness,
contradiction and current qualification separate. A retained failed experiment
can validate successfully; missing history is incomplete; unchanged source
alone is not qualification. An owner that offers no applicability operation must
report unsupported assessment, not silently substitute success.

Prefer an explicit documented mapping initially and small adapters only for a
real aggregate consumer. Reject a replacement validation framework or second
evidence ledger. A small restoration inventory may list exact objects, existing
bundles and replay commands, with no duplicate evidence content. Restoring A's
missing producer history and validating B's complete inventory changes
inspectability, not historical outcomes or current capability support.

### INT2-D10 — Measure scope cost before narrowing dependencies

**Item:** INT-R011. **Status:** accepted investigation boundary; no registry,
validator, workflow or acceptance changes.
**Owners:** observation owner chooses complete source/build/observer scope;
CI measures review and runner cost; BUILD owns reproducible recipes.

CI.4c demonstrates broad-file fan-out. Evaluate stable owner-specific build
recipes, scoped fixture dependencies, explicit consumer inventories and shared
immutable source identities. Derived indices/normalization may reduce duplicate
storage but cannot weaken acceptance. An unchanged generated binary alone does
not prove an observer/compiler/build dependency irrelevant.

Require measurements of changed paths, transition fan-out, digest/registry bytes,
validator time/RSS, review effort, native recapture minutes and adversarial
semantic/observer/compiler/configuration/build edits. A narrowed boundary needs
negative controls that still invalidate every relevant change and preserved
historical replay. Until that evidence and owner approval exist, conservative
whole-file scopes remain authoritative.

### INT2-D11 — Architecture-driven design, application-driven delivery

**Status:** D11 scope explicitly accepted, preserving the principle and
maximum-two-task constraint already authorized by the assignment. **Candidate selection remains a recommendation**, not a claim
of application support or permission to build one in INT.2.

Architectural invariants determine implementation; exact representative
applications determine the next demanded capability slices. Use A0–A7 as
capability classes, not a total order. A real fixed-buffer upstream checksum or
compression component can precede general ISA, CRT, filesystem or concurrency
completion if its exact frozen binary satisfies admission and independent
observations. The full candidate criteria and application evidence contract are
in [application-driven delivery](application-driven-delivery.md). INT.3 chooses
the concrete workload and task sequence. A bounded driver never establishes
support for its entire upstream library.

### INT2-D12 — Expand mechanisms only for an identified obligation

**Status:** D12’s documented retention, simplification and deferral direction
is accepted. Future mechanism selection and expansion still require their
consumer-specific decisions and evidence.
**Owners:** each existing component, with maintainer review for changed
guarantees.

Use [simplification.md](simplification.md)'s per-mechanism analysis. Preserve
coherent identities, ownership and semantic/evidence dependencies as conceptual
distinctions without mandating persistent objects. Keep serial units before
parallel scheduling; exact-snapshot regeneration before general reuse/caches;
scoped operations before async infrastructure; concrete event/provider bridges
before broad graphics; current target specializations before additional hosts.
Neither performance pressure nor runner scarcity permits weaker correctness.

## Bounded empirical questions

These are proposed experiments and estimates, **not dispatched work or final
task order**. Costs are admission budgets to refine, not measured runtimes.

| Question | Smallest distinguishing observation and prerequisite | Expected resource envelope |
| --- | --- | --- |
| CI.4c raw entry/thread/CRT/loader behavior | Existing authoritative manifest, native Windows observer, actual UCRT arm, retained producer/archive validation; then compare pinned Wine separately. Requires maintainer authorization to execute and review C02–C04 afterward. | Existing manifest: 103 launches, 58 of 60 bounded runner-minutes across source/Windows/Wine; no macOS allocation. Zero used by INT.2. |
| Complete shared access | Proposed MEM matrix separates homogeneous atomic, fully mediated and hybrid participation, byte/dword/qword overlap, aliases/copies, transitions and revocation; decide complete candidate before allowing guest concurrency. | First discriminator: one bounded Windows reference and one macOS ARM64 Release/optimized experiment, proposed ceiling 30 minutes each; expand only if a concrete unresolved condition warrants it. This is not a qualification of arbitrary sharing. |
| Safe cleanup failure and integrity | Inject a declared owner release/finish failure without corrupting internal metadata; retain primary result, secondary failure, no late effects and rejected unsafe reuse. | Local model/source preparation followed by focused existing macOS dev/sanitizer lanes when implementation is authorized; propose at most 10 minutes of added test work per lane, subject to pilot measurement. |
| Guest stack growth/probing and native exhaustion | Selected compiled-C consumer; distinguish reserved guest pages, commitment, guard/probe/retry policy and native call-stack bound. Test defined boundary failures and cleanup. | Design first; one focused reference and one target/sanitizer capture, capped by a proposed 30-minute experiment allocation. No universal native-stack recovery experiment implied. |
| FP/vector or SEH state | Exact consumer, precise ISA/ABI/state/fault requirements, independent Windows observations; then native baseline/O2. | Estimate only after choosing feature/continuation subset; no broad campaign allocation justified yet. |
| Dependency precision | Reuse recorded source transitions plus injected relevant/unrelated changes; compare old/new scope decisions and historical validation before any migration. | Local, bounded scripts and existing history; proposed 5-minute structural budget, zero native minutes unless a specific changed contract requires recapture. |
| Application/compilation/long-run limits | Frozen candidate, deterministic corpus, exact reference/checkpoints and attributed frontend/backend/runtime costs. | INT.3 must set a bounded pilot budget from candidate size; hours-long game automation is not justified before a runnable consumer. |

## Acceptance protocol

The accepted scopes, reference and date above are the current record. A future
change to a condition, exclusion or unselected mechanism requires separate
explicit maintainer acceptance in its existing owner. Preserve original
alternatives and the immutable audits. Architectural acceptance never closes
implementation, empirical or qualification gates. The [integration record](integration-readiness.md)
controls the remaining BUILD.0d, audit, publication and merge prerequisites;
#97 stays draft and unmerged until separately authorized.
