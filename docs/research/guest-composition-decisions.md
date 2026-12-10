# Guest composition architectural decision ledger (ARCH.2 / ARCH.3)

## Status and interpretation

**ARCH2-D01–ARCH2-D18 are accepted with their original scope, conditions,
limitations and deferred requirements.** The explicit maintainer instruction
recorded below establishes acceptance; the merge alone does not. Their original
reasoning was written against main 9860bc2bac5a7536ffa863abd8b00b4685ccf24b.

**ARCH3-D01–ARCH3-D12 are recommendations awaiting architectural acceptance.**
They reconcile source at 49405676941d95289b7e6fd7d3993eed2519ae0f and the exact
pending heads in the [inventory](guest-composition-inventory.md). They do not
adopt another track's proposals or claim new experimental qualification. The
canonical explanation and ARCH.4 specification remain in
[Guest machine, platform and ABI composition](../guest-architecture.md).

## Architectural acceptance record

| Decision set | Recorded disposition and authority | Conditions retained |
| --- | --- | --- |
| ARCH.1 D-A1–D-A8 | **Accepted.** Maintainer-supplied ARCH.3 assignment, December 8, 2026, section 3: “Record maintainer acceptance of” these eight decisions. | Wide internal carrier; machine arithmetic versus checked extents; D-P1 timing; common memory/lifetime owners; explicit second-profile compatibility; ABI-specific stacks/providers; consumer-triggered materialization. No x86 support or new ABI is implied. |
| ARCH.2 ARCH2-D01–ARCH2-D18 | **Accepted.** Same explicit assignment and section, naming all eighteen decisions. | Independent guest/native dimensions; one selection authority; per-boundary ABI; memory/execution ownership; CPU-D9; RTP/HOST/BUILD responsibilities; legacy artifacts and staged consumer-driven integration. |
| ARCH.3 ARCH3-D01–ARCH3-D12 | **Proposed, pending explicit acceptance.** This task prepares a reviewable recommendation. | No production changes. ARCH.4 is conditional on the relevant accepted HOST seam and preservation qualification. |
| Other tracks | **Unchanged.** Adoption remains with their explicit owner records. | In particular, RTP A1–A11 and MEM/CPU adopted contracts remain adopted; unresolved RTP P decisions, IO.2a, BUILD research and pending HOST/EXEC/CONC/PATCH/REC decisions do not become accepted through ARCH. |

The instruction is the uploaded task **“ARCH.3 — Cross-track architecture
reconciliation and current-profile integration”**, section 3, received in this
work session. Its original bytes have SHA-256
8c3fbbe504110f445ecef849155bfea85525bde0e509716a903cda2a2b033b23.
This records task authorization; it does not assert that a GitHub APPROVED review
was submitted. The unchanged original decision text remains available at
[ARCH.1 reviewed head][A1HEAD] and [ARCH.2 reviewed head][A2HEAD].

The assignment expressly makes ARCH.3 a reconciliation/specification task and
reserves code for ARCH.4. That is the current sequencing of ARCH2-D18's narrow
integration direction, not an expansion of its scope. ARCH.1 D-A8's original
“no implementation change required now” applies to its historical consumers;
the pending HOST producer/recovery handoff supplies the new concrete trigger
evaluated here. No address, memory, ABI or support decision is reopened.

The Scenario F wording is corrected consistently: additional host CPU
capabilities alone are compatible. Guest-visible exposure or instruction
admission that contradicts selected guest policy is the incompatible condition.
This clarifies ARCH2-D14 without advertising a feature or changing its ownership.

## Decision map

| ID | Question resolved | Canonical design section |
| --- | --- | --- |
| ARCH2-D01 | Guest machine identity and intrinsic properties | Identity and terminology |
| ARCH2-D02 | Execution mode and mixed-mode exclusion | Independent dimensions |
| ARCH2-D03 | Guest platform identity and policy ownership | Identity and component ownership |
| ARCH2-D04 | ABI families and per-boundary conventions | ABI scope and difficult boundaries |
| ARCH2-D05 | Format parsing versus loading semantics | Identity and validation lifecycle |
| ARCH2-D06 | Guest execution-profile composition | Composition and one source of truth |
| ARCH2-D07 | Host identity and capabilities | Separate HOST resolution |
| ARCH2-D08 | Configuration authority, projections and freezing | Authority and derived representations |
| ARCH2-D09 | Guest address arithmetic and memory authority | Address/data-model integration |
| ARCH2-D10 | Pointer, data-layout and serialization ownership | Widths and endianness |
| ARCH2-D11 | Execution state, stacks and exception responsibility | Component ownership and runtime lifecycle |
| ARCH2-D12 | Provider compatibility and adaptation | Runtime-provider composition |
| ARCH2-D13 | Compilation identity and reuse | Compilation, artifacts and reuse |
| ARCH2-D14 | Architectural feature ownership and exposure | Guest feature policy |
| ARCH2-D15 | Artifact compatibility and legacy interpretation | Artifact-format and runtime requirements |
| ARCH2-D16 | Validation, supported-composition recognition and discovery | Selection, compatibility and rejection |
| ARCH2-D17 | Extension mechanisms and abstraction thresholds | Ownership matrix and staged implementation |
| ARCH2-D18 | Acceptance, integration and ARCH.3 scope | Staged implementation and open questions |

## ARCH2-D01 — Guest machine identity

**Problem.** COFF machine metadata, an x86 decoder triple and Windows-named
runtime conventions currently describe different parts of one implicit target.
Treating any one as the architecture would merge ISA, platform, ABI and host.

**Recommendation.** Identify a guest machine family by its instruction semantics,
register model and architectural constraints. Pair it with an explicit valid
execution mode. Keep platform, ABI, format and native target as separate inputs.
Machine-owned address and exception rules stay in machine-specific lowering.

**Alternatives and tradeoffs.** One `WindowsX64` enum is convenient for today's
single target but cannot express independent host or ABI changes. A universal
ISA-neutral register/semantic engine would add a large unneeded abstraction.
Explicit existing specializations plus a bounded descriptive identity preserve
the current implementation and admit later extension without that framework.

