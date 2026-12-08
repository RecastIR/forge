# ARCH.2 architectural decision ledger

## Status and interpretation

Every **ARCH2-D01–ARCH2-D18** decision below is a **recommendation awaiting
explicit architectural acceptance**. This ledger was written against `main`
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. It records design reasoning supported
by the [revision and source inventory](guest-composition-inventory.md), not new
experimental qualification. The canonical explanation is
[Guest machine, platform and ABI composition](../guest-architecture.md).

Adopting these recommendations would adopt their responsibility boundaries and
staging constraints. It would not implement another guest/host configuration,
adopt every proposal in linked research, change a public interface, or close an
owner's qualification gate. Existing accepted contracts retain their authority.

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
pending ARCH.1/RTP/IO recommendations and the inspected open-PR snapshot.

**Consequences and dependencies.** No accepted MEM decision is reopened. Current
MEM/CPU/EXEC work continues under existing contracts. A genuine HOST/RTP/BUILD
conflict must be reconciled before modifying that integration, not hidden by a
second authority. Qualification remains with its owners.

**Remaining uncertainty.** Maintainers must explicitly accept the recommended
composition and ARCH.3 scope. Pending PRs can change; their final revisions require
reconciliation before implementation.
