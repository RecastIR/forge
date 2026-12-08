# Guest composition: baseline, inventory and evidence (ARCH.2 / ARCH.3)

## Scope and evidence status

This is the source inventory for the [guest composition architecture](../guest-architecture.md).
**Current acceptance:** the maintainer's explicit ARCH.3 assignment of December 8,
2026 accepts ARCH.1 D-A1–D-A8 and ARCH.2 ARCH2-D01–ARCH2-D18, preserving their
original scope, limitations and deferred requirements. This acceptance comes from
that instruction, not from merging their documents. ARCH.3 reconciliation
decisions remain recommendations pending architectural review. Acceptance does
not extend to unrelated proposals cited from other tracks.

The original ARCH.2 investigation below is retained as history. Its acceptance
labels describe that investigation's checkpoint and are superseded for the named
ARCH decisions by this explicit overlay. The
[ARCH.3 inventory](#arch3-baseline-and-contract-inventory) records the newer
production baseline, pending inputs and consumer findings separately.

The historical ARCH.2 inventory describes `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
retrieved on December 8, 2026. Its source claims and S/T references remain pinned
to that revision. The tree is
`4dcdcec26915ad21eab675cca5950c2f5d471c48`. Windows x64 → macOS ARM64 remains
the sole implementation target, within its existing bounded support.

The investigation inspected source and existing test assertions. It did not
execute a Windows x86 guest, a Linux guest or host, or a new profile registry.
An existing test named below is an inspection anchor, not a claim of a fresh
passing run. Historical experiments retain their original producer revisions,
reference environments and limitations. Documentation validation of ARCH.2 is
recorded separately from execution qualification.

| Classification | Meaning and authority |
| --- | --- |
| Implemented | Present in the pinned production sources; its supported scope remains bounded by actual admission. |
| Accepted contract | Explicitly adopted by its owning document; may still name an unimplemented milestone. |
| Merged research recommendation | Available on `main`, but the document still labels the decision proposed. Merge alone does not change that label. |
| Pending proposal | An open PR or newly recommended ARCH.2 decision; not a baseline contract. |
| Observed limitation | An absent representation, explicit rejection or source restriction. It is not automatically a defect in the sole supported target. |

## Research revision ledger

This ledger is the historical ARCH.2 checkpoint described above.

The following reviewed heads and merge revisions were checked against the
repository PR inventory. These identify research inputs, not fresh experimental
results. The source snapshot above takes precedence over an older report's word
“current.”

| Input | Reviewed PR head | Merge revision and disposition at baseline |
| --- | --- | --- |
| [ARCH.1 #55](https://github.com/RecastIR/forge/pull/55) | `c7c2391836abd042501a32fa1f4564413a1ebbf6` | `9ace454c1d59d037589c77b853e04d4f00e264c8`; merged research. [D-A1–D-A8](guest-architecture-extensibility.md#9-architectural-decision-ledger) remain recommendations; their preserved MEM inputs are already contracts. |
| [MEM.1b.3 #53](https://github.com/RecastIR/forge/pull/53) | `eca1d3c559b07b00743190de5ca5b33758c0f7ba` | `6700d3dac500ba4aece0c6bed683693155948e29`; owning [memory architecture](../guest-memory-architecture.md#reconciled-decisions) records the accepted dispositions and limitations. |
| [MEM.2a.4 #67](https://github.com/RecastIR/forge/pull/67) | `7384ee357852bc9e26c7333c9bd853caa6789429` | `42b8012257599681e17d3b3e7fe399e049f898f6`; completes the landed MEM.2a.1–4 foundation described by the current memory status. |
| [CONC.1 #40](https://github.com/RecastIR/forge/pull/40) | `9af9fed0499709fa9c0cfc0228707b2d76f2389a` | `df67f304106ecbfe0275df1dbf28e78c05eb6460`; detailed concurrency mechanisms remain proposed. MEM separately adopts bounded authority/lifetime obligations. |
| [EXEC.1 #41](https://github.com/RecastIR/forge/pull/41) | `a31470ec0a012f92ebfba341dab508ce57065425` | `6b6c6714160061b1969efb3c4fdab07ef82e4f6d`; selective materialization and broader continuation proposals are not automatically adopted. |
| [EXEC.2a #42](https://github.com/RecastIR/forge/pull/42) | `b3deb5db7c697a723e9b8a645d6a2929d3b74a7c` | `0f5c3459935a69b7bf609a48b7413ff116f83263`; bounded managed fault/effect qualification and owning runtime/MEM requirements. |
| [RTP.3 #52](https://github.com/RecastIR/forge/pull/52) | `7772b86ff7165ac1381530dbb0cbb8a135089800` | `d291a0a20f0a46abf77f4e060b669fd4cf5c6b67`; [A1–A11](../runtime-provider-architecture.md#accepted-direction) are accepted directions; P decisions and unresolved tradeoffs retain their proposed status. |
| [RTP.4a.0 #54](https://github.com/RecastIR/forge/pull/54) | `e6702ecbb51e7be958ab50dd785d5ba0e54c6df4` | `f76e1826e2765e6fa4bf674e1e96f33871ed52b1`; bounded multi-image reference qualification and current Forge rejection boundary, not implemented Forge multi-image execution. |
| [CPU.0 #62](https://github.com/RecastIR/forge/pull/62) | `c841b94a97d25602d4576468b40c963e9577167b` | `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`; historical architecture recommendations. |
| [CPU.3a #65](https://github.com/RecastIR/forge/pull/65) | `a78e0639b85d704f0f07df56bc3c3b9c48180f64` | `a80d4fccdd1e6f93876c5d6f3222e9cd508c99ad`; historical qualification investigation. |
| [CPU.3b #68](https://github.com/RecastIR/forge/pull/68) | `1c0a295ae0434f27d85a6f47bb5a88164597754a` | `c75ee7fdc8ca70f7236541d273f80a058785761b`; [canonical contract](../instruction-qualification.md) explicitly adopts CPU-D9 and CPU-QD1–QD12. |
| [CPU.3c #72](https://github.com/RecastIR/forge/pull/72) | `5c0927057dca94bc84b96e3fd3a83f5372f3090a` | `a6a96f2063fd445f45faa526559e900a6de1f4a9`; bounded reference/observation infrastructure. This is not whole-x64 certification. |
| [BUILD.1 #73](https://github.com/RecastIR/forge/pull/73) | `63193b20a68970af4890e26d45c1527db901a8d8` | `800a1d745473c676c4ab978b728bf84ac67e60b2`; compilation-unit architecture is labelled proposed. |
| [HOST.0 #75](https://github.com/RecastIR/forge/pull/75) | `a1e8bea3bc889c678b1811814e977dbff19a9595` | `e6349176a8e8a75a597769cedb9b0edcb5e79032`; portability investigation and proposed contracts, not another implemented host. |
| [PATCH.0 #77](https://github.com/RecastIR/forge/pull/77) | `2b44c256db73ff1fc1dfa322c202761f05e0c3c4` | `f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5`; merged modification/preservation research. |
| [IO.2a #83](https://github.com/RecastIR/forge/pull/83) | `8e61343b74e564badef83ca1a4b956d23e20af15` | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`; [owning document](../guest-io-architecture.md#status-and-scope) still says pending architectural acceptance. |

The initial open-PR inventory also contained BUILD.1a #80 at
`0d6f44fad8d881f6d2593ea8a70435d13698ab32`, HOST.1 #81 at
`8a13178853461d0887545ce5f9f8ee7a12ec4118`, and MEM.2b.1 #82 at
`4c2ebe6a6242d42754e1e0e47f81f49244395ad7`. They are not implemented or accepted
inputs at this baseline. Any use of their proposed directions in ARCH.2 must
retain that status and an explicit handoff to the owning track.
HOST.1 documentation was inspected as a pending alignment input by the ARCH.2
host investigation; BUILD.1a and MEM.2b.1 are recorded as pending dependencies,
not as inspected production implementations. Materialized baseline source bytes
were checked against the Git blob identities in the pinned tree. This does not
claim a byte-for-byte audit of every historical research capture.

**Pre-publication recheck.** `main` was still `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`.
The open BUILD.1a branch had advanced to
`e6630280b45e3facab83b99061a39da76062c199`, and
[EXEC.2b #84](https://github.com/RecastIR/forge/pull/84) was open at
`8defef4e0bee5b82d31ac74b3a2f870faa7a4ae2`. These heads were recorded from PR
metadata only; their implementations were not used as baseline evidence.
HOST.1 and MEM.2b.1 retained the heads listed above. This recheck changes no
acceptance or qualification disposition.

## Current architecture inventory

These observations are current at the historical ARCH.2 pin, not a moving-main
claim. The ARCH.3 consumer inventory below records the subsequent reinspection.

| ID | Source-observed behavior | Architectural implication |
| --- | --- | --- |
| ARCH-I01 | `Module` retains COFF machine, DLL kind, image base, entry RVA, sections, imports/exports, relocations, TLS and exception metadata. `ImageParser` rejects non-AMD64 machine values and then requires PE32+ magic. [S01][S01] [S02][S02] | Guest machine, mode and ABI are not independent selected values today. Format and platform restrictions are implicit in this sole-target parser. Identifying another machine name in a diagnostic does not parse that machine. |
| ARCH-I02 | `ParsedImage` owns the immutable byte snapshot and LLVM COFF object; detached inspection metadata is separate. `validateExecutableLayout` in the same PE component rejects unsupported Windows subsystem/loader requirements, TLS initialization, load configuration and other startup directories. [S01][S01] [S02][S02] | Structural parsing and Windows loading policy are distinguishable responsibilities, currently colocated. Their separation in ARCH.2 is conceptual; this task moves no code. Parsing TLS/unwind records is not execution of their semantics. |
| ARCH-I03 | IAT slot width is the constant eight; TLS parsing uses `coff_tls_directory64`; exception records use AMD64 runtime-function structure; admitted relocation application requires supported kinds. [S01][S01] [S02][S02] | PE32 is a new parser/layout consumer, not a pointer-width switch. RVA, pointer and table-entry widths must be selected from the relevant field contract. |
| ARCH-I04 | `RecoveredFunctionGroup::Decoder` selects `x86_64-pc-windows-msvc`, X86 MC components and a `generic` subtarget with an empty feature string. [S03][S03] | Decoder configuration is currently fixed. The LLVM guest triple is an implementation input, not an authority for Windows services, ABI support or advertised CPU features. |
| ARCH-I05 | `Step`, register views, address operands, call proofs and integer descriptions use x86 meanings. General integer memory operands require modeled 64-bit base/index registers; only a restricted `GS:[0x30]` MOV64 read is admitted. [S04][S04] [S05][S05] | ISA-local representations are appropriate. Existing 32-bit register writes do not establish x86-32 execution or general address-size-override support. The Windows GS special case is a specific platform/machine seam. |
| ARCH-I06 | Admission, recovery and lowering select supported forms independently of LLVM's recognition. Unsupported forms reject. Guest register writes and proof transfer distinguish narrow writes, zero-extension and preserved-byte origins. [S03][S03] [S04][S04] [S06][S06] | Replacing the decoder or assigning a profile name supplies neither instruction semantics nor applicable qualification. CPU owns form meaning and proof consistency. |
| ARCH-I07 | `forge_rt_execution` contains native borrows, RCX/RDX inputs, sixteen 64-bit GPR slots and marks, six flags and DF. `ContextLayout` constructs matching native LLVM layout. There is no persistent RIP or complete x87/vector/context representation. [S07][S07] [S08][S08] | This is a native compiler/runtime boundary carrying an x64 payload, not a portable complete machine-state schema. Diagnostic and terminal-result state must not be advertised as resumable context. |
| ARCH-I08 | The managed stack uses base `0x70000000`, size 4096, entry RSP reserving 32 home bytes plus an eight-byte return, and a 64-bit synthetic return marker. Compiler stack checks and runtime protection use this geometry. [S07][S07] [S09][S09] | Stack allocation/lifetime and return/preservation geometry have distinct owners. Another ABI needs qualified geometry without changing common allocation or backing identity. |
| ARCH-I09 | Guest addresses and ranges use unsigned 64-bit carriers. `GuestRange::fromOffset` validates a nonempty non-wrapping span using last-byte arithmetic and permits an inclusive last byte of `UINT64_MAX`. [S10][S10] | Internal width is neither guest pointer-field width nor an exclusive-endpoint mandate. Architectural truncation belongs before the independent memory-range validation. |
| ARCH-I10 | `forge::win64::ServiceBinding` is the shared native service catalogue. Its `Word`, `Address` and `Handle` have 64-bit widths, while I32/U32 and I64/U64 remain distinct. `error()` rejects general variadic/alternate/unwinding conventions and unsupported value kinds. [S11][S11] | A single process-level convention enum cannot describe all future call boundaries. Preserve the catalogue's signature authority while adding qualified boundary-specific ABI adaptation with a real consumer. |
| ARCH-I11 | `ServiceLocation` maps the first four positional arguments to guest registers and later arguments to eight-byte stack slots. `lowerService` extracts guest values, adds native instance/thread/status/result plumbing and calls a native C symbol. [S12][S12] [S06][S06] | Guest ABI extraction is already separate from the native call ABI. A native C function with the same name or integer width is not a qualified guest adapter. |
| ARCH-I12 | Dedicated initializer and retained termination callback paths exist with bounded target evidence and tagged outcome propagation. Generic callback-valued parameters remain unsupported. The CRT format adapter receives an explicit guest argument-list address through a fixed signature. [S06][S06] [S11][S11] | Do not infer either general callback/varargs support or their total absence. Each admitted boundary has a narrower contract, effects and continuation obligation. |
| ARCH-I13 | Managed registration stages `LoadedProcess`, which owns `ProcessImage` and `WindowsProcessState`; imports are selected from the current catalogue, and qword slots receive guest identities. One registered artifact and one managed run per process are the existing restriction. [S13][S13] [S14][S14] | Runtime-provider composition is not a production configurable registry. Existing process ownership must remain the authority when a resolved profile is added. |
| ARCH-I14 | `WindowsProcessState` exposes selected NT_TIB fields and CRT cells through the authoritative guest address space. Dynamic TLS has process slot allocation and a `primary` thread-value store. [S15][S15] [S16][S16] | Platform state ownership, ABI-encoded fields and segment access are different contracts. This is not a full TEB/PEB, static PE TLS startup, or general guest threading implementation. |
| ARCH-I15 | `StartupInfo64` explicitly fixes Windows field widths/padding; standard handles use a bit-63 tagged opaque guest namespace rather than POSIX descriptors. [S17][S17] [S18][S18] | Reusable Windows service logic needs selected guest-layout and opaque-value codecs. Blindly narrowing a current handle or serializing a native structure would change its contract. |
| ARCH-I16 | Artifact versions 1–8 have no guest-profile discriminator. `checkArtifact` checks the known version range and descriptor consistency; the header requires the trusted native entry and tables to come from the same translation. Public runtime C ABI version remains 1. [S07][S07] [S14][S14] [S19][S19] | Preserve the versions' current x64 meaning. Guest semantics, runtime schema compatibility and host native layout are different identities; none is established by an integer version alone. |
| ARCH-I17 | `emitGroup` supplies `arm64-apple-macosx11.0.0` and its native layout. Native output validates ARM64 Mach-O, uses the configured native tools and gates executable linking on macOS ARM64. [S06][S06] [S20][S20] | Guest and host identities are already different in key paths, but there is no implemented cross-target selection. Changing the output triple alone is insufficient. |
| ARCH-I18 | No production CPUID/XGETBV lowering or catalogue entries for `IsProcessorFeaturePresent`, `GetEnabledXStateFeatures`, `GetSystemInfo` or `GetNativeSystemInfo` were found in the inspected compiler/runtime paths. [S03][S03] [S06][S06] [S11][S11] | There is no current guest feature-advertisement contract to copy into ARCH.2. CPU.1 retains the concrete feature-query and enablement decisions; host feature detection is not a guest promise. |

## Semantic inputs versus derived representations

This table is design reasoning from the inventory. It identifies what a future
resolved composition needs to bind, without making another registry, manifest,
provider-selection algorithm or mutable source of truth. The owning proposal
defines selection and immutability.

| Required semantic input | Current evidence or authority | Derived consumer representation; never an independent selector |
| --- | --- | --- |
| Guest ISA and execution mode | AMD64 gate plus x86-64 decoder; CPU instruction contracts | Decoder subtarget, register/operand model and mode-sensitive semantics |
| Guest instruction support and applicable feature policy | Production admission plus [CPU qualification](../instruction-qualification.md); feature queries remain future CPU.1 work | Per-body requirements, permitted query responses and qualification projections where supported |
| Guest platform semantics and permitted loader requirements | Windows startup checks and compatibility services; RTP's proposed platform profile | Admission facts, normalized address-policy data, service behavior selection and process startup requirements |
| Guest data model and boundary ABI | Current win64 catalogue, call proofs and layout-specific adapters | Argument/result locations, pointer serializers, stack requirements and callback adaptation |
| Executable structure and image-specific facts | One immutable `ParsedImage` snapshot, observed machine/headers/directories | Structural metadata, selected loader plan, relocation and import facts with their provenance |
| Provider contract, implementation and state ownership | Catalogue now; RTP's proposed resolved compilation plan for additional compositions | Resolved import/callback targets and runtime requirements; no parallel ARCH binding resolver |
| Guest memory enforcement requirements | [MEM D-P1](../guest-memory-architecture.md#guest-platform-memory-core-and-host-backend) and the single address-space authority | Numeric extents, bounds, permitted transitions and stack-policy inputs; no ISA decoder or ABI object inside generic memory |
| Host target and required mechanisms | Actual ARM64 macOS output/runtime; HOST owns expansion | LLVM triple/data layout, toolchain/link arguments, concrete native mechanism selection and capability checks |
| Artifact and compilation contracts | Existing native ABI/artifact checks; BUILD/RTP own representation evolution | Compatibility keys, assembly requirements and runtime admission projections, derived from one resolved configuration |

Observed PE facts, inferred requirements and explicit choices need separate
provenance. For example, an imported CRT name may inform a provider requirement,
but it does not determine every call convention or prove a Windows semantic
variant. An eight-byte pointer field does not select a native host ABI. A native
token's width does not determine a guest HANDLE codec.

## Leakage and limits requiring an explicit owner

| Finding | Responsibility to preserve or clarify | Trigger and blocking scope |
| --- | --- | --- |
| Windows loader policy is colocated with PE structure/admission. | Keep observed format facts separate from selected guest loading policy; a future component extraction needs an actual second consumer. | New loader/platform consumer. No blocker to the current target. |
| Restricted GS decoding directly denotes a Windows environment field. | Machine semantics describe segment access; platform/ABI select the qualified field meaning and adapter. | Reusing x86 lowering for a different platform or expanding segment/TLS access. |
| x64 stack geometry and state layout cross compiler/runtime headers. | EXEC owns lifetime/materialization; CPU/ABI own payload, return and preservation rules; native C layout belongs to the host/runtime boundary. | MEM.3 and any new state/ABI consumer must preserve the split. No new state schema in ARCH.2. |
| ABI-sized catalogue values, IAT slots and guest structures use x64 widths. | Keep format-specific field widths, guest ABI widths, opaque token codecs and native scalar widths distinguishable. | First second-guest provider, image or ABI adapter. Current x64 consumers remain valid. |
| Artifact identity is implicit under a trusted sole-target boundary. | Bind guest semantics and host/runtime compatibility before allowing a second profile; retain old descriptor interpretation. | Second guest or host artifact admission and any cache/assembly reuse. |
| RTP already describes platform profile and resolved composition concepts. | ARCH supplies semantic dimensions and compatibility requirements; RTP retains selection, binding and occurrence/state-domain authority. | ARCH.3/RTP integration must agree one representation and status, not create two plans. |
| Historical research documents have stale implementation summaries. | Preserve history; use the current owning contract and pinned production code to report current state. | Always. In particular MEM.2a is landed here despite RTP.3/ARCH.1's older summaries. |
| Endianness is partly explicit and partly guaranteed by current native target. | Guest byte order must remain separate from native structure layout; later host/guest serialization changes require their own audit. | Any newly admitted byte-order or host-layout variation. No big-endian support is claimed. |

## Source-reference ledger

Each source link below is immutable at the audited baseline. The symbols give
the claim's inspection anchor. Neighboring source files may contain further
requirements; this ledger is a scoped audit, not a claim to have certified every
path in a component.

| Key | Source and inspected responsibility |
| --- | --- |
| S01 | [PE metadata][S01]: `Module`, `ParsedImage`, `importSlotWidth`, `TLS`, `Exceptions`. |
| S02 | [PE parser and loader checks][S02]: `ImageParser`, `ImportReader`, `ImageParser::tls`, exception records, `validateExecutableLayout`, `imageBytes`. |
| S03 | [Recovery][S03]: `RecoveredFunctionGroup::Decoder`, `validateEntry`, import binding and decoded target evidence. |
| S04 | [Operands][S04]: modeled register aliases, `InstructionOperands::decodeAddress`, restricted GS access. |
| S05 | [CFG declarations][S05]: `Step`, source extents and x86 proof annotations. |
| S06 | [LLVM lowering][S06]: `Translator::lower`, register writes, `lowerService`, callback paths and `emitGroup`. |
| S07 | [Process ABI][S07]: `forge_rt_execution`, `forge_rt_artifact`, versions, stack geometry and return markers. |
| S08 | [Execution-context lowering][S08]: `ContextLayout`, context initialization, preserved-state and callback adapters. |
| S09 | [Memory lowering][S09]: stack bounds, protected returns, guest address resolution and scalar paths. |
| S10 | [Guest ranges][S10]: `GuestAddress`, `GuestRange::fromOffset`, `contains`, `overlaps`. |
| S11 | [Service catalogue][S11]: `Value`, `Convention`, `ServiceBinding::error`, `NativeScalar`, bindings and callback restrictions. |
| S12 | [Guest service locations][S12]: `ServiceLocation` register/stack positions. |
| S13 | [Managed composition][S13]: `LoadedProcess`, `bindImports`, registration, run exclusion and retirement. |
| S14 | [Process core][S14]: `checkArtifact`, `ProcessImage` storage/registration and import identity reservations. |
| S15 | [Windows process state][S15]: parameter/partial NT_TIB mapping and backing publication. |
| S16 | [Dynamic TLS][S16]: `DynamicTls::ThreadValues`, `tlsCall`, primary-thread values and allocation state. |
| S17 | [Startup layout][S17]: explicit `StartupInfo64`, padding assertions and guest pointer fields. |
| S18 | [Standard handles][S18]: `StandardHandles::capture`, tagged guest values and native descriptor ownership. |
| S19 | [Native runtime ABI][S19]: `FORGE_RT_ABI_VERSION`, native descriptor lifetimes, invocation/thread tokens and checked memory. |
| S20 | [Native output][S20]: `verifyMachO`, object generation, native link and host admission. |
| T01 | [ABI integration test source][T01]: register/return/stack argument cases, checked buffers, unsupported signature rejection; inspected, not run by this investigation. |
| T02 | [PE inspection test source][T02]: metadata compared with LLVM facts, imports/exports/TLS/unwind and dependency resolution; inspected, not run. |
| T03 | [Dynamic TLS test source][T03]: isolated process runs and primary-thread state; inspected, not new guest concurrency evidence. |

The principal architectural references are [ARCH.1](guest-architecture-extensibility.md),
[CPU.0](guest-cpu-architecture.md), [CPU qualification](../instruction-qualification.md),
[the design guide](../design-guide.md), [program architecture](../program-architecture.md),
[runtime architecture](../runtime-architecture.md), [MEM](../guest-memory-architecture.md),
and [RTP](../runtime-provider-architecture.md). ARCH.2 neither rewrites their
historical evidence nor adopts pending decisions by citation.

## Remaining evidence requirements

Concrete x86-32 address/segment behavior, supported Windows address-policy
variants, calling-convention combinations, pointer/handle serialization,
exception/unwind and TLS layouts, full machine-state boundaries, actual
cross-host native ABI agreement and provider qualification remain future work.
Each requires a selected bounded consumer and independent evidence. The current
source separation is a reason the proposed composition is feasible, not proof
that those configurations work.

No production storage is acquired, transferred or released by this documentation
change. Existing process owners, backing owners, checked-memory borrowers and
provider semantic-state owners are preserved. No sanitizer workload or native
execution qualification is added here.

[S01]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/pe/image.h
[S02]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/pe/pe.cpp
[S03]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/recovery.cpp
[S04]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/operands.cpp
[S05]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/cfg.h
[S06]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/lift.cpp
[S07]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/include/forge/process.h
[S08]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/execution_context.cpp
[S09]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/memory.cpp
[S10]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/include/forge/guest_range.h
[S11]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/include/forge/service_signature.h
[S12]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/lift/service_location.h
[S13]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/managed_process.cpp
[S14]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/core/process.cpp
[S15]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/compat/process_state.cpp
[S16]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/compat/win32/dynamic_tls.cpp
[S17]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/compat/win32/startup_info.cpp
[S18]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/src/compat/win32/standard_handles.cpp
[S19]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/runtime/include/forge/runtime.h
[S20]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/compiler/src/output/executable.cpp
[T01]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/tests/integration/test_service_abi.py
[T02]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/tests/integration/test_inspect.py
[T03]: https://github.com/RecastIR/forge/blob/9860bc2bac5a7536ffa863abd8b00b4685ccf24b/tests/unit/runtime_dynamic_tls.cpp

## ARCH.3 baseline and contract inventory

The ARCH.3 source baseline is
[`49405676941d95289b7e6fd7d3993eed2519ae0f`](https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f),
tree `53ef0231f2f34a5566a2a5d79630c7b83967dc64`, investigated December 8,
2026. ARCH.2 is present through merge
`9a2c31afd1298f9d297440ea1055c57e0d7dd8a6` (#85, reviewed head
`7a9fb411df4889c5ccf9e536aaea781ceb6f1f9a`); CPU.3d #86 is the subsequent
main change. No ARCH.2 documentation was copied from an unmerged branch.

The original ARCH.2 S/T ledger above is historical. The A3 references below
pin the reinspection, including the newly landed CPU qualification material.
Production files under `compiler/`, `runtime/` and `cli/` did not change between
the two investigated main revisions. This explains continued applicability of
the earlier source observations; it does not carry forward an experimental pass
or certify the newer test/qualification configuration.

### Acceptance overlay

| Decision family | Current disposition and authority | Scope retained |
| --- | --- | --- |
| ARCH.1 D-A1–D-A8 | Accepted by the maintainer's explicit ARCH.3 assignment, December 8, 2026; see the [original ledger](guest-architecture-extensibility.md#9-architectural-decision-ledger). | Original conditions, current-target restrictions, MEM sequencing and deferred second-guest work. Acceptance is not x86 qualification. |
| ARCH.2 ARCH2-D01–ARCH2-D18 | Accepted by the same assignment; see the [composition ledger](guest-composition-decisions.md). | Independent dimensions, boundary-specific ABI, owner-based compatibility, legacy meaning and consumer-driven materialization. Scenario F's clarification does not reject a host merely for additional CPU capabilities. |
| ARCH.3 decisions | Recommended for explicit architectural review. | This inventory supports the recommendation; it does not authorize its implementation or adopt unrelated track proposals. |

### Cross-track inputs and their actual status

All source paths in this table are inspected at the ARCH.3 main pin unless a
pending head is named. A last-changing revision identifies the input history;
the owning document's status controls acceptance, not its presence on main.

| Track | Pinned input and acceptance status | Contract relevant to guest interpretation |
| --- | --- | --- |
| MEM | [Memory architecture][A3C-MEM], last changed by MEM.2a.4 #67 at `42b8012257599681e17d3b3e7fe399e049f898f6`; D-P1–D-P7 retain their accepted, limited or deferred dispositions. MEM.2a.1–4 are implemented. #82 is pending below. | Common wide carriers and nonwrapping range authority; machine-owned arithmetic; ABI-owned pointer representation; separate guest/native geometry and allocation/backing/view identity. D-P1's typed enforcement data and D-P3's PE stack/bounds delivery wait for MEM.3. |
| CPU | [Instruction qualification][A3C-CPU] adopts CPU-D9 and CPU-QD1–QD12; CPU.3c merge `a6a96f2063fd445f45faa526559e900a6de1f4a9`; CPU.3d merge `49405676941d95289b7e6fd7d3993eed2519ae0f`. Older CPU.0/3a reports remain historical. | Machine/mode, selectors, semantic obligations, proof consistency and configuration-specific evidence remain CPU-owned. [CPU.3d's retained limits][A3C-CPU3D] distinguish bounded sequence observations from whole-form/profile certification and still identify required native evidence. |
| EXEC | [Runtime architecture][A3C-EXEC] describes implemented admission and native C ABI; EXEC.1 merge `6b6c6714160061b1969efb3c4fdab07ef82e4f6d` retains proposed general state/continuation mechanisms. EXEC.2a merge `0f5c3459935a69b7bf609a48b7413ff116f83263` contributes bounded fault/effect evidence. #84 and #79 are pending below. | Entry contracts, process/thread/invocation identity, stack ownership, terminal attribution and retirement remain distinct from machine interpretation. No universal context or implied managed-process requirement. |
| CONC | [CONC.1][A3C-CONC] originates in #40 at `df67f304106ecbfe0275df1dbf28e78c05eb6460`, with adjacent clarification in #41. Detailed concurrency mechanisms remain proposed; MEM independently adopts selected authority/lifetime obligations. #87 is pending. | Guest memory-model/event requirements constrain eventual admission. They do not grant execution permission or establish a qualified native shared-memory representation. Current managed restrictions remain. |
| RTP | [Provider architecture][A3C-RTP], RTP.3 merge `d291a0a20f0a46abf77f4e060b669fd4cf5c6b67`, last updated by RTP.4a.0 #54 at `f76e1826e2765e6fa4bf674e1e96f33871ed52b1`. A1–A11 are accepted direction; the plan, selection and unresolved P/U proposals retain their labels. | The conceptual profile belongs to or projects from the future compiler-owned resolved plan. Reuse PlatformProfile and the sole native service catalogue. Provider/occurrence/domain selection is not implemented by naming a guest interpretation. |
| IO | [IO.2a][A3C-IO], #83 at `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`, explicitly leaves IO-A01–A24 awaiting acceptance. IO.1a/IO.1b/FS.1/NET.1 are research inputs, not general resource/operation implementations. | Platform resource identities and guest layout constraints stay separate from each service's widths, sentinels, probe order, memory authority and completion effects. Original-binding A/B, cancellation, retention and publication gates stay open as recorded. |
| HOST | [HOST.0 target investigation][A3C-HOST], #75 at `e6349176a8e8a75a597769cedb9b0edcb5e79032`, remains research. HOST.1 #81 is an inspected pending implementation; its internal adoption declarations do not establish acceptance on main. | Native target, native ABI/layout, toolchain/build environment, runtime/startup compatibility and capabilities remain HOST-owned. Its `GuestInterpretation` must share the compiler's guest selection; no second native resolver. |
| BUILD | [BUILD.1 contracts][A3C-BUILD], #73 at `800a1d745473c676c4ab978b728bf84ac67e60b2`, explicitly a research proposal. #80 is a pending concrete lifetime extraction. | BUILD composes guest interpretation with immutable content, loader assumptions, semantic/entry/configuration inputs and native requirements. It owns unit/artifact compatibility, reuse and invalidation. No separate ARCH digest, cache or schema. |
| PATCH | [PATCH.0 investigation][A3C-PATCH], #77 at `f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5`, is merged research. PATCH.1 #88 remains pending. | Original and transformed snapshots retain distinct observed facts and the same selection authority. Machine-specific applicability and subsequent CPU admission are separate checks. Sealed-code G10 is not closed by profile/content identity. |
| REC | No REC.1 production contract exists on this main. The exact #89 research report is inspected below; its D1–D11 await acceptance. Current recovery remains the production authority. | Independent regions require consistent content/interpretation, decode context, entry/ABI and dependency provenance. Proposed shared instruction identity conflicts with BUILD's proposed body-scoped identity and requires owner reconciliation before REC adoption. It does not block the current decoder handoff. |

IO's retained source lineage is IO.1a #61
`2f27727a35f56a1d9977e38c3af7a4a58bffe594`, IO.1b #64
`3ffe6a11a83e39018089deffb89769ef93601ea8`, FS.1 #66
`ba7b67f806896349065ead040185287b59294144`, and NET.1/1a #71
`d506ded76d20c8575bbf78373a9eb147659e0770`. Their reports remain linked from
IO.2a; ARCH.3 does not change their acceptance or experimental scope.

### Pending inputs actually inspected

These PRs were open and unmerged at this inspection checkpoint. Listed paths
are the scope used for architectural reconciliation, not a claim of complete
code review, independent replay or native qualification of each PR. Reads use
committed heads; uncommitted work in other task worktrees is not evidence.

| PR and exact inspected head | Inspected file scope | Material consequence and retained status |
| --- | --- | --- |
| [CI.4c #79](https://github.com/RecastIR/forge/pull/79), `0a70e08948a6480298886cc8f4bd8defcc4608b7` | [Entry-lifecycle report][A3P79]; corresponding `docs/runtime-architecture.md`, `docs/runtime-provider-architecture.md` and `docs/lifting.md` diffs. | Proposed and NATIVE-PENDING. Its PE-entry return-width finding is an entry-policy proposal, not permission to narrow all `FORGE_RT_RETURNED` results. Preserve current full-RAX behavior until the owner correction is accepted and qualified. |
| [BUILD.1a #80](https://github.com/RecastIR/forge/pull/80), `e6630280b45e3facab83b99061a39da76062c199` | [Lifetime report][A3P80D]; `compiler/src/output/publication.{h,cpp}`, `executable.h`, relevant `executable.cpp` handoff methods and design-guide diff. | Pending owned `PublicationIdentity` and `NativeCompilation` handoff. Guest configuration must not preserve frontend/LLVM borrows beyond their release. Physical source protection is not semantic identity. |
| [HOST.1 #81](https://github.com/RecastIR/forge/pull/81), `8a13178853461d0887545ce5f9f8ee7a12ec4118` | [Host contract][A3P81D], [configuration header][A3P81H] and [implementation][A3P81C]; guest/native handoffs in `compiler/src/lift/lift.{h,cpp}` and `tests/unit/target.cpp`. | Pending representation is the integration candidate. Native-only `resolveNativeTarget()` exposes a default guest value without image admission; recovery still creates its own fixed decoder. These are precise integration gaps, not demonstrated main regressions. |
| [MEM.2b.1 #82](https://github.com/RecastIR/forge/pull/82), `4c2ebe6a6242d42754e1e0e47f81f49244395ad7` | [Core address-space header][A3P82], public `runtime/include/forge/process.h` and `runtime/src/compat/win32/virtual_memory.h` diffs; relevant implementation section in `docs/guest-memory-architecture.md`. | Pending named reservation granularity/envelope and native backing ownership. Distinct placement, reservation and legacy registration admission remain distinct. No general commitment/access qualification is inferred. |
| [EXEC.2b #84](https://github.com/RecastIR/forge/pull/84), `8defef4e0bee5b82d31ac74b3a2f870faa7a4ae2` | [Fault/retirement report][A3P84] and changed-file inventory. | Pending tests/evidence of existing terminal propagation and retirement, without a production context ABI or new continuation. Its exact-head native qualification remains its owner's gate. |
| [CONC.2a #87](https://github.com/RecastIR/forge/pull/87), `e23a4022a970f33e6359f0d4269a5929565a9be5` | [Shared-scalar README][A3P87R] and [semantics][A3P87S]. | Coordinated event-preserving atomic candidate is conditional; the inspected report marks native macOS ARM64 qualification blocked. No production lowering change or concurrent admission follows. |
| [PATCH.1 #88](https://github.com/RecastIR/forge/pull/88), `9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67` | Exact committed [binary-transformation contract][A3P88]. | Pending identity/applicability contracts, ordinary revalidation and separate original/modified qualification. G10 remains an execution gate, including data-only transformation routes. |
| [REC.1 #89](https://github.com/RecastIR/forge/pull/89), `155d2eb1788212bff6c6d52e79fd224985de29c2` | Exact committed [block-oriented recovery report][A3P89]. | Pending shared instruction/basic-block model and proposed BUILD identity amendment. Structural pilot evidence does not establish CPU qualification or execution admission. |

BUILD.0c #78 at `5b2fb23a507ccb54f4fb1f476f1da3fa34ef1ffc` was recorded
from PR metadata only. Its validation-budget/lifecycle changes were not inspected
as architecture source and are not material to the guest-selection handoff.
No new results from #78, or another PR's queued/native jobs, are claimed here.

### Publication recheck

The publication recheck found main still at
`49405676941d95289b7e6fd7d3993eed2519ae0f`. The listed pending heads remained
unchanged except MEM.2b.1 #82, which advanced to
[`216c446402c08b27d586e3dd66447771e72cd644`](https://github.com/RecastIR/forge/commit/216c446402c08b27d586e3dd66447771e72cd644)
and incorporated that main. A bounded reinspection compared the old/new heads
and examined the updated [memory qualification record][A3P82NEW-D],
[mandatory native oracle][A3P82NEW-O], [memory rollback checks][A3P82NEW-M]
and [reservation tests][A3P82NEW-T], plus their test-gate changes.

There was no compiler/runtime/CLI source delta between the two #82 heads.
Excluding inherited main changes, the new work makes the reservation oracle
mandatory, strengthens rollback/retry/direct-destruction failure observations,
and documents qualification. The guest-policy, envelope, geometry and backing
disposition above therefore remains unchanged. The original inspected pin is
retained; this recheck changes no acceptance, support claim or ARCH.4 dependency.
No experiment or native test was rerun by ARCH.3.

## ARCH.3 production consumer inventory

Each C row identifies an existing production consumer or an explicitly labeled
pending seam. The two tables share keys: together they record required facts,
existing representation, current authority, consuming component, duplication,
failure consequence, disposition, implementation owner and materialization trigger.
Only the small admission/recovery/HOST seam justifies immediate representation
work. A current explicit constant is not itself evidence for a configurable field.

### Facts, current representation and consuming component

| ID | Required information | Existing representation and current authority | Consumer and pinned evidence |
| --- | --- | --- | --- |
| C01 | Immutable bytes, format/machine and source identity | `InputFile` supplies descriptor-based identity/snapshot; `ParsedImage` owns bytes/COFF metadata; `Module::machine` is observed. | `ImageParser::ImageParser` enforces AMD64 then PE32+; analysis/recovery borrow the same image. [A3S01][A3S01] [A3S02][A3S02] [A3S30][A3S30] |
| C02 | PE field widths and permitted loader behavior | Eight-byte IAT, `coff_tls_directory64`, AMD64 unwind records, observed directories/characteristics; Windows startup restrictions in the PE component. | Parser, checked RVA mapping, `validateExecutableLayout`, image-plan construction. [A3S02][A3S02] [A3S33][A3S33] |
| C03 | Guest machine/mode and decoder configuration | Private `x86_64-pc-windows-msvc` triple, X86 MC components, `generic` CPU/empty features; fixed x64 frontend is current authority. | `RecoveredFunctionGroup::Decoder`. Pending HOST validates a separate request before this unchanged decoder path. [A3S03][A3S03] [A3P81C][A3P81C] |
| C04 | Exact instruction bytes, decode context, roots and closure | `Step` has RVA/next, `MCInst`, borrowed opcode/bytes. Recovered group owns MC metadata, bodies/calls and revocation replay, borrowing the parsed image. | CFG recovery, `GroupDiscovery`, `CallInputAnalysis`, settled import observer and later analysis. [A3S03][A3S03] [A3S04][A3S04] [A3S40][A3S40] |
| C05 | Register aliases, operand widths and architectural addressing | `RegisterView`, register masks, `AddressOperand` and `InstructionOperands`; modeled 64-bit base/index registers and restricted GS case. | Decode interpretation, proof transfer and `Translator::address`. CPU owns arithmetic; Windows ABI owns the admitted NT_TIB field meaning. [A3S05][A3S05] [A3S06][A3S06] [A3S07][A3S07] [A3S41][A3S41] |
| C06 | Incoming state, preservation, effects and selected image base | `analyzeGroup`, `FunctionAnalyzer`, `AddressFact`, call/return effects and shared operand model, all rooted in the recovered group. Entry mode and load base are separate request inputs. | Group analysis, proof transfer, image planning and LLVM lowering. [A3S06][A3S06] [A3S07][A3S07] [A3S33][A3S33] |
| C07 | Function/process entry and service eligibility | `EntryMode::{RegisterState,WindowsX64I64Pair,PeEntry}`, `LiftOutput`, `runtime` and `checkedMemory` remain distinct. | `generateIR`, `generateExecutableIR`, `generateGroupIR`, entry adapters and process/service restrictions. [A3S07][A3S07] [A3S08][A3S08] [A3S09][A3S09] |
| C08 | Guest-call stack/return/preservation and callback contract | Guest machine state, recovered call-site/effect evidence, eight-byte return slots, Win64 preservation and bounded initializer/termination origins. | Direct/tail/return lowering and dedicated callback adapters; ordinary guest calls need no invented source signature. [A3S03][A3S03] [A3S07][A3S07] [A3S09][A3S09] |
| C09 | Guest argument locations, native signature and service effects | `ServiceBinding` is the sole catalogue; `ServiceLocation` selects register/stack positions. Word/address/handle and DWORD types stay distinct. | `lowerService` and native C adapters consume the same binding, with instance/thread/status/result plumbing. [A3S19][A3S19] [A3S20][A3S20] [A3S07][A3S07] |
| C10 | Guest-visible structures, handles and thread-environment fields | `StartupInfo64`, bit-63 standard-handle tokens, NT_TIB/CRT cells and primary-thread dynamic TLS, owned by Windows compatibility. | Service marshalling, `WindowsProcessState`, guest layout serializers and checked access. [A3S22][A3S22] [A3S23][A3S23] [A3S24][A3S24] [A3S25][A3S25] |
| C11 | Stack storage, bounds, home area and protected return | `FORGE_RT_*` constants define current geometry; `GuestMemory` derives compiler values. `ExecutionContext` owns bytes, initialization marks and descriptor. | Stack checks/lowering, runtime invocation stack publication and Windows TIB projection. [A3S10][A3S10] [A3S11][A3S11] [A3S12][A3S12] [A3S16][A3S16] [A3S22][A3S22] |
| C12 | Guest extent arithmetic and operation-specific placement limits | uint64 guest carriers; `GuestRange::fromOffset` checks a nonwrapping extent through `UINT64_MAX`. Placement and Win32 API envelopes have distinct scopes. | MEM range validation, `AddressSpace::findVacant` and Win32 VM admission; pending #82 consolidates only appropriate aliases. [A3S13][A3S13] [A3S14][A3S14] [A3S15][A3S15] [A3P82][A3P82] |
| C13 | Guest/native page and reservation geometry | Public 4096-byte guest-page constant and core-derived aliases; current native storage realization is separate. #82 adds pending sparse native ownership. | Commitment/page-state and Win32 policy consumers; host backing mechanisms do not select guest page meaning. [A3S12][A3S12] [A3S14][A3S14] [A3P82][A3P82] |
| C14 | Allocation/backing/view identities and access authority | `AllocationId`, `BackingId`, allocation/backing/view records, checked range access and actual owner/borrower lifetimes. | One core address space; process-image/runtime storage supplies bytes beneath it. [A3S14][A3S14] [A3S15][A3S15] [A3S16][A3S16] |
| C15 | Machine state and native compiler/runtime layout | `forge_rt_execution` carries sixteen GPR slots/marks, six flags/DF and native borrows; `ContextLayout` builds the corresponding LLVM layout. | Generated body/entry adapters and managed runtime. No complete RIP/SIMD/FP or general resumable context exists. [A3S12][A3S12] [A3S09][A3S09] |
| C16 | Artifact schema, trusted entry/tables and legacy meaning | Versions 1–8 have no guest-profile discriminator; native runtime C ABI remains version 1. | `checkArtifact` and staged `forge_rt_process_register` validate existing fields before publishing the occurrence. [A3S12][A3S12] [A3S17][A3S17] [A3S18][A3S18] [A3S32][A3S32] |
| C17 | Live process/thread/invocation state and terminal retirement | Core tokens/state, native carrier routing, one managed chain and tagged result; occurrence owner survives native retirement. | `forge_rt_process_run/close`, invocation checks and pending-result propagation. [A3S17][A3S17] [A3S18][A3S18] [A3S39][A3S39] |
| C18 | Scoped memory authority and exact I/O effect order | `ServiceInvocation`/`GuestBuffer` use numeric guest addresses and checked access. `WriteFile` rejects OVERLAPPED, stages data and publishes exact count/errors in its current order. | Synchronous service adapter and native output route; no retained original-binding authority is implied. [A3S21][A3S21] [A3S26][A3S26] |
| C19 | Shared-memory event, synchronization and atomic requirements | Generated ordinary scalar routes, separate unlocked RMW, aligned SC exchange; checked-copy mutex does not synchronize all generated accesses. | CPU memory lowering and core checked memory. CONC.2a's different representation is research only. [A3S11][A3S11] [A3S27][A3S27] [A3P87S][A3P87S] |
| C20 | Native target/layout and build-tool requirements | Main `emitGroup` fixes Darwin ARM64 triple/layout; native output requires ARM64 Mach-O and configured tools. #81 proposes one resolved native owner. | Native-sensitive IR, object generation, linking/archive admission and output validation. [A3S07][A3S07] [A3S28][A3S28] [A3P81D][A3P81D] |
| C21 | Compilation semantic identity and planned placement | Current image/entry/load-base/bindings specialize one compilation; no general unit identity/cache exists. `CompilationProfile` is telemetry, not guest selection. BUILD proposes owned semantic snapshots and assembly identities. | Recovery, image planning and native products; future BUILD consumers combine guest facts with content and native/configuration inputs. [A3S08][A3S08] [A3S33][A3S33] [A3C-BUILD][A3C-BUILD] |
| C22 | Source protection and atomic output publication | Current publisher borrows image/module and checks physical identity/path. #80 detaches `PublicationIdentity` and owns serialized IR in `NativeCompilation`. | Preflight, temporary output, backend handoff and replacement; detached backend must outlive no borrowed frontend owners. [A3S28][A3S28] [A3S29][A3S29] [A3P80D][A3P80D] |
| C23 | Instruction admission and evidence applicability | Production selectors/proofs govern admission; canonical CPU contract and existing evidence owners bind form, effects and configurations. | Compiler rejects unsupported forms; development gates assess evidence separately. Decoder recognition or a profile label is not qualification. [A3S03][A3S03] [A3S07][A3S07] [A3C-CPU][A3C-CPU] |
| C24 | Pending guest-selection availability | #81 `GuestInterpretation` request and `resolveTarget` validate observed image; `ResolvedTarget::guest()` is also available after native-only resolution. | Existing compilation entry points are the proposed producer; recovery is the first missing consumer. [A3P81H][A3P81H] [A3P81C][A3P81C] |

### Duplication, disagreement and implementation disposition

| ID | Duplication assessment and failure consequence | Proposed disposition and implementation owner | Materialization trigger |
| --- | --- | --- | --- |
| C01 | Observation and selection are different facts. Overwriting observed machine/format would reinterpret unsupported input. | Retain parser facts and diagnostics; compiler admission validates one selected interpretation against them. | Current decoder and pending HOST need a shared admitted result; do not widen parser support. |
| C02 | Format-specific widths and colocated Windows checks are valid specialization. A pointer-width switch would misparse records or admit unsupported startup. | Retain current PE/loader rules; derive another variant only under its owning parser/platform task. | A qualified second format/guest/platform consumer; deferred. |
| C03 | Fixed decoder setting is valid today but would be a second selection path beside an explicit descriptor. Disagreement changes decoded meaning. | Derive unchanged MC settings from the compiler-admitted guest view; CPU owns the mapping. | Initial ARCH.4 consumer after HOST seam acceptance/integration. |
| C04 | Borrowed steps/group state are one current authority, not persistent records. Mixed interpretation or expired byte/MC borrows invalidate recovery. | Retain owner lifetime and freeze interpretation before decode. Carry one group view; BUILD/REC own later detached identities. | Group handoff now; persistence/recombination only with their concrete consumer. |
| C05 | Register masks, partial writes and restricted GS are real ISA/platform rules, not duplicate configuration. Reusing them under another mode is incorrect. | Retain x64 specialization; CPU/ABI validate supported context. No general address-width parameter. | New qualified mode or segment/layout consumer; deferred. |
| C06 | Shared operand/proof models already avoid arithmetic duplication. Late roots can revoke proofs even with unchanged interpretation. | Preserve recovery convergence and common group context; CPU owns proofs, BUILD future coherent snapshots. | ARCH.4 context handoff; new summary representations belong to BUILD. |
| C07 | Entry contract is independent of machine mode. Merging the concepts changes service eligibility or forces managed state into legacy lifts. | Retain `EntryMode`/`LiftOutput`, current errors and entry-specific lifetime with compiler/EXEC owners. | Existing entry paths all consume the same interpretation without gaining another lifecycle. |
| C08 | Machine/ABI constants and call evidence are legitimate. Profile equality cannot supply missing signature, target, continuation or preservation evidence. | Retain current ordinary-call and bounded-callback contracts; CPU/EXEC/ABI own changes. | New boundary/ABI requires separate qualification; no ARCH.4 callback expansion. |
| C09 | Catalogue is one native signature authority. Another profile-owned signature could disagree on width, position or effects. | Reference the existing binding; ABI extraction and HOST-native invocation stay separate. | Existing service lowering requires agreement; new adapters extend catalogue only when needed. |
| C10 | Layout offsets and opaque tokens are API/ABI definitions. Treating handles as native descriptors or narrowing them changes identity. | Retain Windows codecs, layouts and TLS ownership. IO/platform semantics consume ABI projections when variants exist. | A concrete second guest-layout/handle consumer; defer new representation. |
| C11 | Compiler aliases derive shared runtime constants; they are not independent selection. Varying runtime geometry alone would make generated bounds stale. | Retain fixed stack in ARCH.4. MEM.3 owns versioned requirements and dynamic bounds with EXEC/ABI/HOST. | First PE-derived variable stack consumer, as D-P1/D-P3 require. |
| C12 | `UINT64_MAX` range support, core placement ceiling and Win32 envelope answer different questions. Collapsing them changes legacy admission. | Retain nonwrapping common mechanism and operation-specific policies; CPU arithmetic precedes MEM validation. | MEM.3 enforcement projection, not a global ARCH mask. |
| C13 | Guest-page aliases are derived; native page size is another fact. Substituting it changes commitment/protection. | MEM retains guest geometry; host backend owns realization. Preserve pending #82 scope. | First varying policy consumer or native allocation class, owned by MEM. |
| C14 | Allocation, backing, view and semantic-profile identities are distinct. Equal profile or stable pointer does not establish original-binding access. | Retain one MEM authority and lifetime model; no ARCH dependency in core. | Qualified new access/binding consumer; no current descriptor field. |
| C15 | Shared native layout carrying x64 state is not universal state. A new label cannot make unmaterialized flags/RIP resumable. | Retain current payload; CPU/EXEC extend for an actual state consumer, HOST validates native layout. | New instruction/state-capture requirement with owner evidence. |
| C16 | Artifact version and selected guest tuple have different roles. Reinterpreting legacy payloads silently changes the runtime ABI. | Preserve versions 1–8 and their current x64 meaning; runtime owner controls future versioned extension. | Actual runtime consumer of varying guest requirements; none in ARCH.4. |
| C17 | Static compatibility cannot replace live carrier/token/pending-result checks. Bypassing them permits invalid reentry or early retirement. | Retain EXEC authority, one-shot managed run and current same-carrier callback restrictions. | Future qualified concurrency/continuation capability; deferred. |
| C18 | A copied buffer or single guest chain is not the whole-call stability proof. Late copyback could target replacement memory; reordering changes errors/effects. | Preserve exact synchronous route; IO/MEM retain A/B original-binding and retention/publication gates. | A concrete blocking/retained operation profile; none in ARCH.4. |
| C19 | Host atomics/mutexes are not interchangeable guest event contracts. Uncoordinated routes remain unqualified for concurrent use. | No lowering change; CONC/CPU qualify every participating access/alias and EXEC admission. | Qualified concurrent population; preserve current restrictions until then. |
| C20 | Native configuration duplicated across emitter/tools belongs to HOST's extraction. Guest feature exposure cannot come from native capabilities. | Reuse HOST's single resolver, native layout/ABI and build environment; no ARCH native owner. | HOST.1 acceptance and integration; additional native targets remain unavailable. |
| C21 | A semantic guest view is only part of BUILD identity. Omitting placement/dependencies or inserting live occurrence tokens breaks reuse semantics. | Supply authoritative facts to BUILD; planned roles/bases may matter, live IDs/pointers do not. | BUILD summary/unit/reuse consumer; no ARCH hash or cache now. |
| C22 | Physical identity protects the input, not code meaning. New guest borrows could undo #80's release boundary. | Retain publication owner; copy only facts consumed after frontend destruction. Preserve prior output on rejection. | Actual detached downstream consumer; do not eagerly serialize the whole profile. |
| C23 | Recognition, admission and qualification are distinct. A manual profile pass could bypass missing evidence. | Preserve CPU-D9 and all adopted evidence requirements; no compiler dependency on research scripts. | Any new/materially expanded form or changed semantic assumption, not naming the current tuple. |
| C24 | A default guest in a native-only result is not image-admitted evidence. Passing it as such would bypass the intended selection boundary. | Guest-only compiler admission owns an immutable validated view; HOST consumes it. Distinguish native-only results and feed recovery without native-machine lifetime coupling. | ARCH.4's exact seam, gated on HOST.1 acceptance/merge or separately agreed narrow integration. |

### What stays implicit, and why

No MEM, EXEC, CONC or IO consumer currently needs a full `GuestExecutionProfile`
object. Their existing constants, versioned descriptors, service contracts and
live owners supply the facts they consume. Legitimate x64 constants include
register counts/write masks, format-defined field widths, Win64 call geometry,
guest structure offsets and the compiler's derived fixed-stack bounds. A repeated
number in different domains is not proof of duplicate policy.

The recommendation is **Alternative D**: narrow the existing HOST.1 candidate
guest representation into the one compiler-admitted immutable value/view and
connect it to recovery. HOST.1 acceptance and merge are implementation sequencing
conditions, not consequences of this inventory. Until that seam is settled,
retain existing specialization and defer the production change; do not introduce
a competing ARCH object. Full RTP selection infrastructure is not a prerequisite.
The [canonical architecture](../guest-architecture.md) owns the authority/freeze
rules and ARCH.4 specification; this inventory supplies their source evidence.

The guest-only admission result must not require a live native `TargetMachine`.
Native-only resolution cannot attest that an input was admitted. Ordinary
recovered calls need their existing machine/effect/stack evidence; they do not
gain a requirement to reconstruct source-language signatures. Current artifact
versions, provider interfaces, runtime state and feature advertisement remain
outside the first representation's scope.

## ARCH.3 pinned source and evidence ledger

All A3S sources use `49405676941d95289b7e6fd7d3993eed2519ae0f`;
A3P sources use their independently listed pending head. These are inspected
source/test contracts, not fresh experimental observations. The consumer keys
make the evidence's scope explicit. References to historical qualification retain
the original producer, execution environment and applicability limits.

| Evidence group | Exact inspected production sources and relevant consumers |
| --- | --- |
| Input and observation | [PE model/owner][A3S01], [parser and loader checks][A3S02], [opened input][A3S30], [analysis owner][A3S31]: C01–C02. |
| Recovery and ISA | [recovery/decoder][A3S03], [group owner][A3S40], [steps/CFG][A3S04], [operand/register types][A3S41] and [semantics][A3S05], [proof transfer][A3S06]: C03–C06, C08, C23. |
| Compilation and boundaries | [lowering/entry guards][A3S07], [requests/entry kinds][A3S08], [context/entry adapters][A3S09], [image plan][A3S33]: C06–C09, C15, C20–C21. |
| Stack and memory | [compiler geometry][A3S10], [memory lowering][A3S11], [runtime ABI/constants][A3S12], [checked ranges][A3S13], [address-space records][A3S14], [placement/access][A3S15], [stack/image owner][A3S16]: C11–C15, C19. |
| Runtime admission | [descriptor/occurrence checks][A3S17], [managed lifecycle][A3S18], [public ABI][A3S32], [instance/invocation owner][A3S39]: C16–C17. |
| Services and guest layout | [catalogue][A3S19], [guest positions][A3S20], [scoped checked buffers][A3S21], [Windows state/layout][A3S22], [startup structure][A3S23], [opaque handles][A3S24], [dynamic TLS][A3S25], [WriteFile ordering][A3S26]: C09–C10, C18. |
| Shared access and output | [core checked memory][A3S27], [native output][A3S28], [publication transaction][A3S29]: C19–C22. |
| Existing assertion anchors | [recovery tests][A3S34], [lift/entry tests][A3S35], [function/negative publication integration][A3S36], [service ABI integration][A3S37], [parser negatives][A3S38]: intended ARCH.4 preservation consumers, inspected rather than rerun in ARCH.3. |
| Pending integration evidence | #81's [type][A3P81H]/[validation][A3P81C] and #80's [lifetime report][A3P80D]: C03, C20, C22, C24. The pending-input table above bounds the review of #79/#82/#84/#87/#88/#89. |

ARCH.3 performs architectural walkthroughs, source inspection and documentation
validation only. It does not rerun the linked native, Windows, sanitizer or
instruction-qualification experiments, and it does not promote their historical
or queued results into current qualification. No unsupported guest/host pair,
feature set, retained operation or concurrency capability becomes implemented
because its owner appears in this inventory.

[A3C-MEM]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/guest-memory-architecture.md
[A3C-CPU]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/instruction-qualification.md
[A3C-CPU3D]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/cpu3d-implementation.md
[A3C-EXEC]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/runtime-architecture.md
[A3C-CONC]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/concurrent-guest-execution-research.md
[A3C-RTP]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/runtime-provider-architecture.md
[A3C-IO]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/guest-io-architecture.md
[A3C-HOST]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/host-portability/target-configuration.md
[A3C-BUILD]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/compilation-unit-contracts.md
[A3C-PATCH]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/binary-modification-preservation.md
[A3P79]: https://github.com/RecastIR/forge/blob/0a70e08948a6480298886cc8f4bd8defcc4608b7/docs/research/entry-lifecycle-semantics.md
[A3P80D]: https://github.com/RecastIR/forge/blob/e6630280b45e3facab83b99061a39da76062c199/docs/research/compilation-backend-lifetimes.md
[A3P81D]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md
[A3P81H]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.h
[A3P81C]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.cpp
[A3P82]: https://github.com/RecastIR/forge/blob/4c2ebe6a6242d42754e1e0e47f81f49244395ad7/runtime/src/core/address_space.h
[A3P84]: https://github.com/RecastIR/forge/blob/8defef4e0bee5b82d31ac74b3a2f870faa7a4ae2/docs/research/managed-fault-retirement-qualification.md
[A3P87R]: https://github.com/RecastIR/forge/blob/e23a4022a970f33e6359f0d4269a5929565a9be5/docs/research/shared-scalar-memory/README.md
[A3P87S]: https://github.com/RecastIR/forge/blob/e23a4022a970f33e6359f0d4269a5929565a9be5/docs/research/shared-scalar-memory/semantics.md
[A3P88]: https://github.com/RecastIR/forge/blob/9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67/docs/binary-transformation.md
[A3P89]: https://github.com/RecastIR/forge/blob/155d2eb1788212bff6c6d52e79fd224985de29c2/docs/research/block-oriented-code-recovery.md
[A3S01]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/image.h
[A3S02]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/pe.cpp
[A3S03]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/recovery.cpp
[A3S04]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/cfg.h
[A3S05]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/operands.cpp
[A3S06]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/group_analysis.cpp
[A3S07]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.cpp
[A3S08]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.h
[A3S09]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/execution_context.cpp
[A3S10]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/memory.h
[A3S11]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/memory.cpp
[A3S12]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/process.h
[A3S13]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/guest_range.h
[A3S14]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/address_space.h
[A3S15]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/address_space.cpp
[A3S16]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/process_image.h
[A3S17]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/process.cpp
[A3S18]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/managed_process.cpp
[A3S19]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/service_signature.h
[A3S20]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/service_location.h
[A3S21]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/service_memory.h
[A3S22]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/process_state.cpp
[A3S23]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/startup_info.cpp
[A3S24]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/standard_handles.cpp
[A3S25]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/dynamic_tls.cpp
[A3S26]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/console.cpp
[A3S27]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/guest_memory.cpp
[A3S28]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/output/executable.cpp
[A3S29]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/output/publication.cpp
[A3S30]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/input.h
[A3S31]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/analysis/analysis.h
[A3S32]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/runtime.h
[A3S33]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/image_memory.h
[A3S34]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/tests/unit/recovery.cpp
[A3S35]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/tests/unit/lift.cpp
[A3S36]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/tests/integration/test_functions.py
[A3S37]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/tests/integration/test_service_abi.py
[A3S38]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/tests/integration/test_inspect.py
[A3S39]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/instance.h
[A3S40]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/recovery.h
[A3S41]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/operands.h

[A3P82NEW-D]: https://github.com/RecastIR/forge/blob/216c446402c08b27d586e3dd66447771e72cd644/docs/guest-memory-architecture.md
[A3P82NEW-O]: https://github.com/RecastIR/forge/blob/216c446402c08b27d586e3dd66447771e72cd644/tools/native_oracles.py
[A3P82NEW-M]: https://github.com/RecastIR/forge/blob/216c446402c08b27d586e3dd66447771e72cd644/tests/unit/runtime_memory_qualification.cpp
[A3P82NEW-T]: https://github.com/RecastIR/forge/blob/216c446402c08b27d586e3dd66447771e72cd644/tests/unit/runtime_reservation.cpp
