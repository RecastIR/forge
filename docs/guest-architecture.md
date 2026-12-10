# Guest machine, platform and ABI composition (ARCH.2 / ARCH.3)

## Status and scope

**ARCH.1 D-A1–D-A8 and ARCH.2 ARCH2-D01–ARCH2-D18 are accepted architectural
directions.** Acceptance is recorded from the maintainer's December 8, 2026
ARCH.3 assignment, section 3, which explicitly directs recording these decisions;
it is not inferred from a merge or a generated GitHub review. Their original
scope, conditions, limitations and deferred requirements remain in force.
The **ARCH3-D01–ARCH3-D12 register retains its pending dispositions outside the
narrow INT2-D03 acceptance** of Alternative D's authoritative image-admitted
guest handoff, recorded [below](#int2-accepted-admitted-guest-handoff) on
December 9, 2026 (EST). This does not adopt the complete ARCH.3 register.
Production integration remains ARCH.4 work.
[Acceptance record and decisions](research/guest-composition-decisions.md#architectural-acceptance-record)

ARCH.2 was investigated against `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
December 8, 2026. ARCH.3 investigates
[`49405676941d95289b7e6fd7d3993eed2519ae0f`](https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f),
including the merged ARCH.2 package and CPU.3d. Windows x64 → macOS ARM64 remains
the sole implementation target, with the existing bounded instruction, entry,
service and lifecycle support. A composition label is not a claim of complete
Windows, x64, or application compatibility.

This document owns the **accepted relationships between architectural identities
and their component owners**, the accepted INT2-D03 handoff, and the remaining
proposed ARCH.3 integration and ARCH.4 specification. It does not replace the
[memory contract](guest-memory-architecture.md),
[execution and native runtime ABI](runtime-architecture.md),
[provider composition contract](runtime-provider-architecture.md),
[instruction qualification contract](instruction-qualification.md), or
[compiler pipeline](program-architecture.md). The decision identifiers below
are **ARCH2-D01–ARCH2-D18** and **ARCH3-D01–ARCH3-D12**, with separate dispositions in the
[decision ledger](research/guest-composition-decisions.md).

Package:

- [Inventory, revision/status ledger and repository evidence](research/guest-composition-inventory.md).
- [Six architectural composition walkthroughs](research/guest-composition-scenarios.md).
- [Current integration walkthroughs and rejection matrix](research/guest-composition-current-walkthroughs.md).
- [Cross-track integration, conflicts and implementation handoffs](research/guest-composition-integration.md).
- [Decisions, alternatives, dependencies and unresolved questions](research/guest-composition-decisions.md).

The inventory distinguishes implemented behavior, explicitly accepted contracts,
merged research recommendations, unmerged work, observed limitations and new
ARCH.3 recommendations. ARCH.1/ARCH.2 acceptance comes from the explicit task
instruction above; INT2-D03 acceptance has its separate approval reference below.
Other owner work retains its own status, including subsequent explicitly scoped
INT.2 acceptance. The
[ARCH.3 inventory](research/guest-composition-inventory.md) records exact pending
heads and inspected scope at the original ARCH.3 cutoff; those historical statuses
do not override the current INT.2 handoff record.

## Executive recommendation

Represent a **guest execution profile** as the semantic composition of a guest
machine and mode, guest platform policy, guest ABI requirements, admitted image
formats and guest feature policy. Keep the resolved native execution target
separate. Validate their combination with the actual input, selected providers,
execution-entry contract and compiler/runtime capabilities before publication.

In the eventual RTP composition, use its proposed **ResolvedCompilationPlan** as
the single compilation selection result. The guest execution profile is a member or semantic
projection of that plan, not another independently mutable plan. Reuse RTP's
**PlatformProfile** for Windows semantics. HOST owns native target resolution;
BUILD owns compilation-product identity and reuse. ARCH supplies the semantic
requirements those owners must reconcile. This conceptual relationship does not
require the plan to exist before a current compiler consumer can own the selected
guest facts. **Alternative D is accepted under INT2-D03**: integrate the existing
HOST guest representation with compiler admission and recovery, using its actual
integrated API and detached lifetime boundaries. Do not introduce a sibling ARCH
profile. [First production representation and ARCH.4](#9-first-production-representation-and-arch4)

Preserve explicit architecture specializations in the frontend and call adapters.
The common memory core receives enforcement data; it does not learn x86 opcodes,
Windows APIs, calling conventions or provider names. Execution owns admission,
stack lifetime and transitions; the machine-specific execution representation
owns registers and machine state. A guest ABI controls how a particular boundary
uses that state, not how the process owns it.

Admit supported **combinations**, not a Cartesian product of independently named
features. No profile registry, dynamic plugin system, public profile API, new
artifact version or additional target is introduced by ARCH.2. Materialize a
representation only when a named consumer needs it. [ARCH2-D01–D08, D16–D18]

## 1. Identity and terminology

### Independent dimensions

| Dimension | Authoritative meaning | Selected constraints and exclusions |
| --- | --- | --- |
| Guest machine family | ISA-defined instructions, architectural registers, instruction effects, address calculation, exception conditions and memory-order obligations | A family does not imply Windows, PE, one pointer representation or one calling convention. CPU owns semantic coverage and qualification. |
| Guest execution mode | A valid mode of that machine family: decoding rules, available register views, default operand/address rules and architectural addressing constraints | Name it explicitly within a validated machine/mode pair. x86 32-bit protected execution and x86 64-bit execution are different pairs. No mixed-mode transition is admitted. |
| Guest platform | Operating-environment semantics: process/thread environment, loader policy, services, resources, virtual-address policy, exception dispatch, filesystem and networking behavior | Reuse the existing RTP platform-profile authority. Windows x86 and Windows x64 may share semantics while requiring different layouts and adapters. A Windows name does not select the ABI. |
| Guest ABI family and supported variants | Object/data representation and the contract for calls, returns, stack geometry, register preservation, variadics, TLS access, unwind and service entry | Machine constraints bound what is possible; typed adaptation boundaries require an admitted convention and signature; signatureless translated calls retain their machine-state/effect contract. A family is not one global convention. |
| Executable format and variant | Byte encoding of image metadata, machine tag, sections, relocations, imports/exports, entry, TLS and unwind records | PE32/PE32+ and ELF are format variants, not platform or ABI proofs. Parsing observes records; platform loading decides their meaning and acceptability. |
| Guest feature policy | Guest-visible architectural capabilities and the semantics associated with enabled state/features | CPU owns feature definitions and evidence. Platform policy constrains exposed OS-managed state. Host CPU features cannot silently become guest-visible features. |
| Host execution target | Native ISA/mode, OS, ABI, object/link format, LLVM target, deployment constraints and required native facilities | HOST owns the resolved target and mechanism contracts. The build machine and SDK/tool locations are separate build-environment facts. |
| Execution-entry contract | How a caller enters a translated function or managed process and which runtime guarantees it receives | Retain existing `EntryMode`/`LiftOutput` distinctions. A guest profile does not turn legacy function lifting into a managed process. |

The machine family and mode are **conceptually separate but validated together**.
They need not become two independently selectable public enums. A tagged pair or
bounded descriptor prevents impossible combinations. Register and instruction
capabilities are machine/mode facts; selected exposure, initialization policy and
admission restrictions are profile facts. An instruction address-size override
changes that instruction's calculation, not the process's machine identity or
address-space envelope. [ARCH2-D01–D03, D14;
ARCH.1](research/guest-architecture-extensibility.md)

### Widths and endianness

Do not use a single `bits` value for all of the following:

| Property | Owner and meaning |
| --- | --- |
| Register width and operand width | Machine/mode and the decoded instruction; partial-register effects remain ISA semantics. |
| Architectural address calculation width | Machine/mode plus the instruction's addressing form; includes truncation/extension and any admitted segment rules. |
| Implemented architectural address validity | Machine rules such as canonicality, qualified for the selected mode; not equivalent to the size of the integer carrier. |
| Guest pointer representation | ABI layout under machine constraints; defines stored pointer fields and boundary conversions. |
| Guest integer/word representation | The exact ABI type or instruction operand. A 64-bit guest does not make all guest integers 64-bit. |
| Internal guest-address carrier | Existing unsigned 64-bit representation for normalized guest addresses, offsets and range calculations where their current contracts specify it. |
| Native pointer and native `size_t` | Host ABI types; never a substitute for a guest pointer, guest range or image RVA. |
| Byte order | Machine/profile-supported memory representation and format-defined encoding. Native structure layout is not a guest serializer. |

No future profile can select an endianness or pointer representation the machine,
loader and ABI adapters do not implement. A serialized ABI value is decoded using
its declared guest width and byte order, then checked before conversion to the
common carrier. This is a relationship, not permission to narrow or mask arbitrary
runtime addresses. [ARCH2-D09–D10]

### ABI scope and difficult ownership boundaries

One process may eventually contain several **admitted calling conventions** while
retaining one machine/mode and one coherent platform/data-model environment.
For example, Windows x86 code may require distinct fixed-argument and variadic
boundary rules. That does not authorize several incompatible process-wide object
layouts or mixed machine modes. An adapter must establish compatibility for each
actual boundary; an unresolved convention or aggregate layout remains unsupported.

This does not require reconstructing a source-language signature for ordinary
translated guest-to-guest calls or the existing `EntryMode::RegisterState` path.
Those paths may use their admitted machine-state, effect, preservation and stack
contracts. Exact guest signatures/conventions are required where typed import,
native-service or callback adaptation needs them. The generated native body ABI
is a separate compiler/runtime contract.
[Call effects](../compiler/src/lift/call_flow.cpp) ·
[Entry modes](../compiler/src/lift/lift.h)

| Concern | Owner split and resolution |
| --- | --- |
| Call arguments and returns | ABI adapter classifies the concrete signature, register/stack positions, widths, preservation, return and aggregate/variadic rules. Machine lowering implements the required register effects. |
| Stack | EXEC/MEM own reservation, backing, lifetime, admission and protected metadata. Machine/ABI supplies stack direction, alignment, call/return slot geometry and convention-specific requirements. Platform policy supplies reserve/commit/guard rules through MEM's accepted data boundary. |
| TLS | Platform owns TLS slot/object lifecycle and service semantics; EXEC/core owns thread identity. ABI/platform layout contract owns access sequences and guest-visible layout; machine semantics owns segment/register interpretation. EXEC stores the context; MEM owns address authority. Dynamic TLS services do not imply static TLS directory or general segment support. |
| Exceptions | Machine owns the architectural condition and defined effects. EXEC owns propagation, stopped state and transitions. Platform owns delivery/dispatch policy; ABI owns unwind conventions and frame/register encoding; format parsing supplies metadata. Current fault tagging is not a complete Windows exception implementation. |
| System-service invocation | Platform owns service behavior; ABI owns the entry convention/marshalling; the machine frontend owns the instruction effect and admission. Import-based native services are not evidence of direct system-call instruction support. |
| Guest-visible structures | Platform specifies required observable fields and behavior; ABI supplies one concrete layout satisfying those requirements under machine constraints. Neither the platform-profile row nor the ABI becomes a second mutable copy of a layout. |
| Native service calls | The existing shared `ServiceBinding` catalogue remains the single native signature authority. Guest-boundary adaptation references that authority; HOST defines the native ABI implementation side. |

The current `forge::win64` catalogue rejects its unsupported alternative,
variadic and unwinding convention categories and broad float/vector/aggregate
signatures. Dedicated bounded initializer and cleanup callback paths remain as
implemented. A future ABI family does not bypass these gates.
[Catalogue](../runtime/include/forge/service_signature.h) ·
[Callback contract](runtime-architecture.md#crt-initializer-callback-design) ·
[ARCH2-D04–D05, D12]

## 2. Composition and one source of configuration truth

### Conceptual guest execution profile

The following names describe information, **not a C++ type, schema, registry or
new configuration file**:

```text
GuestExecutionProfile
  machine and execution mode
  platform profile reference and semantic revision
  guest data model and admitted ABI/boundary variants
  executable format/variant compatibility requirements
  guest feature policy and architectural semantic contract
  platform execution requirements and supported entry contracts
```

A profile denotes a supported semantic family. Its **selected instance** is
constrained by the concrete binary, guest bases, provider requirements and compile
options. A friendly name alone never establishes artifact compatibility. The
resolved plan records the selected requirements and provenance; components derive
only the portions they consume. No free-form override can make an unsupported
pair valid. [ARCH2-D06–D08]

The native target remains separate from the guest profile. HOST owns its
resolved-target model; this document supplies no competing native-target schema.
At the original ARCH.3 baseline the production target was still hardcoded. The
merged [HOST.0 target model](research/host-portability/target-configuration.md)
and the inspected [pending HOST.1 specification](https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md)
were integration inputs, with their historical status preserved. HOST.1 is
implemented at the INT.2 baseline recorded below. [ARCH2-D07]

The accepted INT2-D03 handoff uses HOST.1's **GuestInterpretation** as the narrow
guest-selection representation. The compiler's **guest admission operation**
validates it against the observed image; HOST owns only native selection and
compatibility. A requested/default tuple is not an admitted value. The native-only
resolver must expose no image-admitted guest selection. A compiler-owned,
immutable validated view of the same tuple reaches recovery without owning or
borrowing a native TargetMachine. The broader GuestExecutionProfile stays
conceptual; the eventual RTP plan can own/project this same selection.

The architectural handoff is accepted; its decoder integration remains
unimplemented. The remaining implementation and qualification gates are in
[ARCH.4](#9-first-production-representation-and-arch4). The following diagram
describes the **eventual RTP composition**, not prerequisites for ARCH.4.

```mermaid
flowchart TD
    Facts["Observed image facts and selected requirements"] --> Plan["RTP resolved compilation plan"]
    Guest["Guest profile definitions"] --> Plan
    Providers["RTP provider resolution"] --> Plan
    Host["HOST resolved native target"] --> Plan
    Plan --> Compiler["Compiler semantic and target views"]
    Plan --> Build["BUILD product identity and publication"]
    Build --> Artifact["Artifact execution data and native code"]
    Artifact --> Process["Runtime admission and instantiation"]
```

Arrows show inputs and derived products, not a new runtime dependency on research
metadata. The plan can reference HOST's immutable result; it must not duplicate
or independently resolve it. Runtime admission receives the necessary versioned
execution data and native ABI contracts, not provider manifests, source digests,
qualification ledgers or a selectable platform-profile key.

### Authority and derived representations

The following ARCH.3 model distinguishes eleven categories. INT2-D03 accepts
the guest-admission ownership, immutable same-image handoff and separation from
native resolution; it does not adopt every future mechanism in this table.
“Persist” describes an existing or owner-triggered requirement, not a new artifact
schema. The
[source/consumer inventory](research/guest-composition-inventory.md) pins the
implementations and pending contracts behind each row.

| Category | Owner, origin and selection | Validation | Immutability, lifetime and persistence | Consumers |
| --- | --- | --- | --- | --- |
| Observed executable facts | InputFile/ParsedImage own captured bytes; ImageParser derives COFF machine, PE variant and metadata from that snapshot. | Parser checks structure/ranges and current supported format. An override never rewrites an observation. | Snapshot immutable until its last borrower retires. Original bytes and owner evidence are retained where their existing contract requires; no ARCH manifest. | Analysis, recovery, loading, publication source protection. |
| Explicit requests | Caller/CLI owns LiftRequest and HOST's TargetRequest; defaults have explicit current-target provenance. Entry contract and guest base are independent choices. | Owning compiler boundary validates supported combinations and consistency with observations. Requests are constraints, not evidence. | Caller may edit before selection; selected values must be detached from later request mutation. No new CLI field or persisted request is required. | Guest/native admission and compilation orchestration. |
| Inferred guest requirements | Recovery, ABI/catalogue and future RTP discovery derive calls, effects, state and provider requirements from source evidence. | Requirement owner validates origin, completeness and compatibility; absence of evidence is not a default signature or supported feature. | Provisional until required closure/convergence; dependencies are invalidated when their inputs change. Existing readiness/evidence records retain provenance. | Binding, proofs, qualification applicability, code generation and future BUILD summaries. |
| Machine and execution mode | Compiler guest admission selects the one bounded pair using observed AMD64 PE32+ facts and current implementation constraints. CPU defines its meaning. | Reject contradictory machine/mode before decoding; per-instruction operand/address forms remain CPU-owned. | Fixed per interpretation attempt. Recovery owns/copies its narrow validated view; no runtime profile field in ARCH.4. | Decoder, recovered group, shared operand model, proof transfer and lowering. |
| Platform and ABI requirements | Windows compatibility and win64 catalogue/layout contracts define the current supported environment; future RTP PlatformProfile owns platform semantics. PE metadata alone does not prove every ABI. | Guest admission checks the family; each typed service/callback edge checks its precise convention, layout, signature and effects. | Current specialization remains fixed. Future selected variants are immutable plan inputs; serialization only with an actual owning artifact consumer. | Loader, stack/call adapters, provider compatibility, guest-visible structures and IO contracts. |
| Guest feature policy | CPU owns instruction restrictions, architectural effects and qualification; platform owns constraints on OS-enabled state. Current bounded policy is implicit in admitted implementations. | Decoder recognition and native feature availability do not authorize instructions or guest advertisement. CPU-D9 and applicable evidence remain separate. | Fixed for an attempt; no new feature enum, CPUID policy or serialized feature catalogue. Owner evidence retains actual form/configuration applicability. | Instruction admission, future exposure, proofs, CPU qualification. |
| Resolved provider requirements | Current import binding uses the existing supplied service catalogue; future RTP owns closure, selection provenance, occurrences and state-domain assignment. | Each binding must meet guest ABI, platform, memory and execution obligations; unknown or incompatible dependencies reject. | Catalogue borrows retain their existing lifetime. Future resolved bindings freeze before dependent emission; runtime instantiates without selecting again. | Lowering, artifact requirements and runtime composition. |
| Resolved native execution target | HOST owns native ISA/ABI/layout, CPU/features, object/link format and deployment/runtime compatibility. BuildEnvironment observes build facilities separately. | One native resolver checks supported target and actual facilities before the first native-sensitive consumer; deployment-only requirements are checked before entry. | Immutable native result; HOST.1 is implemented at the INT.2 baseline, with the current bounded native target unchanged. HOST/BUILD own any native identity and serialization. | Native IR layout, ABI validation, backend, linking and startup. |
| Compilation configuration | Compiler orchestration combines snapshot, selected guest/base/entry, stable analysis/bindings, native result and compile options; future BUILD owns unit/product identity. | Freeze after required closure with actual instruction-admission configuration and evidence-relevant inputs fixed. Existing qualification owners assess applicability; the compiler gains no research-ledger query. BUILD validates assembly/reuse compatibility. | Immutable for emitted products. BUILD owns canonical identity, dependency/invalidation records and any serialization. CompilationProfile remains telemetry. | IR generation, native backend, publication and future reuse. |
| Artifact execution requirements | Compiler/artifact owner encodes the existing versioned descriptor and runtime contract; requirements derive from the above configuration. | Current runtime checks supported version, nonnull entry, tables/extents and mappings before occurrence publication. Entry/table provenance from the same translation remains a trusted caller invariant, not something these checks prove. Future native/capability requirements need their owning validation contract. | Current descriptor versions retain implicit x64 meaning. MEM/RTP/HOST/BUILD add fields only with their versioned consumer; ARCH.4 adds none. | Managed registration, startup and execution admission. |
| Live process/execution state | Core, EXEC, platform and provider owners create process/thread/invocation/occurrence identities, stacks, mappings and mutable resource state. | Their live admission, ownership and retirement checks remain authoritative on each operation. | Mutable under owning rules; configuration compatibility is not a live capability. Live IDs/native pointers never enter compilation cache identity. | Guest execution, memory operations, services, cancellation/completion and teardown. |

**No duplicate selectors.** HOST's guest request, the validated compiler value,
recovery's decoder settings and the eventual RTP projection refer to one semantic
selection. A request-to-validated-state transition is legitimate; independently
editable selected tuples are not. The shared service catalogue remains the sole
native signature authority. BUILD's interpretation identity is broader than the
narrow guest tuple because it also binds content, parser/loader assumptions and
semantic dependencies. BUILD.1a's implemented PublicationIdentity protects physical
input identity; it is not another semantic identity.

Machine-specific register masks, operand widths, ABI offsets and return geometry
remain implementation constants. Current GuestMemory stack aliases derive the
FORGE_RT contract. Core placement limits, Win32 API limits and non-wrapping
descriptor extent validity answer different questions; merging them would change
admission. A native target's data layout cannot supply guest pointer widths.

Views may borrow only within an immutable owner's lifetime. A recovery group
continues to borrow its source image and catalogue while owning decoder/CFG
storage. A produced LLVM module remains independent of those owners. Pending
BUILD.1a's detached backend must receive only owned serialized IR/configuration,
without preserving a source-image, group, native-target or LLVMContext borrow.
[ARCH3-D01–D03, D06–D09](research/guest-composition-decisions.md#arch3-decision-map)

### What freezes, and when

There are **two compiler freeze points**. Interpretation must be settled before
decoding under it. The complete compilation configuration can settle later,
after recovery and provider analysis discover the required dependencies.
Neither requires a new pipeline framework.

| Phase | Required predecessor and authoritative action | Product and allowed later work |
| --- | --- | --- |
| F0 — capture and observe | Open one input, preserve immutable snapshot/physical identity, parse under existing strict AMD64/PE32+ admission. Separate requests from observed facts. | Source observations. Current range/unwind analysis already uses that fixed parser contract; ARCH.4 does not generalize parsing. |
| F1 — freeze guest interpretation | Compiler guest admission validates the requested/default bounded tuple against that same image before constructing the decoder. Validate platform/ABI-family compatibility; keep EntryMode/LiftOutput independent. | Immutable validated selection, with no native-only or default-request path masquerading as admission. All subsequently affected guest analysis uses it. |
| F2 — discover and converge | Recover source under F1. Discover imports, callbacks, callee roots, effects and memory/execution requirements. Validate each required ABI edge; apply current recovery/proof convergence. | Provisional graphs/proofs and requirements with dependencies. Compatible discoveries may extend/recompute analysis; they cannot mutate F1. |
| F3 — resolve remaining requirements | Current catalogue resolution, or future RTP closure, resolves all requirements needed by the selected output. HOST resolves one native result before native-layout-sensitive work. | Validated bindings, native configuration and execution requirements. HOST.1 currently resolves before recovery; preserving that earlier order is valid. No requirement is presumed closed merely because parsing finished. |
| F4 — freeze compilation configuration | Required closure/convergence and the actual instruction-admission configuration are known; entry, guest base/planned placement, bindings, semantic options, native target and backend configuration agree. Freeze the inputs relevant to existing evidence assessment. | Immutable inputs for IR/artifacts. CPU-D9 and qualification applicability remain with existing development/qualification owners. No new per-input compiler ledger query or profile-wide qualification gate is introduced. |
| F5 — emit, assemble and publish | Generate and verify IR only from the frozen inputs. BUILD/HOST validate native and product compatibility; publication retains existing input/destination protection and atomic replacement. | Complete output or classified failure preserving previous destination; no publication of a provisional configuration. |
| F6 — register | Runtime validates the artifact's supported encoded requirements and separately permitted process inputs, then stages mappings/resources before publishing the occurrence. Current entry/table pairing still relies on trusted same-translation provenance; future native-capability checks belong to their versioned owner. | Frozen semantic requirements for that occurrence plus live owners. Future runtime-chosen stack placement must satisfy MEM's compiled requirements. |
| F7 — admit and retire execution | EXEC/MEM/platform validate current invocation, memory, callbacks, terminal propagation and cleanup. | Live state may change under its owners; no provider reselection, profile mutation, implicit resumption or concurrency permission. |

Native resolution and requirements discovery have a **dependency order**, not a
mandatory new total ordering. Host-independent recovery may run before final
native selection; native layout-sensitive analysis may not. At the inspected
HOST.1 seam, native resolution already happens before recovery, and ARCH.4
preserves that order for compilation. Guest-only admission/recovery remains usable
without allocating a native target machine.

A discovered dependency can either be compatible with frozen interpretation,
contradict it, or remain unresolved. Compatible requirements join a finite worklist;
affected proofs/bindings are recomputed until the owner establishes closure.
Contradiction or unresolved required compatibility rejects. There is no automatic
“try another ISA/ABI until the input works” loop. An explicit new interpretation
starts a new attempt from immutable observations, discarding the products below.
The current fixed target needs no new resolver iteration infrastructure.

| Changed input or newly discovered contradiction | Products discarded/recomputed before further use | What may survive |
| --- | --- | --- |
| Machine/mode, data model, guest ABI or guest semantic/feature contract | Dependent decoding, CFGs, register/operand interpretations, call/address/flag proofs, summaries, bindings, qualification applicability, IR and native products. Interpretation-sensitive parse/analysis also restarts if its contract changes. | Original immutable bytes, physical input identity and observations proved independent of the changed interpretation. |
| New roots/callers/provider edge under unchanged F1 | Affected graph membership and transitive call/effect/address/flag proofs, service/resource requirements, summaries and qualification applicability; regenerate dependent IR. | Independent observed/decode facts only where the current owner establishes applicability; ARCH.4 introduces no reuse mechanism. |
| Guest base, planned image topology or loader/binding assumption | Address/relocation/binding and transitive semantic proofs, emitted IR/artifacts and BUILD identities that depend on them. | Snapshot; guest-machine facts whose independence is established. Live occurrence IDs never substitute for planned placement. |
| Native target/layout/features/runtime or optimization contract | HOST resolution and every affected native-layout-sensitive proof, ABI type, IR, object, link product and applicable execution evidence. Retagging populated IR is invalid. | Only separately established host-independent source/recovery products; current IR is target-sensitive. |
| Transformed bytes or PATCH interpretation | Ordinary parsing/admission and conservative full downstream regeneration for the initial PATCH profile; original and modified evidence remain distinct. | Immutable original source and transformation provenance; no automatic transfer of original qualification. |
| Runtime-supplied values permitted by the artifact | Runtime validates them against frozen requirements and stages or rolls back its own live state. | Compiled artifacts remain usable only within their stated requirements; a runtime failure cannot retroactively authorize compilation. |

The invalidation rules preserve CPU's actual evidence associations and owner
configuration contracts. Reassessment of affected qualification claims belongs
to the existing development and evidence workflows; it is not a new compiler
pass or a requirement that every existing instruction debt be closed before
ordinary compilation. These rules introduce no ARCH digest, cache key or
artifact protocol. Existing function entries retain their own storage and
lifetime rules; F6 is not imposed on an un-managed function just because its
machine interpretation matches a managed executable.
[ARCH3-D04–D05](research/guest-composition-decisions.md#arch3-decision-map)

## 3. Component ownership matrix

These assignments validate and refine the task's preliminary matrix. The
mechanism/policy splits below prevent two owners from authorizing the same effect.

| Concern and authoritative owner | Consumers and required information | Information excluded from the boundary | Extension mechanism and track |
| --- | --- | --- | --- |
| Instruction semantics — machine frontend/CPU | Decoder, recovery, lowering: mode, instruction form, effects and qualified restrictions | Host opcode equivalence or OS name as a substitute for guest semantics | ISA-specific rules with CPU form obligations; CPU/ARCH |
| Register state — machine-specific execution representation | Lowering and EXEC transitions: register model, defined/origin state and required materialization | A universal register bag in memory core; host register numbers | Specialization behind existing execution representation; CPU/EXEC |
| Architectural address arithmetic — machine frontend | Address facts and generated access: normalized result plus required architectural validity/fault facts | Wraparound hidden inside range validation; host-pointer arithmetic | ISA/mode-specific lowering and qualification; CPU/MEM |
| Range authority — core address space | Every memory consumer: normalized address, non-wrapping extent, access intent and approved enforcement limits | ISA identifiers, ABI layouts, platform version, provider selection | Extend current checked mechanisms only for a consumer; MEM |
| Virtual-address policy — platform composition, enforced by core | Loader/stack/memory paths: permitted envelope, reservations, geometry and budgets | Calls from core into Win32; host page size as guest policy | MEM D-P1 data boundary; ARCH/IO/MEM |
| Guest pointer/data layout — guest ABI under machine constraints | Marshalling, TLS/structure readers and loader: width, endian, alignment and field layout | Native `sizeof` or LLVM target layout as guest layout | Concrete qualified ABI adapters/layout definitions; RTP/CPU |
| Stack storage and lifetime — EXEC/MEM | Admission, calls, cleanup: bounds, backing identity, incarnation and protected metadata | Calling-convention policy in the allocator | Accepted MEM.3 interface evolution; EXEC/MEM |
| Stack geometry/conventions — machine/ABI and platform policy | Call lowering and process composition: return width, alignment, reserved areas, reserve/commit/guard requirements | Duplicated compiler/runtime constants with independent authority | Qualified ABI description plus MEM D-P3 handoff; ARCH/EXEC |
| Executable parsing — format component | Analysis/loader: validated machine tag, format variant, image fields, relocations, TLS/unwind metadata | A claim of runtime compatibility from structural validity | Extend parser for a qualified format consumer; ARCH/RTP |
| Loading policy — guest platform, orchestrated by compiler/managed composition | Image plan and registration: placement, permitted directories, relocations, imports, initialization requirements | A parser choosing providers or invoking guest initialization | Existing image plan and RTP occurrence contracts; RTP/IO |
| Runtime service semantics — platform or runtime-family owner | Guest call adapters: observable contract, errors, state and lifetime effects | HOST error values used directly as Windows behavior | Existing Win32/CRT owners and service catalogue; IO/RTP |
| Runtime call adaptation — ABI adapter | Compiler and native service boundary: guest signature/convention, memory effect and native signature reference | A second signature catalogue or host-cast guest pointer | Extend one binding contract with a concrete adapter; RTP/HOST |
| Native code generation — compiler using HOST target | LLVM/backend/linker: resolved triple, native ABI/layout, CPU/features and deployment requirements | Reinterpreting guest semantics from target triple | HOST target owner, existing output stage; HOST/BUILD |
| Native resource realization — HOST mechanisms | Core/platform services: owned storage/descriptor/synchronization result and explicit failures | Guest policy, Windows identity or global signal changes hidden in a mechanism | Narrow host mechanisms with qualified ownership; HOST/IO |
| Artifact compatibility — BUILD/artifact owner | Link, cache, registration: required semantic/native/schema contracts, concrete image bindings | ARCH cache, magic profile-name equality, implicit legacy reinterpretation | Existing artifact versioning and BUILD identity; BUILD/RTP |
| Architectural feature exposure — CPU definition plus platform/ABI constraints | Admission and future query services: explicitly supported virtual feature/state policy | Raw host CPUID values; decoder recognition as qualification | CPU-owned obligation/advertisement gate; CPU/CONC |
| Machine exceptions/platform delivery — CPU, EXEC, platform and ABI in order | Transition/result/unwind paths: architectural cause/effects, controlled dispatch and frame convention | One shared 'exception handler' owning every layer | Existing outcome taxonomy first; future separately qualified delivery; EXEC/CPU |

The compiler may contain parsing and Windows loading checks in the same source
component today. This matrix specifies their **decision ownership**, not a demand
to split files or introduce virtual interfaces. Equally, stack geometry has
several inputs but one resolved value per consumer; it has no competing allocator
and ABI policy engines. [ARCH2-D03–D05, D09–D12, D17]

```mermaid
flowchart TD
    Machine["Machine and ABI lowering"] -->|normalized addresses and access intent| Memory["MEM address authority"]
    Platform["Platform semantics and policy"] -->|enforcement data| Memory
    Execution["EXEC admission and stack lifetime"] --> Memory
    Platform --> Execution
    Machine --> Execution
    Memory --> Native["HOST storage and synchronization mechanisms"]
    Platform --> Native
```

Arrows are allowed dependency/information directions. Memory does not depend on
machine, ABI or platform implementations to interpret an access.

## 4. Guest addresses and data-model integration

Retain the existing 64-bit **internal carrier** and checked start/length contracts.
This is compatible with a future 32-bit guest because a carrier's capacity is not
the permitted architectural envelope. No reinterpretation of current versions
1–8 or extra low-address host reservation is required by the conceptual model.
[ARCH2-D09; ARCH.1](research/guest-architecture-extensibility.md) ·
[Guest ranges](../runtime/include/forge/guest_range.h)

The ordering is:

1. Machine lowering evaluates the guest instruction's address arithmetic,
   including admitted truncation, extension, segment contribution, validity and
   fault/progress rules. It cannot substitute a generic host integer calculation.
2. The ABI decodes a stored pointer or boundary argument according to its exact
   width/representation when the access originates at an ABI boundary. It does
   not silently truncate an invalid runtime API argument.
3. The memory operation receives a normalized guest address, an explicit extent
   and access intent. It checks the complete, non-wrapping range and relevant
   address-policy limits before granting access.
4. Core resolves the authorized guest range through allocation/backing/view
   identity. The resulting native view is a scoped implementation value, subject
   to the existing borrow, lifetime, alias and execution-safety rules.

For an **illustrative 32-bit arithmetic operation**,
`(0xfffffff0 + 0x20) mod 2^32 = 0x10`. That result can be widened to the carrier
without changing its value. In contrast, an eight-byte memory range beginning at
`0xfffffffc` ends at `0x100000003`; it does not become a two-part range wrapping to
zero merely because pointer storage is 32-bit. Such a range cannot be admitted by
a proposed flat envelope ending at `0xffffffff`. Exact instruction behavior at
segment limits, including ARCH.1's full-limit caveat, still needs the selected
x86 instruction/profile qualification. This arithmetic example asserts neither
universal x86 fault behavior nor Windows x86 support.

Memory core does not obtain those limits by switching on `WindowsX86`. Process
composition eventually supplies the required immutable numeric enforcement data
through **MEM D-P1**, with its existing consumer gate: consolidated constants now,
PE stack geometry as the typed-value consumer in MEM.3. ARCH.2 adds no earlier
policy object or production dependency. Existing inaccessible ranges, reserved
allocations, permissions and commitment remain under MEM. Their storage does not
need to fit below 4 GiB to represent 32-bit guest VAs. Guest-to-native resolution
must not equate either address with the other.

Serializing a pointer into guest memory uses the guest layout; storing a native
address in that field is never a valid shortcut. A 32-bit integer field in a
64-bit ABI stays 32-bit. A PE RVA remains a format-relative offset with checked
base addition. A handle remains its platform-defined opaque representation,
even if it shares the numerical width of a pointer. [ARCH2-D10;
MEM distinctions](guest-memory-architecture.md#required-distinctions)

## 5. Selection, compatibility validation and rejection

### Origin and discovery

Initially the only available composition is the existing compiled-in target.
Observed PE machine/format fields constrain it; a target request cannot override
them. Some platform/ABI requirements can be inferred from imports or metadata,
with their inference provenance retained. Fields that do not identify the
required convention, platform semantics or layout remain unknown. A familiar
file extension or OS label does not supply missing evidence.

When a real consumer needs multiple choices, use a **closed set of supported
compositions** with component-owned predicates, not registration of arbitrary
ISA/OS/ABI strings. The CLI and embedding API should expose the same read-only
capability descriptions: composition identity, entry/output modes, relevant
restrictions and build-enabled runtime/host requirements. Discovery reports
available capability; actual input admission still validates every requirement.
No discovery API is implemented here, and current consumers retain their current
request types. [ARCH2-D16–D17]

### Validation lifecycle

| Stage and responsible owner | Required checks | Failure/publication rule |
| --- | --- | --- |
| Capture and parse — input/format component | Stable snapshot; bounded structural records; machine tag and format consistency | Malformed input remains distinct from a well-formed unsupported format/machine. No reinterpretation from host defaults. |
| Guest interpretation — compiler composition | Valid machine/mode pair, platform/data-model/ABI constraints, entry contract, supported format relation | Contradictory observations and requests are conflicts; missing interpretation evidence remains ambiguous or unsupported. |
| Platform loading — platform/image-plan owner | Sections/segments, placement, relocation forms, import/export/TLS/unwind requirements, required initialization | Structural parsing does not waive loader policy. Existing rejection gates remain in force. |
| Guest capability admission — CPU/EXEC/MEM | Recovered forms/effects, feature policy, address model, stack/entry requirements, callbacks, concurrency and fault obligations | A recognizable profile does not admit unsupported instructions, execution effects or memory behavior. |
| Provider resolution — RTP/catalogue | Exact required contract, platform semantics, guest ABI/adapters, state sharing, memory effects, dependency closure and native requirements | Wrong ABI/platform, unresolved bindings or unsupported effects reject the composition. An explicit choice is not silently replaced. |
| Host resolution — HOST | Target-native ISA/ABI/layout/object/link/deployment requirements and necessary memory/execution facilities | Build-host availability is not target capability. A statically knowable target-capability mismatch fails before native publication. Deployment facts unavailable to the compiler remain explicit runtime preflight requirements; registration/pre-entry must reject an incompatible actual host before guest execution. |
| Freeze and emit — compiler/BUILD | One resolved plan; all owned projections agree; producer/semantic contract identity recorded | No partial accepted plan or cache hit can bypass earlier checks. Output staging preserves existing publication behavior. |
| Link/publish — BUILD/output | Native product/runtime contract, artifact schema, resolved imports, complete output identity | Reject incompatible objects/runtime archives. Current literal layouts remain their existing contract until versioned evolution. |
| Register/instantiate — managed composition/runtime | Supported descriptor and required native/runtime contracts; checked mappings, claims and resources; runtime-supplied values within compiled limits | No guest entry before successful registration. Failed staging follows existing rollback and retry rules. |
| Invoke/retire — EXEC/MEM/platform | Existing dynamic admission, ownership, bounds, termination and resource rules | Static compatibility is not a durable access capability or permission to reenter retired execution. |

These are **responsibilities**, not ten new passes or classes. Checks may share
existing stages as long as their owner, required inputs and failure semantics are
clear. Resolution can revisit requirements before freezing; it must not emit code
with a provisional ABI and reconcile it after publication. Error categories use
Forge's existing distinction among malformed, unsupported, ambiguous/conflicting,
I/O/resource and internal failures. Future concrete diagnostics must be defined
where the relevant component knows the cause; ARCH.2 invents no public codes.

The negative walkthroughs cover machine/mode, PE variant, ABI, provider, host,
feature and legacy-artifact mismatches. They are design checks, not new executed
rejection tests. [Scenario F](research/guest-composition-scenarios.md)

## 6. Runtime-provider composition

RTP retains provider selection, contract resolution, occurrence sharing and state
domain ownership. ARCH adds the interpretation constraints that a selected offer
must satisfy. A reusable algorithm, a guest binary and a native adapter are
separate compatibility claims. [ARCH2-D12;
RTP forms](runtime-provider-architecture.md#provider-forms)

| Layer | Compatibility declaration or requirement | Reuse consequence |
| --- | --- | --- |
| Semantic implementation | Required platform/runtime-family behavior and effects | An algorithm may be reusable across profiles only when those semantics agree; result-value agreement alone is insufficient. |
| Guest ABI adapter | Concrete convention, argument/result/aggregate/variadic rules, layout and guest-memory effects | Several explicit, independently qualified adapters may share one semantic implementation. A cast or a changed pointer-width flag is not an adapter. |
| Translated guest provider image | Machine/mode, format, relocation/loading contract, ABI, dependencies and guest feature requirements | It goes through ordinary guest admission and translation. It is not a host-native library simply because its ISA matches the host. |
| Native service implementation | Shared catalogue signature and control-flow/memory contract, target-native ABI, required host facilities | HOST and the native linker validate the native side; the guest address space and service adapter remain necessary. |
| Runtime state and memory | RTP domain/occurrence assignment, core address authority and admitted execution effects | Supporting two adapters does not duplicate a shared CRT or merge independent occurrences. A profile never becomes another state owner. |

For a future Windows x86 import, a Windows x64-only native service binding is an
incompatible offer even if its DLL/export spelling matches. An explicitly
qualified x86 guest adapter could reach the same platform-semantic implementation
through the appropriate native ABI, while preserving the one service-signature
authority. An unknown pointer/aggregate layout blocks that route. The adapter
converts representations; it does not translate Windows behavior into whatever
the host happens to do.

Technical compatibility and behavioral evidence are separate. The existing RTP
proposal can record an explicit acceptance of **unqualified behavior** within its
own limits; it cannot make a demonstrated ABI mismatch, unsupported machine,
unavailable host capability or unresolved dependency valid. ARCH creates no new
acceptance path and does not relax CPU-D9. Runtime registration instantiates the
resolved result and does not repeat provider discovery.

## 7. Compilation, artifacts and reuse

### Five compatibility categories

| Category | Inputs that must participate when relevant | Owner |
| --- | --- | --- |
| Guest-semantic identity | Machine/mode and instruction-semantic contract; ABI/data model and boundary adapters; platform semantic assumptions; guest feature/exposure policy; entry contract; planned image-role/occurrence topology, selected guest bases and loader assumptions; no live occurrence IDs | Component definitions and the guest member of the RTP plan |
| Host-execution identity | Resolved native ISA/ABI, target triple/data layout, native CPU/features, OS/object/link format, deployment/runtime contract and required facilities | HOST |
| Compilation-configuration identity | Exact input snapshots and planned image placement, recovered membership, plan/bindings, compiler/LLVM version, relevant options and passes, lowering/semantic revisions | BUILD using compiler and RTP inputs |
| Artifact-format identity | Descriptor schema/layout version, callable/native interface representation and serialized-product interpretation | Artifact/runtime ABI owner with BUILD |
| Runtime requirements | Required native service ABI, resolved state/initialization data, memory/execution capabilities and ABI-visible layout contract | RTP/EXEC/MEM/HOST, validated by artifact admission |

A schema version identifies representation, not all semantics. A profile label
identifies a semantic family, not exact toolchain compatibility. Conversely,
qualification receipts and provenance remain in the existing evidence mechanisms;
they do not become live process lookup data. Requirement fingerprints or semantic
versions are design obligations for a future concrete consumer, not a new ARCH
hashing protocol. BUILD owns canonical identity serialization, comparison and
cache invalidation. [ARCH2-D13–D15]

### Reuse boundaries

The detailed [artifact reuse matrix](research/guest-composition-scenarios.md#artifact-reuse-boundaries)
identifies reusable inputs, target-sensitive products and their invalidation
conditions. Captured bytes and some structural/guest facts can in principle be
shared across hosts under their own interpretation contracts. Current emitted
LLVM IR already contains native layouts and runtime interfaces; native objects
also embed selected guest placement. Changing a target triple or matching ISA
names does not establish reuse.

Compilation identity may include **planned image roles/occurrence topology and
selected load bases**, because translation and binding depend on them. It must
exclude a live process's image-occurrence identity, address-space ID, allocation
incarnation and native storage addresses. One compiled artifact can still be
instantiated in independent processes satisfying the same planned requirements.
This preserves [BUILD's occurrence distinction](research/compilation-unit-contracts.md).

These are architectural possibilities, not cache features. Preserve BUILD.1's
conservative identity/reuse proposal and existing publication ownership. Preserve
legacy artifact versions 1–8 as the current x64 contract. Before a second guest
profile can be admitted, the compiler and runtime must distinguish required guest
machine/mode/ABI/platform-semantic contracts through an explicitly designed,
versioned compatibility path. Legacy absence means **legacy x64 interpretation**,
not wildcard compatibility; no old native structure is reinterpreted or extended
in place. HOST owns any native contract handshake, and BUILD/RTP own its artifact
integration. [ARCH2-D13, D15;
BUILD contracts](research/compilation-unit-contracts.md)

A future immutable semantic/ABI discriminator or requirement fingerprint may be
carried only where the owning versioned contract needs compatibility validation
or execution behavior. It is not a runtime lookup key for profile or provider
selection. Source/toolchain provenance and qualification digests remain outside
live policy; this distinction does not prescribe a fingerprint format.

## 8. Architectural validation and cross-track consequences

The [scenario package](research/guest-composition-scenarios.md) applies the model to:

1. Current Windows x64 → macOS ARM64, retaining every present restriction.
2. Hypothetical Windows x86 → macOS ARM64, replacing frontend/ABI/layout/loading
   specializations while preserving memory/backing and execution ownership.
3. Hypothetical Windows x64 → Linux ARM64, retaining guest contracts while changing
   HOST realization and native products.
4. Hypothetical Windows x64 → Linux x64, retaining translation, checked memory,
   guest calls and platform services despite matching ISA names.
5. Hypothetical Linux x64/ELF/System V, testing identity separation only.
6. Incompatible combinations, with the responsible rejection stage and missing
   requirement identified.

These are **design walkthroughs**. No Windows x86, Linux guest/host, mixed-mode,
ELF loader, general unwind, concurrency or feature-advertisement support was
implemented, executed or qualified by ARCH.2.

The [integration matrix](research/guest-composition-integration.md) identifies
contracts, overlaps, leakage and handoffs for MEM, CPU, EXEC, CONC, RTP, IO, HOST,
BUILD and PATCH. No concrete contradiction requires reopening accepted MEM
D-P1–D-P7, runtime ownership or CPU-D9. Existing limitations and pending owner
contracts are recorded as expansion gates. Ordinary work within the current
configuration continues under its own accepted contracts.

## 9. First production representation and ARCH.4

<a id="alternatives-and-recommendation"></a>

### Alternatives and accepted scope

INT2-D03 accepts **D — integration through HOST.1's existing
configuration representation**, with a compiler-owned guest-only admission
boundary. The first value is a validated, immutable view of its current
GuestInterpretation tuple. It is not the complete conceptual GuestExecutionProfile.
The original ARCH.3 recommendation was conditional on acceptance and availability
of that seam. HOST.1 is implemented at the INT.2 baseline; the accepted decoder
handoff still requires the implementation and qualification gates below. The
other ARCH3 decisions retain their own dispositions.

| Alternative | Current consumers and correctness | Authority, lifetime and dependency direction | Cost, extensibility, testing and impact | Disposition |
| --- | --- | --- | --- | --- |
| A — keep compiled-in specialization; improve validation/provenance only | The audited production profile admits one AMD64 PE32+ configuration, but leaves HOST's selected guest value disconnected from recovery. | No new owner/lifetime; existing components retain their constants. | Lowest immediate cost; existing tests apply. It cannot demonstrate one passed selection across the HOST/recovery seam. | Existing bounded behavior remains until D is implemented and qualified; superseded as the selected architectural direction by INT2-D03. |
| B — independent minimal immutable ARCH descriptor | Could serve admission/recovery, but duplicates the already-proposed HOST tuple unless that owner deliberately replaces its representation. | Requires reconciling two similar types or a new owner; otherwise source of truth and lifetime diverge. | Small in isolation, unnecessary migration/parallel-work cost now. Future extensibility does not justify a sibling selector. | Reject as a separate implementation. A bounded validated state of the existing tuple is part of D, not a second descriptor. |
| C — complete guest execution profile | No current consumer needs all platform/provider/feature/state dimensions as a production object. | Would require unfinished RTP/platform/feature and artifact contracts, with premature lifetime/serialization policy. | Largest integration and test surface; blocks unrelated tracks without solving more of the current decoder handoff. | Defer until named consumers require each field. |
| D — integrate existing configuration owner | HOST.1 already validates a guest request before compilation. Recovery is the missing current consumer; native-only resolution exposes a provenance ambiguity. | Compiler guest admission owns the selected value. HOST retains one native resolver. Immutable owned/copyable guest state can outlive the native result without depending on its TargetMachine. | Small current-target change; targeted negative/lifetime/entry tests. Future RTP may own/project the same value; future CPU/ABI extensions remain explicit. | **Accepted under INT2-D03** for the bounded same-image guest handoff; implementation and qualification remain required. |

The exact production problem is **configuration provenance across an existing
boundary**, not a demonstrated current-main miscompilation. At the original
ARCH.3 cutoff the decoder and pending HOST admission both selected x64; INT.2
preserves that bounded observation with HOST.1 implemented. Independent selection
becomes an integration liability as explicit constraints acquire consumers.
[Inspected producer and decoder](research/guest-composition-inventory.md)
· [ARCH3-D01–D03](research/guest-composition-decisions.md#arch3-decision-map)

### ARCH.4 objective and prerequisite

**ARCH.4 — Bind current guest admission to recovery.** On an accepted integrated
HOST baseline, make every compiler recovery path consume the same image-validated,
immutable guest interpretation, while preserving current supported/rejected
behavior, output and runtime contracts.

Before implementation:

1. The applicable narrower architectural decision gate is satisfied by the
   December 9, 2026 (EST) explicit INT2-D03 approval. The complete ARCH3-D01–D12
   register is not adopted by this gate.
2. Require the final HOST.1 guest request/admission and native resolver seam to be
   accepted and merged, and re-inspect its actual revision. HOST.1 is implemented
   at the INT.2 baseline; bind the handoff to the actual integrated API rather
   than copying historical pending HOST files into an ARCH branch.
3. Reconcile any concurrent BUILD.1a lifetime changes at their final accepted
   revision. BUILD.1a's detached backend is implemented at the INT.2 baseline;
   recheck that lifetime boundary at the implementation revision. This does not
   require BUILD's proposed units or every BUILD research task.

The original ARCH.3 fallback retained A while HOST.1 was pending; that waiting
condition is superseded by the integrated HOST.1 baseline and narrow INT2-D03
acceptance. Production still retains its existing behavior until D is implemented
and qualified. The handoff needs no whole HOST roadmap, complete RTP plan, MEM.3,
IO.2b, CONC or REC implementation and does not block those independent owners.

### Selected representation and ownership

Use one **factory-restricted admitted value/view of GuestInterpretation**,
constructed only by the compiler's guest-only validation operation from a
ParsedImage and the existing guest request. It owns the small selected tuple,
has no public default construction as “admitted”, and exposes no mutable selected
fields. The request remains a request. The implementation may choose the C++
type name, but must preserve this request/validated-state distinction and one
semantic tuple definition.

The composed guest-plus-native resolution path obtains this admitted value.
The native-only result has **no admitted guest value**; represent that absence
explicitly rather than returning a default tuple as though it were validated.
Calling native resolution, observing a build host or possessing a default
GuestInterpretation must not authorize recovery. The guest-only validation
operation must not instantiate or retain a native TargetMachine.

Bind the selected value to the same parsed image/validated entry used for
recovery. If a public/compiler API can accept a value validated against another
input, it must validate compatibility at that boundary or make that misuse
unrepresentable. No new content hash is needed: existing image/entry ownership
and observed facts establish the current relation.

RecoveredFunctionGroup owns a copy of the small immutable selection, or a
borrow whose owner is demonstrably longer-lived than the group. Prefer a value
copy so the decoder is independent of a temporary target result. Decoder
construction derives its **unchanged** x86_64-pc-windows-msvc, generic and empty
feature settings from the single bounded selection. The x86 frontend owns this
mapping; native CPU/features are never an input. A bounded match/rejection is
sufficient; do not add a registry or general backend interface.

Recovery, proof transfer and lowering continue to share the recovered group,
decoded Step/InstructionOperands and existing x86 semantics. Do not add separately
editable machine/mode/feature arguments to every analysis pass. Preserve the
group's image/catalogue borrows. Destroy CFG steps and call indices before the
decoder's MC objects that they borrow; keep image/catalogue storage alive through
group use. Generated modules and any detached native backend cannot retain those
borrows.

The selected tuple's current addressBits means the admitted default architectural
addressing contract. It is not pointer width for every field, canonical-address
validity, a MEM envelope, native pointer width or an instruction address-size
override. Keep those distinctions in owner code; do not use it as a global mask.
The COFF machine tag remains a format observation for the current PE-only seam,
not a universal ISA enumeration promised for future formats.

### Initial consumers and file boundaries

| Component / expected files after HOST.1 lands | Required change and invariant |
| --- | --- |
| compiler/src/target/configuration.h and .cpp | Reuse the existing request. Expose guest-only validation and factory-restricted admitted state; represent its absence on native-only resolution. Preserve the sole native resolver and HOST diagnostics/layout contract. Keep helpers in this component; a small header extraction is justified only by an actual include/dependency need. |
| compiler/src/lift/recovery.h and .cpp | Connect ValidatedEntry/group construction to the admitted selection and derive decoder settings there. Every constructor/convenience path either receives the validated value or calls the same guest admission operation. No silent default bypass. Source-only recovery must remain usable without native resolution. |
| compiler/src/lift/lift.cpp; lift.h only if a documented internal interface requires it | Both generateIR overloads and generateExecutableIR use the shared admission result before recovery. Preserve runtime/checkedMemory/output checks, readiness/error context and entry semantics. No new user-facing options. |
| Existing group/operand/proof/lowering owners | Consume group interpretation by construction; no new selector or register/semantic refactor. Existing forms, modular arithmetic, flags, memory effects and call contracts are unchanged. |
| tests/unit/target.cpp in HOST.1; existing recovery/lift and integration suites | Add the focused provenance, contradictory-request, lifetime and entry-mode checks below. Update owning component docs in the same implementation PR. |
| Publication / detached backend if BUILD.1a lands | Preserve existing owned handoff and input/destination protections. Copy only any guest facts a real backend consumer needs; do not add persistence simply to keep the descriptor alive. |
| Runtime, service catalogue, artifact schema, MEM core | No changes for ARCH.4. Preserve existing registration versions, native C ABI and both runtime archives. |

Final filenames must be checked against the accepted HOST/BUILD revisions.
These boundaries are an implementation specification, not permission to import
a pending owner patch or to restructure its whole component.

### Validation and preserved behavior

Reject inconsistent observed machine/PE variant or unsupported requested
machine/mode/platform/data-model/ABI/admission at the earliest existing owning
boundary, before recovery or IR consumes the selection. Preserve the parser's
current malformed/unsupported distinctions and existing diagnostic precedence.
After HOST.1 lands, reuse its guest-configuration failure categories and owned
context; add no public diagnostic code merely for an internal descriptor.

Do not change allowed EntryMode/LiftOutput combinations. RegisterState remains
signatureless; WindowsX64I64Pair retains its typed function contract; checked
function entry retains its own optional registration; PeEntry still uses
generateExecutableIR and managed startup validation. A current x64 tuple does
not imply process services, checked memory, full machine state, PE lifecycle
completion, resumption or concurrency.

Preserve legacy artifact versions and their current x64 interpretation, all
registration rollback, runtime failure and terminal-result behavior. In
particular, pending CI.4c's PE-entry return-width/lifecycle proposals are separate
owner work; ARCH.4 must not narrow all RETURNED values or change host exit policy.

No instruction form, ABI adapter, provider, guest feature or native target is
added. If implementation accidentally requires a semantic change, stop and split
it into its owner task with CPU-D9 and relevant qualification. Current G9/G10,
IO binding A/B, retained completion and CONC admission gates remain open where
their owners say so.

### Required tests and native qualification

These tests verify externally relevant invariants, not merely that a field was
copied. Reuse existing suites/fixtures and avoid a second differential framework.

| Evidence | Required observation |
| --- | --- |
| Guest admission unit/contract tests | Default and explicit current tuple agree. Contradictory machine, mode, ABI/data-model, platform and supported-format facts reject with current classifications/context. Raw/default requests and native-only resolution cannot produce admitted recovery input. |
| Recovery-only integration | Existing direct recovery constructor and ValidatedEntry route use the same admission path without allocating a native target. Representative decoded instructions, CFGs/call edges and negative fixtures retain their behavior. |
| Selection lifetime | Mutating or destroying a caller's request/native result after selection does not alter recovery. Image/catalogue/MC borrows keep existing valid lifetimes; returned IR survives source/group destruction under existing module/LLVMContext rules. |
| Entry preservation | Exercise RegisterState, typed integer-pair, checked function, process artifact and PE-entry paths, including their existing unsupported combinations and readiness failures. Managed service restrictions do not leak into legacy modes. |
| Native independence | Native-only resolution supplies no guest admission; native configuration cannot alter the guest decoder or feature admission. The current supported native tuple and existing unsupported target cases suffice; do not implement another host to test this. |
| Service and publication integration | Existing service ABI fixtures retain argument/result widths and checked-memory effects. Rejected interpretation preserves input, prior destination and temporary-file cleanup. BUILD.1a lifetime tests remain applicable if landed. |
| Semantic preservation | Existing representative differential cases compare ordinary and optimized output with their independent reference, including register/flags, calls/stack and managed terminal behavior. No new form claim or changed observation contract is inferred from descriptor plumbing. |
| Native and quality gates | Run repository format-check, lint and focused tests; then required macOS ARM64 Debug/Release differential/integration and relevant sanitizer lanes at the actual implementation head. Any skipped/pending reference or native lane remains explicitly unqualified. |

ARCH.3 only inspects test sources and architectural paths; it does not claim these
ARCH.4 tests have run. ARCH.4 changes a production decoder-construction path even
if settings are unchanged, so portable type/link checks alone cannot establish
native preservation. Use the existing runner allocation and qualification policy;
no dedicated new platform matrix or CI schedule is part of this task.

### Completion and non-goals

Complete ARCH.4 in a dedicated reviewable PR with exact baseline/dependency
revisions, changed consumer paths, negative/preservation results and retained
native qualification. Leave merge to the requested review process.

Do not implement x86/PE32, another OS/host, mixed modes, feature advertisement,
universal state, complete RTP/provider selection, runtime profile lookup, memory
policy migration, artifact/schema/C ABI changes, independent ARCH identity/cache
protocol, general patching/recombination, or unrelated constant cleanup.
[Implementation dependency matrix](research/guest-composition-integration.md)
· [ARCH3-D12](research/guest-composition-decisions.md#arch3-d12--scope-arch4-and-its-acceptance-gate)

## 10. Open questions and required evidence

| Question | Precise work needed | Gate affected |
| --- | --- | --- |
| Which Windows x86 environment? | Select protected-mode/flat-segment restrictions, platform address limits, ABI variants and required runtime families using concrete inputs; qualify segment-limit/address-size behavior against an independent reference. | Second guest profile only. |
| ABI layouts, aggregates and variadics | Versioned signature/layout fixtures and native Windows observations for the exact boundary classes, including preservation, cleanup and failure effects. | Each new ABI adapter; no generic Windows-x86 claim. |
| TLS, exceptions and system-call entry | Separate metadata parsing, platform lifecycle/delivery, machine access/entry effects and unwind ABI qualification. | Relevant feature only; current rejections remain. |
| Guest CPU feature advertisement | CPU-defined virtual feature policy and dependencies on OS-enabled state, query instructions/services, admitted instruction forms and runtime state transitions; no host passthrough. | Before any feature-advertisement promise. |
| Semantic compatibility version granularity | BUILD/RTP/CPU/HOST choose the smallest concrete contract/version fields and canonical comparison needed by the first reusable product or second profile; preserve current descriptors. | Cross-configuration reuse/admission, not this design PR. |
| Integrated HOST.1 and BUILD.1a contracts | INT2-D03 accepts the guest-only validated handoff and detached lifetime constraints. Re-inspect the actual integrated revisions before code; preserve the original ARCH.3 pending-branch provenance. | ARCH.4 implementation and qualification remain open despite these integrated prerequisites. |
| Retained service memory and concurrency | Apply MEM/EXEC/CONC qualification and IO's A/B memory-authority gates to each blocking, retained or concurrent service profile. | Capability expansion; profile naming supplies no lifetime guarantee. |
| Additional platform/format | A real input and separate loader/ABI/service investigation. Linux/ELF separation here supplies no implementation specification. | Future dedicated track. |

An accepted handoff does not implement these mechanisms or resolve the empirical
questions. Exact investigation owners and blocking status remain in the integration
and decision ledgers, with the narrow INT2-D03 acceptance recorded below.

## 11. Validation and memory/resource safety

ARCH.2 and ARCH.3 use source inspection, explicit ownership/rejection
walkthroughs, documentation-link and decision-coverage checks, and independent
review. The inventory records the pinned inputs. Validation of links or decision
coverage is not experimental confirmation of a new architecture or target.

No production code, artifact schema, provider interface, runtime ownership,
workflow, reference expectation or evidence capture was changed. Core remains the
only guest-address authority; native backing and resource owners retain their
release obligations; process composition stages and rolls back registrations;
providers retain semantic state; execution owns admission and retirement. Derived
configuration views may not outlive their owners, and static compatibility may
not substitute for live memory authority. No new native allocation, borrow,
callback, cleanup path or sanitizer workload was introduced.

### Historical ARCH.2 validation

| Check | Result and boundary |
| --- | --- |
| Revision and source identity | Exact baseline Git commit/tree verified; materialized baseline file contents checked against pinned Git blob identities. Final scope check found 189 unchanged materialized source blobs outside the changed documentation. |
| Documentation structure | Six changed Markdown documents; 211 relative destinations checked for file existence and referenced anchors, balanced fences and consistent table widths. |
| Decision and task coverage | ARCH2-D01–D18 each includes problem, recommendation, alternatives/tradeoffs, evidence, consequences/dependencies and uncertainty. Scenarios A–F and all nine integration tracks are present. |
| Validator sensitivity | One-off scratch checker rejected planted missing-file, missing-anchor and undefined-reference defects without altering tracked files. It validates documentation, not architecture execution. |
| Independent review | Separate source/ABI, integration/task-coverage and HOST/BUILD/scenario reviews completed. Corrected decoder symbol, planned versus live occurrence identity, build-time versus deployment capability checks and preservation of signatureless guest calls. |
| Whitespace and scope | `git diff --cached --check` passed for the staged documentation package; only the five package documents and the documentation index change. |
| `make format-check` | Attempted; blocked because CMake is absent in the local environment. No formatting pass is claimed. |
| `make lint` | Attempted; blocked because the repository's lint preset/toolchain is not provisioned. No static-analysis pass is claimed. |
| Native CTest, Windows references and sanitizers | Not run locally: no production behavior changed, and this Linux environment lacks the provisioned native macOS target. No new-target or sanitizer qualification is claimed. |

The counts above describe the reviewed documentation, not a production capability
matrix. Hosted CI results, if available, belong to the exact published PR head;
this package does not reuse another branch's success as evidence.

### ARCH.3 validation record

ARCH.3's exact current checks and limitations are recorded in the
[reconciliation decision ledger](research/guest-composition-decisions.md#arch3-validation-and-limitations).
The preceding ARCH.2 counts and environment outcomes remain historical and are
not relabelled as new checks. This task changes only architecture documentation
and does not execute or qualify a new configuration.

<a id="int2-proposed-admitted-guest-handoff"></a>
<a id="int2-admitted-guest-handoff"></a>

## INT.2 accepted admitted guest handoff

**Accepted INT2-D03 (INT-R003/R013), December 9, 2026 (EST).** The
[explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts §9's existing Alternative D only within the authoritative image-admitted
guest interpretation and compiler-to-recovery handoff below. It supersedes the
earlier pending acceptance wording and selection of A as the fallback in that scope;
it does not adopt all ARCH3-D01–D12. The [INT.2 decision record](research/architecture-integration/int2/decision-register.md)
retains conditions, exclusions and open obligations. HOST.1 and BUILD.1a's detached
backend are implemented at
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`; historical statements above about
their pending branches describe the original ARCH.3 investigation. The decoder
handoff itself is still unimplemented.

| Fact | Authority and boundary |
| --- | --- |
| Requested guest configuration | Caller intent, including defaults; not proof about an image |
| Image observations | PE parser's immutable snapshot, machine/format/metadata facts |
| Admitted guest interpretation | Compiler guest-only admission reconciles request with that same image; immutable before decoder/recovery construction |
| Guest machine/platform/ABI | Existing guest tuple and semantic owners; ABI boundary policy does not determine native layout or MEM lifetime |
| Guest-visible CPU capabilities | CPU's selected state/instruction/OS-enablement promise, shared consistently by all admitted images and providers |
| Decoder configuration | Derived by the guest frontend from the admitted interpretation; no native feature passthrough |
| Provider compatibility | RTP validates required guest ABI/state/effects and complete binding closure against the admitted interpretation |
| Native target and ABI | HOST's separate resolved native configuration, actual target layout/signature/product validation |
| Deployment requirements | HOST's native runtime/product requirements validated at build/publication and, where needed, before execution |

One small factory-restricted admitted value/view of the existing tuple is
sufficient. It cannot be publicly default-constructed as admitted, and it must
be bound to the same parsed input used by recovery. Native-only resolution
contains no admitted guest value. Every direct group constructor,
ValidatedEntry/convenience path and IR/executable entry route either consumes
the same value or invokes the same guest-only validation operation. A value
copied from an unrelated image cannot authorize recovery without compatibility
validation or a construction rule making that misuse impossible.

The recovered group preferably owns the small immutable selection by value;
the image/catalogue and MC borrow lifetimes remain explicit. Neither source-only
recovery nor an admitted guest value needs to construct or retain a native
TargetMachine. New roots can change graph/proofs, not mutate the frozen guest
interpretation. Incompatible discovered requirements reject or require a fresh
compilation admission.

Guest feature advertisement must agree with actual architectural state,
instruction admission, OS enablement and every selected provider's requirements.
A decoder recognizing an instruction is insufficient, and native ARM64 support
says nothing about the x64 guest promise. CPUID, XGETBV, OS feature-query services
and additional FP/vector state are deferred until a named consumer specifies
the smallest coherent profile. No added guest, host, feature registry or
per-input qualification ledger is required for the current handoff.

Implementation qualification preserves every existing entry mode and rejects
default/native-only/mismatched-image bypasses; destroys caller request/native
configuration without changing recovery; and checks existing generated code,
fault/return and native ABI observations. Until that implementation is qualified,
current fixed-x64 agreement remains a bounded fact; it does not qualify the
accepted handoff's implementation.
