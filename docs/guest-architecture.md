# Guest machine, platform and ABI composition (ARCH.2)

## Status and scope

**Proposed architecture, awaiting explicit architectural acceptance.** This package
was investigated against `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
December 8, 2026. It changes documentation only. Windows x64 → macOS ARM64 remains
the sole implementation target, with the existing bounded instruction, entry,
service and lifecycle support. A composition label is not a claim of complete
Windows, x64, or application compatibility.

This document owns the **recommended relationship between architectural
identities and their existing component owners**. It does not replace the
[memory contract](guest-memory-architecture.md),
[execution and native runtime ABI](runtime-architecture.md),
[provider composition contract](runtime-provider-architecture.md),
[instruction qualification contract](instruction-qualification.md), or
[compiler pipeline](program-architecture.md). The decision identifiers below
are **ARCH2-D01–ARCH2-D18**, all proposed in the
[decision ledger](research/guest-composition-decisions.md).

Package:

- [Inventory, revision/status ledger and repository evidence](research/guest-composition-inventory.md).
- [Six architectural composition walkthroughs](research/guest-composition-scenarios.md).
- [Cross-track integration, conflicts and implementation handoffs](research/guest-composition-integration.md).
- [Decisions, alternatives, dependencies and unresolved questions](research/guest-composition-decisions.md).

The inventory distinguishes implemented behavior, explicitly accepted contracts,
merged research recommendations, unmerged work, observed limitations and new
ARCH.2 recommendations. In particular, merging ARCH.1 did not implicitly adopt
its D-A decisions; merging IO.2a did not remove its explicit acceptance gate.
HOST.1 #81, BUILD.1a #80 and MEM.2b.1 #82 were open at the investigated baseline.
Their existence is not evidence that their changes are implemented on this main.

## Executive recommendation

Represent a **guest execution profile** as the semantic composition of a guest
machine and mode, guest platform policy, guest ABI requirements, admitted image
formats and guest feature policy. Keep the resolved native execution target
separate. Validate their combination with the actual input, selected providers,
execution-entry contract and compiler/runtime capabilities before publication.

Use the existing proposed RTP **ResolvedCompilationPlan** as the single
compilation selection result. The guest execution profile is a member or semantic
projection of that plan, not another independently mutable plan. Reuse RTP's
**PlatformProfile** for Windows semantics. HOST owns native target resolution;
BUILD owns compilation-product identity and reuse. ARCH supplies the semantic
requirements those owners must reconcile.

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

The native target remains separate from the guest profile. HOST's proposed
resolved-target model is its owner; this document intentionally supplies no
competing native-target schema. At the baseline the production target is still
hardcoded. The merged [HOST.0 target model](research/host-portability/target-configuration.md)
and the inspected [pending HOST.1 specification](https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md)
are integration inputs, with their original status preserved. [ARCH2-D07]

Where pending HOST.1 names `GuestInterpretation`, reconcile it as a narrow view
of the same selected guest facts. Do not retain an independent guest selector
alongside the proposed profile. Its pending type name is not adopted by this
package.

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

| Representation | Authority | Derived consumers and validity |
| --- | --- | --- |
| Observed image facts | Captured input and executable parser | Analysis/recovery may borrow the snapshot. Selections and inferences are separate facts; they do not rewrite the observations. |
| Machine/ABI/platform definitions | Existing ISA frontend, ABI catalogue/layout definitions and platform compatibility owner | Profile selection references their semantic contracts. A repeated width constant is a projection that must be derived or validated, not another policy. |
| Selected guest composition | Guest semantic member of the proposed RTP resolved compilation plan | Frontend, ABI adaptation, platform loading and compatibility validation consume immutable views. `CompilationProfile` in current code is telemetry and must not be repurposed. |
| Selected host execution target | HOST resolution | LLVM module layout, native code generation, linking and runtime native contract derive from the same result. Build-host properties do not fill unknown target properties. |
| Provider targets and state-domain assignment | RTP plan | Lowering and artifact construction consume the resolved bindings. The runtime realizes them without selecting again. |
| Memory enforcement data | MEM's existing accepted policy boundary | Process composition supplies checked geometry/limits when a consumer exists; core enforces them mechanically. No architecture-profile lookup inside memory. |
| Artifact execution description | Existing versioned descriptor contract, extended only by its owning task | Runtime validates the supported schema and explicit required contracts before publishing an occurrence. Legacy versions retain their current x64 meaning. |
| Live process/thread state | Existing core, platform and provider owners | Mapping state, register values, TLS values, last error and resource state remain mutable under their owning contracts. They are not mutable profile configuration. |

A derived view must be owned/copied or borrowed only while its immutable owner is
alive. No module retains pointers into a destroyed plan, parsed image or LLVM
context. A detached product needs the exact interpretation inputs it actually
uses, and BUILD governs their ownership. [ARCH2-D08, D13;
RTP plan](runtime-provider-architecture.md#resolved-compilation-plan)

### What freezes, and when

- **Request construction:** paths, user selections, entry contract and build-target
  request may change. Observations stay separately identified and input snapshots
  are immutable after capture.
- **Resolution:** loader/ABI/provider/host constraints may discover additional
  requirements. Resolve to one finite, deterministic admitted composition before
  emission. A conflicting or ambiguous dependency produces a diagnostic, not a
  silently altered earlier selection.
- **Compilation freeze:** machine/mode, semantic platform profile, ABI variants,
  feature policy, entry contract, image occurrence bases, resolved provider
  choices and host target are fixed before affected proofs or IR are emitted.
  If a discovered requirement changes an interpretation input, discard dependent
  results and resolve a new plan; do not patch the old plan in place.
- **Process registration freeze:** runtime instantiates the artifact's resolved
  execution parameters and separately supplied allowed process inputs. It can
  choose values explicitly left dynamic by an accepted contract, such as future
  stack placement, but must validate them against the compiled requirements.
  Publication freezes the process's semantic configuration for that occurrence.
- **Execution:** thread/register/flag values, permitted TLS contents, mappings,
  heap contents, resource state and error cells can change. A future per-thread
  floating-point control value is machine state; its permitted capability set is
  profile policy. A call-site convention may differ within the admitted ABI set.
  Switching the process ISA/mode, ABI data model, platform semantics or advertised
  feature contract is a new configuration, not an in-place thread operation.

Different entry contracts may have different owners and lifetimes. Existing
function-level modes keep their documented limitations; this process-freeze model
does not extend managed guarantees to them. [MEM execution modes](guest-memory-architecture.md#execution-modes-in-scope)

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

## 9. Staged implementation and ARCH.3

| Stage | Concrete scope and owner | Acceptance gate |
| --- | --- | --- |
| ARCH.2 acceptance | Review ARCH2-D01–D18, especially the RTP plan relationship, per-boundary ABI and HOST/BUILD authority | Explicit architectural acceptance; publication alone changes no accepted contract. |
| **ARCH.3: current-profile composition and admission** | Reconcile final merged HOST contracts; identify the smallest immutable current guest-description value needed by compiler admission and its HOST request. Preserve current entry modes and catalogue. Centralize only duplicated interpretation facts with real consumers. | Current Windows x64 behavior/diagnostics preserved; conflicting machine/mode/ABI/format/host requests rejected before output mutation; no public registry, second profile, artifact change or provider-interface redesign without a separate consumer. |
| Owner integration as consumers arrive | MEM.3 consumes stack geometry under D-P1/D-P3; RTP's first concrete composition consumes interpretation requirements; BUILD incorporates authoritative semantic/native identity | Each task retains its existing gates and versioned-interface ownership. ARCH.3 is not a prerequisite for unrelated MEM/CPU progress. |
| Second guest admission research | Select a precise Windows x86 mode/platform/ABI envelope; qualify decoding, address edge behavior, calling/TLS/unwind/data layouts and provider adapters; design explicit artifact identity | All required component implementations, CPU-D9 evidence and versioned registration rejection controls before support is advertised. |
| Host expansion | Follow HOST's accepted sequencing and qualify native ABI/layout/startup/resource contracts for that target | Existing guest semantics preserved with native reference evidence. The Linux scenarios do not change HOST priority. |
| Later broader composition | Additional platform/format, per-thread mode transitions or dynamic provider choices only with dedicated requirements | New research and explicit admission/ownership contracts; no obligation created by this package. |

ARCH.3 should be a narrow implementation task once its relevant owner decisions are
accepted. Its first useful result is one traceable current composition consumed by
existing admission/target selection and diagnostics. It should not introduce every
conceptual row above as an object, nor move runtime policy into a generic manager.
If HOST.1 remains unsettled, ARCH.3 can first prepare the exact guest-to-HOST
reconciliation; it must not ship a competing target resolver.

## 10. Open questions and required evidence

| Question | Precise work needed | Gate affected |
| --- | --- | --- |
| Which Windows x86 environment? | Select protected-mode/flat-segment restrictions, platform address limits, ABI variants and required runtime families using concrete inputs; qualify segment-limit/address-size behavior against an independent reference. | Second guest profile only. |
| ABI layouts, aggregates and variadics | Versioned signature/layout fixtures and native Windows observations for the exact boundary classes, including preservation, cleanup and failure effects. | Each new ABI adapter; no generic Windows-x86 claim. |
| TLS, exceptions and system-call entry | Separate metadata parsing, platform lifecycle/delivery, machine access/entry effects and unwind ABI qualification. | Relevant feature only; current rejections remain. |
| Guest CPU feature advertisement | CPU-defined virtual feature policy and dependencies on OS-enabled state, query instructions/services, admitted instruction forms and runtime state transitions; no host passthrough. | Before any feature-advertisement promise. |
| Semantic compatibility version granularity | BUILD/RTP/CPU/HOST choose the smallest concrete contract/version fields and canonical comparison needed by the first reusable product or second profile; preserve current descriptors. | Cross-configuration reuse/admission, not this design PR. |
| Pending HOST.1 and BUILD.1a contracts | Rebase interpretation of owner contracts on their eventual accepted revisions; verify exact projection and lifetime handoff rather than copying pending types. | ARCH.3 integration touching those boundaries. |
| Retained service memory and concurrency | Apply MEM/EXEC/CONC qualification and IO's A/B memory-authority gates to each blocking, retained or concurrent service profile. | Capability expansion; profile naming supplies no lifetime guarantee. |
| Additional platform/format | A real input and separate loader/ABI/service investigation. Linux/ELF separation here supplies no implementation specification. | Future dedicated track. |

None is disguised as an accepted or implemented mechanism. Exact investigation
owners and blocking status are recorded in the integration and decision ledgers.

## 11. Validation and memory/resource safety

This package is validated by source inspection, explicit ownership/rejection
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

### Checks performed for this package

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