**Evidence.** `Module`, `RecoveredFunctionGroup::Decoder`, the x86 lifting namespace and native
output are distinct current representations; see inventory ARCH-I01–ARCH-I18 and its source
ledger, [CPU.0](guest-cpu-architecture.md), and
[platform boundaries](../program-architecture.md#platform-and-transformation-boundaries).

**Consequences and dependencies.** CPU remains the instruction/qualification
owner; EXEC receives machine-state requirements; common memory sees normalized
addresses. No decoder or register-state refactor is authorized here.

**Remaining uncertainty.** The precise second machine/profile envelope needs a
concrete consumer and CPU qualification; no additional ISA is selected.

## ARCH2-D02 — Execution mode is explicit and constrained

**Problem.** An ISA family name alone does not determine decoding, available
register views, address calculation or stack return width.

**Recommendation.** Represent mode conceptually independently, but validate it as
part of a machine/mode pair. A future x86-32 profile and the current x86-64 profile
are distinct. Fix the pair for a process; mixed-mode execution is out of scope.
An instruction address-size override does not change that pair.

**Alternatives and tradeoffs.** Inferring mode from pointer width breaks the
separation between ABI and instruction semantics. Freely combinable mode enums
permit invalid states. A validated pair is small and explicit, but requires each
new pair to define exact restrictions.

**Evidence.** Current `RecoveredFunctionGroup::Decoder` selects a fixed x86-64 decoder;
[ARCH.1](guest-architecture-extensibility.md) separates architectural arithmetic
from the internal carrier and documents segment-limit uncertainty.

**Consequences and dependencies.** Frontend admission rejects unsupported pairs.
No runtime mode-switch API or mixed-mode stack bridge is implied. CPU and ABI
qualification are prerequisites for a new pair.

**Remaining uncertainty.** Exact protected-mode/segment restrictions for a future
Windows x86 guest require targeted independent observations.

## ARCH2-D03 — Reuse the platform-profile authority

**Problem.** Process, loader, address policy, service, filesystem and networking
semantics are Windows-specific today but are not properties of x86.

**Recommendation.** Use RTP's proposed `PlatformProfile` as the guest operating
environment authority within the guest composition. Platform semantics determine
what is observable; ABI layout implementations satisfy platform requirements under
machine constraints. Windows x86/x64 can share semantic implementations when
qualified, without sharing incompatible representations.

**Alternatives and tradeoffs.** A second ARCH Windows-profile catalogue would
duplicate RTP. Putting policy in core would violate its independence. Reusing the
existing owner avoids both but requires explicit cross-track acceptance because
RTP profiles remain proposed, not implemented.

**Evidence.** [RTP Windows profiles](../runtime-provider-architecture.md#windows-compatibility-profiles),
its accepted A8, [MEM D-P1](../guest-memory-architecture.md#reconciled-decisions),
and the existing Win32/core/Darwin source ownership.

**Consequences and dependencies.** Platform owns loading/service behavior and
policy selection; core enforces supplied data. IO retains family-specific resource
semantics. Platform name does not determine ABI or CRT family.

**Remaining uncertainty.** A named platform value still waits for an actual
consumer; its presence in this model does not create one.

## ARCH2-D04 — ABI family plus exact boundary contract

**Problem.** One global calling-convention label cannot describe every import,
callback, varargs path, aggregate or preserved register requirement.

**Recommendation.** Select a coherent process data model/ABI family and an admitted
set of concrete conventions. Typed import/native/callback adaptation refers to
its exact guest signature and convention through the owning analysis/catalogue.
Translated guest-to-guest and `RegisterState` boundaries retain their admitted
machine-state/effect/stack contract without a reconstructed source signature.
Distinguish guest call lowering from the host-native C signature; retain one native service-signature authority.

**Alternatives and tradeoffs.** A global convention underdescribes heterogeneous
calls. A general FFI/plugin system is premature. Explicit adapters are more work
per new boundary, but make widths, cleanup, preservation and effects reviewable.

**Evidence.** [Service catalogue](../../runtime/include/forge/service_signature.h)
uses fixed conventions and rejects unsupported categories; bounded callbacks and
`vfprintf`'s explicit guest argument-list buffer are separate implemented paths.
[Scenario B](guest-composition-scenarios.md) and its primary ABI sources explain
the future x86 distinction.

**Consequences and dependencies.** ABI adapters own marshalling/stack conventions;
CPU implements register effects; RTP owns binding and state-domain selection.
Unresolved aggregate, variadic or callback ABI requirements remain unsupported.

**Remaining uncertainty.** Exact x86 convention, layout and unwind support must be
selected and independently qualified per boundary, not inferred from export names.

## ARCH2-D05 — Format facts and platform loading are separate

**Problem.** The current PE component both parses structural records and applies
Windows startup restrictions. A format tag cannot prove loader or ABI support.

**Recommendation.** Format support owns bounded structural parsing and observed
metadata. Platform loading consumes those facts and owns placement, admission,
initialization and service requirements. PE32 and PE32+ are explicit format
variants constrained by the selected machine/ABI, not aliases for x86 and x64.

**Alternatives and tradeoffs.** Equating PE with Windows x64 hides genuine
constraints. Splitting the current component into a generic loader hierarchy now
adds machinery without a second consumer. Keep the decision boundary explicit
without requiring a file/class split.

**Evidence.** `ImageParser::ImageParser` enforces AMD64 and PE32+;
`ParsedImage::validateExecutableLayout` checks startup restrictions;
[PE and scenario evidence](guest-composition-scenarios.md) distinguishes format
records from their platform interpretation.

**Consequences and dependencies.** Another format or PE32 needs its own parser and
loader qualification. Current TLS/manifest/import/unwind admission stays intact.
RTP uses existing image facts and does not bypass them.

**Remaining uncertainty.** No PE32 or ELF loader design is attempted; each requires
a specific future input and task.

## ARCH2-D06 — Guest profile is composition, not a new manager

**Problem.** Consumers need a coherent guest interpretation, while independent
ISA/OS/ABI toggles can describe combinations no subsystem supports.

**Recommendation.** Define the conceptual `GuestExecutionProfile` as
machine/mode, the existing platform-profile reference, ABI/data-model requirements,
format compatibility, guest feature policy and execution requirements. Make its
selected instance a semantic member/projection of RTP's resolved compilation plan.
Keep the entry contract explicit.

**Alternatives and tradeoffs.** A Cartesian-product registry promises invalid
combinations. Repeating today's constants in every stage loses traceability.
A bounded semantic composition exposes compatibility obligations while allowing
single-valued identities to remain implicit until needed.

**Evidence.** [RTP plan](../runtime-provider-architecture.md#resolved-compilation-plan),
[ARCH.1](guest-architecture-extensibility.md), current `LiftRequest` and six
[scenario walkthroughs](guest-composition-scenarios.md).

**Consequences and dependencies.** The compiler selects one admitted composition;
subsystems consume minimal immutable views. No production registry, new object
hierarchy or second provider resolver follows from acceptance.

**Remaining uncertainty.** Concrete field/type choices depend on ARCH.3's first
consumer and final owner contracts.

## ARCH2-D07 — HOST remains the native target owner

**Problem.** Guest interpretation, the machine running the compiler, and the machine
running generated code can differ. Their identities are currently partly implicit.

**Recommendation.** Keep host execution identity outside the guest profile. HOST
resolves native ISA/mode, OS, ABI/layout, LLVM target, object/link/deployment
contracts and capabilities. The compilation plan references that immutable result;
ARCH contributes guest requirements without defining a competing native schema.

**Alternatives and tradeoffs.** Deriving native identity from guest ISA breaks
cross-compilation. Deriving it from the build machine breaks target selection.
A second ARCH resolver would conflict with HOST. Reuse requires coordinating with
HOST.1's final accepted representation.

**Evidence.** [HOST.0 target model](host-portability/target-configuration.md),
[current native output](../../compiler/src/output/executable.cpp), and inspected
[pending HOST.1](https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md).

**Consequences and dependencies.** Changing host OS leaves guest semantics stable
but changes native products and resource realization. Matching ISA does not waive
guest-memory or ABI adaptation. BUILD consumes the HOST identity.

**Remaining uncertainty.** HOST.1 was unmerged at baseline; its type names and
adoption claims are not main contracts. Linux scenarios do not change HOST priority.

## ARCH2-D08 — One immutable selected plan, owned projections

**Problem.** Repeated configuration objects can diverge, and mutable interpretation
can invalidate recovered facts, generated code and runtime descriptors.

**Recommendation.** RTP's resolved plan is the single selection result. Preserve
observed/inferred/explicit/default provenance. Freeze interpretation and native
target before dependent proofs/emission; derive or validate subsystem views from
that result. Runtime instantiates resolved execution data; process semantic
configuration is fixed at publication while ordinary guest state remains mutable.

**Alternatives and tradeoffs.** Runtime profile lookup and mutable service locators
allow semantics to change after translation. Copying a full plan everywhere is
wasteful and leaks dependencies. Minimal owned projections reduce coupling but
require explicit lifetime and consistency checks.

**Evidence.** [RTP plan rules](../runtime-provider-architecture.md#resolved-compilation-plan),
[BUILD lifetime contracts](compilation-unit-contracts.md), existing image/module
ownership and integration findings ARCH-X1–X3.

**Consequences and dependencies.** Changed requirements create a new plan and
invalidate dependent products. No projection outlives its owner; serialized runtime
data carries only needed contracts, not research/provider metadata.

**Remaining uncertainty.** Precise materialization and versioning await concrete
BUILD/RTP/HOST consumers. This does not freeze TLS values, mappings or resource state.

## ARCH2-D09 — Wide carriers, architectural arithmetic, checked extents

**Problem.** Carrier width, architectural wrapping and address permission can be
mistaken for the same rule when adding a 32-bit guest.

**Recommendation.** Retain the common unsigned 64-bit carrier. Machine lowering
performs instruction-specific arithmetic and validity checks; memory validates a
complete non-wrapping range and supplied policy constraints. MEM D-P1 remains the
only enforcement-data boundary, with its accepted consumer timing.

**Alternatives and tradeoffs.** Narrowing the common memory core to 32 bits forces
redesign and hides overflow. Making core mask addresses changes instruction and
service semantics. Wide carriers require explicit range/policy checks but already
fit the implemented representation.

**Evidence.** [GuestRange](../../runtime/include/forge/guest_range.h),
[ARCH.1 address reasoning](guest-architecture-extensibility.md),
[accepted MEM decisions](../guest-memory-architecture.md#reconciled-decisions) and
integration address examples.

**Consequences and dependencies.** No low-4-GiB native storage requirement, second
address map or early policy interface. ABI pointer decoding and RVA conversion
remain distinct from memory authorization. Current descriptor admission is unchanged.

**Remaining uncertainty.** Exact future x86 segment/full-limit and address-size
behavior needs CPU/Windows reference qualification; the flat-envelope example is
not a universal ISA claim.

## ARCH2-D10 — Guest representation is not native layout

**Problem.** Current x64 widths, little-endian scalar paths and native layouts can
look interchangeable on the sole target but have different authorities.

**Recommendation.** ABI owns guest pointer/integer/aggregate/structure layouts
under machine constraints and platform field requirements. Decode/encode guest
bytes explicitly through the declared layout. HOST owns native layout. Keep
addresses, RVAs, opaque handles, byte ranges and native pointers distinct.

**Alternatives and tradeoffs.** Host `sizeof`, raw native structure overlays or a
global `bits` flag are convenient but insufficient. A universal serialization
framework is premature. Concrete qualified layouts/adapters add local work while
avoiding broad abstraction.

**Evidence.** Catalogue `Value`/`width`, current 64-bit import slots,
[Windows state](../../runtime/src/compat/process_state.h),
[GuestBuffer](../../runtime/include/forge/service_memory.h) and inventory leakage.

**Consequences and dependencies.** Windows x86 can share algorithms without
sharing x64 layouts. The provider/ABI owner supplies conversions; memory receives
normalized ranges. Native pointers never become guest pointer fields by casting.

**Remaining uncertainty.** Exact additional layouts need fixtures and ABI evidence;
no general endian conversion or guest structure API is implemented.

## ARCH2-D11 — Execution owns lifecycle; machine and ABI describe state use

**Problem.** Register state, stack storage, guest calling conventions, machine
exceptions and platform exception delivery overlap unless each layer is explicit.

**Recommendation.** EXEC/core owns process/thread identity, admission, transitions,
stack lifetime and retirement. Machine-specific execution representation owns
architectural state and ISA effects; ABI owns call/unwind conventions; platform
owns exception delivery and thread-environment policy; MEM owns memory authority.
Keep legacy function-entry contracts distinct from managed process contracts.

**Alternatives and tradeoffs.** A universal register structure or complete-context
rewrite would replace current optimized hybrid state without need. Embedding ABI
policy in stack allocation couples mechanisms to one guest. Explicit ownership
preserves current code but requires disciplined transition contracts for expansion.

**Evidence.** [EXEC.1](guest-execution-state-research.md),
[EXEC.2a](managed-fault-effect-qualification.md),
[MEM managed stacks](../guest-memory-architecture.md), current execution-context and
instance representations, and integration ARCH-X4/X5.

**Consequences and dependencies.** MEM.3 owns dynamic stack geometry delivery;
EXEC/CONC own new concurrency/retention capability. A profile name grants neither
reentry permission nor a stable memory borrow.

**Remaining uncertainty.** Complete exceptions/unwind, extra contexts and shared
execution remain owner-specific gated work, not adopted mechanisms here.

## ARCH2-D12 — Provider compatibility is explicit at both ABIs

**Problem.** A matching DLL/export or reusable algorithm can hide wrong guest ABI,
platform semantics, native ABI, state ownership or memory effects.

**Recommendation.** RTP resolves offers against the selected guest requirements,
exact boundary contract and native capabilities. Separate semantic implementation,
guest adapter, checked memory and host mechanism. Several qualified adapters may
share logic. Translated guest provider code still passes ordinary guest admission;
native services still use the one shared catalogue.

**Alternatives and tradeoffs.** One implementation per whole profile duplicates
logic; selecting by export spelling alone is unsound. Explicit adapters and semantic
contracts permit targeted reuse but require evidence for each claimed combination.

**Evidence.** [RTP identity/selection](../runtime-provider-architecture.md), its
accepted A4/A7/A8/A10/A11, current service lowering and checked buffers, plus
[scenario B/F](guest-composition-scenarios.md).

**Consequences and dependencies.** No second provider registry or signature table.
One adapter does not split shared CRT state. Missing behavioral evidence retains
RTP's proposed assessment rules; known technical incompatibility always rejects.

**Remaining uncertainty.** The first additional ABI/provider must establish exact
layout, side-effect, retention and state-domain qualification. No provider API changes.

## ARCH2-D13 — BUILD owns compilation identity and reuse

**Problem.** Source bytes, a profile name or a native ISA alone do not establish
that a cached intermediate or object preserves the selected composition.

**Recommendation.** Contribute guest-semantic, native-target, compilation and
runtime-contract requirements to BUILD's existing identity model. Account for
machine/mode, ABI/platform/feature policy, source, planned image roles and load bases, providers,
lowering/toolchain/options and product interpretation where relevant. Preserve
conservative exact compatibility before narrower reuse is proved.

**Alternatives and tradeoffs.** An ARCH hash or cache duplicates BUILD. Arbitrary
retargeting of LLVM IR assumes portability it lacks. Conservative keys reduce
reuse but preserve traceable correctness; widening reuse is a separate measured
and qualified decision.

**Evidence.** [BUILD.1 contracts](compilation-unit-contracts.md),
[BUILD.1 decisions](compilation-unit-decisions.md), fixed guest addresses in
current emission and [artifact reuse matrix](guest-composition-scenarios.md).

**Consequences and dependencies.** Parsed facts may be reusable under their own
interpretation contract; current LLVM IR and native products are target-sensitive.
A changed planned base can invalidate code despite identical guest bytes. Live
process/image-occurrence IDs and native storage addresses are excluded from
on-disk code identity, allowing independent runtime instantiations.

**Remaining uncertainty.** BUILD/CPU/RTP/HOST choose concrete semantic-version and
identity fields at the first product consumer. ARCH specifies no hash/schema.

## ARCH2-D14 — CPU owns guest architectural feature policy

**Problem.** Decoder recognition, implemented instruction forms, qualified
semantics, guest-advertised features and native CPU facilities are different sets.

**Recommendation.** CPU defines guest feature semantics, dependencies and
qualification. The guest profile selects a supported virtual policy constrained
by platform/ABI state support. HOST separately selects native features and
mechanisms. Admission and any future feature-query service must agree with the
same guest policy; native capabilities may not leak into guest advertisement.

**Alternatives and tradeoffs.** Raw host feature passthrough varies behavior and
may advertise unsupported state. Treating decoder support as qualification hides
missing effects. A deliberately bounded policy is conservative but honest.

**Evidence.** [CPU.0](guest-cpu-architecture.md), explicitly adopted
[CPU-D9 and CPU-QD1–QD12](../instruction-qualification.md), and current fixed generic
decoder/no implemented advertisement contract in the inventory.

**Consequences and dependencies.** Feature-policy changes participate in semantic
compatibility and requalification. CONC/EXEC must qualify required state and memory
effects. ARCH adds no CPUID/XGETBV or version-reporting implementation.

**Remaining uncertainty.** The exact advertised set and OS-managed state policy
belong to CPU's targeted investigation before any advertisement promise.

## ARCH2-D15 — Artifact schemas and semantic identity stay distinct

**Problem.** Native C ABI version 1 and artifact descriptor versions 1–8 do not
encode a general guest-profile or complete semantic-compatibility declaration.

**Recommendation.** Preserve those layouts and their existing x64 interpretation.
Before admitting a second guest composition, design an explicit versioned path
that rejects wrong guest machine/mode/ABI/platform-semantic requirements and
native/runtime contracts. BUILD/artifact/RTP/HOST own concrete representation and
checks; ARCH contributes required dimensions.

**Alternatives and tradeoffs.** Reinterpreting absent identity as a wildcard would
admit mismatches. Adding speculative fields now creates an unused ABI commitment.
Consumer-driven versioning preserves compatibility while requiring expansion to
supply its own artifact and rejection qualification.

**Evidence.** [Public process descriptor](../../runtime/include/forge/process.h),
`checkArtifact`, [MEM interface evolution](../guest-memory-architecture.md#interface-evolution),
ARCH.1 and RTP's artifact contract.

**Consequences and dependencies.** New semantics are not established by schema
version alone. Runtime receives resolved execution data, not qualification or
provider-selection metadata. Current trusted-entry/descriptor assumptions remain
explicit rather than falsely claiming implemented general mismatch detection.

**Remaining uncertainty.** Concrete new version, compatibility handshake and
migration rules wait for the relevant consumer; this PR changes none.

## ARCH2-D16 — Recognize complete supported compositions and reject early

**Problem.** Independently valid components can form an invalid combination, and
embedding discovery can be mistaken for successful input qualification.

**Recommendation.** Recognize a closed set of actual supported compositions,
constrained by owner predicates and actual input requirements. Validate at the
first stage with sufficient facts and recheck dynamic admission where necessary.
Expose read-only capability descriptions to CLI/embedders through one owner when
a concrete discovery consumer exists. Unknown or contradictory requirements do
not fall back to host/default reinterpretation.

**Alternatives and tradeoffs.** Boolean capability flags permit unsupported
cross-products. Full product execution merely to discover a mismatch is too late.
A bounded catalogue/predicate set is simpler, but every new combination needs
explicit composition and rejection evidence.

**Evidence.** Existing PE/entry/service/registration gates, RTP selection failure
rules and the [twelve negative walkthroughs](guest-composition-scenarios.md).

**Consequences and dependencies.** Preserve malformed, unsupported, ambiguous,
conflicting and resource/internal failure distinctions. Recognition is not full
Windows compatibility; CPU-D9 and runtime admission remain independent gates.

**Remaining uncertainty.** No discovery API, error-code additions or general
registry schema is specified before ARCH.3 or another real consumer.

## ARCH2-D17 — Extensions stay with existing owners

**Problem.** Architectural extensibility can produce speculative interfaces,
registries and duplicate policy without an actual second implementation.

**Recommendation.** Add machine-specific semantics to the frontend, ABI adaptation
to concrete boundary owners, platform policy to existing compatibility owners,
format support to parser/loading responsibilities, native facilities to HOST and
product reuse to BUILD. Common mechanisms consume narrow data contracts. Extract
a value/interface only for a named current consumer or genuine alternative.

**Alternatives and tradeoffs.** A dynamic plugin architecture or universal machine
IR offers theoretical generality but no demonstrated current benefit. Leaving
all future dependencies implicit makes review hard. Documenting extension points
now while delaying unused machinery balances both.

**Evidence.** [Component design guide](../design-guide.md#when-to-introduce-a-component),
MEM D-P1 timing, CPU's direct lowering direction and RTP's consumer thresholds.

**Consequences and dependencies.** No broad refactor or new production registry.
Static recognition may initially be one supported case. Adding a second case must
preserve existing owners and pass that case's independent qualification gates.

**Remaining uncertainty.** Exact component extraction follows a concrete
implementation diff, not the length of this conceptual model.

## ARCH2-D18 — Preserve owner acceptance and stage ARCH.3 narrowly

**Problem.** Parallel research and implementation PRs can be mistaken for accepted
contracts, while a large architecture plan can unnecessarily block current work.

**Recommendation.** Keep the baseline/status ledger explicit and record conflicts
without silently rewriting other tracks. Seek acceptance of these decisions as a
package. Scope ARCH.3 to current-profile composition/admission and guest-to-HOST
integration, preserving current behavior. Expand only after its relevant owner
contracts are accepted.

**Alternatives and tradeoffs.** Adopting all merged research implicitly loses
maintainer choices. Implementing every proposed abstraction now exceeds the task.
Waiting for every future research question would freeze unrelated progress.
Narrow owner-specific gates retain progress and reviewability.

**Evidence.** [Revision/status inventory](guest-composition-inventory.md),
[integration matrix and ARCH-X1–X9](guest-composition-integration.md), explicitly
the then-pending ARCH.1/RTP/IO recommendations at the original checkpoint and
the inspected open-PR snapshot. Current acceptance is recorded above.

**Consequences and dependencies.** No accepted MEM decision is reopened. Current
MEM/CPU/EXEC work continues under existing contracts. A genuine HOST/RTP/BUILD
conflict must be reconciled before modifying that integration, not hidden by a
second authority. Qualification remains with its owners.

**Current disposition.** Composition acceptance and the ARCH.3/ARCH.4 sequencing
are recorded above. Pending owner PRs can change; final revisions still require
reconciliation before implementation. All original owner gates remain.


## ARCH.3 decision map

All decisions in this map remain **proposed**. The classifications describe the
finding, not whether implementation is complete. Detailed cross-track findings
ARCH3-X01–X12 and capability-specific blockers are in the
[integration companion](guest-composition-integration.md).

| Decision | Affected tracks | Finding classification | Recommended resolution / implementation owner |
| --- | --- | --- | --- |
| ARCH3-D01 | ARCH, HOST, RTP | Missing integration contract | Compiler guest admission selects one value; HOST selects native target; future RTP owns/projects the same guest value. |
| ARCH3-D02 | ARCH, HOST, CPU | Compatible with clarification | Image-admitted state is factory-restricted; native-only resolution has no admitted guest. |
| ARCH3-D03 | ARCH, HOST, CPU | Missing integration contract | Choose D; recovery derives unchanged decoder settings from the selected existing tuple. |
| ARCH3-D04 | ARCH, CPU, RTP, HOST, BUILD | Missing integration contract | Freeze interpretation before decoding; freeze full compilation after required closure. |
| ARCH3-D05 | ARCH, CPU, BUILD, PATCH, REC | Compatible with clarification | Recompute interpretation-dependent products; CPU owns feature/qualification applicability, independent of host features. |
| ARCH3-D06 | ARCH, MEM, EXEC | Compatible with clarification | Preserve D-P1–D-P7; MEM.3 receives validated enforcement/stack data through its own versioned consumer. |
| ARCH3-D07 | ARCH, EXEC, CONC, IO | Deferred capability-specific requirement | Entry semantics and live capabilities remain independent from static composition; preserve owner gates. |
| ARCH3-D08 | ARCH, RTP, HOST, IO | Compatible with clarification | No full RTP prerequisite; retain PlatformProfile, catalogue, provider/state-domain ownership. |
| ARCH3-D09 | ARCH, BUILD, HOST | Compatible with clarification | Guest facts feed BUILD identities; no ARCH key; detached backend owns consumed data. |
| ARCH3-D10 | ARCH, PATCH, CPU, MEM, BUILD | Deferred capability-specific requirement | Validate original/derived interpretation separately and retain complete G10 applicability gates. |
| ARCH3-D11 | ARCH, REC, BUILD, CPU, EXEC | Concrete architectural conflict between proposals | REC and BUILD must explicitly reconcile shared instruction identity before REC production adoption. |
| ARCH3-D12 | ARCH and integration owners | Compatible with clarification | ARCH.4 is the small HOST-to-recovery handoff, conditional on seam acceptance/availability; otherwise defer. |

## ARCH3-D01 — One guest selection authority

**Existing contracts and evidence.** ARCH2-D06–D08 separate semantic selection,
native target and derived views. Pending HOST.1 has TargetRequest and
GuestInterpretation; RTP's complete plan remains proposed.
[HOST value][H81H] · [RTP plan](../runtime-provider-architecture.md#resolved-compilation-plan)

**Problem.** Naming an ARCH profile and a HOST guest value can imply two selectors
for the same machine/platform/ABI facts. A native target cannot decide guest
semantics, and an unimplemented RTP plan cannot be a prerequisite for a current
compiler consumer.

**Alternatives and recommendation.** Reject independent ARCH/HOST profiles and
a mandatory full-plan dependency. Let compiler guest admission/composition own
one selected value, validated from image observations and request constraints.
HOST consumes guest requirements and owns native resolution. The future RTP plan
owns or projects that same semantic value; runtime never reselects it.

**Acceptance, owner and dependencies.** Accept this ARCH/HOST boundary explicitly
before ARCH.4. Compiler admission implements the handoff with HOST at its final
accepted seam; no other HOST or RTP proposal is adopted.

**Blocking scope and uncertainty.** Blocks the exact ARCH.4 handoff, not current
main behavior. The candidate HOST API can change before acceptance; re-inspect
the landed representation and preserve this owner split.

## ARCH3-D02 — Validated guest state cannot come from native-only resolution

**Existing contracts and evidence.** The parser owns observed AMD64 PE32+ facts.
At the inspected HOST head, resolveTarget validates them but resolveNativeTarget
returns a ResolvedTarget with default guest fields without observing an image.
[Parser][PE3] · [HOST implementation][H81CPP]

**Problem.** A downstream recovery consumer could mistake the native-only
guest accessor, or a mutable default request, for evidence of guest admission.
This is a concrete pending API ambiguity; no current-main miscompilation is
asserted.

**Alternatives and recommendation.** A comment-only promise is weaker than the
new recovery contract; duplicating guest validation in every caller creates
divergence. Use one guest-only validation operation and a factory-restricted
immutable admitted value/view over the existing tuple. Native-only results
explicitly lack it. Bind selected facts to the image/validated entry used for
recovery. This is a request-to-validated-state distinction, not a second profile.

**Acceptance, owner and dependencies.** Explicit ARCH/HOST acceptance. Compiler
admission and the existing target configuration component own construction and
absence; recovery accepts only the admitted route. No native TargetMachine is
required by guest-only validation.

**Blocking scope and uncertainty.** ARCH.4 must demonstrate the negative path and
request/owner lifetime behavior. C++ naming is an implementation choice; mutable
or default “admitted” state and native-only authorization are excluded choices.

## ARCH3-D03 — Choose D and connect the actual decoder

**Existing contracts and evidence.** RecoveredFunctionGroup owns its MC decoder
and CFG metadata while borrowing the image and service catalogue. Its decoder
privately fixes x86_64-pc-windows-msvc, generic and empty features. HOST's validated
tuple does not reach it. Step/InstructionOperands already provide shared decoded
interpretation to proofs and lowering. [Recovery][RECOVERY3] · [HOST value][H81H]

**Problem.** An explicit guest selection that no decoder consumes would leave the
concrete interpretation path independently configured.

**Alternatives and recommendation.** Choose **D** through the existing candidate
owner; A remains fallback while it is unsettled, B would duplicate its tuple,
and C lacks consumers. Pass an owned immutable admitted view to the recovery
owner; derive the same MC settings through the x86 specialization. Retain the
shared operand/proof path and legitimate ISA constants. Add no register engine,
feature selector or native-target dependency.
[Full alternatives](../guest-architecture.md#alternatives-and-accepted-scope)

**Acceptance, owner and dependencies.** Accept D explicitly; compiler target/
admission, recovery and lifting owners implement it after HOST's seam lands.
No RTP plan, MEM policy object or artifact discriminator is needed.

**Blocking scope and uncertainty.** Initial consumers are both generateIR routes,
generateExecutableIR and direct recovery construction. Every convenience path
must use the same admission authority; native preservation needs actual ARCH.4
evidence even when settings remain equal.

## ARCH3-D04 — Separate interpretation and compilation freeze

**Existing contracts and evidence.** ARCH2-D08 requires immutable selections
before dependent work. Current recovery discovers callee/import/callback edges,
replays caller-sensitive proofs and rejects unresolved required dependencies.
HOST resolves before recovery in its pending integration.
[Recovery][RECOVERY3] · [Compilation paths][LIFT3] · [HOST implementation][H81CPP]

**Problem.** Requiring every dependency before decoding is circular; allowing
analysis to mutate its own machine/ABI afterward leaves stale graphs and proofs.

**Alternatives and recommendation.** Reject both a monolithic pre-analysis
provider resolution requirement and mutable interpretation during analysis.
Freeze guest interpretation before decoding. Discover compatible requirements
under it; converge required closure and proofs; resolve native inputs before
their first dependent consumer; freeze complete compilation before emission.
The canonical F0–F7 lifecycle states dependencies, not new mandatory passes.

**Acceptance, owner and dependencies.** Explicit ARCH/CPU/RTP/HOST/BUILD
integration acceptance. Compiler orchestration owns the attempt; each provider,
proof and target owner establishes its required closure. ARCH.4 uses the current
fixed path without implementing a general resolver worklist.

**Blocking scope and uncertainty.** Current handoff needs a clear F1.
Future provider cycles and partial compilation require RTP/BUILD's concrete
closure contracts; unresolved required compatibility rejects rather than guesses.

## ARCH3-D05 — Invalidation and features remain owner-derived

**Existing contracts and evidence.** CPU-D9/CPU-QD require exact form, observation,
configuration and reference applicability. CPU.3d's bounded sequence work retains
its own missing native/hosted evidence. BUILD owns product identity; ARCH2-D14
keeps guest policy distinct from host capabilities.
[CPU contract](../instruction-qualification.md) · [CPU.3d][CPU3D]

**Problem.** Equal bytes or a profile label do not preserve proofs after mode,
ABI, bindings, guest placement, native layout or transformation changes. Extra
native features are not themselves incompatible with an unchanged guest policy.

**Alternatives and recommendation.** Reject a profile-wide qualification flag,
host feature passthrough and an ARCH cache protocol. Use the canonical
invalidation table: a changed interpretation restarts affected decode/recovery/
proofs/applicability/IR; target changes invalidate target-dependent products.
Compatible newly discovered edges recompute their dependent facts. Preserve
only independently established observations. Contradictory guest exposure or
instruction admission is rejected by its owner; surplus host capability is allowed.

**Acceptance, owner and dependencies.** Accept the integration and Scenario F
clarification, without changing CPU, BUILD or evidence-owner acceptance rules.
CPU owns forms/features/evidence; BUILD owns identity and invalidation mechanisms.

**Blocking scope and uncertainty.** No new CPU form/feature or evidence protocol
in ARCH.4. Future exposure and reuse need dedicated owner contracts; historical
passes never become applicable merely through a new identity label.

## ARCH3-D06 — MEM receives enforcement data at its consumer

**Existing contracts and evidence.** D-A1–D-A8, ARCH2-D09–D11 and accepted D-P1–D-P7
separate carriers, arithmetic, policy, backing and execution. D-P1 defers typed
policy to a varying consumer; D-P3 assigns stack geometry/versioned delivery to
MEM.3. [Memory decisions](../guest-memory-architecture.md#reconciled-decisions)

**Problem.** A full profile in memory core would merge semantic interpretation
with range authority. Consolidating operation-specific limits or every numeric
width would change legacy admission.

**Alternatives and recommendation.** Reject a profile-aware memory manager and
an early global address mask. Preserve wide carriers, non-wrapping extents,
operation-specific address admission, guest/native page separation and current
stack macro projections. MEM.3 receives observed PE geometry, machine/ABI
frame requirements and platform policy as validated data through its own artifact/
runtime design. Live stack bounds/incarnation remain MEM/EXEC state.
[Exact MEM.3 handoff](guest-composition-integration.md)

**Acceptance, owner and dependencies.** Accept this clarification without
rewriting D-P1–D-P7. MEM owns its policy, bounds and artifact consumer; CPU owns
architectural arithmetic and ABI adapters own pointer representation.

**Blocking scope and uncertainty.** No MEM implementation dependency for ARCH.4.
Windows x86 envelope, dynamic stack qualification, G9 aliases and G10 seals retain
their existing capability-specific gates and unknowns.

## ARCH3-D07 — Static composition grants no live capability

**Existing contracts and evidence.** Current EntryMode/LiftOutput distinguish
legacy function and managed execution. MEM/EXEC own invocation, memory and
retirement. IO.2a remains pending with whole-call stability A or original-binding
B; CONC.2a remains conditional with uncompleted native ARM64 qualification.
[Runtime](../runtime-architecture.md) · [IO](../guest-io-architecture.md)
· [CONC candidate][CONC87] · [CI.4c candidate][CI79]

**Problem.** A single architecture label could accidentally imply managed-process
requirements, complete machine state, retained copyback authority or concurrency.
Pending PE-entry lifecycle proposals also differ from ordinary full-RAX returns.

**Alternatives and recommendation.** Reject mode conflation and a universal
runtime context. Preserve each current entry/result/storage contract, one managed
executing chain, callback/retirement rules, exact IO operation effects and A/B
gates. Separate guest handle/layout encoding from operation admission and host
resource identity. Machine identity does not narrow RETURNED results or choose
host exit policy.

**Acceptance, owner and dependencies.** Accept ARCH's preservation constraints
only. EXEC/CONC/IO and their explicit owner reviews retain implementation and
qualification decisions; pending CI.4c and EXEC.2b do not become accepted here.

**Blocking scope and uncertainty.** Preservation tests apply to ARCH.4. Retained
services, concurrent execution, wider state publication and PE lifecycle
corrections remain owner tasks, not prerequisites for this compiler value.

## ARCH3-D08 — Preserve RTP ownership without requiring the full plan

**Existing contracts and evidence.** RTP A1–A11 are accepted direction; broader
plan/provider selection proposals retain their labels. ARCH2-D06/D08/D12 bind guest
composition to the eventual plan and preserve one native service-signature
catalogue. [RTP](../runtime-provider-architecture.md) · [Catalogue][CAT3]

**Problem.** A compiler need for explicit interpretation could be expanded into
a premature provider registry, second Windows profile or state-domain selector.

**Alternatives and recommendation.** Reject those prerequisites. The compiler
owns the current small selected value directly. Future ResolvedCompilationPlan
owns/projects the same semantic composition and reuses PlatformProfile.
Provider compatibility still includes ABI, effects, dependencies, state domains
and memory/execution requirements; exact native signatures remain catalogue-owned.
Application-specific requirements/provenance stay with RTP, never in live lookup.

**Acceptance, owner and dependencies.** Accept this ARCH relationship, not every
RTP P decision. RTP implements selection when its own consumer/gates are ready;
compiler and HOST consume its resolved results without reselection.

**Blocking scope and uncertainty.** ARCH.4 requires no RTP infrastructure.
Provider occurrences, qualified adapters and unqualified-behavior acceptance
remain separately bounded; a documented acceptance cannot make an ABI mismatch
or unsupported machine technically compatible.

## ARCH3-D09 — Feed BUILD identity and preserve detached lifetimes

**Existing contracts and evidence.** BUILD's proposed interpretation binds content,
parser/loader assumptions and semantic context; selected bases/planned roles can
affect compilation while live IDs cannot. Pending BUILD.1a separates physical
PublicationIdentity and owned NativeCompilation from frontend lifetimes.
[BUILD contracts](compilation-unit-contracts.md) · [BUILD.1a candidate][BUILD80]

**Problem.** Reusing a guest tuple as a complete build key omits dependencies.
Persisting pointers into a target/image/LLVM context defeats the backend ownership
boundary and could turn physical protection data into a second semantic identity.

**Alternatives and recommendation.** Reject an ARCH fingerprint, parallel cache
protocol and persistent all-fields profile. BUILD receives authoritative facts
and owns identity/reuse/invalidation. Copy only facts consumed after a lifetime
boundary into the owning product; current verified/serialized IR normally needs
no general guest object at runtime or publication.

**Acceptance, owner and dependencies.** Accept the ARCH handoff. BUILD/HOST own
their final product/target interfaces; ARCH.4 rebases onto #80's ownership if it
lands without depending on units, caching or full semantic snapshot machinery.

**Blocking scope and uncertainty.** No new artifact fields or ABI change in
ARCH.4. Future units/second guests require owner-selected serialization and
compatibility granularity; these are deferred, not hidden in a new ARCH key.

## ARCH3-D10 — Transformations preserve interpretation and sealing gates

**Existing contracts and evidence.** Pending PATCH.1 distinguishes original and
derived content/interpretation, ordered applicability and conservative downstream
regeneration. Its production gate requires complete relevant G10 executable
coherence, including ordinary callees and retained native write paths.
[PATCH candidate][PATCH88] · [Adopted rule and limits](binary-modification-contracts.md#3-executable-coherence-adopted-rule-and-enforcement-limits)

**Problem.** A machine-specific replacement or data-only patch could be mistaken
for authority to reuse original proofs/qualification or bypass executable seals.

**Alternatives and recommendation.** Preserve original and transformed guest
interpretation explicitly in the PATCH owner's applicability checks. Reparse/
readmit transformed inputs and rederive affected CPU/BUILD evidence; no annotation
overrides incompatible mode/ABI. Retain G10's full reachable/access-path scope.
Rejecting a writable PE root alone is insufficient, and data-only transformations
still produce artifacts that execute compiled code.

**Acceptance, owner and dependencies.** Accept ARCH's compatibility constraints
without adopting all PATCH-D proposals. PATCH/MEM/CPU/BUILD own production
transformation and sealing/invalidation qualification.

**Blocking scope and uncertainty.** G10 blocks affected PATCH implementation,
not unchanged ARCH.4 wiring. Concrete patch formats, seals, write enforcement,
original/modified evidence and capability admission remain with those owners.

## ARCH3-D11 — Reconcile REC and BUILD source-instruction identity explicitly

**Existing contracts and evidence.** BUILD's proposed instruction identity includes
body identity; pending REC.1 proposes image/context instruction anchors shared
between body/region membership views. REC explicitly asks for a BUILD amendment.
[BUILD identity](compilation-unit-contracts.md) · [REC proposed amendment][REC89]

**Problem.** The proposals cannot both be the canonical identity rule for one
shared instruction. This is a **concrete conflict between proposals**, not a
contradiction of accepted MEM/CPU/ARCH behavior or a demonstrated existing defect.

**Alternatives and recommendation.** Retaining body identity preserves current
ownership assumptions but duplicates shared source anchors. Image/context anchors
permit shared recovery while requiring distinct function membership and entry
contracts. Recommend the latter direction for joint REC/BUILD review, conditional
on preserving semantic dependency provenance and independent native definition/
link ownership. ARCH.3 does not amend BUILD or choose a recombination mechanism.
Equal bytes/source identity cannot prove incoming-state, flags, memory/fault or
protected-continuation compatibility at another entry.

**Acceptance, owner and dependencies.** The source-identity amendment requires
explicit REC/BUILD owner acceptance and CPU/EXEC qualification of affected
execution boundaries. ARCH acceptance acknowledges this required reconciliation,
not automatic acceptance of REC-D decisions.

**Blocking scope and uncertainty.** Blocks REC production identity/recombination;
does not block ARCH.4. Region granularity, semantic dependency serialization,
native body placement and reusable proof representation remain unsettled owner
contracts. Structural recovery alone never grants execution.

## ARCH3-D12 — Scope ARCH.4 and its acceptance gate

**Existing contracts and evidence.** ARCH2-D17/D18 require current consumers and
narrow staging. The two concrete producers/consumers are the pending HOST guest
validation result and existing recovery decoder. Other investigated runtime
tracks need no new profile object now.
[Production specification](../guest-architecture.md#9-first-production-representation-and-arch4)
· [Consumer inventory](guest-composition-inventory.md)

**Problem.** An implementation could either duplicate a pending owner seam or
wait for every unrelated future subsystem before connecting two current consumers.

**Alternatives and recommendation.** Implement only the selected value/provenance,
guest-only admission and group/decoder handoff, with existing entry/publication/
runtime behavior preserved. Require acceptance/landing of the HOST seam and
ARCH.3 decisions. If that seam is unsettled, retain A and defer production;
coordinate any deliberately narrower extraction through explicit owner review
rather than copying pending code. Full RTP, BUILD units, MEM.3, IO, CONC and REC
are not prerequisites.

**Acceptance, owner and dependencies.** Explicit approval of this ARCH.4 scope.
ARCH/compiler owns the small change in coordination with HOST and landed BUILD
ownership. The canonical specification supplies file boundaries, lifetime,
negative/preservation tests and current macOS native qualification.

**Blocking scope and uncertainty.** Pending owner revisions must be rechecked.
No new public configuration, diagnostics, artifact schema or runtime ABI is
authorized. Portable checks cannot substitute for required native preservation
evidence on the eventual implementation head.

## ARCH.3 validation and limitations

The following checks cover the complete documentation diff. This is
source-grounded architectural validation, not experimental qualification of a
platform, instruction, provider or runtime mode. The one-off documentation
checker is scratch validation tooling, not a new repository test or runtime gate.

| Check | Result |
| --- | --- |
| Baseline and source evidence | Passed: main commit/tree pinned; 94 unique pinned Git file destinations exist at their recorded revisions; all 1,808 baseline blobs outside the seven existing changed documents remain byte-identical. The eighth document is new. Pending-source scope and the newer #82 recheck are in the inventory. |
| Documentation structure and traceability | Passed: eight documents, 310 relative destinations/anchors, balanced fences, consistent table widths and defined references. In-memory missing-file, missing-anchor and undefined-reference controls each caused rejection. |
| Decision and task coverage | Passed: accepted D-A1–D-A8 overlay, all 18 ARCH2 decisions, 12 proposed ARCH3 decisions with required ledger fields, two complete A–F scenario sets, all ten tracks, 24 paired consumer rows and 14 current rejection cases. |
| Independent review and self-review | Passed: three separate source investigations and complete-package/owner-boundary reviews. Corrected reversed CFG/decoder destruction wording, overclaimed artifact-provenance validation and a possible implication of a new compiler qualification-ledger query. No remaining substantive review finding. |
| Whitespace and scope | Passed: `git diff --check`; final staged review uses `git diff --cached --check`. Eight Markdown files only; no production, workflow, fixture or historical-evidence modification. |
| `make format-check` | Attempted, blocked: CMake absent (`make: cmake: No such file or directory`; Make exits 2). No formatting pass is claimed. |
| `make lint` | Attempted, blocked: the repository requests provisioning the lint preset first; Make exits 2 before analysis. No lint result is claimed. |
| Native CTest, Windows references and sanitizers | Not run: documentation-only work and no provisioned native macOS execution target in this workspace. No changed production behavior or new native qualification claim. |

Exact local checker command:
`python /workspace/scratch/a340ce959aee/validate_arch3_docs.py` (exit 0).
It checks files/anchors/table and decision structure, resolves pinned paths with
`git cat-file -e`, and compares unchanged bytes with their pinned Git blob IDs.
The PR source diff and owner documents remain the architectural evidence; these
structural checks cannot prove semantic correctness. `git fetch origin main`
and the pending-PR metadata recheck retained the investigated main revision.

No compiled source, public ABI, artifact schema, workflow, reference expectation
or historical capture is changed by ARCH.3. MEM owns allocation/backing/view
authority; EXEC owns admission/retirement; platform/providers own semantic state;
native resource owners retain destruction. Proposed guest values own only
immutable configuration, and no view may outlive its source owner. The report
does not grant retained memory or completion authority.

[A1HEAD]: https://github.com/RecastIR/forge/blob/c7c2391836abd042501a32fa1f4564413a1ebbf6/docs/research/guest-architecture-extensibility.md
[A2HEAD]: https://github.com/RecastIR/forge/blob/7a9fb411df4889c5ccf9e536aaea781ceb6f1f9a/docs/research/guest-composition-decisions.md
[H81H]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.h
[H81CPP]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.cpp
[PE3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/pe.cpp
[RECOVERY3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/recovery.cpp
[LIFT3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.cpp
[CAT3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/service_signature.h
[CPU3D]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/cpu3d-implementation.md
[CONC87]: https://github.com/RecastIR/forge/blob/e23a4022a970f33e6359f0d4269a5929565a9be5/docs/research/shared-scalar-memory/semantics.md
[CI79]: https://github.com/RecastIR/forge/blob/0a70e08948a6480298886cc8f4bd8defcc4608b7/docs/research/entry-lifecycle-semantics.md
[BUILD80]: https://github.com/RecastIR/forge/blob/e6630280b45e3facab83b99061a39da76062c199/docs/research/compilation-backend-lifetimes.md
[PATCH88]: https://github.com/RecastIR/forge/blob/9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67/docs/binary-transformation.md
[REC89]: https://github.com/RecastIR/forge/blob/155d2eb1788212bff6c6d52e79fd224985de29c2/docs/research/block-oriented-code-recovery.md
