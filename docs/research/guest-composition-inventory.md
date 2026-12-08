# Guest composition: baseline, inventory and evidence (ARCH.2)

## Scope and evidence status

This is the source inventory for the [ARCH.2 composition proposal](../guest-architecture.md).
It describes `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
retrieved on December 8, 2026. All current-source claims and source references
below are pinned to that revision. The tree is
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
