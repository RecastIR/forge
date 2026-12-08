# Guest composition walkthroughs and artifact reuse (ARCH.2)

## Status and scope

These are historical design walkthroughs of the now-accepted ARCH.2
[guest composition model](../guest-architecture.md), against `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b).
They are not execution experiments or additional supported profiles. **Windows
x64 → macOS ARM64 remains the sole implementation target**, within its current
instruction, runtime and execution restrictions. No scenario establishes complete
Windows x64 compatibility.

The [inventory](guest-composition-inventory.md) owns current source observations;
the [integration record](guest-composition-integration.md) owns cross-track
handoffs. The scenarios apply existing owner boundaries and ARCH.2 design
reasoning. They do not adopt every proposal in a merged research document.

The merged [HOST.0 target proposal][H0] already separates the build machine, guest
and execution host. [HOST.1 at the inspected open-PR head][H1] proposes concrete
native configuration and ABI checks. Its declarations of adoption are scoped to
that pending branch, not this baseline. ARCH's guest requirements feed that
HOST-owned resolution boundary; these walkthroughs introduce no competing native
target schema or resolver. The Linux examples do not supersede HOST.0's proposed
next-host priority of Windows x64.

## Composition comparison

Names in this table identify conceptual dimensions, not selectable CLI profiles
or a production manifest format. Each proposed combination still needs explicit
admission and the owning track's qualification.

| Scenario | Guest machine and mode | Guest platform and ABI | Guest executable input | Native execution target | Status |
| --- | --- | --- | --- | --- | --- |
| A | x86-64, 64-bit mode, current bounded forms | Current Windows semantics; bounded Windows x64 calls and service contracts | Admitted AMD64 PE32+ | macOS ARM64, Darwin native ABI, Mach-O | Existing implementation; described without expanding admission |
| B | x86, 32-bit mode; separately selected feature policy | Selected Windows x86 semantics and per-boundary x86 conventions | I386 PE32 after future parser/loader work | Same macOS ARM64 target as A | Architectural case only |
| C | Same as A | Same as A | Same admitted PE32+ interpretation as A | A selected Linux ARM64 native ABI, ELF, native runtime and deployment profile | Architectural case only |
| D | Same as A | Same as A | Same admitted PE32+ interpretation as A | Linux x64, selected System V native ABI, ELF | Architectural case only; ISA equality does not change guest ownership |
| E | x86-64, 64-bit mode under a separately admitted guest policy | Hypothetical Linux environment and System V guest ABI | Hypothetical x86-64 ELF input | Independently selected; macOS ARM64 is an illustrative host | Separation check only; no Linux guest design |
| F | Conflicting or unsupported selection | Incompatible ABI, provider or platform requirements | Contradictory facts or unavailable format support | Missing capability or incompatible native product | Explicit refusal at the earliest authoritative boundary |

## A — Current Windows x64 guest on macOS ARM64

**Composition.** The parser observes AMD64 and PE32+ independently; the existing
frontend uses x86-64 decoding, Windows x64 argument/return rules and the current
guest address interpretation. Win32 and CRT implementations supply their bounded
guest semantics. The native module uses `arm64-apple-macosx11.0.0`; native output
validates ARM64 Mach-O products. These facts currently live at concrete source
seams, rather than in an implemented guest-profile object. [S1] [S2] [S3] [S4]

The composition model gives those existing choices a common interpretation. It
does not require every component to receive a large profile object. The decoder
needs its machine/mode and admitted form requirements; a memory operation needs
the normalized guest address, extent and relevant policy; the host output stage
needs the resolved native target and compatible runtime inputs. The current
service catalogue remains the signature authority, and the managed occurrence
remains the state owner. [S4] [S5]

**Concrete boundary.** For an admitted integer `WriteFile` import, the compiler
uses the guest binding to obtain arguments from guest registers/stack. The
service validates guest handles and buffers through existing runtime owners,
copies bounded chunks into native staging, and asks the native
output mechanism to transfer bytes. Guest count, return and last-error rules
remain Windows-owned. Native register assignment, descriptors and native error
codes do not become guest values. The real service catalogue and implementation,
not a global `Windows` label, establish the allowed argument types and effects.
[S4] [S5]

**Reuse and specialization.** Reuse the existing parsed snapshot, recovered group,
checked memory, process lifetime, service binding and native output mechanisms.
Name existing x64-specific frontend, stack and marshalling responsibilities
explicitly; introduce no new machine hierarchy, loader, runtime resolver or
virtual interface. The proposed guest-profile view is a future consumer-driven
extraction, not an additional mutable source of truth.

**Artifact boundary.** Existing artifact versions retain their Windows x64
meaning. The proposed composition identity must eventually reach BUILD's guest
interpretation and execution contracts, while HOST contributes native target and
ABI facts. This task does not append fields to the current descriptors or claim
that a durable cache already exists. [S6] [B1]

**Unresolved requirements.** The current instruction and service subsets,
single managed execution chain, guest exception restrictions and incomplete
qualification remain unchanged. The IR triple's macOS floor is not proof of the
final linked product's minimum OS: separately built runtime/startup inputs may
have stronger requirements. Pending HOST.1 addresses that native compatibility
boundary; ARCH does not claim it implemented on this baseline. [H1]

## B — Windows x86 guest on macOS ARM64

**Composition.** Select x86 32-bit mode and a bounded Windows x86 guest contract;
parse I386 PE32 through future format support. Select the same independent
Darwin ARM64 native target as A. This does not require mixed-mode execution, a
32-bit native process or native backing below 4 GiB. [A1]

| Treatment | Components and required consequence |
| --- | --- |
| Reuse architecture-independent mechanisms | Process-owned address-space authority, stable allocation/backing/view identity, checked non-wrapping ranges, transactional publication, lifetime and retirement rules. Wide internal guest addresses and native storage remain wide. |
| Specialize existing guest machinery | Decoder mode, register views and origin rules, instruction/address arithmetic, machine exception conditions, stack/return geometry and guest structure serialization. Analysis/proof transfer functions must use the same widths and extension rules as lowering. |
| Add missing format/ABI consumers | PE32 structural support, x86-compatible discovery and relocation interpretation, x86 call-boundary descriptions, x86 platform structures/TLS access and compatible provider adapters. These are missing components, not existing implementations selected by a flag. |
| Preserve the native backend responsibility | Darwin ARM64 code generation, linking, native resource ownership and native ABI remain HOST concerns. Native layout still describes ARM64 pointers and structures, even when a field contains a normalized 32-bit guest address. |
| Qualify the new composition | Windows x86 references for exact admitted forms, call conventions, pointer/layout conversions, stack effects, memory boundary cases and platform behavior; target-native observations for the resulting ARM64 code. x64 evidence may be reused only where its declared obligation and configuration apply. |

**ABI difference.** A Windows x86 process may contain functions using different
calling conventions. Microsoft's documented x86 conventions differ in argument
placement and stack cleanup: `__cdecl` and `__stdcall`, for example, assign
cleanup to different sides of the call. A single global `WindowsX86` calling
convention cannot describe all boundaries. A selected ABI family therefore
constrains an explicit convention/signature where typed entry, service or
callback adaptation requires it. Signatureless recovered guest calls retain their
machine-state/effect/stack contract and do not require source type recovery.
Unknown conventions needed for adaptation remain unresolved; symbol spelling
alone does not prove a signature. [P1]

The reusable algorithm inside a provider may survive this change; its guest
pointer widths, structure layouts, callbacks, errors and ownership contracts
must still match. A native function with the same C signature is not an x86
guest adapter. A translated x64 runtime binary is also not made x86-compatible
by changing its metadata. The selected provider implementation and adapter
belong to RTP's resolved compilation plan. [R1]

**Address and data example.** A guest pointer with bits `0xf1234567` can be
normalized as `0x00000000f1234567` in the common address carrier and stored as
four guest bytes. Its native backing may have a larger native address. A
32-bit effective-address sum may wrap before resolution, but the range resolver
must not wrap an access's byte extent. Address-size rules, segment conditions
and exact fault behavior remain machine/profile obligations; ARCH.1 explicitly
does not establish universal boundary-crossing x86 fault behavior. [A1]

**Artifact differences.** Image interpretation, decoding/semantics identity,
guest ABI, platform layouts, provider adaptation and execution-state contract
all change. Existing x64 body/support artifacts cannot be retagged. The native
target may remain identical, but that is only one compatibility dimension.
Shared source algorithms and a qualified native runtime mechanism may be reused
under the right contracts; generated guest code must be produced and qualified
for the new guest interpretation. [B1] [R1]

**Open requirements.** An actual first x86 consumer must select the bounded
Windows profile, address envelope/exclusions, calling conventions, required
TLS/segment behavior, discovery strategy and exact provider layouts. PE32
availability alone does not settle those choices. No architectural contradiction
requires replacing MEM's ownership model, but concrete adapters and execution
state representations still need implementation and evidence. [A1]

## C — Windows x64 guest on Linux ARM64

**Composition.** Preserve A's admitted guest machine, Windows platform policy,
guest ABI, PE32+ interpretation, feature policy, roots and provider semantics.
Change only the selected execution-host family and its resulting native
requirements. A concrete Linux ARM64 deployment/native ABI profile is deliberately
not selected here. HOST owns that future decision. [H0]

**Reuse.** Guest decoding, recovery and semantic analysis remain under the same
guest contracts; common allocation/backing/view and execution lifetimes remain
valid. The byte snapshot and genuinely host-independent facts are candidates for
reuse. No x64 Windows service becomes a Linux guest syscall merely because the
native runtime now runs on Linux.

**Specialization/new components.** HOST must supply Linux native ABI/layout
agreement, ELF product generation/inspection/linking, runtime/startup artifacts
and the concrete memory, output, wait and other mechanisms required by the
admitted guest services. Darwin-specific implementation types cannot simply be
retained behind a different target string. A native capability can realize a
guest contract only after the owner validates its observable behavior and
failure/partial-effect rules. The implementation boundary is already described
by HOST.0; ARCH adds no separate platform abstraction. [H0] [S5]

**Artifact differences.** ARM64 instruction-set equality does not establish
native ABI, object-format, symbol, relocation, unwind or startup agreement.
Target-sensitive LLVM IR, native objects, runtime/startup archives and final
products need distinct compatible inputs and validation. Regenerate IR using
the actual native target before layout-sensitive transformations; do not change
the triple of an optimized Darwin module and call it reusable. [P4] [B1]

**Open requirements.** Exact Linux native ABI/deployment/toolchain/CRT choices,
native resource mechanisms, runtime-layout checks and end-to-end qualification
remain absent. Build-machine support is a separate question: a Linux lint job
or cross-generated ELF object establishes neither a Linux guest nor successful
Linux-hosted Forge execution. No change to the guest profile is justified merely
to accommodate a different native page size or resource API. [H0]

## D — Windows x64 guest on Linux x64

**Composition.** Keep A's guest side and C's Linux host separation; choose native
x86-64 code generation with an explicitly selected System V native ABI. The
guest Windows x64 ABI remains a separate contract. Equal ISA and native pointer
width do not collapse the two call boundaries. [P2] [P5] [H0]

**Reuse.** The same guest semantic frontend, range/lifetime mechanisms,
Windows-visible service semantics and normal recovered control flow remain
applicable in architectural terms. Native x86-64 code generation is a HOST
consumer, not an alternate guest decoder or execution path.

**Concrete boundary.** Guest argument values reside in Forge's modeled guest
state and guest stack. The guest ABI adapter extracts them; the native compiler
places adapter arguments according to the selected host ABI. A generated native
register that happens to have the same name as a guest register is not the
authoritative guest state. Guest RSP does not become the native stack pointer,
and a guest callback address does not become a callable native pointer. [S2]
[S4] [S5]

**Specialization and remaining work.** Linux x64 needs native target/layout,
ELF/link/startup/runtime mechanisms and new target-native qualification. Matching
instruction sets do not justify executing original guest bytes, exposing native
addresses or handles, suppressing guest access checks, delegating Windows APIs
by name, or mapping native unwind directly to guest exceptions. Native x86
ordering also does not repair invalid LLVM/C++ alias, race or memory-order
assumptions. Any future direct-access optimization requires its own MEM/CPU/CONC
proof and revocation contract. [H0] [S5]

**Artifact differences.** Guest input interpretation can remain the same as A;
the native ABI/layout, generated code, native runtime and final product change.
An x86-64 machine tag on a runtime archive is insufficient compatibility evidence.
The host configuration and complete consumed semantic dependencies remain part
of BUILD/RTP compatibility. [B1] [R1]

**Open requirements.** The selected Linux profile, host-native ABI witnesses,
memory/control-flow/terminal observations and independent reference comparison
remain unimplemented. There is no shortcut from ISA equality to support.

## E — Hypothetical Linux x64 guest with ELF and a System V ABI

This scenario changes the **guest operating environment**, while retaining the
x86-64 machine family and 64-bit execution mode. ELF parsing supplies structural
facts; a separately selected Linux loading/platform contract supplies their
guest meaning; the selected System V guest ABI supplies call and data rules.
The execution host remains independent, with macOS ARM64 serving as an
illustrative target. These names do not define a Linux implementation plan.

**Reusable candidates.** Appropriate x86-64 instruction semantics, checked guest
range/lifetime machinery, generic diagnostics/provenance and HOST's native
execution mechanisms can retain their responsibilities. This is conditional on
their consumed contracts: analysis embedded with Windows x64 preservation or
loader assumptions is not automatically a platform-neutral summary. [B1]

**Required specialization.** The existing parser owns a COFF object and PE
metadata, so a future ELF component needs actual structural support and its own
validated loader inputs. It cannot reuse PE's import, relocation, TLS or unwind
interpretation by changing a format label. Linux process/thread, resource,
exception/signal, startup and service semantics would need their own platform
owner and ABI adapters. Windows service catalogue entries do not satisfy them.
These are separation boundaries, not new APIs designed by ARCH.2. [S1] [S4]

**Artifact differences.** Raw bytes, format interpretation, guest platform/ABI,
provider selection, memory/execution policy and semantic assumptions become a
different guest interpretation even if many instruction bytes are familiar.
Host-native products are still selected independently. No Windows artifact,
provider or exception policy is accepted merely because its machine is x86-64.
[B1] [R1]

**Open requirements.** Everything needed to admit that guest remains outside
scope, including exact ELF/platform profiles, service invocation, TLS,
exceptions, runtime providers and reference evidence. This example establishes
only that the conceptual owners can change independently. It supplies no
experimental Linux guest support.

## F — Unsupported or contradictory compositions

The following are ARCH.2 validation obligations, not tests added or executed
by that investigation. ARCH.3 corrects the feature-policy row: surplus host
capabilities alone are compatible; contradictory guest exposure/admission is not. Failure categories are conceptual; this document allocates ownership
without inventing diagnostic enums. Validation preserves observations, requests
and inferred facts separately and reports the conflicting requirement and owner.

| Incompatible composition | First authoritative refusal | What the refusal prevents |
| --- | --- | --- |
| AMD64 PE32+ facts with a requested x86 32-bit interpretation | Guest input/profile admission before decoding | Reinterpreting immutable bytes to accommodate an unsupported request |
| I386 PE32 input on the current implementation | Existing input admission; future structural parsing would still require separate execution admission | Treating a recognized machine name or parseable header as an implemented guest |
| Guest pointer/data layout incompatible with the selected mode and ABI family | Guest composition/ABI validation before recovery consumes the layout | Silent narrowing or expansion of IAT slots, callbacks and structures |
| An admitted x86 family with an unresolved convention required by a typed adaptation boundary | Existing/future call-binding owner at that affected edge | Guessing stack cleanup or argument placement from the process label |
| Windows guest requests a provider with a Linux contract or wrong guest ABI | RTP compilation-plan selection before the affected service is lowered | Selecting by export spelling or reusable algorithm alone |
| Guest provider requires instruction forms, TLS, exceptions or callbacks absent from the chosen profile | CPU/EXEC/platform admission during provider closure validation | Treating a compatible container as a complete runtime implementation |
| Host lacks a capability consumed by a selected native mechanism | HOST/component capability validation at the earliest build or runtime boundary where knowable | Silent use of a weaker mechanism or changed guest semantics |
| Correct native ISA with wrong runtime structure layout, native ABI or artifact contract | HOST/runtime artifact validation before invocation | Calling a binary-compatible-looking adapter with incompatible native data |
| Units name different guest profiles, semantic snapshots or required ABI contracts | BUILD assembly/reuse validation | Linking symbol-compatible products from different semantic interpretations |
| Different native target, CPU features, deployment or optimization assumptions under the same cache label | BUILD/HOST validation; regenerate affected products | Retagging target-sensitive IR or trusting incomplete cache keys |
| Guest-visible feature exposure or instruction admission contradicts the selected guest feature policy | CPU/platform feature-policy and instruction/service admission | Making guest CPUID or instruction availability depend on incidental host capabilities; additional host CPU capabilities alone are compatible |
| Unknown profile/schema/semantic-contract version | The receiving versioned-contract owner | Treating missing compatibility information as the current default |

Compile-time refusal preserves the existing output transaction. A failure during
runtime acquisition preserves or rolls back state according to its owning
MEM/EXEC/RTP contract; a genuinely late missing capability is not retroactively
called successful compilation or execution. Runtime instantiation validates the
plan-derived execution data and requirements, and does not select a different provider or
guest profile as a fallback. [R1] [B1] [S3]

## Artifact reuse boundaries

The following matrix states **theoretical eligibility**, not an implemented
cache or permission to weaken BUILD's proposed conservative first reuse rule.
BUILD owns canonical persistent encoding, dependency closure, completion records
and reuse decisions; CPU owns semantic qualification; RTP owns provider contracts;
HOST supplies native facts. ARCH contributes guest identity requirements to those
owners. [B1] [B2] [R1] [H0]

| Artifact or retained information | Potential reuse | Compatibility requirements and reasons to reject |
| --- | --- | --- |
| Immutable input bytes | Across hosts or analyses of the exact same content | Bind complete bytes and length, including metadata. A path or timestamp cannot prove content identity. |
| Structural format facts | Across host targets when parsing is genuinely host-independent | Same content, format/parser contract and all consumed interpretation options. Do not reuse a PE interpretation as an ELF one. Live LLVM/parser pointers are not a persistent representation. |
| Decoded instruction facts | Across hosts for the same guest interpretation | Same bytes/extents, guest machine/mode, decoder/form semantics and consumed feature policy. Decoding success is not instruction qualification. |
| Guest recovery and semantic summaries | Potentially across native targets | Exact guest/profile/root/provider/load configuration and complete positive/negative proof dependencies. Host independence must be established; summaries that consumed native layout/alignment or target-sensitive assumptions are not eligible merely because their filename says `semantic`. |
| Image templates and loader plan | Potentially across compatible occurrences/hosts | Same guest image interpretation, selected base/relocations, import/layout and memory policy. Current generated code embeds selected guest addresses; an unchanged file digest does not permit arbitrary rebasing. Writable occurrence state remains separately owned. |
| Unoptimized or optimized LLVM IR | Only under compatible native and guest contracts | Native triple/data layout, helper/body ABI, attributes, codegen requirements and semantic inputs already matter before optimization. Neither form is a generic guest IR. Retarget by regenerating from admitted facts, not editing its triple. |
| Native object | Same compatible guest and native build request | Exact required semantic snapshot/plan, native ABI/format/features/deployment, LLVM/toolchain identity, IR and native optimization settings, relocation/code model and runtime/body contracts. An ISA tag alone is insufficient. |
| Native runtime/provider implementation | Reusable source or native mechanism where its contract permits | Separate semantic algorithm reuse from guest ABI adapters and native binary reuse. Match guest service/state/allocator/effect/callback contract and native layout/ABI. Translated guest runtime code also requires compatible guest machine and loading contracts. |
| Final executable/package | Only under the complete compatible assembly contract | All constituent object/runtime/startup/library identities, link/SDK/toolchain choices, deployment, native product and packaging validation; preserve atomic publication. |
| Qualification receipts | Reuse only for their declared claim and applicability | Bind inputs, producer, observer, comparison/definedness policy, required guest/native configurations and actual outcomes. A current hash or a structurally valid profile does not extend historical evidence to another target. |

Changing an architectural feature policy can affect both accepted instructions
and branch/recovery evidence even if the modified feature is never executed.
Changing a provider's effects can invalidate memory or call proofs without
changing its export names. Build identity must therefore bind the facts actually
consumed and their semantic versions, while the initial conservative reuse
policy remains free to invalidate more broadly. It must never silently omit a
dependency to improve cache hits. [B1] [B2]

Artifact-format identity remains distinct from semantic compatibility. A reader
understanding a descriptor's byte encoding does not prove the selected guest
mode, platform, provider or native ABI matches it. Conversely, a semantic
compatibility claim cannot authorize decoding an unknown schema. Existing v1–v8
artifacts keep their x64 interpretation until their owning versioned contracts
explicitly evolve. [S6] [A1]

## Evidence and limitations

Repository observations below are pinned to the baseline named at the top,
except the explicitly pending HOST.1 source. Relative source links aid navigation;
the baseline commit fixes their investigated contents. External references were
checked on December 8, 2026 and support only the named distinctions. No native
execution, alternate-target compilation or new qualification occurred as part
of these walkthroughs.

| Reference | Source and supported scope |
| --- | --- |
| S1 | [PE parsing](../../compiler/src/pe/pe.cpp), `ImageParser::ImageParser` admission of AMD64/PE32+; [image model](../../compiler/src/pe/image.h), COFF ownership and `importSlotWidth = 8`. Establishes current concrete format/machine coupling, not PE32 support. |
| S2 | [Emission](../../compiler/src/lift/lift.cpp), `emitGroup` selecting the Darwin ARM64 triple/layout; [platform boundaries](../program-architecture.md#platform-and-transformation-boundaries) and [guest invocation](../program-architecture.md#guest-stack-memory). Establishes current guest/native separation with x64-specific state. |
| S3 | [Native output](../../compiler/src/output/executable.cpp), `verifyMachO`, `emitObject` and publication paths. Establishes ARM64 Mach-O verification and target-sensitive optimization/code generation. |
| S4 | [Service catalogue](../../runtime/include/forge/service_signature.h), `forge::win64` widths/conventions and unsupported types; [import path](../runtime-architecture.md#from-pe-import-to-native-call). Establishes one current guest-signature authority with bounded adapters. |
| S5 | [Runtime boundaries](../runtime-architecture.md#runtime-component-boundaries), [guest-memory architecture](../guest-memory-architecture.md), [managed execution research](guest-execution-state-research.md). Establishes owner boundaries and the retained distinction between current behavior and proposed broader execution. |
| S6 | [Current native artifact ABI](../../runtime/include/forge/process.h), version constants v1–v8; [`checkArtifact`](../../runtime/src/core/process.cpp) and [managed registration](../../runtime/src/managed_process.cpp). Establishes current descriptor admission; no new identity fields are added. |
| A1 | [ARCH.1](guest-architecture-extensibility.md), especially address domains, common memory-core applicability and D-A decisions. Preserves its architectural conclusions and explicit x86 qualification limits. |
| B1 | [BUILD.1 compilation contracts](compilation-unit-contracts.md), image interpretation, semantic snapshots, native configuration and reuse. These remain proposed compilation-unit contracts. |
| B2 | [BUILD1-D13 and D16](compilation-unit-decisions.md), conservative reuse and reusable bookkeeping with explicit guest/host policy. No production cache is inferred. |
| R1 | [RTP architecture](../runtime-provider-architecture.md), platform profiles, provider ownership, resolved compilation plan and runtime instantiation. Accepted direction and proposed mechanisms retain their original status. |
| H0 | [Merged HOST.0 target configuration](host-portability/target-configuration.md), three machine roles, target/native ABI ownership and artifact requirements. Research proposal, not implemented target selection. |
| H1 | [Pending HOST.1 architecture at `8a13178853461d0887545ce5f9f8ee7a12ec4118`](https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md), inspected separately from main. Concrete proposed resolver/layout/product owners inform reconciliation; its adoption wording and tests are not baseline acceptance or new execution evidence. |
| P1 | [Microsoft x86 argument-passing conventions](https://learn.microsoft.com/en-us/cpp/cpp/argument-passing-and-naming-conventions?view=msvc-170), convention-dependent placement and cleanup. Does not select which conventions Forge should implement first. |
| P2 | [Microsoft x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170), guest Windows x64 calling rules. Does not establish complete support by Forge. |
| P3 | [Microsoft PE specification](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format), independent COFF machine and PE32/PE32+ optional-header identification. Format names alone are not OS/ABI admission. |
| P4 | [LLVM data layout](https://llvm.org/docs/LangRef.html#data-layout), native layout and code-generator agreement. Does not establish that arbitrary Forge IR can be retargeted. |
| P5 | [x86-64 psABI project](https://gitlab.com/x86-psABIs/x86-64-ABI/-/tree/master), identifies the separate ELF x86-64 ABI specification. Used only to name the hypothetical System V ABI family; no detailed Linux ABI implementation is derived here. |

[H0]: host-portability/target-configuration.md
[H1]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md
[S1]: ../../compiler/src/pe/pe.cpp
[S2]: ../program-architecture.md#platform-and-transformation-boundaries
[S3]: ../../compiler/src/output/executable.cpp
[S4]: ../../runtime/include/forge/service_signature.h
[S5]: ../runtime-architecture.md#runtime-component-boundaries
[S6]: ../../runtime/include/forge/process.h
[A1]: guest-architecture-extensibility.md
[B1]: compilation-unit-contracts.md
[B2]: compilation-unit-decisions.md
[R1]: ../runtime-provider-architecture.md
[P1]: https://learn.microsoft.com/en-us/cpp/cpp/argument-passing-and-naming-conventions?view=msvc-170
[P2]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170
[P3]: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
[P4]: https://llvm.org/docs/LangRef.html#data-layout
[P5]: https://gitlab.com/x86-psABIs/x86-64-ABI/-/tree/master
