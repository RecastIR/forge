# Current-profile integration walkthroughs and rejection contracts

## Status and evidence boundary

**ARCH.3 architectural walkthroughs; recommended integration awaiting acceptance.**
The current-source baseline is
[`49405676941d95289b7e6fd7d3993eed2519ae0f`][BASE]. These traces describe inspected
source and proposed data flow, not new execution or qualification evidence.
Windows x64 → macOS ARM64 remains the sole implementation target with its existing
bounded support. The [guest architecture](../guest-architecture.md) owns the
composition model; this companion applies it to concrete consumers.

The selected recommendation is **Alternative D**: reuse HOST.1's
`GuestInterpretation` through compiler-owned guest validation and an immutable
selected view, conditional on explicit acceptance and landing of that seam.
Pending [HOST.1 #81][HOSTPR] was inspected at
`8a13178853461d0887545ce5f9f8ee7a12ec4118`; its proposed types are not main behavior.
Its requested/default guest value and the guest fields returned by native-only
`resolveNativeTarget` do not attest image admission. ARCH.4 must close that
distinction before recovery can consume the selected view. If this dependency
remains unsettled, retain current specialization and defer the handoff.

In the tables, **current** refers to the pinned main source, **proposed** to the
ARCH.4 integration or an explicitly named pending owner contract, and
**hypothetical** to an unsupported future capability. No hypothetical row adds
a public option, diagnostic, artifact field or supported composition.

## A — Current managed executable

Consider an already admitted AMD64 PE32+ executable using supported instructions
and services. The actual CLI path is `executeMeasuredLift`; it captures and
analyzes the input, preflights the output, calls `generateExecutableIR`, then
publishes the native executable. It does not construct a general guest profile.
[CLI orchestration][CLI] · [Compiler entry paths][LIFT]

| Stage | Current source, origin and consumer | Proposed ARCH.4 handoff |
| --- | --- | --- |
| Observe input | `InputFile` and `ParsedImage` retain the captured bytes and physical input identity. `ImageParser` observes AMD64 and PE32+ and validates their existing structural constraints. | Select against these observations; do not overwrite the COFF machine or optional-header facts from a request. |
| Select entry and placement | `generateExecutableIR` takes the PE entry RVA, validates entry and guest load base, records executable requirements and uses `RecoveryMode::PeEntry`. Entry selection and planned guest base are separate from the machine. | Validate the bounded guest interpretation before constructing its decoder, while preserving the existing entry/base and error-order contracts. |
| Recover code | `RecoveredFunctionGroup::Decoder` currently creates `x86_64-pc-windows-msvc`, CPU `generic`, empty feature string. Recovery uses source bytes, unwind/entry records and the shared Win64 service catalogue. | The recovered-group owner consumes the admitted immutable guest view and derives these unchanged x86 decoder settings. It does not borrow HOST's native `TargetMachine`. |
| Close requirements | Recovery discovers calls, callback roots and imports; group analysis derives effects, incoming-state proofs and image/stack needs. `validateExecutableStartup` checks the bounded PE startup and layout requirements. | Newly discovered requirements must fit the frozen interpretation. Compatible discovery extends closure; a contradiction rejects or starts a separate compilation after discarding dependent products. |
| Emit native IR | `emitGroup` sets `arm64-apple-macosx11.0.0` and its native layout before constructing bodies. x64 state/effects stay guest-specific; `ContextLayout` and service adapters build the native bridge. | HOST's accepted resolver remains the native authority. Its candidate resolves before recovery; preserve that order in the first handoff. No guest setting is derived from native layout. |
| Publish | Native output uses the configured tools and protected publication path. Original source identity and the previous destination remain protected on failure. | Carry no ARCH cache key or artifact discriminator. Pending BUILD.1a's detached publication/backend handoff must not retain frontend or selected-view borrows after owner destruction. |
| Register | `checkArtifact` validates versions 1–8, descriptor tables, extents and stack conflict. Managed composition constructs the occurrence, Windows state and private writable backing. | Keep the existing x64 meaning and ABI of these artifacts. Registration consumes compiled execution requirements; it does not reselect guest interpretation or providers. |
| Admit and retire | `READY → RUNNING` pins one occurrence and its single managed chain. Generated failures propagate through native returns; invocation/stack and captured descriptors retire before public completion. | Static compatibility grants no live admission. Keep all current instance/thread/invocation, pending-result, callback and one-shot-run checks. |

The source of the guest facts is therefore the captured PE plus the bounded
compiler/Win64 contracts. The native target comes from the output owner. Live
stack, mappings, tokens and resource state belong to runtime owners; none is a
persistent compilation identity. [Input ownership][INPUT] · [Recovery][RECOVERY]
· [Executable admission][EXE] · [Runtime registration][PROCESS] · [Managed run][RUN]

This trace preserves CPU-D9 and applicable qualification requirements. Successful
decoding, IR verification or an accepted descriptor is not a profile-wide
qualification result. G9 congruence and G10 sealing limits remain owner gates.
[Instruction qualification](../instruction-qualification.md)
· [Memory limitations](../guest-memory-architecture.md#current-implementation-gaps)

## B — Current function-level entry

`generateIR` accepts the existing function-level entry choices and explicitly
rejects `EntryMode::PeEntry`; PE entry uses its dedicated compiler path. A
`RegisterState` entry uses the admitted signatureless register-array contract.
`WindowsX64I64Pair` selects its existing typed entry. The `runtime`,
`checkedMemory` and `LiftOutput` choices retain their own validation and meaning.
A selected function can also be emitted as a managed artifact; it does not
thereby become the original PE entry. [Entry request][REQUEST] · [Entry paths][LIFT]

| Concern | Current boundary that the selected guest view preserves |
| --- | --- |
| Source and decoding | The same AMD64 PE32+ observation and x64 decoder are used; roots and recovery mode remain specific to the request. |
| State | Legacy entries create an activation-owned context; managed entries use occurrence-owned execution storage. There is no universally materialized CPU context. |
| Stack | Function entry owns per-activation storage at the existing fixed guest VA. Marks control validity; native bytes are not all initialized as managed storage is. |
| Runtime participation | Plain/runtime-only function modes retain their existing contracts. Checked entry publishes its image/stack under the low-level invocation contract; it does not acquire managed process lifecycle. |
| Failure and return | Legacy guards and return adapters retain their current behavior. Managed results remain tagged; machine identity does not merge these error or return contracts. |
| Publication | Function IR publication retains input/destination protection and its current output form. No new descriptor version is required. |

ARCH.4 supplies one image-admitted interpretation to the relevant recovery path;
it does not require managed runtime infrastructure to prove that legacy code is
x64. Fixed return-slot widths, GPR indices and ABI layouts stay with the x64
implementation. [Context emission][CONTEXT] · [Stack lowering][MEMORY]

Pending [CI.4c #79][CI4C] distinguishes PE initial-thread return, ordinary function
return, process completion and host exit. Its proposed PE-entry EAX/DWORD
correction is separate from this handoff; its native evidence is pending at the
inspected head. ARCH.4 preserves current full-RAX result behavior and must not
globally narrow ordinary function or selected-function managed results.

## C — Current native WriteFile service

Use an admitted synchronous call to the existing standard-output `WriteFile`
route. This trace does not assume ordinary-file, socket or asynchronous support.
The sole native signature authority is `ServiceBinding` in the shared catalogue;
the guest ABI family does not replace its argument, extent, effect or result rules.
[Service catalogue][CATALOGUE] · [Call adaptation][LIFT]

| Boundary | Origin, validation, effect and owner |
| --- | --- |
| Guest call | Recovery binds the named import to the catalogue. Lowering reads the Windows x64 register/stack arguments at the catalogue's widths, preserving guest addresses as integers. |
| Native bridge | The generated call supplies instance/thread, typed arguments, result storage and fault detail according to the same binding. HOST owns native ABI/layout compatibility, separately from Windows guest argument placement. |
| Invocation | `forge_rt_write_file` resolves the current invocation and requires initialized standard-handle state. Nonzero `OVERLAPPED` is rejected before buffer access. |
| Guest operands | The service validates nonempty input and requires a count pointer. It initializes the complete DWORD count through checked memory before handle lookup. This API-specific order must survive any generic configuration refactor. |
| Resource identity | The existing standard-stream token selects a captured `darwin::Descriptor`. Bit-63 guest tokens are separate from native descriptor numbers; no native pointer or fd is returned as a guest handle. |
| Native effect | `transferOutput` uses at most 16 KiB native staging, obtains each chunk through the checked guest buffer, invokes the descriptor and records actual progress/error. Existing signal-policy requirements remain. |
| Publication | Checked output writes publish the actual count; Windows error translation and result bits follow the existing order. A late failure does not undo prior native output. Generated terminal propagation precedes consuming invalid service outputs or continuing guest execution. |
| Retirement | Scoped buffers and borrows end with the call. The occurrence owns captured descriptors until the existing terminal cleanup path releases them. |

[Current service][WRITE] · [Handle encoding][HANDLES] · [Checked service buffers][BUFFER]
· [Core guest access][ACCESS] · [Managed retirement][RUN]

The proposed selected guest view establishes compatibility with the Windows x64
ABI family only. Exact buffer widths, optionality, overlap, callback/retention
rules and error ordering belong to this operation contract. `GuestBuffer` holds
a scoped invocation reference, numeric VA and extent; it is not an original-binding
capability for later completion.

The still-proposed [IO architecture](../guest-io-architecture.md#memory-authority)
requires a complete per-consumer whole-call stability proof (A), or MEM-owned
identity-bound checked access (B), for new synchronous/retained profiles.
Single guest execution and input staging alone prove neither late output authority
nor stability of external borrowed contents. No ARCH value closes IO-G04/05/10/14.

## D — Contradictory interpretation

Start with unchanged AMD64 PE32+ bytes and request protected 32-bit mode or a
Windows x86 ABI. Current main has no general guest-selection API; the pending
HOST API provides this negative case for the proposed integration. Its
`validateGuest` checks the observed input, rejects machine disagreement and
rejects the noncurrent tuple. The observed image remains unchanged.
[Pending guest validation][HOSTCPP]

ARCH.4 must make that image-validating boundary the only source of the admitted
guest view supplied to recovery. A default `GuestInterpretation`, or
`resolveNativeTarget().guest()` from the inspected HOST candidate, is not such a
source: native-only resolution sees no input. The implementation must prevent
that path from authorizing recovery without creating a second guest tuple or
validator. [Pending value and factories][HOSTH]

A different negative case changes the executable itself: i386 machine fails the
current parser's `UnsupportedArchitecture` path, while an AMD64 file with PE32
optional magic fails the existing `InvalidPe` path. Preserve this ordering and
classification; do not normalize either file into an admitted x64 observation.
[Parser][PE] · [Current diagnostics][DIAGNOSTICS]

Neither failure reaches IR/output publication or runtime registration. If recovery
later discovers an incompatible requirement, it must not mutate the selected
interpretation and keep old decoded instructions, proofs or summaries. Reject
that compilation, or explicitly restart from captured observations with all
dependent products discarded. Historical evidence keeps its original applicability.

## E — Hypothetical changed native target

Consider the same admitted Windows x64 input with a hypothetical additional native
execution target. This is a dependency test, not a request to enable one. Current
main emits the Darwin ARM64 target; the inspected HOST candidate rejects explicit
unavailable targets and incompatible ABI/format/configuration before emission.
[Current lowering][LIFT] · [Pending target validation][HOSTCPP]

| May remain a guest fact | Must be resolved or requalified by the relevant native owner |
| --- | --- |
| Observed PE32+/AMD64 bytes; selected Windows long-mode interpretation | Native ISA/OS, target machine, CPU/features, deployment floor and object/executable formats |
| Guest pointer/data representation and Windows call semantics | Native C ABI, layouts, adapter entry declarations and runtime/startup compatibility |
| Guest 4 KiB page semantics and platform allocation rules | Native page discovery, backing acquisition/alignment/release and mechanism capabilities |
| Pure guest recovery facts whose complete dependencies remain equal | Native-layout-dependent IR, emitted objects, toolchain outputs and applicable execution evidence |

HOST remains the sole native resolver. Changing the triple on populated IR is
insufficient; revalidate and rebuild every dependent native-layout product before
publication. BUILD owns identity, invalidation and artifact compatibility, not a
new ARCH fingerprint. Pending BUILD.1a also requires detached backend owners to
own everything they need after frontend destruction. [Backend handoff][BUILD80]

Additional host CPU capabilities alone are compatible with an unchanged guest
policy. A contradiction occurs if guest-visible feature exposure or instruction
admission exceeds or disagrees with the selected guest policy. Host features
cannot qualify instructions, memory-event protocols or new concurrent execution.
Deployment-only capabilities that compilation cannot establish must be checked
by their runtime/startup owner before guest entry; no new deployment protocol is
implemented by ARCH.4. [Concurrency constraints][CONC] · [Host contract][HOSTDOC]

## F — Future Windows x86 guest

The first selected view must not claim that changing one width enables x86.
Current AMD64/PE32+ parser rejection and pending bounded-target rejection stay
in force. A future x86 task needs independently admitted parsing, machine mode,
instruction forms, guest ABI/layouts and execution contracts.
[ARCH.1](guest-architecture-extensibility.md) · [Composition design](../guest-architecture.md)

| Boundary | Future owner work; preserved first-implementation constraint |
| --- | --- |
| Observation and machine | Admit PE32/i386 with its loader rules; validate observed format and chosen mode. Do not make COFF's machine enum the universal ISA model for every future container. |
| CPU/recovery | Select the correct decoder and qualify mode/address-size arithmetic, register/operand and fault semantics. Same bytes/RVA under another mode are not the same instruction interpretation. |
| Guest ABI | Admit ILP32 and the required per-boundary conventions, return/stack layout, pointer extensions, TLS/unwind and service structures. A family does not supply missing source signatures for ordinary recovered calls. |
| MEM | Keep wide internal guest addresses and checked nonwrapping extents. CPU performs architectural wrapping/extension; composition supplies admitted enforcement data. Native backing may live above the guest address envelope. |
| EXEC/stacks | Qualify machine-specific state and frame geometry while retaining process/thread/invocation ownership. MEM.3 owns typed stack requirements, runtime bounds and versioned delivery. No universal context is required. |
| Runtime/services | Validate actual structure/handle widths and native bridge adaptation with the catalogue and service owners. Existing artifact versions retain x64 interpretation; they cannot silently decode as x86. |
| BUILD/PATCH/REC | Bind interpretation to original/derived images and recovered products. Cross-region compatibility includes entry/state/ABI/effect dependencies, not only equal machine labels. |

The memory core, backing ownership, native resolver and execution-lifetime model
need no x86-specific architecture dependency merely to allow this future work.
That is an architectural boundary claim, not evidence that existing implementations
already satisfy all x86 requirements. G9/G10, CPU-D9 and IO/CONC gates still apply.
[MEM direction](../guest-memory-architecture.md#reconciled-decisions)
· [Pending PATCH contract][PATCH] · [Pending REC contract][REC]

## Compatibility and rejection matrix

Every row identifies the earliest owner with sufficient evidence. Static failures
must precede final artifact publication; a failed compilation does not create a
runtime occurrence. Runtime refusals preserve their established lifecycle and
rollback behavior. Future failure classes below describe responsibilities, not
new public codes. Existing codes remain authoritative where implemented.

| Contradiction or unsupported contract | Earliest authoritative stage and required evidence | Responsible owner | Failure classification | Publication consequence | Runtime consequence |
| --- | --- | --- | --- | --- | --- |
| Unsupported observed machine | Current parser, COFF machine read from captured input | PE admission | Existing `UnsupportedArchitecture` | No IR/product; prior destination preserved | No occurrence |
| Format/machine contradiction or malformed PE | Current parser, signatures/optional magic and checked structures | PE parser | Existing `InvalidPe` for invalid PE32+ structure; retain first authoritative failure | No publication | No occurrence |
| Requested machine/mode/platform/ABI disagrees | Proposed pre-recovery selection against observed PE and bounded tuple; HOST candidate already validates this request | Compiler guest admission; HOST consumes selected result | Candidate `GuestConfiguration`; unavailable observed input retains parser classification | No decoded product from unadmitted selection; no output | No occurrence |
| Native-only/default value presented as guest admission | Proposed recovered-group construction requires image-admitted view/provenance | Compiler selection/recovery boundary | Invalid internal handoff, or prevented by type/API; no new public diagnostic required | No recovery/IR publication | No occurrence |
| Wrong function/PE entry contract or unsupported startup | Current `generateIR`/`generateExecutableIR`, exact root/request and PE startup facts | Entry/EXEC integration and PE loader | Existing entry/startup errors, including `ExecutableStartup` | No final product | No new runtime obligations |
| Unsupported form or contradicting feature policy | Current CPU selectors after decode; future exposure validation before publication/entry using the same guest policy | CPU and exposure owner | Existing unsupported form/category; qualification debt remains evidence-derived | No new unsupported capability publication; CPU-D9 blocks expansions without evidence | No additional execution admission |
| Incompatible provider ABI/effect/state requirement | Current service binding/complete recovery checks; future RTP closure when provider requirement becomes known | Catalogue/CPU boundary and RTP selection | Existing binding/startup rejection; future provider class remains RTP-owned | No artifact using inconsistent binding or state domain | No reselection during registration |
| Incompatible native target, ABI or format | HOST resolution before native-dependent types/IR; module/runtime/toolchain requirements | HOST | Candidate unsupported target/native ABI/target configuration categories; current native-host/tool failures retained | Reject before final replacement; invalidate dependent native products | No entry on an incompatible deployment |
| Changed requirements after freeze | Discovery of conflicting machine/ABI/semantic/native requirement with its source provenance | Selecting owner plus BUILD dependency owner | Owner-specific contradiction or explicit fresh compilation | Discard affected graph/proofs/IR/products; no stale output | No partially selected occurrence |
| Different interpretations across compilation units or recovered regions | Future BUILD assembly/REC boundary before reuse/link, exact input/context and semantic dependency identities | BUILD with REC/CPU/RTP | Incompatible assembly/reuse, not a new ARCH protocol | Reject reuse or regenerate with coherent inputs; no mixed final artifact | Runtime is not a repair stage |
| Unsupported artifact execution contract/version | Current `checkArtifact` before occurrence publication, descriptor version/tables/extents; future additions need versioned owner validation | Runtime artifact/EXEC owner | Existing `FORGE_RT_ABI_MISMATCH`, argument or mapping status as applicable | Existing artifact bytes unchanged | Failed registration exposes no ready occurrence; staged owners roll back |
| Legacy descriptor proposed for another guest | Compiler/artifact construction must forbid relabeling; current runtime gives v1–v8 their fixed x64 meaning and has no general guest discriminator | Artifact/EXEC/BUILD owners | Unsupported new interpretation is refused by its construction/admission owner; runtime cannot prove that a trusted native entry matches its tables | No relabeled legacy artifact may be published | Existing descriptor semantics and trusted same-translation entry/table invariant remain; future discrimination needs a versioned contract |
| Live invocation, memory or I/O authority absent | Actual access/callback/publication using current tokens, allocation/view/backing, permissions and safety metadata | EXEC/MEM; IO supplies operation obligations | Existing runtime/guest-fault/status channel; future A/B consumer retains own gate | Static profile acceptance does not override live refusal | Preserve completed effects; retire obligations without unauthorized guest entry/output |
| Unqualified concurrency, alias alignment or executable mutation | Owning capability's admission before relying on it; guest/native alignment, alias population, seals and effect evidence | CPU/CONC/MEM/PATCH | Existing unsupported/fault outcomes; G9/G10 remain scoped gaps | No new claim from descriptor, host feature or structural model | Keep single managed execution and applicable retention/retirement rules |

The requested/default guest tuple, source observation, selected interpretation,
instruction qualification, artifact compatibility and live execution authority
are therefore separate claims. ARCH.4 connects the first real consumers without
introducing a shortcut between these claims.

## Validation limits

These are source-grounded architectural traces. They run no Windows reference,
macOS ARM64 executable, sanitizer, recovery pilot or retained-I/O experiment.
No current entry mode, artifact ABI, supported/rejected input, target or operation
is changed. Tests for the implementation belong to ARCH.4's accepted scoped
specification and the affected owners; walkthrough completion closes no native
or production qualification gate.

[BASE]: https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f
[CLI]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/cli/src/commands/lift_execution.cpp
[INPUT]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/input.h
[PE]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/pe/pe.cpp
[REQUEST]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.h
[RECOVERY]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/recovery.cpp
[LIFT]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.cpp
[EXE]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/executable.cpp
[CONTEXT]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/execution_context.cpp
[MEMORY]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/memory.cpp
[PROCESS]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/process.cpp
[RUN]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/managed_process.cpp
[CATALOGUE]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/service_signature.h
[WRITE]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/console.cpp
[HANDLES]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/compat/win32/standard_handles.cpp
[BUFFER]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/include/forge/service_memory.h
[ACCESS]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/runtime/src/core/guest_memory.cpp
[DIAGNOSTICS]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/diagnostics.def
[CONC]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/concurrent-guest-execution-research.md
[HOSTPR]: https://github.com/RecastIR/forge/pull/81
[HOSTH]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.h
[HOSTCPP]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.cpp
[HOSTDOC]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/docs/host-architecture.md
[BUILD80]: https://github.com/RecastIR/forge/blob/e6630280b45e3facab83b99061a39da76062c199/docs/research/compilation-backend-lifetimes.md
[CI4C]: https://github.com/RecastIR/forge/blob/0a70e08948a6480298886cc8f4bd8defcc4608b7/docs/research/entry-lifecycle-semantics.md
[PATCH]: https://github.com/RecastIR/forge/blob/9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67/docs/binary-transformation.md
[REC]: https://github.com/RecastIR/forge/blob/155d2eb1788212bff6c6d52e79fd224985de29c2/docs/research/block-oriented-code-recovery.md
