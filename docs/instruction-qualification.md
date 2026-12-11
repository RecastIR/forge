# Instruction qualification contract

This document defines the evidence required to claim support for a bounded guest
instruction form. It adopts **CPU-QD1–CPU-QD12** from
[CPU.3a/CPU.3a.1](research/guest-instruction-qualification.md#12-proposed-decision-ledger)
and the **CPU-D9 instruction-support acceptance gate** from
[CPU.0/CPU.0a](research/guest-cpu-architecture.md#proposed-incremental-instruction-admission-gate-cpu-d9).
The historical reports retain their original proposal status, source revisions
and observations. This document owns the adopted contract.

Windows x64 guests running on macOS ARM64 remain the sole implementation target.
The production selectors, recovery, proofs and lowering remain authoritative for
actual admission. Qualification describes what evidence establishes about that
admission; it does not add another decoder or change the execution-state ABI.
[Program architecture](program-architecture.md) ·
[Memory authority](guest-memory-architecture.md) ·
[Component ownership](design-guide.md)

## Status and implementation boundary

CPU.3b adopts architectural requirements and introduces bounded associations,
structural validation and evidence-derived accounting. It adds no instruction
support or semantic behavior. Accepted requirements below apply to future support
changes even where the corresponding observation infrastructure is still absent.
Absent infrastructure leaves a visible obligation and can block that expansion.

The implementation baseline is `main` at
[`ba7b67f806896349065ead040185287b59294144`](https://github.com/RecastIR/forge/commit/ba7b67f806896349065ead040185287b59294144),
after merged CPU.3a/CPU.3a.1 PR #65 and FS.1 PR #66. The historical CPU.3a source
audit remains at `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`; the selected hosted
pilot producer remains `9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`.
All 39 instruction-support source identities in CPU.3a's inventory match this
implementation baseline. This is a source comparison, not fresh qualification;
the original inventory and evidence are unchanged.

| Boundary | Status |
| --- | --- |
| Form identity, semantic obligations, case associations, explicit configurations and qualification accounting | CPU.3b foundation |
| Reviewed ordinary observation identities, baseline transitions, named hosted acceptance and precise negative evidence | CPU.3b.1 hardening; no additional observers or instruction support |
| Existing case definitions, comparison policies, native/differential runners and historical receipt validators | Reused owners; expectations and observations stay with them |
| Direct ISA-specific LLVM lowering, current proof transfer, execution ownership and memory authority | Preserved production contracts |
| Fresh per-input Unicorn isolation, independent prepared-input captures and bounded ADD/MOV/SHR register/flag projections | CPU.3c implementation; actual qualification remains evidence-derived, with required hosted acceptance reported separately |
| Independent native prerequisite validation, actual LLVM tool compatibility and supplementary Linux body/bridge binding | CPU.3c.1 hardening of the existing evidence owners; versioned fresh records preserve historical contract limits |
| Mixed-width, carry/borrow, flag, shift, join and stack/call sequence projections | CPU.3d bounded sequence claims through the existing ordinary owners; supplemental experiments do not fill missing native/hosted evidence |
| General definedness-mask engine, input generator, fuzzer, complete state observer or dependency graph | Deferred; no current implementation claim |
| Bounded managed fault, byte-effect and REP progress observations | CPU.3e consumer through the existing process owner; successful crossing, retry and complete terminal state remain blocked on their authoritative implementations |
| Deterministic boundary and seeded operand campaigns, bounded MOV/LEA sequence templates, exact batch replay and same-category reduction | CPU.3f experimental consumer of existing cases; expanded domains require reassessment and do not automatically qualify enclosing instruction forms |
| Overall x64 certification or retrospective qualification of existing admission | Not established |

## Adopted decisions

The identifiers and research provenance are preserved. Acceptance of a direction
does not imply that every mechanism discussed in the research is implemented.
The [original decision ledger](research/guest-instruction-qualification.md#12-proposed-decision-ledger)
records alternatives, evidence, limits and reconsideration conditions.

| Decision | Accepted architectural requirement | Implementation boundary |
| --- | --- | --- |
| **CPU-QD1 — Form identity/denominator** | Identify bounded architectural forms, their restrictions and a finite obligation/configuration matrix. A mnemonic or LLVM opcode is insufficient. | CPU.3b associates selected forms; the encoding/context cross-product stays unknown. |
| **CPU-QD2 — Observation model** | Declare claim-specific architectural observations and their boundary through the owning harness or observer. | No second writable state owner or full execution-state ABI. |
| **CPU-QD3 — References** | Choose independent references for the actual claim: source-backed formulas or Unicorn for suitable integer projections, native Windows for Windows platform behavior, and additional investigation on disagreement. | Reference identity, scope and shared implementation lineage remain explicit. No universal oracle. |
| **CPU-QD4 — Definedness** | Establish input-dependent definedness and allowed comparison relations from the ISA/profile before examining outcomes. Preserve raw observations, including excluded bits. | Existing exact comparisons are reused. A general mask engine remains deferred. |
| **CPU-QD5 — Instruction/sequence** | Combine direct effect checks with short sequences that expose dependencies, preservation and transitions. | Sequence success certifies only the sequence's declared observations. |
| **CPU-QD6 — Generation** | Use reproducible valid inputs, initially explicit boundary sets; retain seeds and exact inputs when generation is introduced. | No general generator or fuzzer is introduced by CPU.3b. |
| **CPU-QD7 — LLVM** | Keep guest semantics, LLVM validity and native preservation as separate obligations; name both IR and code-generation configurations. | Baseline and O2 remain separate. LLVM verification is necessary and cannot establish guest semantics alone. |
| **CPU-QD8 — Evidence/reproduction** | Bind inputs, producer, applicable execution stages, artifacts/configurations and observations consistently; preserve original comparison contracts and failed attempts. | Reuse existing evidence validators. Association checks do not reconstruct an independent execution attestation. |
| **CPU-QD9 — CI tiers** | Adopt qualification incrementally with measured costs, preserving existing test identities, producer responsibilities and the regression gate. | Hermetic structural checks use existing allocations. Broader native campaigns need a measured consumer. |
| **CPU-QD10 — Multi-ISA ownership** | Share scheduling, provenance and reporting while keeping generation, state, definedness, references and ABI semantics ISA-specific. | Ordinary functions and existing infrastructure suffice; no CPU plugin framework. |
| **CPU-QD11 — Semantic representation** | Retain typed x86 descriptions, semantic helpers and direct LLVM lowering; test consistency between existing semantic views. | No universal instruction IR or parallel instruction decoder table. |
| **CPU-QD12 — Adoption/gaps** | Require applicable qualification for new or materially expanded support while retaining existing qualification debt and every enabled regression case. | Existing gaps do not freeze unrelated development and do not become retrospective passes. |

## Qualification invariants

Use these identifiers in changes, diagnostics and review. They complement the
existing [program contracts](program-architecture.md#design-contracts) and
[evidence revision rules](research/evidence-revisions.md).

| Invariant | Requirement |
| --- | --- |
| **CPU-QI1 — Recognition** | Decoder recognition establishes an encoding interpretation, not Forge support. |
| **CPU-QI2 — Admission** | Compiler admission establishes acceptance under its complete conditions, not semantic qualification. |
| **CPU-QI3 — Bounded claims** | Qualification applies only to declared forms, restrictions, inputs, observations, boundaries and configurations. Evidence sharing requires an explicit justification. |
| **CPU-QI4 — Complete accounting** | Every applicable obligation and required configuration remains represented. Required observations cannot silently disappear or be replaced by optional evidence. |
| **CPU-QI5 — Defined comparisons** | A defined mismatch cannot be hidden by an exclusion, mask, normalization or changed expected result. Every non-applicable effect has an architectural justification. |
| **CPU-QI6 — Bound evidence** | Evidence consistently binds its inputs, original producer and comparison policy, applicable execution stages, artifacts and actual observations. Fresh ordinary execution must also remain applicable to the reviewed observation implementation and case contract. A scalar pass cannot repair missing execution evidence or approve a changed observer. |
| **CPU-QI7 — Distinct configurations** | Baseline, optimized and reference configurations retain separate outcomes even when their artifact bytes or observations coincide. |
| **CPU-QI8 — Visible disagreement** | Reference disagreement and failed comparisons remain visible. Majority agreement and optional passes do not discharge an unresolved required mismatch. |
| **CPU-QI9 — Evidence availability** | Missing, failed, unavailable, incompatible or incomplete evidence cannot satisfy a required qualification obligation. |
| **CPU-QI10 — Historical integrity** | Historical evidence retains its original identity, outcomes and limitations. Source applicability and present qualification are separate conclusions. |
| **CPU-QI11 — Support expansion** | New or materially expanded instruction support requires applicable evidence for every required obligation before the expansion is accepted. A semantic change identifies affected existing obligations. |
| **CPU-QI12 — Incremental adoption** | Existing debt stays visible without blocking unrelated changes. A structural check, smoke test or fixture count cannot turn that debt into qualification. |

## Association model and ownership

A **form claim** identifies the supported behavior and conditions. Its
**obligations** describe what must be correct. A **case association** identifies
which of those effects an existing case actually observes. Evidence from a named
producer/configuration can discharge an obligation only after the owning
validator establishes integrity and the applicability requirements are met.
Several cases may contribute to one obligation, and one case may observe several
obligations. Neither relationship requires copying the case definition.

The inventory keeps a claim's `kind` visible in its report:

| Kind | What a qualified result establishes |
| --- | --- |
| `instruction` | The declared architectural form's reviewed obligations, within its restrictions and evidence scope. |
| `sequence` | The declared dependency or transition behavior of the sequence; no automatic qualification of each participating instruction. |
| `observation` | Only the exact bounded projection named by the claim, such as a fixture's returned flag bits; no complete instruction-form qualification. |

The same status word has the scope of the named claim. An observation claim can
be complete while its enclosing instruction form retains unresolved effects.
Scope and kind must accompany the status; reporting only “ADD qualified” would
lose that distinction.

### Bounded architectural form identity

Stable, reviewable form IDs name architectural claims rather than LLVM opcode
numbers. The claim records ISA/mode, operation, operand roles/form, widths,
encoding restrictions, addressing class, required features, execution context,
preconditions and admission restrictions. The record may link to production
selectors as evidence of admission; it never replaces them.

For example, a byte register-register ADD claim must account for x86-64 long
mode, the selected byte-register encoding class, initialized operand bits and
the admitted leaf/proof context. An AH encoding and a REX byte-register encoding
cannot be treated as interchangeable merely because they use the same arithmetic
helper. A restricted evidence set can deliberately select one class.

Register assignments and immediates need not each receive a form ID when their
equivalence is justified. The review must identify the common semantic path,
parameter coverage and separate decoding or preservation obligations. Width,
sign extension, addressing, fault, prefix, feature or execution-context changes
that alter those obligations require a distinct or explicitly expanded claim.

### Semantic obligations

Obligations have stable identities that are globally unique within the bounded
inventory, independent of case names. A case association's obligation references
must still belong to its enclosing form; global uniqueness does not authorize
evidence sharing across form boundaries.
Review the applicable destination result, parent-register preservation,
non-destination preservation, defined/preserved flags, memory extent and bytes,
control-flow outcome, faults, partial commitment and architectural-state or
transition preservation. Keep guest rules, valid LLVM lowering and native
preservation distinguishable in the required observations/configurations.

| Classification | Meaning and consequence |
| --- | --- |
| `required` | The declared form needs the effect established. Missing evidence blocks complete qualification. |
| `non-applicable` | The effect does not arise within the declared scope. An explicit source/scope justification is mandatory; this is not a remedy for a failed observation. |
| `deferred` | The effect is known but its observer or implementation belongs to named future work. It remains visible and cannot be counted as satisfied. |
| `unresolved` | Applicability, semantics or sufficient evidence has not been settled. It cannot be counted as satisfied. |

Marking an applicable requirement deferred does not make a broad claim complete.
Narrowing a claim to exclude the effect is an intentional contract change, with
the same review obligations as removing coverage. Source-backed undefinedness is
input-dependent: a flag can be defined for one count and undefined for another.

### Case association and evidence owners

An association names the stable existing case or fixture, its form, the exact
observations it supplies, required target/reference configurations, applicable
reference mechanisms, comparison policy and evidence limitations. Executing an
instruction within a fixture does not establish its complete semantics.

An association also declares whether that case is mandatory. For each required
obligation/configuration, every mandatory associated case must supply applicable
passing evidence. Several mandatory cases therefore compose conjunctively, not
as alternatives from which the reporter selects a convenient pass. An optional
case can strengthen the evidence but cannot fill a missing mandatory case or
configuration. An applicable contradictory optional observation remains visible
and prevents a successful claim.

Keep authoritative data with its existing owner:

| Fact | Owner |
| --- | --- |
| Accepted encodings and conditions | Production selectors, recovery and proofs |
| Inputs, expected values and comparison policy | Existing case or fixture definition |
| Execution stages, artifacts and actual outcomes | Existing producer receipts and evidence validators |
| Form scope, obligations and case-to-observation relationship | Bounded qualification association |
| Current qualification result | Deterministic derivation from the above, never a hand-maintained success field |
| Historical 49-category audit and unknown remainder | Original CPU.3a support inventory |

[`qualification-associations.json`](../tests/differential/qualification-associations.json)
is a narrow companion to existing test manifests. Their
executable source/expected-stream contract is retained. The companion supplies
obligations and observation relationships that those manifests do not represent;
it does not copy expected streams, scalar values or captured results. Production
compilation has no dependency on the qualification tool or research code.

### Reviewed ordinary observation contracts

A stable case ID does not prove that the current fixture still observes the
effects associated with it. Each ordinary association therefore references a
reviewed, versioned observation contract in the same companion document. Several
form associations can reuse one contract. The case owner continues to own its
implementation, inputs, expectations and execution receipts.

| Identity | Reviewed binding |
| --- | --- |
| Fixture | Existing stable case ID and source-content digests |
| Shared projection and initialization | Relevant assembly helpers and the observer/harness implementation |
| Manifest | Existing manifest path and exact content digest |
| Enabled configuration | Digests of the selected case-owned Debug/Release definitions |
| Input contract | Digest of the existing manifest's argument declaration; no copied vectors |
| Comparison | Exact comparison-policy identity and source identities of its implementation |
| Semantic scope | Reviewed observation names, boundary, limitations and source-scope rationale |

The initial consumers are `arithmetic/flag_add` (six ADD flag projections)
and `arithmetic/shift_dword` (SHR result plus four flag projections). CPU.3c adds
five exact `arithmetic/observe_*` cases for ADD CL,DL, MOV AH/AX/EAX aliases and
SHR EAX,CL. They use multiple ordinary scalar projections with declared identical
initial state to observe complete destination/source registers, initialized R8
and applicable arithmetic flags. Dynamic SHR AF/OF and full-state preservation
remain unresolved. [Scope and evidence](research/cpu3c-implementation.md)

CPU.3d adds six `arithmetic/sequence_*` ordinary cases with 200 ordered scalar
projections per execution configuration. Their `kind: sequence` claims identify
exact dependencies, complete input matrices and projection boundaries. Alias
composition, carry/borrow, preserved flags, dynamic shifts, joins and a bounded
stack/internal-call sequence remain separate from full certification of their
participating instructions. Both fixture configurations, both target IR variants
and matching Wine references are required. Existing instruction-form debt and
fresh v3 CPU.3c capture requirements remain.
[Scope, controls and evidence](research/cpu3d-implementation.md)

CPU.3e adds five bounded managed observation/sequence claims through the existing
`guest_process` owner. Raw receipts retain the exact input matrix, baseline/O2
commands, tagged outcomes, selected private byte/progress observations and an
independent reference. Native Dev/Sanitize results require their existing hosted
producer binding. Unsupported crossing rejection qualifies rejection only;
successful MEM.2b loads, MEM.3 retry and unavailable terminal state remain
separate blocked obligations. The original thirteen named selections and fresh
v3 requirements are preserved. [Scope and evidence](research/cpu3e-implementation.md)

The shared
assembly file is bound in full so changes to its initialization and projection
macros cannot escape a top-level-function-only check. Other relevant helpers
are explicitly listed in each contract. This is a conservative source scope,
not an inferred dependency graph. Unrelated case definitions need no duplicate
entry, input list or expected result in the qualification companion.

The report compares those identities with the existing case owners. Any change
identifies the reviewed and current values and requires reassessment. Fresh
successful execution against changed code does not satisfy the old observation
contract: current qualification becomes `stale`, with the execution outcome and
observation-contract applicability retained separately. A changed source is not
an instruction correctness defect. Already established failures and incompatible
identities remain visible and cannot become a pass through reassessment.

An intentional update adds a replacement contract version, retains the previous
version unchanged, updates the applicable associations, and records the exact
previous/replacement IDs and digests plus the reason in the reviewed baseline.
Initial adoption has an explicit absent previous identity. The affected
per-form baseline digests change too. Updating current digests alone does not
establish review: comparison with the reviewed Git base rejects an unrecorded
transition or a rewritten old contract. The explicit record is a request for
maintainer review, not automated certification that approval occurred. Fresh
execution under every required configuration remains necessary after the update.

## Admission and qualification accounting

Admission and qualification are independent dimensions. Preserve admission
classifications `recognized`, `admitted`, `restricted`, `unsupported` and
`unknown`, including the basis for each claim. A restricted admitted form can
have partial or stale evidence. A successful rejection case confirms an
unsupported boundary; it cannot qualify the rejected form's execution semantics.

Per-obligation/configuration outcomes are authoritative for the report. The
form-level result summarizes them without removing rows or merging historical
and present outcomes.

| Qualification status | Meaning |
| --- | --- |
| `qualified` | Every applicable required obligation/configuration has compatible, applicable passing evidence; all required observations/references are present and no required conflict remains. |
| `partial` | Some applicable obligations have passing evidence but other obligations or configurations are incomplete. |
| `unqualified` | Required evidence has not been established. |
| `failed` | Required applicable evidence establishes a mismatch or failed required stage. |
| `unavailable` | Required execution or reference evidence could not be obtained; the reason remains visible. |
| `stale` | Previously usable evidence requires reassessment because an applicable identity or contract changed. This does not establish a semantic regression. |
| `unknown` | The investigation has not established the obligations or evidence needed for the claim. |

Derivation is deterministic and conservative. A claim with no established
required obligations is `unknown`; vacuous completeness cannot qualify it.
Otherwise a claim becomes `qualified` only when every required cell passes,
including the required baseline/O2/reference cells, with no unresolved or
deferred obligation. For incomplete claims the summary precedence is `failed`,
`stale`, `unavailable`, `partial`, `unqualified`, then `unknown`. Historical
qualification is derived separately from current applicability. The report keeps
every row and reason, so a stale summary does not conceal missing observations.

Reject inconsistent asserted success, incompatible producers/references,
associations outside case observation scope and unsupported forms promoted to
qualified. Required failed evidence or reference disagreement cannot be outvoted
by passing evidence. Missing rows, observations or provenance remain incomplete;
optional evidence cannot fill a mandatory row. A historical mismatch remains a
historical failure even if current applicability is stale; a source change alone
does not establish a current semantic failure.

Complete evidence also requires a complete reviewed claim scope. Automation
cannot infer every required architectural effect from an instruction name. A
`qualified` result therefore means complete *within the explicit reviewed
contract*, not correctness across all encodings, inputs or execution contexts.

### Ordinary failures and unavailable evidence

`coverage_report.py` remains the sole owner of ordinary execution validation.
It retains structured negative facts at the point where it establishes them,
alongside its original errors and case diagnostics. The qualification adapter
consumes that fresh in-memory result; it neither reopens a second evidence
format nor infers outcomes from error-message wording.

| Owner evidence | Qualification treatment |
| --- | --- |
| Validated semantic mismatch | `failed` for the established case/execution variant |
| Validated failure of a required stage | `failed` at the scope established by the owner |
| Missing reference or producer; skipped or unexecuted stage | `unavailable` |
| Contradictory producer, reference or artifact identity | `incompatible` evidence; cannot satisfy a claim |
| Failure with no independent baseline/O2 attribution | Retain the broader producer/build/case failure; keep unestablished variant outcomes unavailable |
| Passing case within a failed overall owner gate | No positive ordinary qualification imported |

A producer or build failure is not duplicated as an independently observed
failure of every variant or flag. Conversely, an established variant mismatch
is not reduced to missing evidence. The report preserves broad owner outcomes,
configuration outcomes and original failure details together. An applicable
broader required failure makes the form summary `failed`, while unestablished
baseline/O2 outcomes remain `unavailable`; the association's `owner_outcomes`
records the scope that caused the form to fail.
An incompatible cell is retained as such even where the existing form summary
uses `failed` to express that complete qualification is blocked.

### Independent reference and native prerequisites

CPU-QI6–CPU-QI10 also apply when a reference finishes before native preparation.
Validated guest provenance remains mandatory for both paths. Reference-specific
applicability is checked independently of target producer, tool, compiler, SDK
and harness success. A valid native setup failure retains its actual operation
or command evidence and its completed prerequisites; downstream native work
remains unattempted. Passing reference observations cannot satisfy those missing
target requirements. Contradictory records and unsupported downstream execution
are rejected by the existing receipt owner before accounting.

Fresh CPU.3c.1 records bind the actual `llvm-mc`, `lld-link`, `opt` and `llc`
identities and version queries to their respective stages and the required
LLVM 23.1.5 profile. A preparation tool's version cannot establish the version
of a separately selected optimizer or code generator. Baseline and O2 pipeline
bindings remain distinct. Supplementary Linux evidence must bind symbol
extents, exact body bytes and the selected ABI bridge to the prepared specimen.
Optional unavailability does not add a required configuration, while an actual
contradictory observation remains visible.

The existing pilot distinguishes fresh v3 records from the frozen v1/v2
contracts. New requirements do not reconstruct missing historical operations
or upgrade an older receipt. CPU.3c.2 resolves contract eligibility from reviewed
producer source fingerprints before schema dispatch; matching input/receipt
labels alone cannot select a historical policy. The current hosted independent
acceptance path explicitly requires v3, separately from historical validity and
current source applicability. Unknown producer contracts supply no positive
qualification. See the
[CPU.3c.1 prerequisite and version contract](research/cpu3c-reference-independence.md#cpu3c1-independent-prerequisite-validation)
for the bounded implementation and historical limitations. No new instruction
claim, observation scope or architectural decision is introduced by this correction.

## Historical evidence and present applicability

Follow the existing [evidence revision contract](research/evidence-revisions.md).
Historical integrity checks recorded Git objects and original producer contracts.
Applicability compares the declared source identities with a named target
revision. Requalification produces a new retained observation. These operations
answer different questions and remain separately inspectable.

| Event | Required treatment |
| --- | --- |
| Historical sources and original receipt are internally consistent | Retain the historical result at its original producer/configuration. |
| Required Git objects, provenance or execution records are missing | Report incomplete evidence; never substitute today's files. |
| A relevant source identity differs | Report reassessment required and list the changed scope. Preserve the historical pass or failure. |
| Sources match but the host, toolchain, reference or comparison contract is incompatible | Reject applicability to that claim; source identity alone is insufficient. |
| A new qualified observation supersedes stale applicability | Retain both observations and their relationship; do not relabel the old capture. |

Initial scopes are conservative and explicit. Reassess after changes to
instruction admission or operand decoding; semantic helpers and architectural
proof transfer; register/flag lowering; relevant runtime memory helpers;
ABI/execution-state contracts; reference implementation/configuration;
LLVM version, IR pipeline or code-generation settings; case initialization or
comparison policy; and instrumentation/observation boundaries. Shared helpers can
affect several forms. A broad source scope is preferable to a falsely precise
dependency claim. CPU.3b introduces no automatic dependency graph.

Source changes establish a need for reassessment, not a defect. A maintainer may
review a scope change with explicit rationale, or require fresh execution under
the affected configurations. Changing the scope cannot silently convert an old
observation into new execution evidence. Unavailable generated binary payloads,
finite hosted artifact retention and limitations of the original instrumentation
remain visible even when retained receipt validation passes.

The original pilot's source scope includes the complete `tests` tree and its
build configuration. CPU.3b adds test infrastructure inside that scope, so a
comparison with the CPU.3b implementation reports changed applicability even
though the 39 instruction-support files are unchanged. Keep that conservative
`stale` result. The historical observations remain passing within their original
scope; the enclosing form contracts still have missing effects. A tooling-only
change is not evidence of a semantic regression, and this task does not silently
narrow the original scope to avoid reassessment.

CPU.3b also declares a conservative **additional applicability scope**:
`.github`, `tools`, `requirements-build.txt` and `conan`. These cover LLVM
installation, runner policy, producer instrumentation, compiler/dependency
profiles and the pinned Unicorn dependency that
the original receipt's production-tree scope does not fully capture. Compare
their Git identities at each original producer revision with the selected target
using the existing history helper. Keep this additional assessment distinct from
the receipt's original source-scope result. It changes no receipt, original
source list or historical qualification claim. Any changed identity makes current
applicability stale; unavailable historical objects leave it incomplete.

## Initial bounded associations

The seven original probes retain their exact bytes, inputs, producers and
comparison policies. Their observations are the following, as defined by the
[pilot](research/guest-instruction-qualification/README.md#claims-and-case-selection).
The association does not rewrite its receipts, capture ledger, expected values,
negative controls or the 49-category support inventory.

| Existing case | Observation supplied | Obligations it does not establish |
| --- | --- | --- |
| `cpuq_add8` | Byte result and projected CF/PF/AF/ZF/SF/OF, including the projection's fixed bits | Upper destination bits, all other registers, additional byte-register encodings and full state preservation |
| `cpuq_alias8` | AH write and preserved bits of its containing RAX | Other register aliases, other registers and all preserved flags |
| `cpuq_alias16` | AX write and preserved bits of its containing RAX | Other register assignments, other registers and all preserved flags |
| `cpuq_alias32` | EAX write and zero extension into RAX | Other register assignments, other registers and all preserved flags |
| `cpuq_shift32` | Dword SHR result and declared CF/PF/ZF/SF projections at the original raw counts | AF/OF where applicable, unrelated register preservation and additional encoding classes |
| `cpuq_sequence` | CMP carry conveyed through MOV/LEA to JB and the selected return value | Independent complete qualification of CMP, MOV, LEA, JB or the projection helpers |
| `cpuq_memory` | Eight-byte stack-slot readback after a two-byte overlapping write | Native store occurrence, full write/read sets, untouched regions, faults and partial commitment |

SHR count-zero preservation and count-one OF are genuine obligations even though
the original projection omits AF/OF. The pilot's O2 stack operations can disappear
into a scalar result; readback equivalence cannot certify a native write event.
LAHF's required long-mode capability is a declared pilot restriction; completed
execution does not establish general guest feature advertisement.

The selected pilot configurations remain distinct: Forge baseline ARM64, Forge
O2 ARM64, Unicorn x64, native Windows x64 and supplementary native Linux x64.
Linux supplies ordinary integer reference observations only; it does not qualify
Windows platform behavior or another Forge host. Existing production regression
cases can participate through their existing identities and actual observation
scope. A case definition with no applicable retained execution evidence is an
association and visible gap, not a newly observed pass.

The initial ordinary-case associations reuse `arithmetic/flag_add` and
`arithmetic/shift_dword` from the existing manifests. Their inputs, expected
streams and fixture source remain there. The standalone qualification CLI has no
ordinary-artifact importer and reports their execution evidence as missing. The
existing hosted regression validator can supply freshly validated ordinary
baseline/O2/Wine evidence to the association report through an in-memory bridge.
That is an additional consumer of its verified outcomes, not a second validator
or a trusted summary-file import. Neither an enabled manifest nor a CI job's
success alone manufactures qualification evidence. An admission-restriction case
establishes only its declared rejection boundary, never positive semantics for
the rejected neighboring form.

The two ordinary entries have `kind: observation` and deliberately bounded scopes:

| Observation claim | Complete declared projection |
| --- | --- |
| `x86-64.observation.differential-flag-add` | The original `flag_add` fixture's six projected ADD arithmetic flags. It does not return the ADD destination byte. |
| `x86-64.observation.differential-shift-dword` | The original `shift_dword` fixture's SHR result and CF/PF/ZF/SF projections, with its own initialized inputs and comparison policy. |

For these two claims, complete instruction-state qualification is explicitly
non-applicable to the projection's scope; the enclosing ADD and SHR claims
separately retain their preservation, definedness and other unresolved
obligations. Successful, applicable Debug/Release baseline, O2 and Wine evidence
can therefore derive `qualified` for both observation claims. That is a real
ordinary-evidence positive path, without narrowing or promoting the enclosing
instruction forms. The default standalone historical report has no ordinary
artifact input and cannot produce those passes. At CPU.3b the seven pilot claims
remain historically partial and currently stale under the declared source
scopes. None of these outcomes promotes any historical audit category.

The [historical audit](research/guest-instruction-qualification/support-inventory.json)
contains 49 bounded selector/behavior categories and an explicit unknown
remainder. Its whole-category qualification statuses remain historical and
unknown. Narrow claims do not promote an enclosing category. Reports must not
compute an overall x64 certification percentage from this bounded inventory.

## CPU-D9: instruction-support PR acceptance gate

Every PR that adds or materially expands instruction support must provide a
reviewable acceptance record covering the following. A semantic change to an
existing instruction must also identify its affected existing obligations.

1. Forms added or changed: ISA/mode, encoding class, operand/address widths,
   prefixes/features, execution context and production admission paths.
2. Admission conditions, initialized state, proof requirements and restrictions,
   including unsupported neighboring forms and their negative cases.
3. Applicable architectural obligations and justified non-applicable effects.
4. Existing or new case identities and the observations each actually supplies.
5. Required baseline, optimized and reference configurations, exact oracle scope,
   independence and comparison/definedness policy.
6. Actual applicable evidence and stage/comparison outcomes, including unresolved
   disagreements, unavailable runs and missing observations.
7. Updated associations and reviewed coverage obligations, with an explicit
   explanation of any removal, narrowing or weakening.

Implementing the instruction, producing valid LLVM IR or launching a program is
insufficient to declare the expansion supported. Required semantic evidence must
accompany it. Existing evidence may be reused when applicable to the complete
claim. Missing required evidence blocks the expansion; a separate experimental
path must stay explicitly isolated from supported admission. Existing gaps do
not block unrelated changes and cannot justify extending a gap to new support.

Use the existing hosted regression gate's repeatable `--require-qualified FORM_ID`
acceptance check for each
changed form whose support is being expanded. It fails unless that named claim's
current evidence derives `qualified`; the option is repeatable. This targets the
requested expansion without imposing qualification of the entire existing
inventory. Select the claim that describes the requested support: a qualified
`observation` entry cannot substitute for the enclosing `instruction` claim.
Passing that check still requires the semantic review below. The supported
selection mechanism is the explicit argument list in the `regression-gate`
invocation of `coverage_report.py` in [the CI workflow](../.github/workflows/ci.yml).
Add every affected **instruction-form ID** to that list in the support PR and
describe those selections in its acceptance record. Merely retaining the two
passing `observation` selections does not accept new instruction support.
Selection is visible in the PR, and an unknown or unsatisfied explicitly selected
ID cannot be silently omitted. Semantic review identifies all affected forms;
there is no automatic instruction-support-change detector.

### Automated enforcement and maintainer review

| Automated validation | Maintainer judgment |
| --- | --- |
| Unique form/obligation IDs, known cases and obligations, explicit non-applicability reasons | Whether the architectural identity and restrictions truthfully describe admission |
| Associations remain within declared case observations | Whether the required architectural obligations and observation boundary are complete |
| Required configurations, references and producer compatibility are accounted for | Whether evidence sharing and the chosen reference independence are sufficient |
| Evidence-derived outcomes preserve failure, unavailability and staleness | Whether exclusions and definedness rules follow the ISA/profile |
| Reviewed associations, observation implementation identities and required observations/configurations cannot silently disappear | Whether an intentional scope change is justified and its effect on support is acceptable |
| Every explicitly selected hosted claim must pass with its exact identity and kind | Whether the PR selected every instruction form whose support it expands |

A passing structural validator establishes these mechanical relationships. It
does not automatically prove the judgments in the right-hand column. Review must
inspect the actual case, source and evidence rather than relying on a summary
status alone.

## Coverage changes and execution policy

Keep a small
[`qualification-baseline.json`](../tests/differential/qualification-baseline.json)
for the qualification contract, separate from the
existing executable/differential coverage baselines. It protects form
associations, required observations, configuration requirements, reference
strength, comparison policies and reviewed ordinary observation contracts. A removed form, weakened obligation or promoted
claim requires an explicit contract diff and maintainer review. Updating a local
baseline is not evidence that a change has been approved; preserve a comparison
with the reviewed base revision in the PR workflow.

The baseline follows the existing
[`CODEOWNERS`](../.github/CODEOWNERS) convention with `@ziflex` as its review
owner. This records responsibility for review; the validator does not certify
that approval occurred.

The baseline's `required_forms` records form IDs and their contract digests.
Every intentional change relative to an existing reviewed baseline, including
addition or removal, records the old and new contract digests and an explanation
in its per-form `changes` record (`from_sha256`, `to_sha256`, `reason`). An absent
side of an addition/removal is explicit. CPU.3b's initial adoption permits a base
revision that predates this file. Validation against the PR base catches
changes to both the association and local baseline that would otherwise conceal
a removal. The record makes a change reviewable; maintainer review decides
whether the change is acceptable.

The baseline also retains every reviewed observation-contract ID and digest,
its case and whether associations currently select it. `observation_changes`
records exact `from_id`, `from_sha256`, `to_id`, `to_sha256` and `reason` values
for the case. The previous version cannot be edited or removed. Including the
selected observation contract in each affected form's digest makes a fixture,
manifest, helper or comparison change reviewable even when the form, obligation,
case, association and enabled-configuration IDs are otherwise unchanged. A
changed fixture plus matching updated expected results and fresh execution still
requires this review transition. Old captures are never interpreted under the
replacement contract.

The baseline contains contract obligations and relationships, not expected values
or duplicated execution receipts. New forms and stronger requirements can be
added incrementally. Do not disable enabled cases, delete failed evidence or
weaken comparison policies merely to restore green checks.

Structural validation is hermetic and inexpensive. It must not require native
Windows or macOS execution, add a dedicated hosted native job or consume another
ordinary macOS allocation. Preserve the `differential` CTest identity, enabled
fixture baseline, independent producer responsibilities and `regression-gate`.
Native qualification uses existing producers, with baseline/O2 scopes stated
exactly. Measure added structural cost separately from builds, provisioning and
native campaigns. [Runner policy](testing.md#hosted-macos-runners)

Synthetic evidence used for accounting tests must be visibly test-only. Positive
controls demonstrate that a complete bounded contract derives `qualified`;
negative controls remove/corrupt required observations, configurations, references
and source applicability. A synthetic success never enters the real inventory.

## Developer inspection and validation

The developer tool is
[`tests/differential/qualification.py`](../tests/differential/qualification.py).
It reports declared forms and restrictions, obligations, associated case IDs,
claim kinds, required configuration outcomes, historical/current applicability,
missing observations, derived status and structural failures. Text and JSON carry the
same bounded inventory; neither reports a whole-ISA percentage.

From the repository root, inspect the association without replaying historical
evidence:

```sh
python3 -B tests/differential/qualification.py --structural-only
python3 -B tests/differential/qualification.py --structural-only --format json
python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main
python3 -B tests/differential/test_qualification.py
python3 -B tests/differential/test_qualification_evidence.py
```

`--structural-only` validates current case/catalog identities, observation scope,
comparison policies, configuration accounting and the reviewed baseline. It
labels historical execution evidence as not validated and cannot promote a form
from a receipt it has not checked. Hermetic structural tests and this mode run
inside existing verification jobs. Hosted base comparison uses the existing
`FORGE_STYLE_BASE` base revision. No new native job or historical Git download is
required for this mode.

The default mode additionally loads the retained CPU.3a capture ledger through
its existing `validate_evidence.validate` implementation. It preserves the
original producer and execution/artifact checks instead of implementing a second
general execution validator. It needs the historical Git objects named by those
records. Fetch them explicitly when they are absent, then inspect the complete
historical/current report:

```sh
git fetch origin refs/pull/65/head:refs/remotes/origin/cpu3a-evidence
python3 -B tests/differential/qualification.py
python3 -B tests/differential/qualification.py --format json
python3 -B tests/differential/qualification.py --target HEAD --format json
```

`--target` selects the Git revision for source applicability and defaults to
`HEAD`. When the selected target is the current HEAD, relevant staged, unstaged,
removed and untracked working files also trigger reassessment. A historical
target is compared with its own committed sources, without borrowing unrelated
working-tree changes.

Missing history remains incomplete evidence. A successful structural invocation
is not a claim that all inventory forms are qualified. Ordinary cases without
retained receipts remain evidence gaps in either mode. The report's failures,
missing requirements and historical applicability are intended for the CPU-D9
review, alongside existing native/differential stage receipts.

Ordinary inventory inspection returns zero when validation completed; a valid
inventory can still contain partial, unqualified or stale claims. Structural
contradictions return one, and incomplete full-history evidence returns two.
This separation lets CI
enforce the contract without disguising existing debt or freezing unrelated work.

For an explicit support-expansion check, replace `FORM_ID` with the stable claim
identity declared by the PR and repeat the option for each affected claim:

```sh
python3 -B tests/differential/qualification.py --require-qualified FORM_ID
```

This mode additionally returns failure unless every named claim's current status
is `qualified`. Unknown IDs fail. Structural-only mode cannot supply passing
execution evidence and therefore cannot satisfy this acceptance check. The
initial `x86-64.add.r8-r8.low-byte.leaf` claim intentionally fails it: its
historical form qualification is partial, and its current pilot evidence requires
reassessment. Neither the ordinary inventory report's zero exit nor a historical
scalar pass bypasses that result.

### Existing hosted evidence producer

After validating the existing hosted producer identities, stage receipts,
artifacts and comparisons, `coverage_report.py` can also write a qualification
report from that same in-memory result:

```sh
python3 -B tests/differential/coverage_report.py --jobs "$JOBS" \
  --qualification-report build/differential/coverage/qualification.json \
  --require-qualified x86-64.observation.differential-flag-add \
  --require-qualified x86-64.observation.differential-shift-dword
```

`JOBS` is the existing GitHub `needs` context consumed by the regression gate;
the command uses its ordinary downloaded evidence and environment. It is not a
standalone replacement for running those producers. The bridge accounts for
the selected ordinary cases' Debug and Release baseline, O2 and Wine
configurations through their original observation and comparison policies.
Passing rows require a complete successful hosted evidence validation bound to
the exact clean revision and an applicable reviewed observation contract. An
incomplete or failed owner result supplies no passing qualification rows and
keeps validated failures, incompatibilities and unavailable evidence distinct at
their established scopes.
It does not read an asserted pass from a previous qualification or coverage JSON
file. The ordinary case owners continue to define all inputs, expectations,
producer responsibilities and evidence validation.

The hosted bridge uses the structural pilot catalog and explicitly leaves
historical CPU.3a execution evidence unvalidated. It can qualify only claims
whose actual mandatory ordinary evidence is sufficient; it cannot borrow a pilot
pass, remove the enclosing instruction's unresolved obligations or use an
optional ordinary case to replace a mandatory pilot case. The standalone full
pilot report and hosted ordinary report therefore have different evidence scopes
that remain explicit in their output.

When all required ordinary rows pass, the two bounded `observation` claims above
derive `qualified`. The enclosing ADD and SHR `instruction` claims remain
unqualified in that hosted report: their mandatory pilot evidence was not
validated there and their broader effects remain unresolved. Keep the complete
projection claims' exact scope instead of silently broadening them to force a
`partial` status.

The existing `regression-gate` selects those two exact observation claims and
uploads both reports in the same regression-coverage artifact directory. Use
additional repeatable arguments for instruction-form claims required by a support
PR. The hosted path calls the same `require_qualified()` implementation as the
standalone tool, using the coverage owner's freshly validated in-memory result.
It rejects unknown, unsupported/not-admitted, partial, unqualified, failed,
unavailable, stale and incompatible required claims. An ordinary coverage pass
cannot compensate for an unsatisfied named qualification requirement.

Both JSON reports retain the requested IDs, each claim's kind and derived
obligation/configuration outcomes, and the exact acceptance failures. Coverage
retains `ordinary_gate` separately from the final gate result. A named acceptance
failure returns a failing exit status after writing the ordinary coverage and
qualification diagnostics. Selecting claims without `--qualification-report`
still writes the default `build/differential/coverage/qualification.json`; there
is no report-file import option. The hosted review compares the qualification
baseline with the existing `FORGE_STYLE_BASE` revision.

No additional native job,
macOS allocation or comparison run is introduced. Default standalone inspection
continues to show missing ordinary evidence because it does not accept local
ordinary artifacts or previously exported summaries.

The [CPU.3b implementation report](instruction-qualification-implementation.md)
records the exact baseline, decisions, validation commands and results, measured
costs, self-review and remaining limitations.

## Follow-up boundaries

CPU.3c owns independent reference execution after target failure, deterministic
reference reset and selected missing observations. CPU.3d extends bounded
instruction sequences and LLVM regression coverage. CPU.3e consumes accepted
fault/event/retry contracts with MEM and EXEC. The
[CPU.3f pilot](research/cpu3f-scalability/README.md) implements bounded generated
campaigns with exact inputs, fresh references, independent baseline/O2 records,
failure replay and measured cost tiers. Its new domains remain supplemental;
adoption into reviewed observations requires the existing transition mechanism. These
tasks extend the current owners; CPU.3b is not a prerequisite universal framework.

<a id="int2-proposed-reporting-precision"></a>
<a id="int2-reporting-precision"></a>

## INT.2 accepted reporting precision

**Accepted on December 9, 2026 (EST), within INT2-D09/D10's documented scopes
and exclusions; INT-R009/R011.** The
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
supersedes only the pending reporting/investigation status in the
[prepared amendment](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/instruction-qualification.md#int2-proposed-reporting-precision).
CPU-D9, association ownership, observed form scopes, predecessor contracts,
reviewed transitions and all existing gates remain unchanged. The accepted
cross-owner vocabulary is documented in the existing
[evidence contract](research/evidence-revisions.md#int2-accepted-cross-owner-reporting-and-restoration-contract).
It does not create a second instruction qualification authority, qualify a new
claim or authorize dependency narrowing.

Keep implementation admission, observation/sequence claims, instruction-form
claims and application claims distinct. A passed named projection does not
qualify all effects or encodings admitted by a selector. Historical support
inventories and supplemental Linux/randomized campaigns cannot stand in for
required macOS ARM64/reference configurations. Source-current structural
associations alone consume no execution evidence.

INT.2 records exact completed-run producer identities, thirteen ordinary and
five managed selections, environment applicability and outstanding obligations in
[qualification reconciliation](research/architecture-integration/int2/qualification-reconciliation.md).
That analytical record never rebinds earlier observations to later revisions.
A new CI.4c observation contract retains its predecessor and requires applicable
execution; unchanged production code does not erase observer/build changes.

Observe contract-transition fan-out and review/runner cost before revising
source scopes. Shared immutable identities or derived indices may reduce
storage duplication without reducing the dependency set. A narrower recipe/
fixture boundary must retain every relevant semantic, observer, compiler,
configuration and build dependency and pass relevant-change controls before
separate owner approval. D10 accepts investigation, not removal or narrowing of
current dependencies. No registry migration, validator or CI-gate change is made
here; required execution and any consumer-specific implementation remain open.

## A1.CPU.2 qualified exact memory operands

The [A1.CPU.2 implementation and acceptance records](research/application-workloads/a1-cpu2/README.md)
establish five exact instruction claims: `AND32mi`, `CMP32mr`, `CMP32mi`,
`CMP64mi32` and `OR32rm`. Each requires its own ordinary semantic observations
and managed-memory obligations. The ordinary hosted gate reopens both existing
evidence owners and explicitly selects all five instruction IDs. Native Windows
uses the shared integer reference owner; managed reference v3 retains v1/v2
interpretation and adds attributable effects for these forms. Missing either owner
blocks qualification.

The [original transition inventory](research/application-workloads/a1-cpu2/contract-transitions.json)
retains all historical objects and adds nineteen approved source-bound successors
and ten new observation contracts. The separately approved
[follow-up inventory](research/application-workloads/a1-cpu2/followup-transitions.json)
adds ten immutable managed successors for two regression-test source corrections.
All 353 objects remain preserved. The
[second ordinary run](research/application-workloads/a1-cpu2/second-qualification.md)
failed when Sanitize `guest_process` reached its unchanged 120-second watchdog.
The missing producer receipt and Debug differential execution left all five
instruction claims unknown in that run. Passing raw observations did not override
the failure, which remains retained unchanged.

The maintainer-triggered [third ordinary run](research/application-workloads/a1-cpu2/qualification.md)
qualified all five exact instruction claims on producer
`290427658748eb547a7c3d1cd7c9d675f8d0250a`, along with IMUL, the thirteen prior
ordinary claims and five prior managed claims. Each new form has ten required
obligations and 68 passing configuration cells. Dev and Sanitize CTest passed
86/86, including the unchanged process-test watchdog, and required Debug/Release
baseline/O2 and independent reference evidence passed. The maintainer merge changed
only research documentation; all observation source bindings and approved objects
are unchanged. Frozen workload classifier closure and verified ARM64 lowering
remain separate from application qualification, which is not claimed.
