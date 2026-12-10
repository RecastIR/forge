# Host platform contracts (HOST.1)

Windows x64 → macOS ARM64 remains Forge's only production guest/host pair.
HOST.1 makes that pair explicit, separates its native product and runtime
mechanisms, and establishes the boundaries needed by the next Windows x64 host.
It does not admit Windows output, another guest ISA, or additional instructions.

This document owns the adopted host contracts. The
[HOST.0 investigation](research/host-platform-portability.md) remains a historical
proposal and experiment record. Its decisions are adopted only to the scope
specified below. The [updated dependency inventory](research/host-contracts-inventory.md)
reconciles every H01–H43 entry with this implementation. The
[qualification plan](research/host-contracts-qualification.md) defines the bounded
R/W/D handoff; it records requirements, not successful Windows execution.

## Baseline and adjacent contracts

**Original production comparison baseline:** `800a1d745473c676c4ab978b728bf84ac67e60b2` on `main`.
The HOST.0 source audit was performed against
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. Between those revisions there are no
changes under `compiler/`, `runtime/`, `cli/`, `cmake/`, or root
`CMakeLists.txt`. The historical source observations therefore remain applicable
at the HOST.1 starting point; their line numbers are not a permanent API.

The intervening merges are COMP.2/COMP.2a (`c957d41e`, #74), HOST.0/HOST.0a
(`e6349176`, #75), and BUILD.1 (`800a1d74`, #73). All three retain the distinction
between research acceptance, proposed contracts, implemented behavior and
qualified execution. HOST.0a strengthens the binding and replay of historical
object evidence. It supplies neither a production native layout oracle nor a
Windows execution result.

**Integrated review base:** `7cfd438fa77baa7feff14261b03a206b8738ffe5` (#76).
The subsequent CI.4/CI.4a and reference process-exit merge changes test producers,
observers, fixtures and their reviewed identity contracts; it changes no
`compiler/`, `runtime/`, `cli/`, `cmake/` or root `CMakeLists.txt` production
source. HOST.1 retains the original production comparison and consumes the
accepted reference changes from this newer review base. Fresh results identify
which fixture/observer revision produced them; earlier fixture products are not
relabeled as the integrated corpus.

**Initial HOST.1a reconciliation:** the reviewed HOST.1 head is
`8a13178853461d0887545ce5f9f8ee7a12ec4118`. Before its corrections,
`dd56a444a02b0ff3e1467f1ffe6ea405144e05ec` integrates accepted main
`d506ded76d20c8575bbf78373a9eb147659e0770`, whose NET.1/NET.1a changes are
research documentation only. Production, test, build and workflow sources are
unchanged by that reconciliation. The
[HOST.1a validation record](research/host-portability/host1a-validation.md)
retains the reviewed head's historical native run under its actual Actions
merge checkout, separately from later corrected-source qualification.

**CPU.3c/IO.2a integration:** `b6218836aeb758f8895ed64107f7d45cdf055a9e`
merges accepted main `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`, including
CPU.3c (`a6a96f2063fd445f45faa526559e900a6de1f4a9`) and IO.2a. The accepted
CPU independent-reference and bounded architectural-observation consumers are
therefore available from this phase. IO.2a supplies a merged
reconciliation proposal whose decisions remain subject to its stated
architectural acceptance gates. Producer
`7f8f64760930321b36f72615842b8c3540fe9121` retains this phase's contracts.

**CPU.3d/ARCH.2 integration:** accepted main
`49405676941d95289b7e6fd7d3993eed2519ae0f` adds CPU.3d and ARCH.2
(`9a2c31afd1298f9d297440ea1055c57e0d7dd8a6`). CPU.3d's bounded sequence
qualification machinery is merged; its native and hosted evidence requirements
remain open. At this historical phase, ARCH.2's composition proposal still
awaited explicit architectural acceptance. Its source audit describes its own
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b` baseline, including the then-pending
HOST.1 work. Tested HOST producer `10c88dee41499c2d2c1e4e602467dffeb2c60e1b`
and published head `1cd4591a2768bffa6a5cf49da21f9ca604c7f1c4` retain this
integration's contracts and observations.

**Current BUILD/ARCH integration:** accepted main
`9922c203d352dc5d20288d81103f142a4a7515ce` adds BUILD.0c's bounded validation
and profiler cleanup, ARCH.3's architectural reconciliation, and BUILD.1a's
detached publication identity and owned backend handoff. ARCH.3 records explicit
maintainer acceptance of ARCH.1/ARCH.2; its own ARCH3-D01–D12 recommendations
were pending at that integration. The later narrow
[INT2-D03 acceptance](guest-architecture.md#int2-accepted-admitted-guest-handoff)
adopts the image-admitted guest handoff; remaining ARCH3 dispositions and the
unimplemented ARCH.4 production integration are unchanged.
The HOST merge preserves those implemented BUILD ownership boundaries together
with actual ABI binding validation and snapshot-bound archive admission.
Current applicability follows the
[shared observation transitions](#existing-evidence-contracts), with both
`9922c20` and prior HOST head `1cd4591` retained as review parents.
The merged producer's receipt/report must identify its exact tested source and
configuration. Neither the incoming-main identity nor an earlier HOST capture
qualifies the merged source. Earlier review bases and observations retain their
historical contracts in the unchanged
[HOST.1a validation record](research/host-portability/host1a-validation.md).

| Owner | Applicable baseline and consequence for HOST.1 |
| --- | --- |
| ARCH | [ARCH.1 D-A1–D-A8 and ARCH.2 ARCH2-D01–D18](guest-architecture.md#status-and-scope) are explicitly accepted architectural directions, preserving guest machine/mode, platform, per-boundary ABI and format composition separately from HOST's native target. INT2-D03 accepts only the bounded image-admitted handoff; other ARCH3 dispositions remain pending and ARCH.4 is unimplemented. Acceptance does not admit PE32 or x86 guests. |
| CPU | [Instruction qualification](instruction-qualification.md), including CPU-D9 and CPU-QI, is adopted. Existing selectors and forms remain the instruction admission authority. Current integration includes CPU.3c independent-reference/architectural observers and [CPU.3d's six bounded sequence claims](research/cpu3d-implementation.md). HOST preserves their semantics, scopes and required configurations. Sequence success cannot certify participating instruction forms; the [observation transitions](#existing-evidence-contracts) preserve producer-specific history and require fresh current execution. |
| MEM | [Guest memory architecture](guest-memory-architecture.md), through MEM.2a.4 / #67, owns logical allocations, backing identity, views, page state, transactions and commitment accounting. Current ordinary C++ storage stays in use. Sparse native backing remains MEM.2b work. |
| EXEC / CONC | Current [managed execution](runtime-architecture.md) and tagged outcomes are implemented; [EXEC.1](research/guest-execution-state-research.md) and [CONC.1](research/concurrent-guest-execution-research.md) describe broader proposed transitions. Preserve one managed chain. Native threads, SEH and host TLS do not admit guest concurrency, resumable snapshots or exception dispatch. |
| RTP | [Provider architecture](runtime-provider-architecture.md) owns provider identity, state domains and future composition. The existing service catalogue and native C adapters remain authoritative. A host OS change cannot select another guest CRT or enable direct API passthrough. |
| IO / FS | [IO.1a](research/guest-resource-architecture.md), [IO.1b](research/guest-io-execution-architecture.md) and [FS.1](research/guest-filesystem-architecture.md) remain historical research. [INT2-D08](guest-io-architecture.md#int2-accepted-first-file-scope) accepts only IO.2a's bounded FS-P1 first-file portions of MD01–MD07 and MD11–MD13. MD08–MD10 and wider IO.2a proposals remain pending; implementation and qualification gates remain open. Acceptance implements no filesystem operations, general resource framework or asynchronous engine. Existing standard-output contracts remain the concrete HOST consumer. |
| NET | [NET.1/NET.1a](research/guest-networking-architecture.md) is accepted research in the HOST.1a reconciled base; it was absent at the original HOST.1 baseline. Native socket-backed output supplies no guest socket identity, Winsock API or networking admission. Consume the accepted contracts only at a concrete guest networking consumer. |
| BUILD | [BUILD.0c](research/compilation-validation-reliability.md) bounds validation work and owns profiler cleanup. [BUILD.1a](research/compilation-backend-lifetimes.md) implements detached `PublicationIdentity` and the owned `NativeCompilation` handoff, releasing frontend/LLVM owners before backend tools. [BUILD.1 contracts](research/compilation-unit-contracts.md) still govern future semantic snapshots, partitioned compilation, persistent artifacts and caching; those mechanisms remain unimplemented. HOST contributes native identity and admission requirements to these owners. |
| COMP | [COMP.2/COMP.2a](research/pcrecomp-comparative-investigation.md) supports explicit guest-width marshalling and normal same-ISA recompilation. Its corrected observer experiments are not Forge CPU evidence. Application-specific patches, annotations and native delegation remain separate owners. |
| CI | Existing [runner allocation and evidence rules](testing.md#hosted-macos-runners) remain in force. [CI.4/CI.4a and the process-exit fix](research/reference-process-reliability.md) are accepted in the integrated review base. Their lifecycle collectors, capture-failure publication and reviewed reference-entry wrappers are available. A raw PE-entry return outside those wrapper recipes is still not full process completion; the qualification plan records the remaining per-fixture gates. |

## Adopted decisions

“Adopted” below establishes a constraint or downstream requirement. It does not
declare the corresponding future backend or experiment implemented. This scope
is narrower than adopting every mechanism considered in HOST.0.

| Decision | Contract and implementation owner | Invariant and failure behavior | Validation and downstream consumer |
| --- | --- | --- | --- |
| HOST-D01 | HOST target admission; [bounded Windows profile](#initial-windows-x64-profile) | Windows x64 is the first additional host to implement. The current resolver rejects it as unavailable; an explicit unsupported request never falls back to Darwin. | Negative target tests now; HOST.2a/2b implement the profile, HOST.2c/3 supply native/integrated qualification. |
| HOST-D02 | PE loader, guest recovery and native target resolver | Observed PE format/machine/entry metadata stay loader-owned. Guest interpretation, native target and build environment are independent. Contradictions reject before target-sensitive emission. | Guest/machine/mode/ABI negatives and explicit/default current-target agreement; all future output consumers. |
| HOST-D03 | [Program architecture](program-architecture.md), compiler recovery/lifting | One normal semantic pipeline handles every admitted host. Native ISA equality never authorizes jumping to original guest instructions or changing guest stack/control rules. | Current direct/callback/return tests; HOST.2c must bind the exact PE through recovery, IR and native artifact. |
| HOST-D04 | [Runtime ownership](runtime-architecture.md), Win32/CRT and RTP | Guest results, last-error/errno, resource identity and callbacks remain guest-owned. Native adapters report mechanisms and effects. Unqualified operation/callback requirements reject at their owning boundary. | Existing service, lifetime and partial-effect tests; HOST.2b and future RTP/IO provider consumers. |
| HOST-D05 | Compiler native output, build-machine file/process owners and runtime host mechanisms | Extract only concrete target/layout, product, output/wait and startup consumers. Portable storage, locks and TLS need no abstract platform counterpart. | Source dependency inventory and unchanged semantic tests; HOST.2a/2b replace mechanisms without cloning guest semantics. |
| HOST-D06 | [MEM authority](guest-memory-architecture.md) | Host allocation supplies bytes beneath logical allocation/backing/view/page state. Native pointers, page sizes and resource identities do not become guest state. Ordinary storage is sufficient for the first Windows host. | Existing allocation/alias/transaction/recommit tests; sparse native realization requires MEM.2b's own contract and evidence. |
| HOST-D07 | EXEC/CPU admission; native backend unwind policy | Native exceptions/unwind describe generated host frames. They do not imply a coherent guest snapshot or guest SEH. Preserve current tagged faults and existing unsupported cases. | Fault/return/terminal tests now; any native-to-guest exception mapping needs an explicit future EXEC consumer. |
| HOST-D08 | BUILD identity, RTP compatibility, CPU configuration owners | Bind every consumed native layout/ABI/codegen/runtime/startup fact at the applicable boundary. Matching names or pointer widths are insufficient. No parallel HOST qualification or artifact store. | Wrong-layout/module/archive negatives; BUILD.1 extraction and future BUILD.3 persistence consume the [identity requirements](#artifact-and-provider-identity). |
| HOST-D09 | CPU evidence owners; HOST.3 configuration plan | R, W and D remain separate outcomes. A missing or failed arm cannot become success; R must run independently of either translation. | Failure/substitution controls and complete declared denominator; accepted CPU.3c/CPU.3d/CI.4 consumers and HOST.3. |
| HOST-D10 | ARCH/CPU guest data model, RTP and future PATCH provenance | Guest pointer arithmetic/serialized layouts stay at the admitted guest width. Native target choice does not widen the guest or silently change its provider/patch contract. | Current guest width/relocation/service tests; future x86 or PATCH profiles require their own admission/evidence. |
| HOST-D11 | Core tagged completion and native startup/embedding policy | Guest exit is a full guest outcome until retirement settles. Only native startup renders a host process status. Ordinary guest services do not terminate the host. | Full-result versus Darwin low-byte tests and cleanup witnesses; Windows DWORD process reporting is HOST.2a/2c. |
| HOST-D12 | Existing producer/evidence contracts | Cross-generated objects and alternative-toolchain results establish only the recorded mechanism. Unrun native execution, wrong pins and missing required stages remain explicit. | Retain exact tool, producer, input and target identities; all HOST handoffs and [evidence revisions](research/evidence-revisions.md). |

HOST-D01 is refined to permit Darwin-hosted Windows product generation before a
Windows-hosted Forge compiler exists. HOST-D06 explicitly does not depend on
sparse VM completion. These refinements follow the source audit's existing
portable storage and separate build-machine responsibilities; they change no
guest contract.

## Configuration and resolution

There are four distinct inputs, followed by one resolved native configuration.

| Input | Authoritative owner and facts | Consumer |
| --- | --- | --- |
| Observed guest image | `ParsedImage` owns the opened byte snapshot, physical identity and PE metadata: PE32+ magic, AMD64 machine, image/entry/base, subsystem and loader characteristics. | Admission and recovery; never overwritten by a requested configuration. |
| Guest interpretation | Existing x86-64 long mode, 64-bit guest addresses, Windows LLP64 data model, bounded Windows x64 entry/service ABI and existing execution/instruction admission. | Decoder, recovery, guest arithmetic, service lowering and guest runtime. |
| Requested native target | Native OS/ISA/ABI, object/executable formats, LLVM triple, CPU/features, deployment and code-generation requirements. | Native target resolver before any target-sensitive structure, signature or IR. |
| Build environment | Compiler build-machine identity, available tools/SDK, process-launch and file-publication capabilities, explicitly selected runtime/startup artifacts. | Native generation/linking/publication. It does not infer the requested execution host. |

Resolution validates the requested pair, selects the native target machine and
derives its LLVM data layout. That resolved configuration is the source for
module triple/layout and native code-generation decisions. Guest integers and
addresses retain their guest widths; an LLVM native pointer has the selected
target's representation.

[`TargetRequest` and `ResolvedTarget`](../compiler/src/target/configuration.h)
carry that boundary. `GuestInterpretation` constrains observed input;
`NativeTargetRequest` requests the native profile; `BuildEnvironment` records
the compiler's own machine separately. `ResolvedTarget` owns the selected LLVM
target machine, configures the module and validates its configuration at native
output. The canonical
[Darwin native profile](../compiler/targets/darwin-arm64.json) also supplies the
target-compiled ABI probe and native archive compatibility identity through
[CMake's profile configuration](../cmake/native_target.cmake). Consumers do not
maintain independent copies of its triple, CPU/features and codegen settings.

The accepted
[ARCH.2 composition direction](guest-architecture.md#2-composition-and-one-source-of-configuration-truth)
keeps guest selection separate from HOST's native-target result.
[INT2-D03's accepted ARCH.4 handoff](guest-architecture.md#9-first-production-representation-and-arch4)
requires extending the existing `GuestInterpretation` seam for compiler
admission and recovery, with no sibling mutable guest profile. Its eventual
relationship to RTP's proposed resolved compilation plan preserves one owner
for selected guest facts. The remaining ARCH3-D01–D12 dispositions retain their
acceptance gates and ARCH.4 is not implemented; no profile registry,
legacy-artifact reinterpretation or additional resolver is introduced by this merge.

The current profile is Windows / PE32+ / AMD64 long mode with the existing
bounded Windows x64 guest ABI, producing macOS / ARM64 / Darwin native ABI /
Mach-O. Existing CPU, entry and runtime admission remains in force. Unsupported
guest architectures or modes, contradictory PE facts, unavailable hosts,
incompatible native ABI, invalid settings and missing required tool capabilities
are classified failures. A module whose triple/layout disagrees with its
resolved configuration cannot be published as a native product.

The pre-HOST.1 generated-IR triple is `arm64-apple-macosx11.0.0`. This minimum
must not be confused with the deployment floor of separately compiled runtime
and startup archives or the hosted runner image. The qualified CI profile can
compile those archives with a newer `MACOSX_DEPLOYMENT_TARGET`. The linked
product's actual deployment requirements must include every selected native
input. HOST.0's `macosx15.0.0` experiment is historical mechanism evidence,
not a change to the default production IR profile.

Darwin artifact inspection derives the runtime/startup deployment requirements
from the native inputs, and final executable validation requires a deployment
floor at least as high as every selected input. The canonical profile's codegen
floor and the final linked product's observed floor are different facts.
Generated objects must declare the exact resolved deployment profile; a lower
or higher object floor, another Apple platform, or contradictory macOS and
legacy iOS/tvOS/watchOS requirements is rejected. An independently compiled
runtime/startup member may declare a newer macOS floor, which raises the final
product's required floor instead of retargeting the generated guest object.

No public CLI target selector is required for this extraction. Native target
validation is an internal compiler boundary. Future selectors must feed that
same resolver and must not silently reinterpret already emitted Darwin IR.

Tool discovery follows the [consumer matrix](building.md#required-tools-by-consumer).
The compiler core requires Clang from the explicitly selected LLVM package for
its independent target-C observation. Optional differential, fixture, native
product and quality consumers retain their own discovery boundaries. A missing
selected-package tool cannot be replaced implicitly by an unrelated executable
on `PATH`; the runtime-only build remains independent of the compiler package.

## Target-sensitive LLVM and native ABI

The order is admission → native target resolution → module triple/layout →
native structures and helper signatures → guest emission → verification →
native product generation. Optimization and object generation consume the
already configured module; changing its triple afterward is not a retargeting
mechanism.

Native records shared by generated IR and the runtime include execution state,
process results, image/range/import/callback descriptions and artifact records.
Their explicitly sized guest values remain guest values; native pointers,
structure alignment, padding and helper call signatures follow the native ABI.
The runtime headers remain the authoritative C definitions. HOST does not add
a second writable register, page-state or execution owner.

The independent observation is compiled from those headers for the **selected
native target**. It derives `sizeof`, alignment, every consumed field offset and
field size/alignment, native pointer representation and ABI-relevant scalar
types. Compiler validation compares that observation with the generated LLVM
types and helper declarations. A build-host `sizeof` comparison alone would
be insufficient when the compiler and product targets differ. A mismatch is a
compilation/admission failure before native output publication.

[`validateNativeABI`](../compiler/src/target/native_abi.h) consumes the independent
[target-C observation](../compiler/probes/native_abi.c). The
[consumed-field inventory](../runtime/src/native_abi_fields.def) lists C types and
field names, and the probe references authoritative C declarations and invokes
their function-pointer types. It contains no independently maintained numeric
layout or callback signature. The target C compiler supplies calling convention,
return/argument representation, variadic status and physical ABI attributes.

### Runtime-facing binding inventory

The inventory follows the current image emitter, execution adapter, scalar
boundary helpers and service catalogue. It is not inferred only from names
found in one emitted module. Every callable row below uses the **resolved target's
native C calling convention**, independently of the Windows guest calling
convention. Where present, sign/zero/no extension, register placement,
`sret`/`byval`/`byref`, `inalloca`/`preallocated`, nested or Swift context and stack
alignment attributes must match the observation, including type/integer payloads.
Inferred optimizer facts such as `noundef` and memory effects are not ABI identity.

| Interface and authoritative declaration | Generated representation and actual binding | Required role and validation |
| --- | --- | --- |
| Process accessor, `forge_lifted_artifact` in [process.h](../runtime/include/forge/process.h) | External native C `ptr ()` definition emitted by `ImagePlan::emitProcess`; native startup calls it and consumes the returned descriptor. | Required for a process artifact. Validate signature, definition/linkage and the actual returned immutable local object; an unrelated opaque pointer or missing accessor fails. |
| Process entry, `forge_rt_artifact::entry` in [process.h](../runtime/include/forge/process.h) | Native callable pointer in the actual returned descriptor's base prefix; the C witness calls this field with `forge_rt_execution *`. | Required local definition with the observed native callback ABI. Follow the actual field, not a function named `forge_process_entry`; null, declaration-only, incompatible or unresolved bindings fail. |
| Checked image accessor, `forge_lifted_image` in [runtime.h](../runtime/include/forge/runtime.h) | External native C `ptr ()` definition emitted by `ImagePlan::emit`; its result supplies the image argument of `forge_rt_enter` in the generated execution adapter. | Required for a checked standalone function. Validate the accessor and the actual image-descriptor relationship. Ordinary standalone functions do not acquire this requirement. Backing initialization inside the accessor remains permitted. |
| Invocation helpers, `forge_rt_enter`/`forge_rt_leave` in [runtime.h](../runtime/include/forge/runtime.h) | External declarations and actual calls in [execution_context.cpp](../compiler/src/lift/execution_context.cpp); checked entry supplies the observed `forge_rt_image`, optional stack and invocation-token storage. | Validate declared and call-site native ABI. The checked image operand must refer to that artifact's accessor or its descriptor after inlining. Stack optionality and invocation ownership remain runtime contracts. |
| Scalar/TEB helpers, `forge_rt_report_scalar_boundary`, `forge_rt_resolve_process_scalar`, `forge_rt_primary_teb` in [process.h](../runtime/include/forge/process.h) | External calls from [execution_checks.cpp](../compiler/src/lift/execution_checks.cpp) and [lift.cpp](../compiler/src/lift/lift.cpp), borrowing the active execution view. | Validate declarations, actual calls and pointer representation against their C declarations. Guest access semantics and tagged outcomes remain CPU/MEM/EXEC-owned. |
| Win32 and CRT service adapters in [runtime.h](../runtime/include/forge/runtime.h) and [msvcrt_process.h](../runtime/include/forge/msvcrt_process.h) | [Service catalogue](../runtime/include/forge/service_signature.h) selects native symbol and lowering; the probe's explicit `FORGE_NATIVE_FUNCTION` inventory retains each currently emitted adapter declaration. | Validate every emitted helper declaration and its actual uses. Unsupported escaping/indirect helper bindings fail. The catalogue still owns guest argument widths, pointer direction, error and control-flow semantics. |
| Initializer dispatcher, `forge_rt_initializer_dispatch` and `forge_rt_msvcrt_initterm` in [msvcrt_process.h](../runtime/include/forge/msvcrt_process.h) | Actual dispatcher argument to the native helper; the C call witness derives its argument position, and a C indirect-call witness derives its signature. | Every reachable selected/PHI-bound implementation must be a compatible local definition. A helper call requires its dispatcher; absence of the entire unused interface remains valid. |
| Termination dispatcher, `forge_rt_termination_dispatch`, `forge_rt_msvcrt_cexit` and `forge_rt_msvcrt_exit` in [msvcrt_process.h](../runtime/include/forge/msvcrt_process.h) | Actual dispatcher argument at each helper call, with argument position and signature observed independently from C. | Apply the same local-definition, convention and attribute checks. Retained `_onexit` targets and callback-origin values are guest integers, not native function pointers; their existing null/absent guest cases remain unchanged. |
| Native records in [runtime.h](../runtime/include/forge/runtime.h) and [process.h](../runtime/include/forge/process.h) | `forge.native.*` LLVM structures for execution/result/fault/stack, image regions, backing/fragments/imports and every versioned artifact prefix; the field inventory identifies all consumed fields. | Compare native type shape, allocation size, alignment and every consumed field offset/size/alignment. Actual accessor bindings additionally identify the descriptor object and, for process artifacts, the version-selected complete nested prefix. Runtime registration continues to validate semantic contents and lifetime requirements. |

The process descriptor versions are observed from the authoritative version
macros. The base `forge_rt_artifact` is extended through named, CRT,
function-import, PE, protection, query-header and loader-page records. Validation
uses the version in the actual returned object to select the complete observed
structure. A matching opaque pointer or a correct unused descriptor does not
satisfy this relationship. For checked standalone functions the descriptor is
the independently observed `forge_rt_image`, with no process-artifact version.

The caller-selected `forge_lifted` entry itself belongs to the existing
`EntryMode`/native caller contract and its integration harness. There is no one
universal runtime C declaration for all entry modes. Private guest bodies,
internal LLVM helpers and intrinsics are not additional runtime exports.
Adding a new generated/runtime interface requires extending this bounded
inventory, the independent declaration/witness and its regression controls.

### Binding validation and optimization

Emission records the artifact role before creating runtime-facing IR. The gate
runs at generated-module verification, serialized IR publication, admission of
the optimized module and the native object boundary. Native publication retains
the original required role across an external optimizer; losing required
bindings cannot silently turn a process or checked artifact into an ordinary
standalone function.

Bindings may use supported local aliases, zero-offset address expressions,
bitcasts and bounded selected/PHI/frozen callback values. Every reachable
callback alternative must satisfy its role. Descriptor traversal follows the
actual object and its native structure; incidental LLVM global/function names
need not survive optimization. The process accessor's currently generated
return-only form is bounded separately from the checked image accessor, which
legitimately performs initialization before returning its stable descriptor.
General pointer analysis and arbitrary semantic equivalence are outside this
gate. The checks do not prove that initialization or callback bodies implement
the desired guest behavior.

## Runtime and startup archive compatibility

The selected mechanism combines **BUILD-derived expected inventories with
per-translation-unit native observations**. A separately compiled compatible
record cannot establish how the remaining implementations were compiled. The
original archive-level observation remains useful as a unique role-specific
header/ABI record, but admission now also inspects every implementation member.

[`cmake/native_archive.cmake`](../cmake/native_archive.cmake) derives runtime and
startup inventories from the same CMake source lists used for compilation. It
generates the compiler's expected member table and the producer's per-source and
per-configuration headers. The expected inventory is established before selecting
an archive; neither archive filenames nor an archive's own claimed member list
define it. BUILD remains the owner of source/dependency identity and future
persistent artifact encoding. No HOST registry or cache is introduced.

Each implementation translation unit receives
[`native_member.h`](../runtime/src/native_member.h) through its target's forced
include. Its retained local record contains the archive role, source-path and
source-byte identities, runtime public/private header closure, source-specific
recipe identity, producer configuration, compiler facts and native observations.
The [shared expression inventory](../runtime/src/native_contract_values.def)
evaluates actual sizes, alignments, field offsets and scalar/target facts in that
same compilation. Its data cannot be supplied solely by a companion observation
object. The private member schema and archive ABI record are versioned; they do
not change the public guest/runtime ABI versions.

### Configuration and composition checks

| Input | What admission establishes | Distinction retained |
| --- | --- | --- |
| Required members | Exactly one member for each expected source identity and role; reject missing, unexpected or duplicate implementations. Only `runtime/src/native_contract.cpp` may own the unique archive-level observation and size record. | A valid architecture and familiar symbol spelling do not establish the expected implementation inventory. |
| Source, headers and source options | Member source/header/source-recipe digests agree with the compiler's BUILD-derived expectations; stale source or header objects fail. CMake tracks these inputs for reconfiguration and generated-header dependencies. | The header closure includes public/private runtime headers, field/observation definitions, relevant CMake recipes and the native profile. Source bytes have individual identities, avoiding a gratuitous rebuild of every member for one source edit. |
| Producer configuration | All members of an archive share the applicable producer recipe and observed compiler/language/C++ ABI, exception/RTTI, optimization/fast-math and sanitizer facts. | A compatible complete archive may come from a separate native build. The compiler's own build configuration is not imposed as the runtime configuration, and runtime/startup roles have distinct producer recipes. Mixed members from different configurations fail. |
| Native ABI and target | Every implementation's observed layout, scalar model, endianness, native ISA/ABI and feature requirements agree with the independent target-C observation. Packing/alignment and unsupported optional ISA requirements fail even on the same native machine. | The observation evaluates the implementation compiler's actual macros and layout, rather than repeating only the requested triple or CPU. |
| Deployment | Inspect every actual object's format/machine/platform/load commands and compare its native deployment declaration with the member's compiler observation. The maximum compatible input floor constrains the executable. | An allowed newer archive floor does not retarget the generated guest object. Other Apple platforms remain unavailable. |
| Sanitizers | The member's observed instrumentation must be supported by the selected native link options; unsupported instrumentation is rejected. | Instrumented objects do not become link-compatible merely because public structures have the same layout. A static record is not evidence that sanitizer execution passed. |

The producer recipe binds selected compiler identity, target/sysroot/SDK,
configuration flags, target and directory options/definitions/include paths,
C++ mode and IPO settings. Source-specific settings have their own expected
identity. Optimization choices belong to BUILD provenance and the coherent
archive producer; they are not compared to the independent C probe as though
`-O0` and `-O2` necessarily define different public C ABIs. The actual native
observations and product inspection remain independent checks of material ABI
effects.

The implementation archives opt out of CMake unity compilation so one expected
translation unit remains one inspectable object member. Per-configuration
headers support both single- and multi-configuration builds. Runtime-only builds
generate their records with CMake and the native C++ compiler, without acquiring
Python or compiler-LLVM discovery requirements. IPO settings remain represented
in producer identity; archive admission still requires actual inspectable native
object members. A bitcode-only archive is not accepted as Mach-O merely because
its build requested IPO. Wider LTO/archive formats require a separately reviewed
product contract.

### Selected mechanism and alternatives

| Alternative | Assessment for the current supported producer |
| --- | --- |
| Archive-level observation alone | Small, but it does not bind implementation composition or per-member compiler settings; this is the original F3 gap. |
| Per-translation-unit ABI records alone | Observe actual member layout/target effects, but an arbitrary collection of compatible records would not establish the required source inventory or stale-source rejection. |
| Build-generated member manifest alone | Supplies expected sources and recipes, but a requested recipe alone cannot observe actual packing or compiler target effects in each implementation. A detached mutable sidecar also needs its own byte binding. |
| Producer identity over a whole archive only | Can bind exact archive bytes if an independent expected identity is supplied, but adds post-archive identity/publication machinery and still needs a compatible producer contract. It would duplicate future BUILD artifact responsibilities here. |
| Selected combined inventory and in-member record | Uses existing CMake source ownership and compile dependencies; actual ABI expressions are compiled inside each member, with no separate compiler invocation per member and no detached admission sidecar. It supplies both expected composition and native observations. |

The cost is a retained record and size word in each member, repeated evaluation
of the bounded public layout expressions, configuration/header generation and
inspection of each archive member. These records intentionally duplicate
observations, not layout authorities. This task claims no measured compilation
speedup or negligible overhead; native build/size measurements must identify
their actual configuration. Future COFF admission must preserve the independent
inventory and per-member observations while qualifying COFF symbol retention,
sections, compiler-option realization and archive behavior. Current Mach-O
symbol lookup is not automatically a portable COFF implementation.

### Snapshot and trust boundary

Native publication snapshots the selected startup and runtime bytes into its
private destination-local staging directory. It validates those snapshots and
passes the same snapshot paths to the linker. Member metadata is read from the
snapshot's object bytes, not an independently reopened sidecar or the original
mutable archive pathname. Rejection preserves the previous destination, retains
the classified archive diagnostic and releases staging resources through the
existing owner; input/output/archive alias protections remain in force.

This contract assumes an honest supported Forge producer. Source/configuration
records describe that producer's compilation, and actual object observations
check its composition, native format and bounded ABI effects. They are not
cryptographic build/execution attestation or proof that arbitrary third-party
objects truthfully implement the runtime. Publisher trust, exact artifact-byte
identity, semantic implementation correctness and executed qualification remain
different obligations. BUILD/RTP retain their applicable identity/provider
requirements; HOST introduces neither signing nor a competing ledger.

Independent C layout/signature agreement, generated LLVM binding validation,
archive composition admission and executed native ABI qualification are four
separate checks. None replaces an executing target-native caller/callee witness.
Windows stack alignment, nonvolatile registers, aggregate lowering, unwind and
actual native startup remain HOST.2a obligations.

## Native products and build-machine operations

Shared compiler orchestration owns verified IR, optimization, object-generation
sequencing and the publication transaction. Darwin product operations own
Mach-O inspection, macOS linker/SDK arguments, native libraries and the current
startup/runtime choice. HOST.2a adds COFF/PE inspection and a Windows linker
profile at this boundary; guest parsing, recovery, instruction lifting and
provider resolution remain shared.

The concrete implementation boundaries are
[`output/executable.h`](../compiler/src/output/executable.h) for orchestration,
[`output/darwin.h`](../compiler/src/output/darwin.h) for product inspection,
archive admission and linker policy, and
[`output/build_environment.h`](../compiler/src/output/build_environment.h) for
required tools, argument-vector execution, artifact paths and private staging.
Existing [`publication.h`](../compiler/src/output/publication.h) remains the
input-identity/alias/replacement authority.

BUILD.1a's `PublicationIdentity` owns copied input-path and physical-identity
values independently of `ParsedImage`. `NativeCompilation` verifies and
serializes the module synchronously, then owns private serialized IR, staging,
destination identity, the required artifact role and copied native-target and
tool configuration. It retains no frontend or LLVM borrows. The CLI releases
its analyzed image after emission and its module before its LLVM context after
serialization, before launching external backend tools. Existing APIs that
borrow caller-owned images and modules use the same handoff without destroying
those caller-owned objects.

Delayed publication resolves the copied target configuration, retains the
original role through optimized-module ABI admission, and rechecks mutable
archive/output aliases before acquiring private archive snapshots. Admission
and linking consume those same snapshots. The handoff permits one publication
attempt; its destructor removes staging after abandonment, success or failure.
This implemented lifetime boundary remains within monolithic
compilation; it supplies no semantic snapshot, partitioned artifact or cache.

Compiler-host input/output is separate from guest filesystem behavior and
execution-host runtime operations:

| Operation | Owner and required lifetime/failure behavior |
| --- | --- |
| Input acquisition and snapshot | `InputFile` owns one opened identity; `ParsedImage` owns the captured bytes and metadata. Do not reopen by path after validation. |
| Paths and physical identity | Detached `PublicationIdentity` retains the captured source spelling, absolute path and physical identity after the parsed image is released. Existing build-machine checks distinguish directory-entry and file identity. Guest DLL-name policy stays in dependency resolution; Windows compiler paths/sharing require separate qualification. |
| Backend handoff | `NativeCompilation` owns verified serialized IR, publication inputs, artifact role and copied target/tool settings. Its frontend/LLVM inputs are borrowed only during synchronous construction; the owning CLI path releases them before backend tools. |
| Tool invocation | Build-machine process support launches argument vectors from the handoff's captured configuration, retains native failure/status diagnostics and observes actual output. A failed tool does not authorize publication. |
| Private staging | Create temporary native products on the destination filesystem; RAII cleanup removes unpublished temporaries after failure. |
| Runtime/startup snapshots | Acquire each selected archive through the existing descriptor-bound input reader, copy it into private staging, validate that snapshot and link those same bytes. Replacing the original pathname after admission cannot substitute different native input. |
| Output replacement | Existing `checkedOutputDestination`/publication rules reject input/output and selected-archive aliases, recheck before replacement, and preserve valid previous output when generation, verification or publication fails. |

The build-machine implementation remains POSIX-specific where its current
contract requires that. A Darwin-hosted compiler emitting Windows products
would still use these Darwin/POSIX input, process and publication mechanisms.
Windows-native runtime implementation does not require a Windows-hosted Forge
compiler in the same task.

## Runtime mechanisms and ownership

The host mechanism boundary is private to the runtime. It represents owned
native output resources, native errors and exact accepted byte prefixes.
Compatibility code continues to define guest handle identity, buffer validation,
text conversion, last-error/errno and result publication. Native descriptors,
HANDLEs and pointers never become generic guest resource values.

[`host::OutputResource`](../runtime/src/platform/host/output.h) owns a private
implementation and is move-only. Its `CaptureResult` distinguishes captured,
unavailable, exhausted and other failed acquisition. `WriteProgress` preserves
accepted bytes even when an operation fails; `inspectionFailed` distinguishes
a failed prerequisite observation from a write error. The
[`host::Error`](../runtime/src/platform/host/error.h) category is a native
mechanism classification with an optional raw native code; Win32 and CRT map
it independently to their guest contracts. The private
[host wait declarations](../runtime/src/platform/host/wait.h) are implemented
by the current Darwin backend, and so are the private
[host memory declarations](../runtime/src/platform/host/memory.h).
`host::AnonymousMapping` owns one anonymous private mapping; its
`MappingAcquisition` distinguishes acquired, exhausted and other failed
acquisition and carries a classified `host::Error`, and `retire()` reports a
refused return the same way. `host::hostPageSize()` discovers the native page
on each call.

| Boundary | Native owner, borrowed values and operation contract | Guest responsibility |
| --- | --- | --- |
| Standard-output acquisition | A move-only host output owner acquires its own native resource from the selected standard stream. The original host stream stays borrowed during acquisition. Failure distinguishes missing source, exhaustion and other host errors, releasing every acquired resource. | Win32 decides whether a missing stream is admissible, issues opaque guest handles and maps capture failure to registration status. |
| Output transfer | A live owned resource borrows a bounded native byte span for the synchronous call. Return the exact committed prefix and classified native error, including failed inspection. Preserve raw native diagnostics. Destruction releases the resource once. | Win32/CRT validate guest memory and operation shape, stage bytes, map errors, perform text/buffer accounting and publish the guest count/result under their existing contracts. |
| Output signal policy | The Darwin backend reports safety requirements and checks current policy. The native executable or embedding host owns signal dispositions and shared native descriptor flags throughout a borrow. | Services retain their existing refusal behavior when the host cannot safely report an output failure. |
| Yield and wait | Host operations implement the already selected yield/finite/infinite wait, including native interruption handling. They run outside the instance lock where the existing service requires it. | Win32 selects `Sleep` semantics and preserves guest last-error state. HOST does not introduce cancellation or guest scheduling. |
| Invocation routing | Existing portable C++ `thread_local` routes native callers to the active managed invocation. | Core retains guest thread token, invocation, continuation and retirement authority; Win32 owns guest dynamic TLS slots. |
| Ordinary backing | Existing vectors/arrays own bytes; address-space records borrow them under MEM publication and teardown rules. | MEM alone owns allocations, backing identity, views, guest protection/page state and commitment. |
| Sparse reservation mapping | A move-only `host::AnonymousMapping` owns exactly the range the native mapping call returned, readable and writable from acquisition, and returns it once. A refused return is reported and the range is abandoned, never returned again. The host page is discovered on every use. Native pointers and page sizes never become guest values. | MEM.2b.1 is the consumer: core decides placement, guest pages, identities, accounting and the guest status for each outcome, and owns every mapping for the address space's lifetime. [Sparse reservations](guest-memory-architecture.md#mem2b1--sparse-reservations-and-native-backing) |

Darwin's descriptor duplication, pipe/regular-file/socket mechanics, wait
and anonymous-mapping implementations remain concrete backend code. Linux conditional branches and
portable mechanism tests are not Linux production-host admission. Standard C++
mutexes, arrays, vectors and native TLS remain directly used where they already
provide the required semantics.

## Startup and completion

Shared startup orchestration validates the generated artifact, creates the
managed process, registers the occurrence with owned startup inputs, invokes it
synchronously and destroys it after settlement. Native startup supplies native
arguments/environment and output-signal policy, reports diagnostic failures,
and renders the terminal outcome to its OS process interface. Embedding remains
a separate client of the public process ABI and supplies its own policy.

The full guest completion value is retained in the process result. Darwin
startup exposes the existing low eight exit bits to its process interface.
Windows startup must later preserve its defined DWORD exit observation; it
must not reuse the Darwin mask. A stdout match followed by a stalled reference
process is not successful completion. Guest `ExitProcess` remains a tagged
guest outcome until the responsible startup/embedding boundary applies its
policy, after resource retirement.

[`startup::runArtifact`](../runtime/src/startup.h) returns an `Outcome` containing
the failed/completed stage, runtime status and full process result. Shared
[`startup.cpp`](../runtime/src/startup.cpp) owns this lifecycle; native
[`platform/darwin/startup.cpp`](../runtime/src/platform/darwin/startup.cpp) owns
`main`, host signals/inputs and rendering. Both remain in the separate static
startup archive; embedded clients need not link native `main`.

## Artifact and provider identity

HOST contributes required inputs to BUILD and RTP. It does not create a cache,
provider lockfile, persistent unit format or instruction-qualification ledger.
The existing [BUILD identity owner](research/compilation-unit-contracts.md#2-identity-domains)
distinguishes semantic snapshot, native unit and final assembly. INT2-D01/D02
accept only its mapped source/native identity and consumed startup-name scope;
the remaining BUILD.1 mechanisms retain their proposal and implementation gates.

| Owner/boundary | Facts to bind when consumed | Incompatibility consequence |
| --- | --- | --- |
| Guest image interpretation | Exact PE bytes/length, parser and guest ISA/mode/ABI/profile, selected base/relocation policy and entry contract | Reject contradictory input/configuration; invalidate affected guest facts rather than retagging them. |
| Native IR/unit | Resolved OS/ISA/ABI, canonical target triple/data layout, CPU/features, code/relocation model, target-sensitive native ABI observation and relevant emission contract | Regenerate target-sensitive IR; reject a mixed configuration even if the LLVM verifier accepts it. |
| Native object | Exact input IR/optimized bitcode, LLVM identity, IR and native optimization settings, native format, deployment and feature requirements, runtime/body ABI | Reject incompatible assembly or reuse. Equal symbol names or native pointer widths are insufficient. |
| Runtime/startup selection | Actual native machine/format, public runtime ABI and descriptor contract, independent expected source/member inventory, per-member source/header/recipe and producer observations, startup policy, deployment, sanitizer/CRT/native-library requirements and archive bytes | Reject stale/mixed/missing/incompatible implementations before linking; runtime registration retains semantic admission. A filename or one compatible observation is not composition proof. |
| Provider selection | Existing guest API/CRT contract, implementation and state-domain identity, buffer/callback/effect policy, native adapter ABI and required target capability | RTP re-resolves or rejects; never silently select the Windows host CRT as the guest CRT. |
| Final product | Exact objects, runtime/startup inputs, linker/SDK/import-library identity, flags, subsystem/entry/unwind requirements and independently inspected native product | Publish only after product validation; keep previous output on failure. |
| Qualification | Guest input/observer/comparison contracts, producer revision, build environment, resolved target, runtime/provider identities, execution OS/architecture, every required stage/configuration | Retain failure, skip or blocked outcome; derive status through the existing evidence owner. |

Canonical persistent encoding and cache invalidation belong to BUILD.3. Physical
paths, native pointers and wall-clock timestamps are provenance rather than
content identity. **Accepted INT2-D02, December 9, 2026 (EST):** the
[explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
establishes the consumed-name exception to any blanket path-independence claim. An
explicitly selected or path-derived guest-visible executable name is a semantic
startup input, even though its physical source path is not content identity.
Bind the consumed default/override in its support/startup dependency; preserve
physical publication protection separately. See the
[BUILD amendment](research/compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment)
and [decision record](research/architecture-integration/int2/decision-register.md)
for conditions, implementation and qualification obligations. The earlier
unqualified wording remains historical at the
[common audit baseline](https://github.com/RecastIR/forge/blob/9f292d082051d93e8e5ef4d34335fce8ecc363fc/docs/host-architecture.md).
This changes no current default, publication protection, cache or ABI.
The implementation must not claim that merely listing these future inputs
supplies a persistent artifact system.

Current enforcement covers the resolved module/artifact role, independent native
layout/signatures and actual accessor/descriptor/callback bindings, BUILD-derived
archive membership and per-member source/configuration/native observations,
inspected deployment floors and snapshot-bound native input. Exact persistent LLVM,
linker/SDK/library and full artifact identities in the table are requirements
for their existing BUILD/RTP/evidence consumers; HOST.1 does not implement a
durable compilation identity or attest arbitrary tool binaries from a pathname.

## Initial Windows x64 profile

This is the selected bounded implementation direction for HOST.2a/2b, **not an
available target**. The current ordinary guest profile is deliberately retained
so the first port can isolate target/ABI/mechanism differences. The hypothetical
Linux walkthroughs in [ARCH.2](guest-architecture.md) leave this sequencing intact.

| Dimension | Selection or explicit deferral | Owner and acceptance gate |
| --- | --- | --- |
| Guest and native ISA | Existing Windows x64 guest; native Windows x64. Normal recovery/lifting; no execution of original instructions. | HOST.2c retains provenance and current guest negatives. |
| Native ABI/triple | Microsoft x64 native C ABI, `x86_64-pc-windows-msvc`; little-endian 64-bit native pointers. | HOST.2a target-compiled layout/signature agreement and executing caller/callee witnesses. |
| CPU feature floor | LLVM generic x86-64 baseline, including baseline SSE2; no host-native CPU autodetection or optional AVX requirement. This does not enable guest SSE instructions. | HOST.2a inspect generated requirements; HOST.2c execute on a recorded compatible CPU. Any extension requires explicit profile identity. |
| Native formats and subsystem | AMD64 COFF objects and ordinary PE32+ console executable; no ARM64EC, mixed-mode module or GUI startup contract. | HOST.2a verifies machine, subsystem, entry, imports, sections and unwind metadata. |
| LLVM and linker family | Repository-pinned stable LLVM family with `lld-link` and explicitly supplied Windows SDK libraries. Exact compatible release/SDK revision is deferred. | HOST.2a records checksum/tool identities and demonstrates actual linking/native execution without an implicit SDK download. |
| Native CRT/library family | Microsoft/UCRT-compatible native C/C++ runtime family for Forge itself. Exact static/dynamic linkage and C++ support-library packaging are deferred. Guest legacy MSVCRT behavior stays with the current provider. | HOST.2a selects one coherent compiler/CRT/STL/unwind combination, inventories required DLLs and demonstrates clean-host startup; RTP reviews any guest provider change separately. |
| Deployment version | Initial reference/qualification infrastructure may reuse the existing `windows-2022` x64 job family. That runner label does not define a supported Windows client range. Exact minimum Windows build and SDK API floor are deferred. | HOST.2a declares the version before execution, verifies imports/API availability and records the actual OS build. No Windows 10/11 compatibility claim before its required matrix runs. |
| Archives | COFF static runtime and startup archives (`.lib`), distinct from generated guest object and original guest PE. | HOST.2a qualifies record retention/inspection and BUILD-derived expected membership, rejects stale/mixed/wrong-machine/ABI inputs, and binds the same validated snapshots to linking. |
| Startup/result | Dedicated Windows native entry; shared managed startup/retirement; full guest DWORD completion reported under a declared process policy. Unicode command-line/environment capture requires explicit guest conversion. | HOST.2a/2c full-value, empty/Unicode argument/environment, startup-failure, resource-closure and embedding tests. |
| Storage | Current ordinary C++ backing and MEM authority, preserving existing guest addresses/page/accounting rules. Sparse native reservation is not required. | HOST.2b existing allocation/isolation/zeroing/rollback tests; MEM.2b owns any later sparse realization. |
| Required mechanisms | Owned standard-stream resources; synchronous exact-prefix writes; native error classification; yield/wait; existing native TLS and locks; native startup signal/error policy equivalent in scope. | HOST.2b actual Windows acquisition, borrowing, failure/partial-write/close/retirement and wait tests. No general files, sockets or async framework. |
| Compiler build host | Cross-generating/linking from an admitted build environment is the first consumer. A Windows-hosted Forge compiler is explicitly deferred. | HOST.2a demonstrates target-compatible tool/runtime discovery independently of build-host identity; Windows filesystem/process/locking portability is a separately authorized follow-up. |

Unresolved native deployment/SDK/CRT choices block Windows admission, not the
current Darwin extraction. HOST.2a must resolve them in one reviewable profile
before publishing or executing claimed Windows products.

## Existing evidence contracts

The historical HOST.1 producer gave ordinary `flag_add` and `shift_dword`
observations `.v5` identity contracts for its build/ABI wiring and diagnostic
consumers. CPU.3c independently allocated those same two `.v5` labels to different
source contracts. Equal labels in the two historical producer documents do not
make their observations interchangeable. The shared registry's
[`host1a_main_reconciliation` provenance](../tests/differential/qualification-associations.json)
records both exact contract digests and their producer context.

The original HOST associations and baseline remain byte-identical in
`review/producer-qualification-associations.json` and
`review/producer-qualification-baseline.json` inside the unchanged
[HOST.1 capture](research/host-portability/host1/linux-eb9eea9-local.zip).
The [original producer bundle](research/host-portability/host1/producer.bundle)
retains that tested source, and reviewed head
`8a13178853461d0887545ce5f9f8ee7a12ec4118` retains the published historical
documents. Those HOST contracts are not renamed, relabeled or rewritten to
resolve the collision with accepted CPU history.

The earlier `b6218836aeb758f8895ed64107f7d45cdf055a9e` integration, retained by
producer `7f8f64760930321b36f72615842b8c3540fe9121`, preserved all **20
observation objects** from main `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` and
added **seven `.host1a.v1` successors**. Its **15 form semantics were unchanged**;
**12 projected form digests** changed because they selected those successors.
Those counts describe that historical integration and remain bound to it.

The CPU.3d integration retained at HOST producer `10c88de` and published head
`1cd4591` preserves all **33 observation objects** from
main `49405676941d95289b7e6fd7d3993eed2519ae0f` and the **seven prior HOST
`.host1a.v1` objects**, then adds **13 successors**, for **53 retained
objects**. Its seven earlier ordinary cases select `.host1a.v2` and its six
sequence cases select `.host1a.v1`. These remain immutable historical records
after the next integration.

The current merge with main `9922c203d352dc5d20288d81103f142a4a7515ce`
preserves both parents' complete observation histories: **53 HOST objects** and
**46 main objects**, sharing **33 identical objects**, yield **66 distinct
historical objects**. It adds **13 active successors**, for **79 retained
objects**. No parent object is rewritten and no new identity collision occurs.
The current cases select these versions:

| Cases | Active HOST successor | Count |
| --- | --- | --- |
| Seven ordinary cases present before CPU.3d | `.host1a.v3` | 7 |
| Six CPU.3d sequence cases | `.host1a.v2` | 6 |

The shared registry's
[`host1a_build_main_reconciliation` provenance](../tests/differential/qualification-associations.json)
and [review transitions](../tests/differential/qualification-baseline.json)
record exact parent-to-successor identities against both `1cd4591` and
`9922c20`, while preserving their prior transition rows. Relative to the prior
HOST parent, each successor changes only its identity and the existing
`tests/CMakeLists.txt` source hash. Relative to its accepted-main contract,
the same four HOST paths remain different within the existing source scope:

- `CMakeLists.txt` resolves native target/ABI inputs before target-sensitive
  compilation.
- `tests/CMakeLists.txt` retains BUILD's backend-lifetime and evidence suites
  together with HOST's native contracts, the canonical CPU for the native C++
  witness and actual fixtures for checked-image controls.
- `tests/differential/differential.py` and
  `tests/differential/lift_diagnostics.py` recognize target-configuration failure
  without classifying an unsupported native target as an unsupported guest
  instruction.

All **21 form semantics from both parents remain unchanged**; **18 projected
form digests** change against each parent because their associations select
the current successors:
12 existing forms and six sequence forms. Obligations, scopes,
guest assembly, initialization/projection helpers, native harnesses, manifests,
case definitions, inputs, expected outcomes, configurations, comparison policies,
admission and unresolved effects retain their accepted-main meaning. BUILD's
backend ownership and publication implementation changes are outside this
pre-existing ordinary observer source scope; their applicable producer and
native qualification requirements remain separate. The
unpublished intermediate HOST.1a `.v6` work is superseded; it is not accepted
execution evidence or the current handoff identity. This description is scoped
to that unpublished HOST correction; CPU.3d's separately retained versioned
contracts keep their independent identities.

These are explicit source-contract reassessment transitions. They create no new
instruction admission or successful qualification. Fresh execution in every
required configuration remains necessary, and historical results continue to
use their actual producer-specific contracts. Captures from `7f8f647` or
`10c88de` cannot be relabeled as executions of the current merged producer.

The historical BUILD.0 reader obtains its original diagnostic vocabulary
from a [versioned, hash-checked source snapshot](../tests/benchmarks/compilation/fixtures/README.md).
Hermetic history tests use the same pinned compiler and measurement-producer
bytes. The adjacent `build1a-observation-v1.zip` pins **22 BUILD.1a source and
observer files** from accepted main `9922c20` for synthetic source-binding and
lifetime tests. Each fixture validates its archive hash, complete member list
and source hashes; auxiliary test-script identities remain explicitly declared.
Actual retained captures still require verification against their own Git
objects and execution records. Passing those hermetic tests does not establish
that the merged HOST compiler satisfies an older measurement producer contract
or that native execution passed. New measurements require their actual reviewed
producer/source contract. The original BUILD.0 fixture and all retained BUILD.0
and BUILD.1a capture identities, results and historical gates remain unchanged.

## Handoff and acceptance

The [HOST.1 implementation validation record](research/host-portability/host1-validation.md)
binds the actual local producer, source-publication tree, commands, artifacts,
baseline comparisons and its native/quality limits. The separate
[HOST.1a record](research/host-portability/host1a-validation.md) retains the
subsequent historical macOS observations and corrected-source qualification.
Each result remains bound to its actual producer; a later pass does not rewrite
an earlier failed or unexecuted gate.

The focused checks are registered with the existing CTest inventory:

| Check | Observed boundary and limit |
| --- | --- |
| [`target_contract`](../tests/unit/target.cpp) | Default/explicit profile agreement, guest/configuration contradictions, unavailable target/ABI, module triple/layout/features and output preservation after refusal. |
| [`native_abi_contract`](../tests/unit/native_abi.cpp) | Independent C layout/type/signature and attribute-payload agreement; actual process/checked-image accessors, descriptors and entry/initializer/termination bindings before and after optimization. The target-native C++ observation comparison remains production-host-only; portable checks do not claim native execution. |
| [`native_archive_contract`](../tests/integration/test_native_target.py) | Actual cross-target Mach-O objects, independent expected inventories and per-member observations; packed production startup, stale/mixed/missing/duplicate implementations, correct archive-level record with an incompatible implementation, native platform/deployment and role controls. Static archive acceptance is not target execution. Native publication rollback controls require their actual macOS execution. |
| [`build_config`](../tests/integration/test_build.py) | Real selected-package tool discovery, independent missing-Clang/`opt`/archive-tool and failed-observation conditions, explicit selector conflicts, reduced core and runtime-only boundaries. Platform-specific cases remain distinct from portable configuration checks. |
| [`backend_lifetime`](../tests/unit/backend_lifetime.cpp) | Detached publication after frontend/LLVM owners are destroyed, caller-owned object validity, handoff abandonment/single-attempt cleanup and path identity. Target/ABI and archive admission remain active on the same native-output path. Native linking still requires its production host. |
| [`runtime_host_output`](../tests/unit/runtime_host_output.cpp) | Owned capture, retained borrowing, category/native-error observations, acquisition failure and resource release under the current native implementation. |
| [`runtime_startup_contract`](../tests/unit/runtime_startup_contract.cpp) | Shared startup stages, process-ABI failure cleanup and full tagged result preservation through controlled ABI outcomes. Native process startup still requires integration execution. |

Existing runtime write/sleep/process, compiler publication, integration and
differential suites retain the wider guest semantics and native behavior checks.
Test registration describes the assertions available; actual outcomes and
environment limits must accompany the implementation evidence.

**HOST.2a** consumes the resolved target, complete bounded binding inventory,
independent target-C observation and native product boundary. It must implement
COFF/PE generation, member-record retention/inspection and independent expected
inventory admission; select compatible runtime/startup/SDK/CRT artifacts; execute
native ABI/unwind/startup witnesses; and preserve the owned backend handoff,
copied target/role/tool configuration and snapshot/publication guarantees.
The [detailed prerequisites](research/host-contracts-qualification.md#host2a-prerequisites-and-acceptance)
include optimized bindings and same-machine incompatible archive controls.
Producing a COFF file alone does not satisfy its executable gate.

**HOST.2b** implements the private runtime host mechanism contracts on Windows
while keeping guest identities, memory, TLS, errors, callbacks and terminal
policy with existing owners. It must exercise real acquired resources and
failure/partial-effect settlement; stubs alone cannot establish Windows behavior.
Its source selection must feed the same BUILD inventory and per-member
observations while preserving runtime-only independence. The
[detailed prerequisites](research/host-contracts-qualification.md#host2b-prerequisites-and-acceptance)
include actual integrated archive compatibility with HOST.2a. It can proceed
alongside HOST.2a without waiting for sparse VM support.

**HOST.2c/3** integrate the exact guest fixtures from the
[qualification plan](research/host-contracts-qualification.md), preserving
independent reference execution and existing CPU/evidence ownership. Full
R/W/D qualification remains downstream. Existing native Darwin build,
integration/differential, Debug/Release and sanitizer observations remain
required to qualify preservation of the production pair; a portable Linux
build or source review cannot substitute for them.
