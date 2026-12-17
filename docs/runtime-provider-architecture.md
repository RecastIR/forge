# Runtime provider architecture and composition contracts

## Status and scope

**Status.** RTP.3, architecture specification. This document changes no compiler, runtime, CLI, ABI, admission or publication behavior. It was written against Forge `main` at [`b9feb779f6cc146fddf017b0db46f9b6fcebc2ac`](https://github.com/RecastIR/forge/commit/b9feb779f6cc146fddf017b0db46f9b6fcebc2ac), December 6, 2026. That revision includes RTP.1 (#43), RTP.1a (#45), RTP.2a (#46), RTP.2b (#47), MEM.1b.1 (#44), the prefixed-NOP follow-up (#48), the evidence-revision model (#51) and the multibyte NOP admission contract (#49).

**INT.2b acceptance.** The coherent state-domain rule and frozen two-image
boundary are accepted under **INT2-D07**, approved on **2026-12-09 (EST)** in the
[maintainer decision](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
The [accepted amendment](#int2-accepted-provider-and-frozen-composition-amendment)
defines the exact scope and exclusions. Other RTP.3 proposals remain pending;
acceptance establishes no production multi-image support or qualification.

**The question.** How can Forge compose a translated application with independently sourced runtime implementations without conflicting state ownership, ambiguous bindings, unsupported execution effects or unnecessary maintenance obligations?

**The answer in brief.**

1. Composition is decided before execution. Selection produces one immutable [resolved compilation plan](#resolved-compilation-plan). The runtime instantiates that plan and never selects a provider.
2. Every imported requirement resolves to exactly one target. A callable requirement has four possible [callable targets](#callable-targets). A data requirement has three possible [data targets](#data-targets). An unsupported or unresolved requirement blocks publication.
3. Every mutable object and release obligation has one [state owner](#state-ownership-matrix). Operations that share a state domain are selected together. Selecting an implementation never changes which guest objects share state.
4. Provider code runs under contracts that already exist. Guest code is translated under ordinary admission. Native code sits behind the [service catalogue](../runtime/include/forge/service_signature.h). All of it uses one guest address space and one execution authority.
5. A published terminal result ends guest execution. Guest-visible termination procedures run before it and never after. [Termination responsibilities](#termination-responsibilities)
6. Nothing is built ahead of a consumer. Existing Forge services need no manifest, wrapper or provider object.

Every contract below carries one of these labels.

| Label | Meaning |
| --- | --- |
| **Current** | Implemented at the audited revision. A source or test anchor identifies the evidence. |
| **Planned (task)** | An accepted target of the named task. It is not implemented. |
| **Accepted design (INT.2)** | A normative requirement within the explicitly accepted INT.2 scope. Implementation and qualification remain separate obligations. |
| **Proposed** | A recommendation of this document. It needs maintainer approval and is recorded in the [decision register](#architectural-decision-register). |
| **Deferred** | Outside the first implementation slice. It needs its own task and consumer. |
| **Needs evidence** | Waits on a Windows reference observation, a measurement or a concrete input. |

### What this document owns

This document owns the provider identity model, the selection and binding contracts, the state ownership rules for composed runtimes, the lifecycle obligations of a composition, the qualification and sourcing policy, and the first implementation boundary.

It does not restate these contracts, which stay authoritative:

- Guest memory: [guest virtual memory architecture](guest-memory-architecture.md).
- Process ownership, the native C ABI and service behavior: [runtime architecture](runtime-architecture.md).
- Recovery, lowering and publication: [program architecture](program-architecture.md).
- Native service signatures: the [service catalogue](../runtime/include/forge/service_signature.h).
- Evidence handling: [historical evidence and current applicability](research/evidence-revisions.md).
- Execution and concurrency requirements: [EXEC.1](research/guest-execution-state-research.md), [EXEC.2a](research/managed-fault-effect-qualification.md) and [CONC.1](research/concurrent-guest-execution-research.md).

No provider registry, resolver, Blueprint parser, package manager, plugin loader or multi-image execution is implemented or enabled here.

## Accepted direction

The following is maintainer direction given with the RTP.3 task. It is the basis of this specification, not a proposal of it.

| # | Accepted direction |
| --- | --- |
| A1 | Forge remains an AOT binary translation compiler and execution infrastructure. |
| A2 | Original embedded runtime code is preserved by default where it can be translated correctly. |
| A3 | Qualified open-source implementations are the supported default sourcing route. |
| A4 | Runtime reuse occurs at the smallest coherent semantic and ownership boundary. |
| A5 | Existing Forge implementations remain appropriate where upstream reuse provides no meaningful benefit. |
| A6 | Explicitly supplied alternative implementations remain representable. |
| A7 | Provider origin does not alter technical admission, memory safety or execution requirements. |
| A8 | Windows compatibility profiles and CRT implementation identities are independent. |
| A9 | Blueprints remain optional for automatically resolvable inputs. |
| A10 | Provider resolution and specialization occur ahead of execution wherever practical. |
| A11 | The existing MEM, EXEC and CONC contracts remain authoritative. |

The architecture does not assume that every runtime component is interchangeable, open source, native, guest-compiled or maintained by Forge.

## Existing architecture reconciliation

### Representations retained or extended

| Representation | What it is authoritative for | Disposition |
| --- | --- | --- |
| [`Module`, `Import`, `Symbol`, `Export`](../compiler/src/pe/image.h) | Observed PE facts: machine, DLL spelling and normalized name, symbols and ordinals, exports and forwarder strings, relocations, TLS, exception records. | **Retain.** They are the observed guest requirement and the observed provider offer. |
| [`Report`, `Dependency`](../compiler/src/pe/dependencies.h) | Static dependency edges and their status: `resolved`, `external_api`, `unresolved_contract`, `missing`, `ambiguous`, `incompatible`, `inaccessible`. [Dependency resolution](inspection.md#dependency-resolution) | **Retain** as the inspection authority. Provider resolution consumes it and does not replace its search policy. |
| [`ImportBindings`, `ImportSlot`](../compiler/src/pe/image.h) | IAT slot ownership, lookup identity and stability under relocation and loader writes. | **Retain.** The slot is the binding site for every imported callable or data target. |
| [`ServiceBinding` and `services`](../runtime/include/forge/service_signature.h) | Native service contracts: DLL and export, native symbol, argument types, pointer direction and extent, last-error policy, process requirement, control flow, callback kind. 43 bindings: 22 `kernel32.dll`, 21 `msvcrt.dll`. | **Retain as the only native signature authority.** Extend it only for a concrete native adapter. |
| [`crtDataExport`](../compiler/src/lift/executable.cpp) | The legacy MSVCRT cells `_acmdln`, `__initenv`, `_fmode`, `_commode` and [`__argv` (development model)](runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage). | **Retain.** It is the current data-export binding for form A. General data exports arrive with guest images. |
| [`validateEagerImports`, `validateReachableHandlers`](../compiler/src/lift/executable.cpp) | Publication gates: every eager import is satisfied, and no reachable function declares an unsupported handler. | **Retain unchanged.** Provider resolution adds ways to satisfy an import. It never waives the gate. |
| [`ExecutableReadiness`](../compiler/src/lift/lift.h) | Owned facts about recovery progress, imports, slots, tables and failures. [Readiness report](diagnostics.md#executable-readiness) | **Extend** with resolved targets and their provenance when the first target outside the catalogue and the CRT cells exists. |
| [`forge_rt_artifact` versions 1–8](../runtime/include/forge/process.h) | The resolved execution data of one recovered group at a fixed guest load base. | **Extend through a new version** when a composition has more than one image. [Interface evolution](guest-memory-architecture.md#interface-evolution) |
| [`LoadedProcess`](../runtime/src/managed_process.cpp) | One managed occurrence: a `ProcessImage` and a `WindowsProcessState`, staged and published together. | **Extend.** It stays the only process owner. No competing owner is introduced. |
| [`WindowsProcessState`](../runtime/src/compat/process_state.h) | One native legacy MSVCRT runtime occurrence and the Win32 process state. | **Retain.** Split its CRT members per occurrence only when a second native occurrence exists. |
| [`forge_rt_instance`](../runtime/src/core/instance.h) | Reservations, heap blocks, thread records and invocation admission. | **Retain** as the single address-space and execution authority. |
| `TerminationRegistration` and the generated dispatchers. [Retained callbacks](program-architecture.md#retained-termination-callbacks) · [Initializer dispatch](runtime-architecture.md#crt-initializer-callback-design) | Proved same-image callback targets, origin evidence, and the translated entry they map to. | **Retain.** Cross-image callback targets need their own proof. |
| [`evidence_revisions.py`](research/evidence_revisions.py) | Historical integrity, applicability and requalification as separate operations. | **Retain** as the only research evidence mechanism. |

### Qualification evidence this specification incorporates

| Finding | Evidence | Architectural consequence |
| --- | --- | --- |
| Runtime reuse is selective. | RTP.2a retains Forge's checked `crtStrcmp`. Raw musl `strcmp` differs from the selected Windows result in 64,797 of 65,590 cases. Normalizing it leaves the checked reads, fault propagation and status handling with Forge. [RTP.2a decision](research/runtime-leaf-qualification.md#decision) | An existing Forge service is a first-class provider route (form A). It needs no wrapper or package. [Provider forms](#provider-forms) |
| Compatibility includes execution effects. | The Windows-compiled musl `fmax` returns the same result bits as UCRT and differs in floating-point exception flags. [RTP.2a matrix](research/runtime-leaf-qualification.md#comparative-decision-matrix) | A contract names its effects. Names, signatures and result values do not establish compatibility. [Execution and callback effects](#execution-and-callback-effects) |
| Stateful components need coherent ownership. | The MinGW onexit-table family differs from the measured UCRT reentry behavior. Its allocation, registration, execution and retirement must share one representation, owner and lifecycle. Forge's legacy termination owner is a different contract. [RTP.2b decision](research/runtime-stateful-qualification.md#decision-and-scope) | Selection granularity is the state domain. [Component selection](#component-selection) |
| Guest preservation is technically promising. | The independent musl guest-body EXE executed through Forge on Darwin ARM64 at O0 and O2 at capture commit `f7ec58865cad3f25041d1421a034e3ed77d4c001`. [Prefixed-NOP capture](research/runtime-leaf-qualification/prefixed-nop/capture.json) | This is a bounded single-image result. It does not establish DLL-provider execution or general runtime compatibility. [Composition B](#composition-b--preserved-embedded-runtime-code) |
| Qualification must preserve history. | At the audited revision the RTP.2a validator reports that capture's applicability as `changed`: `compiler/src/lift/cfg.cpp` and `compiler/src/lift/operands.h` differ after #49. No later observation of the specimen is retained. | The O0 and O2 result is historical. It is not a current qualification. [Qualification policy](#qualification-provenance-and-distribution-policy) |

### Implemented, accepted, pending and deferred

| Capability | State at the audited revision |
| --- | --- |
| One translated EXE per process, native KERNEL32 and legacy MSVCRT services, five CRT data cells, bounded same-image initializer and termination callbacks | **Current.** |
| Static dependency inspection across DLLs, including exports and forwarder strings | **Current**, inspection only. Export binding, forwarder resolution and API-set mapping are outside the resolver. [Inspection](inspection.md#dependency-resolution) |
| DLL lifting | **Current rejection.** `validateEntry` reports `ENTRY_DLL`. [Entry gate](../compiler/src/lift/recovery.cpp) |
| Executables with a TLS directory, an embedded manifest, delayed or bound imports | **Current rejection** as unsupported startup. [PE admission](../compiler/src/pe/pe.cpp) · [Import admission](../compiler/src/lift/executable.cpp) |
| Floating-point, vector, aggregate and general callback service signatures | **Current rejection** by the catalogue's `unsupportedType`. |
| Allocation identity, backing objects, unified access, scoped borrows, managed stacks | **Planned (MEM.2a–MEM.4).** MEM.1b is not complete. MEM.1b.1 is merged. [Roadmap](guest-memory-architecture.md#migration-roadmap) |
| Service summaries for mapping mutation, callbacks, blocking and retained borrows | **Planned (MEM.2b).** [Service memory effects](guest-memory-architecture.md#service-memory-effects) |
| Multi-image composition, guest function and guest-image data binding | **Proposed here**, first implemented by RTP.4a. |
| Provider selection, behavioral assessment and acceptance | **Proposed here, Deferred** to Blueprint integration. |
| Platform profiles, Blueprint input, lockfile | **Proposed here, Deferred.** Each waits for its first consumer. |
| Concurrent guest execution, exception dispatch, unwinding, nonlocal transfer, dynamic loading | **Deferred.** [Concurrency boundary](runtime-architecture.md#guest-memory-concurrency-boundary) |

The merged research reports contain recommendations that maintainers have not accepted as contracts, such as a research manifest format and a rights review per artifact. Where this document adopts one, it is labeled **Proposed** and listed in the decision register. The rest stay recommendations of their reports.

## Responsibilities and dependency boundaries

```mermaid
flowchart TD
    CLI["CLI: policy input, reports"] --> C["Compiler: PE facts, recovery, plan, admission, emission"]
    C -->|artifact descriptor and native code| MP["Managed process composition"]
    MP --> CORE["Execution and memory core"]
    MP --> PC["Platform compatibility: Win32"]
    MP --> RP["Runtime providers: CRT and library state"]
    RP -->|platform services| PC
    RP -->|checked memory, admission, terminal results| CORE
    PC -->|checked memory, admission, terminal results| CORE
    PC --> HB["Host backend: Darwin"]
    CORE --> HB
    C -.->|shared headers only| CAT["Service catalogue"]
    MP -.-> CAT
```

Arrows point from a component to what it may depend on. The compiler links no runtime implementation. Core depends on no compatibility or provider code.

| Responsibility | Owns | May depend on | Must not |
| --- | --- | --- | --- |
| **Compiler** | Input binary interpretation. Guest instruction semantics and ABI lowering. Recovery and analysis. Static dependency and binding plans. Capability admission. Translation and specialization of provider guest code. Artifact construction. | Shared catalogue and ABI headers. | Require a live compatibility runtime to analyze or resolve ordinary inputs. Emit a call to an unresolved target. |
| **Managed process composition** | Instantiation of the resolved artifact. Process-scoped composition. Image and runtime occurrence relationships. Binding realization. Ordered initialization and retirement. Failure rollback. | Core, platform compatibility, providers and the catalogue, through private interfaces. | Select providers. Become a second process owner. Run guest code during registration. |
| **Execution and memory core** | Guest process, thread and invocation identity. The guest address space. Backing and mapping lifetimes. Guest execution state. Stacks. Callable admission and execution transitions. Fault and terminal-result propagation. The synchronization these need. | Host backend. | Depend on a CRT implementation or Windows policy. Interpret provider metadata. |
| **Platform compatibility** | Windows semantics: process and thread environment, handles and kernel objects, synchronization, Windows-visible memory operations, loader semantics, platform errors, adaptation of OS services. | Core. Host backend through narrow interfaces. | Own backing or mappings. Own a CRT's state. |
| **Runtime providers** | Their runtime-specific algorithms, policies and state: CRT allocation policy, argument parsing, library algorithms, locale and encoding, runtime error state, registration tables, streams, language initialization and termination. | Platform compatibility and core mechanisms. | Keep a second address map. Hold a native pointer to guest memory outside a qualified scope. Own guest thread identity or Windows last error. |
| **Host backend** | Native operating-system mechanisms. | Darwin. | Become the authority for Windows compatibility or guest runtime semantics. |

These boundaries are the existing ones. [Runtime component boundaries](runtime-architecture.md#runtime-component-boundaries) · [Guest platform, memory core and host backend](guest-memory-architecture.md#guest-platform-memory-core-and-host-backend) The only addition is naming *runtime providers* as the role that MSVCRT already plays inside Windows compatibility. A provider can be Forge-authored native code, as today, or translated guest code. In both cases it sits above core and platform compatibility.

## Identity model

Ten identities are distinct. Most already have a representation.

| Identity | Meaning | Representation | Where it must exist |
| --- | --- | --- | --- |
| **Guest contract** | A required module or API-set name, symbol or ordinal, function or data kind, ABI and the behavior the consumer relies on. | **Current:** `Import`, `Symbol`, `ImportSlot`. For native boundaries, the matching `ServiceBinding`. | Plan. The artifact keeps the slot and what registration needs to publish its value. Today that is the catalogue DLL and symbol name. |
| **Platform profile** | Guest Windows capabilities and observable platform semantics. | **Current:** implicit. One unnamed profile is compiled into the catalogue and Win32 services. **Proposed:** a named value when a second profile exists. | Plan, once named. Never the live process as a lookup key. |
| **Runtime family** | Legacy MSVCRT, a versioned MSVC runtime, UCRT, or another ecosystem. | **Current:** implicit in the catalogue's `msvcrt.dll` rows. | Plan, as a property of a guest contract. |
| **Provider implementation** | The implementation selected to satisfy a contract. | **Current:** implicit. Forge's native adapters are the only implementation. | Plan and provenance metadata. |
| **Provider artifact** | Exact bytes, or a reproducible source and build identity, of what a provider is supplied as. | **Current:** none besides the linked runtime archives. | Plan, provenance metadata and a future lockfile. |
| **Image content** | The immutable bytes of one PE image. | **Current:** owned immutable snapshot bytes and captured physical file identity; no content-digest identity is stored by the PE input owner. **Proposed:** a content digest when a concrete plan/artifact consumer requires one. [PE snapshot](program-architecture.md#pe-snapshot-and-stage-policies) | Plan, provenance metadata and a future lockfile. |
| **Image occurrence** | One loaded instance of an image content in one process: its guest base, reservation, private writable backing, guest-visible addresses, and initialization and retirement obligations. | **Current:** `ProcessImage`, one per process. Claim words bind writable backing to one occurrence. | Plan, artifact and live process. |
| **Runtime occurrence** | One instance of runtime-specific state. | **Current:** the CRT members of `WindowsProcessState`, exactly one. Runtime code embedded in a guest image keeps its state in that image occurrence's guest memory. No identifier exists. | Plan, where the composition needs it. Materialized further only when a consumer needs it to preserve binding, sharing or lifecycle semantics. |
| **State or allocation domain** | The authority for a coherent family of related resources. | **Current:** implicit. One CRT heap policy, one errno cell, one termination registry. | Plan, as an assignment. Live only when a consumer must tell two domains of one kind apart. |
| **Qualification record** | Evidence supporting specific compatibility claims. | **Current:** retained research receipts and differential references. | Provenance metadata. Never the artifact or the live process. |

**Configuration selection scope** is not an identity. It states which requirements a configured choice applies to. It is independent of every row above. In particular it does not decide which guest objects share state. [Precedence and scope](#precedence-and-scope)

```mermaid
flowchart LR
    GC["Guest contract"] -->|resolved under| PP["Platform profile"]
    GC -->|belongs to| RF["Runtime family"]
    GC -->|satisfied by exactly one| PI["Provider implementation"]
    PI -->|built or supplied as| PA["Provider artifact"]
    PA -->|guest forms supply| IC["Image content"]
    IC -->|instantiated as one or more| IO["Image occurrence"]
    PI -->|state lives in| RO["Runtime occurrence"]
    IO -.->|may contain or share| RO
    RO -->|owns| SD["State and allocation domains"]
    QR["Qualification record"] -.->|supports a combination of| GC
    QR -.-> PA
    QR -.-> PP
```

### Relationships

- A guest contract is satisfied by exactly one binding in a plan.
- A provider implementation can have several artifacts. An artifact can be instantiated in many processes.
- A guest image form supplies an image content. A native form supplies none.
- An image content can have more than one occurrence. Each occurrence is separate even when the bytes are identical.
- **Accepted design (INT2-D07):** provider selection is per coherent state/effect domain within a runtime occurrence, as specified under [component selection](#component-selection). Several image occurrences can share an occurrence, and disjoint stateless components can use different implementations. This supersedes the earlier occurrence-wide cardinality proposal only in this scope; it does not create or split guest state. [Approval and historical rationale](#int2-accepted-provider-and-frozen-composition-amendment)
- Which guest objects share a runtime occurrence is a property of the original composition. Neither the provider implementation nor a configured selection decides it. [Sharing and isolation](#sharing-and-isolation-come-from-the-guest)
- Each state domain belongs to exactly one runtime occurrence, or to platform compatibility, or to core.
- A qualification record supports a combination of contract, artifact, profile and environment. It is not a property of an upstream project name.

### Image content and image occurrence

A snapshot digest identifies immutable image content. It does not identify an image occurrence. Two occurrences can use identical input bytes and still own distinct guest load bases, writable image backing, runtime state, initialization and retirement obligations, and guest-visible addresses.

An image-qualified function or data identity is therefore an image occurrence and an RVA, or an equivalent unambiguous representation. A digest and an RVA are sufficient only while a composition has one occurrence of that content, which is the case for the single image the compiler handles today. [Ownership and platform boundaries](program-architecture.md#ownership-and-platform-boundaries)

No production identifier hierarchy is introduced. How an occurrence is named inside the compiler and the artifact is RTP.4a specification work.

### What must not be assumed

| Assumption to avoid | Example |
| --- | --- |
| One DLL name corresponds to one state owner. | The MinGW onexit-table code imports `calloc`, `realloc`, `free`, `_lock` and `_unlock` from `msvcrt.dll`. Those imports are its allocator and lock dependencies. They do not make its table API a legacy MSVCRT contract. The selected contract is requested through `ucrtbase.dll` and `api-ms-win-crt-runtime-l1-1-0.dll`. [RTP.2b scope](research/runtime-stateful-qualification.md#decision-and-scope) |
| One provider implementation implies one runtime occurrence. | RTP.2b runs identical table code as independent runtime occurrences, each with its own ownership and error slot. [Ownership closure](research/runtime-stateful-qualification.md#ownership-closure-and-lifecycle) |
| One runtime occurrence corresponds to one PE image. | Forge's native MSVCRT occurrence has no PE image. Its state is `WindowsProcessState` plus guest cells in the parameter mapping. An EXE and a DLL that both import `msvcrt.dll` share one occurrence on Windows. |
| One Windows version determines the application CRT. | Windows Server 2022 build 20348 carries both system MSVCRT 7.0.20348.5756 and UCRT 10.0.20348.5756. `fmax` is exported by the second and absent from the first. [Contract B](research/runtime-leaf-qualification.md#contract-b-ucrt-binary64-fmax) |
| Identical implementation bytes imply shared mutable state. | Two images that statically embed the same runtime object code each get private writable backing. Their heaps, errno and exit tables are independent. Immutable bytes can still be shared. [Process mappings](runtime-architecture.md#process-mappings-and-lifecycle) |
| Identical image bytes identify one occurrence. | Two occurrences of one image content have different bases and different writable backing. A function address in one is not a function address in the other. |
| Aliased exports imply interchangeable ownership. | `KERNEL32.dll!lstrlenA` and `msvcrt.dll!strlen` share a checked NUL scan. They keep separate bindings, result types, null handling, scan limits and guest addresses. [Imported function addresses](runtime-architecture.md#imported-function-addresses) |
| A configured selection defines a runtime occurrence. | Selecting a provider for one importer of `msvcrt.dll` does not give that importer a private CRT. The importers that shared one occurrence still share one. |

### What stays implicit

Identities are materialized when a consumer needs to tell two values apart.

- **Compilation plan.** The first multi-image composition needs image contents, image occurrences, per-requirement targets and artifact identities. Profile, family and domain identities can be single implied values until a second one exists.
- **Generated artifact.** It carries resolved execution data: image extents and backings, slot targets, initialization order and the native services the linker resolved. It carries no provider names, digests or qualification.
- **Live process.** It holds image occurrences and state. No runtime occurrence or domain identifier is introduced while a process has one native CRT occurrence.
- **Guest-owned state.** A runtime embedded in a guest image keeps its state in that occurrence's memory. Ordinary image and memory identity are sufficient for it while nothing else must refer to it.

Additional identity is materialized only when it is necessary to preserve binding, sharing or lifecycle semantics. That applies to native and guest-owned occurrences alike. A guest-owned runtime occurrence can need an explicit identity, for example when two image occurrences must share it or when it carries a loader-controlled initialization or termination obligation. A native occurrence can stay implicit, as today's single one does.

## Windows compatibility profiles

A platform profile represents version-sensitive Windows behavior without a separate runtime implementation per Windows release. **Proposed.** No profile type exists today.

| Dimension | What a profile states | Current |
| --- | --- | --- |
| API availability | Which platform exports exist. | The catalogue's 22 KERNEL32 rows. An absent row is an unsupported import. |
| API-set and forwarder resolution | Which host module implements a contract name, and where a forwarder string leads. | None. Inspection reports API-set names as `unresolved_contract` and does not follow forwarders. |
| Guest-visible version reporting | The values version queries return. | None. No version service is bound. |
| Data-layout requirements | Layouts the guest reads directly: TEB and PEB fields, `CRITICAL_SECTION`, startup structures. | Selected `NT_TIB` fields, an opaque 40-byte critical section, a 104-byte startup-info record. [Process parameters](runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage) |
| Loader behavior | Search order, initialization order, static TLS, attach and detach semantics. | One image. No loader events. |
| Compatibility-manifest effects | Behavior switched by an application manifest. | An embedded manifest is rejected as unsupported startup. |
| Semantic variants and documented quirks | Named behavioral differences between Windows releases. | One behavior per service. Differences from Wine are recorded, not selectable. |

**Rules.**

1. One service implementation serves every profile for which its behavior is established as equivalent. This is the default.
2. A behavioral difference that a consumer depends on gets an explicit named variant of that service. The plan selects the variant. The runtime does not branch on a reported version number.
3. A profile claims only what it lists. Reporting a Windows version, or exposing some of its APIs, is not a claim of complete support for that release.
4. A profile is independent of CRT family, provider implementation, provider version and artifact identity. The same profile can host legacy MSVCRT and UCRT consumers. The same provider artifact can be qualified under several profiles.

| Source of a profile fact | Examples |
| --- | --- |
| **Observed directly from PE metadata** | Machine and format. Subsystem. The header's operating-system and subsystem version fields, which Forge does not read today. Import names and ordinals, including API-set names. Delay imports. TLS and load-config directories. Presence of a manifest resource. |
| **Inferred from imports and dependencies** | A lower bound on API availability. The runtime family in use, from the imported runtime module names. |
| **Ambiguous** | Which host module implements an API-set contract. Which quirk a consumer relies on. Whether two modules expect one shared CRT or private copies. |
| **Requires explicit selection** | Reported version values. A semantic variant where behavior differs and the binary does not decide. |
| **Requires independent behavioral qualification** | Any semantic variant. Any claim that one implementation serves two profiles. |

Observed facts, inferences and selections stay distinguishable in the plan, as the repository requires for all inputs. A manifest expresses a request. It does not prove that the requested behavior is implemented. [Versions and qualification identity](research/runtime-component-sourcing-research.md#windowsruntime-versions-and-qualification-identity)

No Windows-version catalogue is specified here. The first profile value is introduced with the first input that needs API-set resolution or a second behavior.

## Provider forms

Six forms are represented. They do not all need implementing. Forms A and B exist today.

| Form | Required inputs | Binding and identity | Ownership and lifecycle | Admission boundary | Current support | Required future capability |
| --- | --- | --- | --- | --- | --- | --- |
| **A. Forge compatibility service** | A catalogue row and its native C adapter. | The slot binds by normalized DLL and exact export name. The guest-visible function address comes from the catalogue index. Data cells bind through `crtDataExport`. | State lives in `WindowsProcessState` or core. Registration constructs it from the imports the artifact declares. Close retires it without guest code. | Catalogue validation of types, extents and callback kinds. Publication gates. | **Current.** No external manifest or package is needed, and none is introduced. | None for existing behavior. |
| **B. Preserved embedded guest code** | The application image itself. | Calls resolve as same-image guest targets. No contract is recorded for an internal call. | State is ordinary guest memory in the image's writable backing. It follows the image occurrence. | Ordinary instruction, control-flow and ABI admission. | **Current** for admissible instructions. | Wider instruction and startup coverage. Stack probes and unwind-free recovery arrive with MEM.3 and MEM.4. |
| **C. Guest runtime image** | A Windows x64 PE32+ DLL: exact bytes and digest. | The image occupies its own reservation. Function exports bind as guest functions of that occurrence. Data exports bind to that occurrence's storage. | The image occurrence owns its writable backing. Its initialization and termination roots belong to the composition lifecycle. | The same guest admission and memory contracts as the application, applied to all reachable provider code. | **Not supported.** `ENTRY_DLL`. | RTP.4a. |
| **D. Native implementation or adapter** | Native code, a catalogue of `ServiceBinding` rows for its adapters, and an explicit trust decision if it is externally supplied. | As form A, through an explicitly supplied catalogue. | As form A. The adapter states where its state lives and how it retires. | Catalogue validation. Trust is a separate decision. Native code has host-process privileges and is not sandboxed by guest-memory checks. | **Partly current.** `generateIR` accepts an explicit catalogue for function-level hosts that link their own adapters. Managed executables use only the built-in catalogue. [Compiler interface](../compiler/src/lift/lift.h) | A consumer. Then a way to compose an external catalogue into a managed process. No generic plugin loader. |
| **E. Source-build recipe** | Pinned source, dependencies, patches, configuration and toolchain. | None of its own. It yields a form C or form D artifact. | Those of the produced form. | Those of the produced form, applied to the produced artifact. | **Not supported.** Research reproducers only. | RTP.2c, only for an accepted provider that needs reproducible packaging. |
| **F. Guest-aware LLVM IR** | Provider IR with explicit guest layout, pointers and globals. | Not specified. | Not specified. | Must not assume arbitrary upstream IR can be retargeted while preserving guest ABI, pointer, memory, exception and optimization semantics. | **Not supported. Experimental route.** | RTP.5, optional. |

Three consequences follow.

- **Recognition is never a prerequisite.** Form B translates otherwise admissible instructions without identifying a language or CRT. Runtime recognition may later inform a proven specialization. It cannot gate ordinary translation or replace machine code on the strength of a name.
- **A source-build recipe is an acquisition mechanism.** It is not an execution model. A successful build authorizes nothing.
- **Origin does not change admission.** A Forge-built provider image and a user-supplied one pass the same checks (A7).

## Component selection

### Granularity

| Level | Independently selectable when | Example |
| --- | --- | --- |
| **Individual stateless operation** | Its effect closure is empty: it reads only its arguments and the memory they designate, writes only its result, touches no runtime error state, locale, allocation or stream, retains no pointer and invokes no callback. Its remaining effects, including faults and flag effects, are qualified for the selected profile. | `strcmp` under the exact RTP.2a contract. |
| **Coherent stateful component** | The whole closure of operations and directly accessible data over one invariant is selected together, with one owner for every mutable object and release obligation. | The onexit-table family: initialize, register, execute, plus its allocator, lock, callback and retirement contracts. |
| **Runtime occurrence** | It is the scope the selection rule applies within, not a unit of implementation. Components that share a domain in the occurrence resolve to the same provider. Components whose semantic and state-ownership closures are disjoint may be provided independently. | Legacy MSVCRT's heap, errno, streams and termination registry share domains and resolve together. Forge's checked `strcmp` in the same occurrence is independent of them. |
| **Complete library or family** | A guest image is selected as a unit. Its own code owns all its state. | A provider DLL bound as form C. |

**The selection rule. Accepted design (INT2-D07).** A composition is valid only if, for every state domain, every operation in the composition that touches that domain within one runtime occurrence resolves to the same provider implementation and the same occurrence, subject to the explicit qualified transfer/borrow contracts below.

The rule has three corollaries.

1. **No provider object per stateless function.** Forge's native services are catalogue rows. In a plan they share one implied provider. Nothing is constructed for them.
2. **Mixed ownership is prohibited** unless an explicit, qualified transfer contract establishes compatibility. Copying a value across is not a transfer. Passing an object to another domain's `free` is.
3. **A partial override of a guest image is mixed ownership by default.** Binding some exports of a guest image to a different provider is admissible only for operations that meet the stateless test above. [U6](#tradeoffs-and-recommended-resolutions)

The rule constrains each domain, not each runtime occurrence. An occurrence does not need one implementation for all of its components. It may combine independently provided components when each component's semantic and state-ownership closure is satisfied by its own provider. Authorized borrowing and service calls across domains remain permissible. A component that calls another domain's operation through that domain's provider, or borrows guest memory through the existing access authority, owns none of that domain's state.

### Sharing and isolation come from the guest

**Accepted design (INT2-D07).** The runtime-occurrence structure of a composition is established from the original guest composition. It is not chosen by configuration. This rule does not admit a general loader or selection framework.

- **Evidence.** Which importers share an occurrence follows from which module each importer resolves to under the selected profile's loader semantics, and from what state each image holds in its own memory. Inspection already resolves each import per importing directory and reports ambiguity. [Dependency resolution](inspection.md#dependency-resolution)
- **Legitimately shared state stays shared.** An EXE and a DLL that share one CRT instance can exchange allocations, FILE objects, runtime-specific handles and other state. They keep one runtime occurrence.
- **Independent occurrences stay independent.** Where the guest expects separate state, the composition keeps separate domains, even when the implementation bytes are identical.
- **A selection requests an implementation.** It applies to a runtime occurrence as the original composition defines it. It never determines which guest objects share state.
- **Splitting is not implied.** Creating separate runtime occurrences where the original shares one requires evidence that the original guest semantics permit independent occurrences, or a separately supported and qualified compatibility transformation. No such transformation is specified, and none is in the implementation scope.
- **Merging is not implied.** Independently owned runtime domains are never merged because one implementation serves both.
- **Conflict, not duplication.** Where two explicit selections would split a coherent state domain shared within a runtime occurrence, the composition is rejected as a conflict. State is never silently duplicated. Independent implementations for disjoint closures do not create this conflict.

### State ownership matrix

| State family | Operations that must resolve together | Current authoritative owner | Rule for a composed runtime |
| --- | --- | --- | --- |
| **Allocation, reallocation, release** | `malloc`, `calloc`, `realloc`, `free`, aligned variants, size queries, and runtime-internal object allocation. | CRT policy in [`process_heap.cpp`](../runtime/src/compat/crt/process_heap.cpp) with `heapUsage`. Backing and reservations in core. `realloc` is not bound. | One allocation domain per runtime occurrence. Core owns backing in every case. A block is released only through the domain that allocated it. |
| **FILE and descriptor ownership** | Stream objects, modes, buffers, locking, formatted output, flush, close, exit drain. | `CrtStandardStreams` owns FILE records and buffers. Win32 owns guest handles. Darwin owns descriptors. [Standard streams](runtime-architecture.md#standard-streams-and-process-exit) | A FILE belongs to one runtime occurrence. Its layout is that occurrence's. Windows handles stay with platform compatibility. |
| **Error state** | `errno` and related accessors, invalid-parameter and math-error policy. | One `crtErrno` cell for the primary thread. Last error is a core thread cell that Win32 defines. | Runtime error state follows the runtime occurrence and guest thread. Windows last error is platform state and is shared. Host `errno` is never guest state. |
| **Locale and encoding** | Locale handles, ctype tables, code pages, conversions. | None. ASCII contracts only. | **Deferred.** One occurrence and one version when introduced. |
| **Exported mutable cells** | Every direct access, every importer's slot and any accessor function. | `CrtParameters` cells in the parameter mapping. Each IAT slot holds the cell's guest address. | One guest storage identity. Adapters derive views. No second mutable copy. [Exported data](#exported-data-and-mutable-storage) |
| **Runtime TLS** | Slot allocation and per-thread payloads and destructors. | Win32 `DynamicTls` for the primary thread. Static TLS is rejected. | A runtime-owned TLS index does not make its payload platform-owned. Both outlive the detach that uses them. |
| **Argument and environment storage** | Command line, parsed argv, environment snapshots, their exported cells. | Win32 owns the command line and its [private environment snapshot](runtime-architecture.md#win32-environment-lookup). CRT owns parsing, writable environment storage, the optional `__argv` cell and argv copies on the process heap. | Windows process inputs are platform state. Each runtime's mutable snapshot is its own. Distinct snapshots are legitimate. |
| **Initialization and termination** | Registration, deregistration, ordered callbacks, reentrant registration, stream drain. | The compiled `_initterm` dispatcher and the process's `TerminationRegistry`. | One lifecycle owner per runtime occurrence. `_cexit`, CRT `exit` and `ExitProcess` remain different operations. |
| **Retained callbacks** | The registration, its origin evidence and its delivery. | `TerminationRegistry` stores `{site, target}` guest values. The filter and math-error handler are stored and never called. | A retained callback is a guest value with registration evidence. It is matched to a translated entry at delivery. |
| **Active and detached execution batches** | The active table and every batch an execution has detached. | Forge's legacy cleanup pops from one live stack and has no detached batch. | A component with detached batches owns each batch's release exactly once, including on a terminal outcome. [Terminal outcomes](#terminal-outcomes-and-provider-loops) |

## Binding and dependency resolution

### From observation to binding

| Stage | Input | Output | Authority |
| --- | --- | --- | --- |
| Observe | Application and dependency files. | Modules, imports by name and ordinal, exports, forwarder strings, relocations, TLS, exception records. | **Current.** PE parsing. |
| Locate | Imports and search paths. | Dependency edges with status. | **Current.** Dependency inspection. |
| Resolve names | An import's module name and symbol. | The guest contract it denotes, after API-set and forwarder resolution under the selected profile. | **Proposed.** Not implemented. Unresolved names stay unresolved. |
| Select | Guest contracts, explicit selections, defaults. | One binding per contract, one coherent provider closure per state/effect domain; preserve original occurrence boundaries. | **Accepted within D07** for domain coherence; selection machinery remains proposed. [Selection policy](#provider-selection-and-blueprint-integration) |
| Bind | Selected providers. | One target per callable requirement and one per data requirement. | **Current** for native services and the five data cells. **Proposed** for guest exports. |
| Close | Bindings and roots. | The transitive closure of code, data, initialization, TLS and callback targets. | **Current** within one image. **Proposed** across images. |

### Callable targets

Every recovered call site and every imported callable requirement resolves to exactly one callable target.

| Callable target | Evidence required | Lowering | Import slot |
| --- | --- | --- | --- |
| **Admitted guest function in the same image occurrence** | A validated function start in that image. | Direct call to the translated body with the shared guest context. **Current.** | None is needed. A direct same-image call has no associated import slot. |
| **Admitted guest function in another image occurrence** | An export of an admitted image occurrence, resolved by name or ordinal. The body at that occurrence and RVA is recovered and admitted under the same instruction, control-flow and ABI checks as any guest function. | Direct call to the translated body, with the same guest context. No native signature is invented for a translated guest export. **Proposed (RTP.4a).** | The target's guest address: the exporting occurrence's base plus the export RVA. |
| **Native compatibility service** | A `ServiceBinding` matching the resolved guest contract. | The existing ABI bridge. **Current.** | An opaque guest address in the reserved function-address range. **Current.** |
| **Unsupported or unresolved callable requirement** | None of the above. | No code is emitted. Recovery reports the site, slot and import identity. **Current.** | Nothing is published. |

`ServiceBinding` remains the sole authority for native service signatures. Provider metadata references a binding. It does not redefine one. A guest export has no catalogue row, because its ABI is the machine code's.

Complete guest ABI compatibility is never inferred from a PE machine field or an export name. A cross-image target is admitted on the evidence of its recovered body and of the call site, as a same-image target is.

### Data targets

Every imported data requirement resolves to exactly one data target.

| Data target | Evidence required | Authoritative storage | Import slot |
| --- | --- | --- | --- |
| **Guest-image storage** | A data export of an admitted image occurrence, resolved by name or ordinal, at an RVA inside that occurrence's mapped data. | The bytes at that occurrence and RVA, in the occurrence's backing. **Proposed (RTP.4a).** | That storage's guest address. |
| **Provider-owned guest-visible storage** | A recognized data export of a provider whose state is not a guest image. **Current:** `crtDataExport` recognizes `_acmdln`, `__initenv`, `_fmode`, `_commode` and `__argv` of `msvcrt.dll`. | A process-owned guest cell that the provider's runtime occurrence owns. **Current:** the `CrtParameters` cells in the parameter mapping. | That cell's guest address. **Current.** |
| **Unsupported or unresolved data requirement** | Neither of the above. | None. | Nothing is published. **Current.** |

The existing `crtDataExport` behavior is unchanged. It is the second row, not a special case outside the model.

### Rules common to both

- **PE identities are preserved.** A requirement is the importer's module spelling, normalized name, symbol or ordinal, and slot. An offer is an export's ordinal, RVA, names and forwarder string. Neither is rewritten.
- **Slot validation is unchanged.** Slot ownership, lookup identity and stability under relocation and loader writes are checked for every target kind before a value is published. [Imported call recovery](program-architecture.md#imported-call-recovery)
- **Unsatisfied eager imports block publication**, whether callable or data, and whether or not the recovered group uses them.
- **Callable and data identities are image-qualified.** A guest target is an image occurrence and an RVA.
- **No production variant, enumeration, ABI structure or catalogue extension follows from these tables.** They are conceptual. Their representation is RTP.4a specification work.

### Slot values and function-pointer identity

- An IAT slot contains a guest-visible address appropriate to its resolved target kind: a code address inside another image occurrence, an opaque service address, or the address of data storage.
- An address the guest can observe is a guest value. It is never a native pointer. [When native pointers may exist](guest-memory-architecture.md#when-native-pointers-may-exist)
- **Function-pointer equality follows the resolved guest target identity.** Two observable function addresses are equal when they resolve to the same target and differ when they resolve to different targets. Distinct import names can legitimately refer to one target through aliasing or forwarding. They then hold one value.
- **Current** for native services: two slots for the same catalogue service compare equal throughout a run, and different services have distinct addresses. No current input observes an alias across catalogue rows.
- Guest-observable equality is preserved where the resolved target identity and the selected contract require it. API-set, forwarder and native alias resolution are not implemented, and this rule does not specify them. [U3](#tradeoffs-and-recommended-resolutions)
- A slot bound to a guest function holds an address inside the exporting occurrence's reservation. Reading that address as data follows the section's permissions. Calling it requires a compiler-proved target. **Proposed.**
- An indirect call through a guest value is admitted only against a proved finite target set, as bounded table calls and retained callbacks are today. A value outside the set produces a control fault or a tagged unsupported result. A cross-image target set needs image-qualified targets.

### Exported data and mutable storage

Exported mutable data has one authoritative guest storage identity: one range of guest bytes with one owner.

- For guest-image storage, it is the bytes at the export's RVA in the exporting occurrence's backing.
- For provider-owned storage, it is a process-owned guest cell that the provider's runtime occurrence owns, as the five MSVCRT cells are today.
- Every importer's slot holds that storage's guest address. An alias holds the same address.
- A provider alias never creates a second independently mutable copy. A native adapter that needs the value reads the guest cell through checked access. It does not cache a mirror.
- An accessor function does not replace a directly readable cell.
- Pointers to the storage that the image itself contains are relocated with the image. They refer to the same storage as the importers' slots.

### Dependency closure

Closure follows roots, not traces. The [root accounting](research/runtime-provider-bootstrap-research.md#required-root-accounting) of RTP.1 applies: entries, initialization and termination roots, TLS template and callbacks, exports of the selected scope, address-taken functions and tables, retained callback registrations, exception metadata and mutable exported cells.

Three dependency states stay distinct in the plan and in diagnostics.

| State | Meaning | Effect |
| --- | --- | --- |
| **Proven unnecessary** | A proof over the admitted closed graph shows the dependency is unreachable from every root. | **Deferred.** No such cross-image proof exists. Until it does, nothing is in this state. |
| **Excluded by a supported profile** | A declared provider build or profile omits it and enforces the omission with a defined rejection. | The exclusion is recorded with its enforcement. |
| **Reachability unknown** | Neither of the above. | The dependency is retained, or the composition is rejected. |

An import that a trace did not exercise is in the third state. The eager-import gate applies to it unchanged.

**Dynamic loading and lookup remain unsupported.** `LoadLibrary`, `GetProcAddress` and equivalent lookups have no catalogue binding. A composition is a closed world. Admitting a lookup later requires a proved finite universe with defined failure behavior.

## Provider selection and Blueprint integration

### Resolution flow

**Proposed.** The policy is deterministic. It never backtracks silently.

1. **Inspect** the original application and its dependencies.
2. **Establish** the observed guest requirements.
3. **Infer** compatibility requirements where the evidence permits, and record them as inferences.
4. **Apply** explicit application configuration or Blueprint overrides to their declared scope.
5. **Validate** each explicit selection and its ownership constraints.
6. **Resolve** qualified defaults for the requirements that remain.
7. **Validate** the complete composition: dependencies, capabilities and ownership, with defaults held to the same rules as explicit selections.
8. **Produce** the immutable resolved compilation plan.
9. **Translate, specialize and publish** only the admitted composition.

An input that needs no override passes through steps 4 and 5 with nothing to do. Blueprints stay optional (A9).

### Precedence and scope

- A selection requests an implementation for a requirement. Its scope states which requirements it covers. It decides nothing else.
- Selection scope is independent of runtime occurrence. The occurrence a requirement belongs to comes from the original composition. A selection covers its coherent state/effect closure across all importers that share that domain. Disjoint closures may use different implementations within the same occurrence. [Accepted sharing and isolation rule](#sharing-and-isolation-come-from-the-guest)
- An explicit selection takes precedence over a default for its declared scope.
- Selections that would give one coherent state domain incompatible owners are a composition conflict. Forge neither duplicates the state nor merges domains to make them fit. Merely using different implementations for disjoint domains is permitted by the accepted rule.
- Selecting an artifact does not establish what behavior the application requires. An ambiguous semantic requirement stays ambiguous until evidence, or an explicit and recorded statement of the required contract, resolves it.
- An override cannot change an observed guest ABI. It cannot discard a required dependency.
- An explicit selection that cannot satisfy its requirement is reported as a conflict. Forge does not substitute another implementation.
- A default never conflicts silently with an explicit state owner. The conflict is reported.

### Behavior in difficult cases

| Situation | Outcome |
| --- | --- |
| Several compatible providers exist | Policy names at most one qualified default per guest contract and profile. Other providers are used only when selected explicitly. Two defaults for one contract are a policy defect and are reported as ambiguous. Search order never decides. |
| No qualified default exists | The requirement stays unresolved. The existing unsupported-import diagnostic identifies the module, symbol and slot. Nothing is published. |
| Multiple selections claim the same state | Conflict. Both selections and the contested domain are reported. |
| Selections would split a coherent domain shared within a runtime occurrence | Conflict. The domain, occurrence, importers and competing selections are reported. No state is duplicated. Disjoint closures may use different implementations. |
| The required behavior cannot be inferred | The requirement is reported as ambiguous with the candidates and the evidence that would decide. Selecting an artifact does not resolve it. A recorded statement of the required contract, or evidence, does. |
| A provider requires an unavailable capability | Unsupported capability. The diagnostic names the provider and the capability. The explicit choice is preserved in the report. |
| Explicit configuration contradicts observed PE evidence | Conflict. The observed fact and the override are both shown. The observation is not overwritten. |
| The provider's behavior is unqualified for the required contract | The selection is admitted only under an explicit acceptance. The plan and the provenance metadata record it as unqualified. No qualification record is issued. [Acceptance policy](#acceptance-of-unqualified-behavior) |
| Evidence shows the provider is incompatible with the required contract | Rejected for that contract. An acceptance of unqualified behavior does not apply. [Behavioral assessment](#behavioral-assessment) |

### Illustrative configuration

The following illustrates the information an explicit selection carries. It is not a Blueprint schema, a file format or a CLI input.

```text
# Illustrative only.
application   App.exe                     sha256:<application digest>

select        requirement  strings.dll                     # the module, as its importers spell it
              provider     guest-image
              artifact     providers/musl.dll  sha256:01929d39…b78941
              contract     strcmp: sign-only result        # a recorded statement of what the application requires
              accept       unqualified-behavior            # explicit and recorded

platform      profile      <named profile>                 # only when a choice exists
```

The selection names a requirement, an implementation and an artifact. It does not name a runtime occurrence, and it cannot create one. `accept` covers missing evidence only. It cannot accept a demonstrated incompatibility. `contract` records a requirement the binary does not decide. It is a user statement and is kept distinct from observed facts.

A Blueprint expresses application-specific choices and requirements: which artifact satisfies which requirement, with which accepted exclusions. It never restates an ABI, a service signature or a platform definition. Those stay in the catalogue and the profile.

## Resolved compilation plan

The plan is the single output of selection. **Proposed.** It is an immutable value the compiler owns for one compilation.

| Fact | Authoritative representation |
| --- | --- |
| Image contents of the application and its dependencies: snapshot digests, roles, module names as referenced | **Plan.** Copied to provenance metadata and a future lockfile. |
| Selected platform profile and revision | **Plan.** Lockfile. Not the artifact, unless a service reads a profile parameter at registration. |
| Selected providers and exact artifact identities | **Plan.** Provenance metadata. Lockfile. |
| Image occurrences: which content, guest base, extents, form | **Plan**, then the **artifact descriptor**. The live process realizes them. |
| Runtime-occurrence structure: which importers share an occurrence, and the evidence for it | **Plan.** It is derived from the original composition and never from a selection. The artifact carries only what registration must construct. |
| The callable target or data target of each imported requirement, with its image-qualified identity and its provenance (observed, inferred, default, explicit) | **Plan.** The artifact carries the slot and its resolved target. Provenance goes to diagnostics. |
| State-domain assignments | **Plan.** Live state only when two domains of one kind coexist. |
| Required capabilities and how each is satisfied | **Plan.** Diagnostics on failure. |
| Dependency closure and initialization order | **Plan**, then the **artifact** as ordered resolved roots. |
| Behavioral assessment of each selected provider for each contract, any acceptance of unqualified behavior, qualification evidence and exclusions | **Provenance metadata**, referenced from the plan. Never the artifact. |
| Trust and licensing disposition | **Provenance metadata**, referenced from the plan. |
| Explicit overrides and where each came from | **Plan** and **diagnostics**. |
| Mutable runtime state | **Live runtime occurrence** only. |

**Rules.**

- Each fact has one authoritative representation. Others reference it.
- Runtime structures receive resolved execution data. They do not receive provider manifests.
- The plan is deterministic for the same inputs, policy and provider availability. Modules keep the deterministic discovery order inspection already defines.
- Byte-identical output across unqualified toolchain or host changes is not promised.
- A lockfile or equivalent reproducibility record is **Deferred** to Blueprint integration. Until then the plan's identity is its inputs.

**Accepted design for the frozen pair (INT2-D07); proposed for wider compositions.** One resolved composition yields one native artifact, and one process registers one artifact, as today. A multi-image composition extends the artifact through a new descriptor version. The exact representation and versioning are RTP.4a specification work. Reusing compilation results across compositions later is a caching question. It does not require several independently registered runtime artifacts. [P10](#decision-scope-after-int2-acceptance) · [U1](#tradeoffs-and-recommended-resolutions)

## Memory, allocation and storage contracts

All providers use the one authoritative guest address space. [Principles P1 and P2](guest-memory-architecture.md#architectural-principles)

| Subject | Contract |
| --- | --- |
| **Provider image reservations and backing** | Core owns each image occurrence's reservation over its full `SizeOfImage` and its mapping registrations. The occurrence owns fresh writable backing. Immutable bytes are borrowed from the linked artifact. The claim rule is unchanged: writable backing binds to one occurrence. **Current** for one image. |
| **Guest address identity across image occurrences** | Each image occurrence has one guest base, disjoint from every other reservation. The plan selects the base, because translated code is specialized to it. Relocations are applied into the artifact's fragments at that base, as today. An image that cannot be placed at a disjoint base, for example one with stripped relocations at a conflicting preferred base, is rejected. |
| **Provider allocations and allocation-domain policy** | Core owns backing, publication and removal. The provider's runtime occurrence owns allocation policy, accounting and error results. A guest provider allocates through whatever its code calls, and those calls are bound like any other. A native provider allocates guest-visible memory through core's allocation path. |
| **Guest-visible versus native-private storage** | State is guest-visible when a guest can address it. Native-private storage is acceptable only where the selected guest contract permits it. An opaque structure does not by itself permit it: the caller allocates the storage under its ABI and may take its address. A native-private representation requires showing that every admitted consumer reaches the state only through an admitted bridge. Otherwise canonical guest storage is authoritative, with no native mirror. [Opacity and guest storage](research/runtime-stateful-qualification.md#selected-contract-and-representation) |
| **Scoped native borrowing** | A raw guest address becomes a native pointer only through the existing qualified access authority. **Current:** checked copies through `GuestBuffer` and the instruction-scoped scalar resolver. **Planned (MEM.2b):** scoped contiguous borrows. A provider uses these and nothing else. [Proofs, resolution and borrows](guest-memory-architecture.md#proofs-resolution-and-borrows) |
| **Read, write and mutation effects** | A native adapter declares them in its `ServiceBinding`. **Current:** direction and extent per pointer argument. **Planned (MEM.2b):** mapping mutation, callback, blocking and retention. A service without a summary is conservative. Guest provider code declares nothing: its effects are those of its translated instructions. |
| **Pointer retention and lifetime** | A provider may retain a guest address as a value. The value grants no authority. Each later use resolves it again. A native pointer to guest memory never outlives its scope. |
| **Callback boundaries** | Every borrow and every low-level lock ends before guest code is entered. The callback reacquires the current view. It never inherits a host pointer. [Calls and callbacks](guest-memory-architecture.md#calls-and-callbacks) |
| **Allocation failure and rollback** | A guest-visible allocation failure is the contract's result, for example a null return with the runtime's error value. A host resource failure is a native status and is never reported as a guest fault. A failed multi-step operation leaves prior state intact, as failed registry growth does today. |
| **Resource retirement** | A mapping is removed before its bytes are released. Backing outlives every borrower. Retirement calls no guest code. |

A provider gains no mapping registry of its own. Core owns backing and mappings. A provider owns allocation policy and its runtime objects.

### Provider requirements the MEM milestones must preserve

Only demonstrated requirements are listed. No provider-specific abstraction is requested of MEM.

| Requirement | Demonstrated by | Milestone |
| --- | --- | --- |
| An address space can hold more than one image-typed allocation, each with exclusive writable backing and shared immutable bytes. | Form C. The claim rule already exists for one image. | MEM.2a |
| An allocation's policy owner can be outside core. | The current CRT heap: policy in CRT, backing in core. | MEM.2a |
| A service summary states callback, mapping-mutation, blocking and retention effects. | `_initterm`, `_onexit`, `_cexit`, and the onexit-table family. | MEM.2b |
| A scoped borrow ends before guest re-entry. Its extent never exceeds what the operation's semantics read. | `_initterm` completes each checked read before dispatch. RTP.2a shows that reading a whole string in advance can add a fault after an earlier decisive byte pair. | MEM.2b |
| Stack ownership does not presume one permanently fixed stack for every runtime. | RTP.1's bootstrap inventory. No current consumer. | MEM.3, as a boundary to keep open only. |

One further requirement belongs to RTP.4a and not to MEM: **site identity must be image-qualified.** A bounded-call fault currently carries an instruction RVA and a table-origin RVA in the result's `value`. With two images an RVA alone is ambiguous. The extension should arrive through a versioned diagnostic, as EXEC.2a recommends, and not by reinterpreting existing fields. [EXEC.2a recommendation](research/managed-fault-effect-qualification.md#recommendation-for-mem2b)

## Execution and callback effects

### The effect contract at a provider boundary

A provider boundary is crossed in one of two ways, and they carry effects differently.

| Effect | Guest-to-guest boundary (forms B and C) | Guest-to-native boundary (forms A and D) |
| --- | --- | --- |
| Calling convention | The machine code's own. Windows x64 is checked, not assumed, wherever recovery relies on it. A PE's AMD64 machine field does not prove every entry uses the public convention. | The binding's `Convention`. Only `WindowsX64` is admitted. |
| Argument and result representation | Guest registers and stack, unchanged. | The binding's `Value` types. Floating-point, vector and aggregate values are rejected today. |
| Guest register and flag effects | Derived by the existing call-effect fixed point over the callee's translated body. | Volatile registers and flags are invalidated. Nonvolatiles and RSP are preserved. 32-bit results zero the upper half of RAX. [ABI bridge](runtime-architecture.md#12e--windows-x64-abi-bridge) |
| Memory-access effects | Each instruction's checked or proven access. | Declared direction and extent. Checked access per operation. |
| Runtime-specific error state | Guest memory of the owning occurrence. | The owning occurrence's cell. Never host `errno`. |
| Windows last error | The platform's thread cell, through whatever the code calls. | The binding's `LastError` policy. |
| Floating-point state | **Not supported.** No guest FP or SIMD state exists. | **Not supported.** Host FP state is never promoted to guest state. |
| Synchronous guest faults | Tagged result from the faulting instruction. Earlier effects remain. Later ones do not run. | `FORGE_RT_GUEST_FAULT` with the fault slot. Checked before the guest sees a result. |
| Returning and nonreturning operations | Recovery proves a reachable `RET` before resuming a fallthrough. | The binding's `Control`. A terminal service ends its path. |
| Nested callbacks | Ordinary guest calls. | A generated dispatcher bound to the call site, for the admitted callback kinds only. |
| Retained callback identity and lifetime | Guest values in guest memory. Invoked through a proved indirect target set. | Guest value plus registration evidence, stored in the owning process and matched again at delivery. |
| Terminal outcomes | Propagated through generated callers. | Published through core's terminal-result operation. |
| Potential blocking and reentry | Through the platform services the code calls. | No lock is held across a host wait or a guest callback. |

### Why result-only qualification is insufficient

RTP.2a supplies two counterexamples.

- **`strcmp`.** Raw musl has the right sign and the wrong integer in 64,797 of 65,590 cases, because the selected Windows runtime returns −1, 0 or 1. An existing compiled caller can observe the full integer. Beyond the result, a bridge that scans the whole string first can fault where the original stops at an earlier decisive byte pair.
- **`fmax`.** The Windows-compiled musl body returns identical result bits and different exception flags.

A qualification record therefore states which effects were compared: result bits, register and flag effects, memory reads and their order, fault behavior, runtime error state, last error, floating-point state, callbacks, terminal outcomes and persistent state changes. An effect that was not compared is recorded as not compared.

### Terminal outcomes and provider loops

RTP.2b shows that recording a terminal callback outcome and then continuing an upstream dispatch loop is incorrect. The MinGW loop has no result channel. A callback bridge that returns normally after signaling termination lets the loop call the remaining callbacks. [Terminal outcomes](research/runtime-stateful-qualification.md#terminal-outcomes-and-synchronization)

A native provider that invokes guest callbacks therefore obeys the contract Forge's own dispatch loops already implement.

1. Validate the pending execution before each dispatch.
2. Release every borrow and low-level lock before entering guest code.
3. After each callback returns, inspect the execution result. If its kind is nonzero (a terminal outcome rather than the pending zero state), **stop dispatching**. Continue only while execution remains pending and the next dispatch is admitted.
4. Release or transfer the resources the provider still owns, such as a detached batch, exactly once.
5. Return through ordinary native returns. The first terminal result is preserved and propagated by the generated callers.
6. Never dispatch guest code once a result is published. A provider has no exception to [the publication rule](#termination-responsibilities).

[`initterm.cpp`](../runtime/src/compat/crt/initterm.cpp) and [`termination.cpp`](../runtime/src/compat/crt/termination.cpp) are the current instances: both test `result.kind` after each dispatch and break. Unmodified upstream source that cannot do this is not admissible as a native provider. It needs an effect-aware adaptation, or it runs as guest code where the propagation is the translated code's own.

No new control-transfer mechanism is introduced. The existing result types and invocation ownership serve provider consumers: `forge_rt_process_result`, `publishTerminalResult`, and the borrowed managed invocation. General exception propagation, unwinding, alternate stacks and nonlocal transfers stay **Deferred** until qualified. [Cleanup and continuation admission](research/guest-execution-state-research.md#7-cleanup-and-continuation-admission)

## Initialization, rollback and retirement

### Phases

| # | Phase | Current anchor | Provider extension |
| --- | --- | --- | --- |
| 1 | Resolve and validate the compilation plan. | Compile time: recovery, admission and publication gates. | Selection and composition validation join this phase. Nothing later can fail for a selection reason. |
| 2 | Construct process-owned resources. | `forge_rt_process_register` stages a `LoadedProcess` under the lifecycle lock. | Unchanged. |
| 3 | Establish image occurrences and backing. | `ProcessImage::prepare` materializes private storage and registers the image. | Every image occurrence is reserved before any is bound, so overlap checks see all of them. |
| 4 | Apply admitted relocations and binding. | Fragments carry relocated bytes. `bindImports` stages every slot, checks overlaps and aliases, then patches. | Slot values for guest functions and guest-image storage join the same staged, all-or-nothing patch. |
| 5 | Establish required platform and runtime state. | Import-driven selection of handles, parameters, CRT cells and streams. | Each native runtime occurrence is constructed here, from the plan's resolved data. |
| — | Publish the process as ready. | `Ready` is published only after all bindings succeed. | Unchanged. |
| 6 | Execute admitted initialization roots in the required order. | None run by Forge. Guest startup code calls `_initterm` itself. | Guest initialization roots of provider images. **Deferred** to the second RTP.4a slice. |
| 7 | Enter the original application startup path. | The artifact's entry thunk at the original PE entry. | Unchanged. The original entry is never replaced by a direct call into the application. |
| 8 | Execute until a guest termination request or another terminal condition. | Guest code runs under one admitted invocation. | Unchanged. |
| 9 | Perform applicable guest-visible termination procedures, before the final result is published. | CRT `exit` and `_cexit` dispatch registered handlers under the pending invocation. Nothing else does. | Future loader-controlled procedures belong here, under an explicitly admitted contract. **Deferred.** |
| 10 | Publish the final terminal result, propagate it and retire the invocation. | The entry or a terminal service publishes one tagged result. Generated and native frames propagate it. `leaveInvocation` retires the invocation and stack. | Unchanged. No new execution-result type. |
| 11 | Retire host resources. | The native stream drain, descriptor release, state publication. Close runs `ProcessImage::retire`, then destroys owners. | The same order, extended over every occurrence. No guest code. |

This is a conceptual sequence. The constraints below are what the contracts require.

### Termination responsibilities

Six responsibilities are distinct.

| # | Responsibility | Owner | Current behavior |
| --- | --- | --- | --- |
| 1 | **A guest termination request.** | Guest code, through a service or by returning from the original entry. | `ExitProcess`, CRT `exit`, `abort`, `_amsg_exit`, or a return from the entry. |
| 2 | **Applicable guest-visible termination procedures.** | The runtime or platform semantics that define them. | CRT `exit` and `_cexit` dispatch registered handlers. No other procedure exists. |
| 3 | **Publication of the final terminal execution result.** | Core, through the entry or a terminal service. | One result per run. `publishTerminalResult` succeeds only while the execution has no result. |
| 4 | **Propagation through existing execution boundaries.** | Generated code and native adapters. | Each checks the result before a guest continuation, a later callback or a later effect. |
| 5 | **Invocation retirement.** | Core. | `leaveInvocation` after the entry thunk returns. |
| 6 | **Host resource retirement.** | Managed process composition and each resource owner. | Native stream drain, descriptor release, state publication, then close. |

These are responsibilities. They are not a universally prescribed Windows event sequence. Which procedures a request triggers, and in what order, belongs to the selected Windows and runtime semantics.

Here terminal execution-result publication is the internal execution seal, not
public managed completion. The
[accepted EXEC completion contract](runtime-architecture.md#int2-accepted-completion-and-retirement-contract)
requires primary-outcome preservation and settlement of Forge-owned native and
provider obligations before public completion. Finish-only endpoint grants stay
live until permitted native provider finishing completes. Unknown settlement
does not permit early EXITED/FAULTED return, guest reentry or unsafe release.
The current cleanup-failure projection and its missing qualification remain
explicit in that owner contract; these requirements change no public ABI.

**A published terminal result ends guest execution.** Once Forge publishes a terminal execution result:

- Guest continuations stop.
- The result propagates through the enclosing translated and native frames.
- The admitted invocation is retired.
- Host resource cleanup may continue.
- Retained guest state does not grant permission to resume execution.

This is the established EXEC contract, and this specification introduces no exception to it. [Cleanup and continuation admission](research/guest-execution-state-research.md#7-cleanup-and-continuation-admission) It is enforced today: every service that dispatches a guest callback or publishes a result first validates a pending execution through `checkPendingExecution`, which fails once a result exists. [Core execution](../runtime/src/core/process.cpp)

Guest-visible termination procedures therefore run **before** final publication, or not at all. The existing operations divide as follows, and none of them changes.

| Operation | Guest-visible procedures | Publication |
| --- | --- | --- |
| `ExitProcess` | None. | Publishes `FORGE_RT_EXIT_PROCESS` with the DWORD at the call. |
| CRT `exit` | Registered handlers, newest first, each under the pending invocation. | Publishes `FORGE_RT_EXIT_PROCESS` after the last handler returns normally. |
| `_cexit` | The same handlers. | None. It returns to the guest. |
| A returning guest callback | The callback itself. | None. The dispatcher validates the return and the service continues. |
| A terminal guest callback | The callback's own terminal action. | The result that action published stands. The dispatch loop stops. `exit` publishes no second result. |
| Return from the original entry | None. | The entry publishes `FORGE_RT_RETURNED` with RAX. CI.4c records a documented raw-PE-entry/thread-exit hypothesis involving EAX; native/Wine lifecycle observations remain pending. It does not redefine arbitrary selected-function returns or establish complete Windows process termination ([CI.4c](research/entry-lifecycle-semantics.md), [INT.2 boundary](#int2-accepted-provider-and-frozen-composition-amendment)). |
| `abort`, `_amsg_exit` | None. Registered handlers are skipped. | Each publishes its exit code. |
| A guest fault or unsupported outcome | None. | The fault or unsupported result. Earlier effects remain. Later ones do not run. |

Two host operations follow publication and are not guest execution.

- **Native stream cleanup.** After the invocation is retired, for a returned or exited run, the runtime writes pending legacy stream bytes natively and then releases the captured descriptors. It executes no guest code. It does not establish a mechanism for executing guest code after a result. [Managed run](../runtime/src/managed_process.cpp)
- **Process close and resource retirement.** Close releases the occurrence. Stored registrations are released, not delivered.

**Future loader-controlled termination procedures. Proposed, Deferred.** Where the selected Windows semantics require a loader-controlled termination procedure, such as a provider image's termination root, it executes under an explicitly admitted execution contract before the final terminal result is published. It is reached from the path that handles the termination request, as CRT `exit` reaches its handlers today. Which requests trigger such procedures, in which order, and what a failure inside one means are **Needs evidence** and belong to the reference-qualified second RTP.4a slice.

### Ordering constraints

- **No guest code runs during registration.** Registration holds the lifecycle lock and has no admitted invocation. **Current.**
- **Guest initialization roots run inside the admitted run.** They run on the primary guest thread, before the original entry, under the same checked memory and tagged-result propagation as any guest code. **Proposed, Deferred.** The roots and their order are resolved in the plan and emitted in the artifact's entry path. No runtime dispatcher enumerates providers.
- **Dependencies initialize before their dependents.** The exact order and the position of TLS callbacks relative to a DLL entry are loader semantics of the selected profile. **Needs evidence:** a Windows reference before any such root is admitted.
- **Guest-visible termination procedures precede final publication.** **Current** for CRT `exit`.
- **No guest execution follows publication.** **Current.** No exception is introduced.
- **Invocation retirement precedes host resource retirement.** **Current.**
- **Mappings retire before backing.** Close clears reservations and thread records, and drops the instance borrows, while storage is still live. **Current.**

### Initialization outcomes

Five outcomes are distinct. Only the first is a host rollback.

| Outcome | Classification | Rule |
| --- | --- | --- |
| **Host registration or construction failure** | A native status. The process stays `Created` and retryable. | Host acquisition rollback: the staged candidate is destroyed with its registrations and captured descriptors. No guest code has run, so nothing guest-visible exists to undo. **Current.** |
| **A DLL initialization routine reports failure through its normal ABI** | A normally returning guest call that returns a failure value. | It is not a guest fault and is never classified as one automatically. What follows is guest-visible loader semantics: whether process start fails, which routines are then called, and what the process result is. **Needs evidence.** Second RTP.4a slice. |
| **A guest fault during initialization** | The existing fault result. | Published and propagated as any fault. No later root and no original entry runs. |
| **An unsupported execution outcome** | The existing unsupported result. | Published and propagated. It is not converted to a fault or to success. |
| **A guest-requested process termination during initialization** | The existing result of the terminal service the guest called. | That service's existing behavior applies. The original entry is not entered. |

No new execution-result type is introduced. How a reported attach failure maps onto the existing result kinds is decided with its Windows reference.

**Host acquisition rollback is not guest-visible loader cleanup.** Destroying host resources cannot undo guest initialization effects: writes to shared guest memory, registrations in another runtime occurrence, output already written, or platform state already changed. Where the selected semantics require cleanup after a failed attach, for example notifying images that were already initialized, that cleanup is a guest-visible procedure. It needs an admitted execution contract and runs before final publication. The exact Windows attach-failure, detach and loader cleanup semantics are left to the reference-qualified second RTP.4a slice.

### Distinct events

| Event | Kind | Rule |
| --- | --- | --- |
| Native provider construction | Host | Part of registration. Staged in the unpublished occurrence. No guest code. |
| Guest DLL initialization | Guest | An initialization root. **Deferred** beyond the first slice. |
| TLS callbacks | Guest | Separate roots with their own signature and admission. **Deferred.** Static TLS is rejected today. |
| CRT startup | Guest | Ordinary translated code of the application or provider image. It is not a Forge lifecycle step. |
| Runtime-specific registration | Guest call into a provider | `_onexit` and similar. State belongs to the runtime occurrence. |
| Guest termination request | Guest | `ExitProcess`, `exit`, `abort`, `_amsg_exit` and a return from the entry are different operations with different procedures. `_cexit` runs procedures and is not a termination request. |
| Failure before process publication | Host | Host acquisition rollback. The process stays `Created` and retryable. **Current.** |
| Outcome during initialization | Guest | One of the four guest [initialization outcomes](#initialization-outcomes). Never a host rollback. |
| Final result publication | Core | Ends guest execution for the run. |
| Host-side retirement | Host | Releases storage and registrations. Calls no guest code. |

### Obligations for partially initialized compositions

- Every acquisition during registration is owned by the staged occurrence from the moment it succeeds. Destroying the candidate releases it. A retry starts with fresh private storage and claims. **Current.**
- A native runtime occurrence releases its own state in its destructor without invoking guest code. Stored registrations are released, not delivered. **Current** for `TerminationRegistry`.
- **A host cleanup obligation must remain fulfillable when guest execution cannot safely continue.** A provider must therefore be able to release every resource it owns, including detached batches and active tables, without running a guest callback. A component whose only release path executes guest callbacks is not admissible as a native provider.
- Host destruction never invokes arbitrary guest cleanup code.
- A partially initialized guest composition is not repaired by the host. Its guest-visible state is what the guest code made it, and the run ends with one of the outcomes above.

### Quiescence

Managed execution admits one run. The running state pins the occurrence, and close reports `BUSY`. That is the current quiescence guarantee and it is sufficient for single execution. Retirement while another guest thread executes a provider callback, and retirement with a detached batch outstanding, are unqualified. They wait for CONC's authority and retirement work. This document does not enable concurrent guest execution.

**No generic lifecycle dispatcher is assumed.** Forms A and B need none. Form C's roots are static and resolved in the plan.

## Qualification, provenance and distribution policy

Five assessments stay distinct. Each has its own evidence and its own statuses.

| Assessment | Question | Evidence | It does not establish |
| --- | --- | --- | --- |
| **1. Artifact identity and integrity** | Are these the exact bytes, or the exact source and build inputs? | Digests, source revision, ordered patches, configuration, toolchain identity. | Anything about behavior. |
| **2. Technical admission** | Can Forge represent, translate and compose it under the existing contracts? | Compiler admission and composition validation. | Behavioral compatibility. |
| **3. Behavioral assessment** | Does it match the required contract, for the effects compared? | Retained observations bound to exact revisions and configurations. | Permission to distribute. |
| **4. Native-code trust** | May this native code run with host-process privileges? | An explicit decision naming the artifact. | Technical admission or qualification. |
| **5. Licensing and distribution rights** | May this artifact be used, transformed or distributed in the intended way? | File-level notices, dependency licenses and a disposition per intended activity. | Any technical property. |

An artifact can be technically representable without being officially qualified. A behaviorally matching artifact is not necessarily authorized for distribution.

### Behavioral assessment

A behavioral assessment is made for a provider artifact against one required contract, its effects and its scope. It has three outcomes.

| Assessment | Meaning | Consequence |
| --- | --- | --- |
| **Qualified** | Sufficient supporting evidence for the declared contract, effects and scope. | Eligible as a default for that contract and scope. |
| **Unqualified** | The available evidence is insufficient to establish compatibility. Nothing contradicts it. | Not a default. Selectable only under an explicit acceptance. |
| **Incompatible** | The available evidence establishes a relevant contradiction with the required contract. | Rejected for that contract. No acceptance applies. |

- The assessment is per contract. A provider that is incompatible with one contract can be unqualified or qualified for another whose requirements are established independently.
- Unknown and contradicted are different states. Missing evidence is never recorded as a contradiction, and a contradiction is never recorded as missing evidence.
- A contradiction is relevant when it concerns an effect the required contract includes. RTP.2a's raw musl `strcmp` contradicts the measured exact-return legacy MSVCRT profile. It does not contradict a contract that requires only the sign of the result.
- Establishing which contract the application requires is a separate question from selecting an artifact. Where the binary and the evidence do not decide, the requirement is ambiguous until an explicit statement of the required contract is recorded.

### Acceptance of unqualified behavior

**Proposed.** A technically admissible but unqualified user-supplied provider remains selectable through an explicit acceptance. The acceptance names the provider artifact and the contract, and it is recorded in the plan and in provenance metadata. It accepts incomplete evidence. It establishes nothing else.

An acceptance must not:

- Override technical admission.
- Conceal a missing capability.
- Merge incompatible ownership domains, or split a shared one.
- Disregard native-code trust requirements.
- Convert a known semantic incompatibility into qualification.
- Establish licensing or distribution permission.

A provider demonstrated to be incompatible with a required contract is rejected for that contract. A deliberate semantic override, or an experimental compatibility transformation that changes the contract an application receives, would need its own policy and an explicit description of the changed contract. That capability is not introduced.

### Sourcing and rights

**Sourcing.** Qualified open-source implementations are the supported default route (A3). Explicitly supplied alternatives stay representable (A6), including original proprietary runtime binaries where the user has the necessary rights. This document neither certifies nor categorically prohibits Microsoft runtime translation. [Microsoft-specific route](research/runtime-component-sourcing/provider-walkthrough.md#microsoft-specific-route-stays-open) · [Distribution policy](licensing.md#third-party-runtime-source-and-distribution)

**Rights disposition.** An unresolved rights question is recorded as such and is never reported as technical incompatibility. The record needs four fields.

| Field | Values |
| --- | --- |
| Activity | Local use. Local transformation. Distribution of the original. Distribution of a translated or combined artifact. |
| Disposition | Established. Unresolved. Not assessed. |
| Basis | A reference to the notices, terms or review that supports the disposition. |
| Scope | The exact artifact identity it applies to. |

Translation does not erase an input's license. Generated code is traced back to its source closure. [Generated artifacts](licensing.md#generated-artifacts)

### Evidence

Provider qualification uses the existing model and adds no framework. [Evidence model](research/evidence-revisions.md) Six questions stay separate: historical evidence integrity, current applicability, behavioral assessment, technical admission, native-code trust, and rights. An answer to one is never an answer to another.

- Bind each observation to exact revisions and configurations, including source, dependency, compiler and build configuration identities.
- Preserve historical receipts. Never rewrite one to satisfy a later check.
- Identify source changes that affect applicability. `unchanged` and `requalified` are identity comparisons. They are necessary for applying an observation and are not new behavioral evidence.
- Require a new observation for requalification.
- Record unexecuted stages and unsupported behavior as such.
- State which effects an observation compared. An effect that was not compared is unqualified, not qualified.
- Keep Windows, Wine and Darwin observations distinct. Translating Wine preserves Wine's behavior.

## Composition walkthroughs

These are specification exercises over real repository mechanisms and retained evidence. None is a new integration experiment. Each separates implemented validation from proposed behavior.

### Composition A — Existing Forge MSVCRT

**Input.** `crt-term-exit.exe`, built from [`crt-termination.s`](../tests/fixtures/crt-termination.s). It registers handlers through `msvcrt.dll!_onexit` and terminates through `msvcrt.dll!exit`.

| Step | Mechanism | Provider-model reading |
| --- | --- | --- |
| Import identity | The PE reader relates each IAT slot to `msvcrt.dll` and its symbol. | Guest contracts in the legacy MSVCRT family. |
| Selection | `findService` matches the normalized DLL and exact name against `services`. | The only provider is Forge's native runtime. There is nothing to choose. |
| Admission | `validateEagerImports` accepts each slot because a binding exists. Recovery proves each `_onexit` argument and its registration origin. | Technical admission. |
| Binding | Call sites lower to `forge_rt_msvcrt_onexit`, `forge_rt_msvcrt_exit` and the generated dispatcher. | Callable target: native compatibility service. |
| State | Registration stores `{site, target}` in `WindowsProcessState::termination`. | One runtime occurrence. One termination domain. No image occurrence for the provider. |
| Termination request | The guest calls `exit`. | A guest termination request. |
| Termination procedures | `exit` pops and dispatches each handler under the pending invocation and tests the result after each. | Guest-visible termination procedures, before publication. |
| Publication | After the last handler returns, `exit` publishes `FORGE_RT_EXIT_PROCESS`. Generated callers propagate it and the invocation is retired. | The final terminal result. No guest code runs after it. |
| Retirement | Descriptors are released and the state is published. Close destroys the occurrence. Stored registrations are released without guest calls. | Host resource retirement. |

**Implemented validation:** every step. [Executable tests](../tests/integration/test_executable.py) · [Termination references](../tests/differential/fixtures/startup/termination/README.md)
**Data.** This input imports no CRT data cell. An input that does, such as `crt-argument-heap.exe` with `_acmdln`, `__initenv`, `_fmode` and `_commode`, binds each as provider-owned guest-visible storage through `crtDataExport`. [Fixture generator](../tests/fixtures/generate.py)
**Proposed behavior:** none. The architecture adds only names for what exists. No indirection, manifest or behavior change is introduced.

### Composition B — Preserved embedded runtime code

**Input.** The independent single-image EXE of RTP.2a. It embeds the separately compiled, pinned musl `strcmp` body, calls it on mutable image data, and imports only `kernel32.dll!ExitProcess`. [Guest specimen](research/runtime-leaf-qualification/strcmp_guest.c)

The musl body is reached by a direct call inside the image. Recovery validates it as a function start and translates its instructions. Nothing identifies it as `strcmp`, as musl or as a library routine, and nothing needs to. It has no import, no slot and no guest contract. Its state is the caller's memory. A provider registration would add an identity with no consumer and a recognition step that ordinary translation must not depend on.

**Implemented validation:** Forge lifting, native publication and execution on Darwin ARM64 at O0 and O2, exit status 42, at capture commit `f7ec588`. [Prefixed-NOP capture](research/runtime-leaf-qualification/prefixed-nop/capture.json)
**Limit:** that observation's applicability at the audited revision is `changed` after #49. It is historical evidence of feasibility. The specimen has not been requalified at `b9feb77`.
**Not established:** DLL-provider execution, cross-image binding, or general runtime compatibility.

### Composition C — Stateful runtime component

**Input.** The MinGW onexit-table family examined by RTP.1a and RTP.2b. It is a deferred candidate. This walkthrough does not promote it.

| Aspect | Finding |
| --- | --- |
| Exact runtime contract | The Windows x64 UCRT table contract: `_initialize_onexit_table`, `_register_onexit_function`, `_execute_onexit_table`, requested through `ucrtbase.dll` and `api-ms-win-crt-runtime-l1-1-0.dll`. It is not legacy `_onexit`, `atexit`, `_cexit` or `exit`. |
| Coherent ownership boundary | The three functions plus one allocation domain, one lock domain, the callback contract and a retirement contract. Selecting by symbol cannot establish this. |
| Dependencies | `calloc`, `realloc`, `free`, `_lock`, `_unlock`. The catalogue binds `calloc` and `free`. It has no `realloc`, `_lock` or `_unlock`, and none of the three table functions. An equal name does not establish the required allocation policy. |
| Guest storage requirements | The caller allocates `_onexit_table_t` under its producer ABI and may take its address. Canonical guest storage is authoritative unless every admitted caller is shown to use only the API bridge. |
| Callback and terminal effects | Callbacks have the exact type `int (__cdecl *)(void)`. A terminal callback outcome is a published result: dispatch must stop, no further guest callback may run, and the detached batch is released once. The source loop cannot do this. |
| Why unrestricted substitution is rejected | Windows executes registrations made during dispatch in the current drain. MinGW and Wine defer them. Two same-table nested cases fault on the measured Windows runtime and return normally in MinGW and Wine. |
| Remaining prerequisites for a narrower integration | A concrete consumer and its profile. An admitted retained callback identity for table callbacks. A domain-qualified allocate, grow and release path. A lock-domain decision. An effect-aware dispatch adaptation. A release path that runs no guest code. A decision on guest versus native-private table storage. |

**Implemented validation:** none in Forge. Host, Windows and Wine observations are retained research. [RTP.2b](research/runtime-stateful-qualification.md)
**Proposed behavior:** the selection rule rejects any composition that binds part of this family to one owner and part to another.

### Composition D — Multiple runtime occurrences

**Model.** `App.exe` imports `msvcrt.dll`. `Plugin.dll` is a guest image that statically embeds its own C runtime. This is a model. No such fixture exists.

| Concern | Occurrence R1: native legacy MSVCRT | Occurrence R2: runtime embedded in `Plugin.dll` |
| --- | --- | --- |
| Implementation | Forge's native adapters (form A). | Translated guest code of the plugin image (form B inside form C). |
| Why it is a separate occurrence | The original composition: `App.exe` resolves `msvcrt.dll`. | The original composition: the plugin carries its own runtime code and data. |
| Identity needed | None beyond today's single implied occurrence. | The plugin's image occurrence and its memory. An explicit identity is needed only if something must refer to R2 as a unit, such as a loader-controlled termination obligation. |
| Allocation | CRT policy and `heapUsage`. Core heap blocks. | The embedded allocator's own structures in guest memory, over whatever platform services it calls. |
| Error state | The `crtErrno` cell returned by `_errno`. | A location inside the plugin's own data or TLS. |
| Termination procedures | `TerminationRegistry`, dispatched by `exit` or `_cexit` before publication. | The embedded runtime's own tables. Draining them at process exit is a loader-controlled termination procedure. It would run before final publication under an admitted contract. It is not admitted today. |
| Windows last error | Shared platform thread cell. | The same cell. |

- **Implementation sharing differs from state sharing.** If a second plugin embedded the same runtime bytes, the two image occurrences would share immutable bytes and nothing else. Each has private writable backing, so each has its own heap, errno and exit table. Identical image content does not make them one occurrence.
- **Allocation isolation.** A block from R1 passed to R2's `free` is a cross-domain release. It is a defect of the guest program on Windows too. Forge neither repairs nor creates it.
- **No merge.** Recognizing the plugin's embedded `malloc` and rebinding it to R1's would merge two runtime domains the guest keeps apart. It is not done, whichever implementation is selected for R1.
- **Legitimate sharing.** If `Plugin.dll` instead imported `msvcrt.dll`, the original composition would give it and the application one CRT instance. They would share R1, and one allocation domain would be correct. Blocks, FILE objects and runtime handles can then cross between the two images.
- **No split by selection.** In that shared case, a configuration that selects one provider for `App.exe`'s `msvcrt.dll` imports and another for `Plugin.dll`'s would split R1. It is rejected as a composition conflict. Neither importer receives a private copy of the state.
- **Two native occurrences.** If the original composition required two native runtime families, `WindowsProcessState` would need its CRT members once per occurrence. No consumer exists. The split is not made now.

**Implemented validation:** exclusive writable backing per occurrence, for one image.
**Proposed behavior:** occurrence structure derived from the original composition, domain assignment in the plan, and rejection of mixed ownership, of merges and of selection-induced splits.
**Current blockers:** `ENTRY_DLL`. No multi-image composition. No DLL initialization roots or loader-controlled termination procedures. No platform heap or virtual-memory allocation services for an embedded allocator to call.

### Composition E — Explicit external provider

**Model.** A user supplies the pinned musl `strcmp` component DLL of RTP.1a through the [illustrative configuration](#illustrative-configuration). The artifact is real: Windows AMD64 PE32+, SHA-256 `01929d3988b7b497764a063405dec02cbda0fefe53fd60f4888ff69b12b78941`, one export `strcmp`, no imports, no automatic initialization roots. [External evidence](research/runtime-component-sourcing/external-evidence.json)

The structural checks are the same whichever requirement the artifact is selected for.

| Check | What is compared | Result for this artifact |
| --- | --- | --- |
| Artifact identity | The supplied bytes against the selection's digest. | Must match. A mismatch is a conflict, not a search for another file. |
| Module identity | The module name the importers spell against the selection's requirement. | Explicit: the selection names the module. |
| Guest architecture | Observed machine and format against the application's. | AMD64 PE32+. Compatible. This is not evidence of the export's calling convention. |
| Exports | Each imported symbol or ordinal against the artifact's export table, with function or data kind. | `strcmp` is present as a function. Any other symbol imported from that module is a missing export. |
| Dependencies | The artifact's own imports, resolved recursively. | None. |
| Roots | Entry point, TLS directory, exception records. | No initialization roots. |
| Capabilities | Multi-image binding. Instruction, control-flow and ABI admission of the reachable body. Any callbacks, FP state or loader events it needs. | Needs multi-image binding only. |
| Runtime occurrence and ownership | The occurrence the requirement belongs to in the original composition, and the state domains the exports touch. | A stateless leaf that declares that limited scope. It owns no domain, so it neither splits nor merges an occurrence. |
| Rights | Notices and disposition for the intended activity. | The musl notice is recorded. Distribution is assessed separately. |

The behavioral assessment depends on the requirement. Selecting the artifact does not decide what the application requires.

| Requirement | What the application requires | Assessment of this artifact | Outcome |
| --- | --- | --- | --- |
| `msvcrt.dll!strcmp` of the measured legacy runtime | The exact-return profile of RTP.2a's Contract A: the result is −1, 0 or 1. | **Incompatible.** The raw result differs from the Windows result in 64,797 of 65,590 retained cases. [RTP.2a decision](research/runtime-leaf-qualification.md#decision) | Rejected for this contract. An acceptance of unqualified behavior does not apply, because the evidence is a contradiction and not a gap. |
| `strings.dll!strcmp`, an application-private module, where the required contract is not yet established | Unknown. It is not inherited from the MSVCRT conclusion. The original `strings.dll`, where available, is the reference. Otherwise an explicit statement of the required contract is recorded. | None can be made. | Reported as an ambiguous requirement. Selecting the artifact does not resolve it. |
| `strings.dll!strcmp`, with a recorded sign-only contract | The sign of the unsigned-byte comparison of two NUL-terminated strings. | **Unqualified.** The source's sign agreement comes from host and source-level comparisons. As a provider image the artifact has not been executed through Forge, and its access order and fault behavior there are unobserved. | Admissible only with an explicit acceptance. Recorded as unqualified. |
| `strings.dll!strcmp`, with a recorded exact-return contract | The result is −1, 0 or 1. | **Incompatible**, by the same evidence as the first row. | Rejected for this contract. |

Two structural points apply to the first row as well. Selected for all of `msvcrt.dll`, the artifact fails on missing exports: the application's other `msvcrt.dll` imports have no export in a one-export DLL. Selected for `strcmp` alone, it would be a per-symbol override, which is deferred. [U6](#tradeoffs-and-recommended-resolutions)

**Implemented validation:** PE inspection of machine, imports and exports through `forge inspect`. Search-order and ambiguity reporting. The behavioral evidence is retained research, not a Forge admission result.
**Proposed behavior:** every check in the first table as a composition validation, and the three-way behavioral assessment.
**Exact current execution blockers:** `validateEntry` rejects a DLL with `ENTRY_DLL`. A recovered group borrows one analyzed image. The artifact describes one image at one base. Registration accepts one artifact per process. No provider selection input exists. Import slots bind only to the catalogue or the five CRT cells.

### Composition F — Contradictory selection

Each row is a deterministic rejection before publication. None triggers a fallback.

| Contradiction | Rejection | Implemented or proposed |
| --- | --- | --- |
| Wrong guest architecture | The artifact's machine differs from the requirement's. The real ARM64 PE that exports `strcmp` (SHA-256 `959e6c45ed6a02c1016d16ce284be6bda999f782467200dc8e0024aa11e31f92`) cannot satisfy an x64 requirement. | **Implemented** as inspection: an incompatible file in the winning directory is reported as `incompatible`. **Proposed** as a provider rejection. |
| Missing export | A required symbol or ordinal is absent from the selected artifact, or it is present with the wrong kind: a function where data is required, or the reverse. | **Proposed.** Inspection reads exports. It does not bind them. |
| Incompatible ABI | The required calling convention or layout differs from what the provider offers. A matching machine field and export name do not settle this. | **Implemented** for native adapters: the catalogue rejects unsupported value types and conventions. **Proposed** for guest exports. |
| Conflicting state owners | Two selections claim one domain, or a coherent family is split across incompatible owners. | **Accepted design (INT2-D07).** RTP.2b's metadata validator models the rule. It is research material, not a resolver. [Modeled cases](research/runtime-stateful-qualification/composition-results.json) |
| Selections that split a shared state domain | Two importers share one domain in the original composition, and configuration selects incompatible owners for it. | **Accepted design (INT2-D07).** Composition conflict. No state is duplicated. Different implementations for disjoint closures within the occurrence are permitted. |
| Unsatisfied required capability | The provider needs a capability Forge lacks: DLL lifting, a callback signature, FP state, a loader event. | **Implemented** for each individual gate, for example `ENTRY_DLL` and `unsupportedType`. **Proposed** as a composition diagnostic that names provider and capability together. |
| Demonstrated behavioral incompatibility | Retained evidence contradicts the required contract. Raw musl `strcmp` selected for the exact-return legacy MSVCRT profile is the example. | **Proposed.** Rejected for that contract. An acceptance of unqualified behavior cannot override it. |
| Unqualified behavior without acceptance | The evidence is insufficient and the configuration records no acceptance. | **Proposed.** Rejected, with the missing evidence named. |
| Explicit selection cannot satisfy the observed contract | The selected provider fails any check above. | **Proposed.** The conflict is reported with the observed requirement and the selection. No other implementation is tried. |
| Untrusted native adapter | Externally supplied native code without an explicit trust decision for that artifact. An acceptance of unqualified behavior is not a trust decision. | **Proposed.** No external native adapter can be composed into a managed process today. |

## Initial implementation boundary

**Accepted design (INT2-D07).** The first bounded production candidate is one
EXE plus one import-, entry- and TLS-free guest provider, with explicit function
and data bindings: one process, one authoritative address space, two image
occurrences and one managed chain. Its
[consumer-specific prerequisites](#accepted-frozen-two-image-boundary)
supersede the earlier blanket MEM.4 prerequisite for this pair throughout this
document. Current production still rejects the additional image. Actual
stack/probe/startup requirements remain prerequisites of consumers that need
them; the broader memory roadmap is unchanged.

The sequence follows the order the evidence supports.

1. Preserve the native service catalogue and every current behavior. Existing fixtures and references are the regression baseline.
2. Introduce only the identity and composition concepts this consumer needs: image content, image occurrence, the callable or data target of each imported requirement, and artifact identity in the plan. Profile, family, runtime occurrence and domain identities stay implicit.
3. Enable one bounded additional guest image.
4. Support explicitly required function and data bindings. No ordinal-only, forwarder or API-set resolution.
5. Preserve process, image and runtime ownership. One `LoadedProcess`, one artifact, one registration.
6. Qualify establishment, host acquisition rollback and retirement for the admitted subset.
7. Execute the original application entry path against the composition.

### The first additional image

The first image should be a small original, purpose-built, permissively licensed test provider, not a CRT. A CRT brings initialization, TLS, heap, locale and stream dependencies that would hide the binding and identity defects this slice exists to expose. The RTP.2 candidates are rejected or deferred and are not used to justify a framework.

**Proposed fixture: `provider-pair`.** Two SDK-free assembly sources under `tests/fixtures/`, Forge-authored under the project license, built by the existing generator, which already links DLLs with `lld-link`. [Fixture generator](../tests/fixtures/generate.py) RTP.4a.0 authored the fixture and captured its Windows and Wine references. Its sources, its exact exit statuses and output, and its retained results are authoritative where they refine the outline below. In particular, the application writes its observations before each check decides the exit status, and its controls include a function-address decoy. Forge support remains pending. [Application](../tests/fixtures/provider-app.s) · [Provider](../tests/fixtures/provider.s) · [Reference qualification](research/multi-image-reference-qualification.md)

| Element | Content |
| --- | --- |
| `ForgeProvider.dll` | No entry point. No imports. Preferred base equal to the application's. |
| `provider_total` | A writable exported DWORD in provider data. |
| `provider_total_ref` | An initialized eight-byte pointer in provider data whose value is the address of `provider_total`. It is not formed by code. It requires one genuine `IMAGE_REL_BASED_DIR64` base relocation. |
| `provider_add(value)` | Loads the pointer from `provider_total_ref`, adds `value` through it and returns the sum. The provider's write therefore depends on the relocated pointer. |
| `provider_ref()` | Returns the pointer value loaded from `provider_total_ref`. |
| `provider_self()` | Returns the address of `provider_add`, formed RIP-relative. |
| `provider-app.exe` | Linked at the shared preferred base and not relocatable. Imports the three functions and the data export. |

The application performs these steps and exits through `ExitProcess`. Each failed check exits with its own nonzero code. The expected successful exit status is 42.

1. Compare `provider_ref()` with the value in its `provider_total` import slot. The relocated pointer and the slot must name the same storage.
2. Compare the value in its `provider_add` import slot with `provider_self()`.
3. Report the three observed addresses through the existing standard-output service, so a harness can record them.
4. Store 40 to `provider_total` directly through the data slot.
5. Call `provider_add(2)` and require the returned sum to be 42.
6. Read `provider_total` directly through the data slot and require 42.
7. Exit with the value read.

The address checks precede the first write, so an unrelocated pointer is detected before anything is written through it.

| Defect | How the fixture exposes it |
| --- | --- |
| **State duplication** | A provider copy and an importer copy of `provider_total` yield 40 or 2 at steps 5 and 6, not 42. |
| **Missing relocation** | `provider_total_ref` still holds the preferred-base address. Step 1 fails. |
| **Incorrect relocation** | The pointer holds another address. Step 1 fails. |
| **Duplicate relocation** | The delta is applied twice. Step 1 fails. |
| **Unrelocated or misplaced code** | RIP-relative code alone would pass at any base. It does not establish relocation processing. Steps 1 and 5 depend on the relocated data pointer instead. |
| **Missing image-qualified targets, wrong guest context across images** | The cross-image call at step 5. |
| **Fabricated or native-derived function address** | Step 2. |

### What the reference and Forge tests must establish

| Requirement | Windows and Wine reference | Forge |
| --- | --- | --- |
| **A deterministic requirement to rebase** | Both PE headers carry the same preferred base, their image ranges overlap, and the application is not relocatable. The provider therefore cannot load at its preferred base under any loader. Checked from the PE headers before the run. | The same header check. The plan must place the provider at a disjoint guest base. |
| **The actual selected guest bases** | The harness subtracts each export's RVA, read from the provider PE, from the addresses the application reports. All three must give one base that differs from the preferred base. The receipt records it. Bases are recorded per environment and are not compared across environments. | The plan's selected bases appear in diagnostics. The reported addresses must equal the selected provider base plus each RVA. |
| **Presence of the relocation** | PE inspection of the provider: a `IMAGE_REL_BASED_DIR64` entry at the RVA of `provider_total_ref`, whose file value is the preferred base plus the RVA of `provider_total`. | The same inspection, through `forge inspect`. |
| **Application of the relocation, exactly once** | Step 1 passes. | Step 1 passes at baseline and at O2. |
| **Correct relocated pointer identity** | The reported pointer equals the reported address of `provider_total`. | The same, and both equal the selected base plus the export RVA. |
| **Shared mutable storage** | Steps 4 to 6: a direct write, an update through the relocated pointer, a direct read. | The same. |
| **Correct observable execution results** | Exit status 42 and the reported addresses, with separate Windows and Wine receipts, following the [whole-executable test design](../tests/differential/README.md). | Exit status 42 and matching relations between reported addresses, at baseline and at O2. |

**Negative controls.**

- A conflicting-base provider with stripped relocations. It cannot be placed. Forge must reject the composition before publication. The references record the loader's refusal.
- A sensitivity control: a provider whose `provider_total_ref` refers to a private decoy object. It must fail step 1 with that step's exit code on Windows, on Wine and through Forge. This shows the pointer check discriminates. A second sensitivity control returns another valid provider function from `provider_self` and must fail step 2 with that step's exit code.
- A provider without a required export.
- An ARM64 provider.
- A provider with an entry point, a TLS directory or an import, none of which the first slice admits.
- A slot whose backing a writable guest mapping aliases.
- A late registration failure followed by a successful retry on the same process handle.

The two sensitivity controls differ from the others. Each is a structurally valid guest program inside the admitted profile. Forge must translate and execute it, and it must report its intended behavioral failure through its own exit status. A translation or registration rejection of a sensitivity control is a defect, not a pass. Every other control is an admission or registration rejection control: it must fail before publication, or leave the process `Created`, with a diagnostic that identifies the image and slot. A late registration failure followed by a successful retry belongs to this second kind.

**Excluded from the first slice.** DLL entry points and attach or detach roots. Loader-controlled termination procedures. TLS. Provider imports and transitive providers. Cross-image callbacks and indirect cross-image calls. Forwarders, ordinal-only imports and API sets. Any CRT. Any provider selection input: the pair is located by the existing dependency inspection.

A second slice qualifies DLL initialization and termination separately. It waits for the Windows reference on attach order, attach failure, detach and loader cleanup. [Initialization outcomes](#initialization-outcomes)

### Interfaces that stay internal

These stay private to the compiler or to managed process composition until a second genuine consumer establishes their generality: the plan's in-memory representation, the image-qualified function and data identity used by recovery, the per-requirement target record, the image table of the new artifact version beyond what the runtime must read, and any occurrence or domain identifier. No public provider API, manifest format or registration entry point is part of this slice.

## Architectural decision register

### Accepted maintainer direction

A1–A11 in [accepted direction](#accepted-direction) are not proposals of this document and need no further approval here.

<a id="proposed-decisions"></a>

### Decision scope after INT.2 acceptance

The P1–P12 entries preserve RTP.3's alternatives, rationale and provenance.
Only the coherent-domain relationships and frozen-pair requirements stated in
the [accepted INT2-D07 amendment](#int2-accepted-provider-and-frozen-composition-amendment)
are normative. P12's first-pair direction is updated to that boundary below.
All remaining P-decision scope still requires maintainer approval; D07 does not
accept RTP.3's entire register or authorize the proposed general resolver,
selection input, native adapter, loader lifecycle or later profile machinery.

**P1. Provider selection granularity.**
- *Direction:* the state domain is the unit of selection. A single operation is selectable only if it passes the stateless test. A guest image is selected whole. A selection applies to a runtime occurrence as the original composition defines it.
- *Evidence:* RTP.2b's ownership closure. RTP.2a's retained `crtStrcmp`.
- *Alternatives:* selection per import name. Selection per whole library only. Selection per importer.
- *Why not:* per-name selection splits allocator and table families across owners. Whole-library-only selection forbids keeping a Forge leaf where reuse has no benefit (A5). Per-importer selection would let configuration split state that importers share.
- *Consequences:* a composition validator must know each operation's domains and each occurrence's importers.

**P2. Runtime occurrence identity.**
- *Direction:* runtime occurrence identity is independent of provider implementation, provider artifact, image content, image occurrence, state domain and selection scope. The occurrence structure is derived from the original composition. An explicit identifier is materialized only when a concrete consumer needs it to preserve binding, sharing or lifecycle semantics. Guest-owned state stays implicit where ordinary image and memory identity are sufficient. The rule is the same for native and guest-owned occurrences.
- *Evidence:* `WindowsProcessState` holds exactly one CRT occurrence. Composition D.
- *Alternatives:* introduce occurrence identifiers in the runtime now. Key state by DLL name. Restrict identifiers to native providers.
- *Why not:* an identifier with one value has no consumer. DLL names do not identify state owners. A categorical restriction would fail the first guest-owned occurrence that two images share or that carries a loader obligation.
- *Consequences:* the first composition that needs to tell two occurrences apart introduces the identifier, in whichever form that consumer requires.

**P3. State and allocation-domain ownership.**
- *Direction:* one authoritative owner per mutable object and release obligation. Core owns backing and mappings. A runtime occurrence owns policy and objects. Mixed ownership needs a qualified transfer contract. State is never silently duplicated, and independently owned domains are never merged.
- *Evidence:* the current CRT heap split. RTP.2b's allocation-domain finding.
- *Alternatives:* a core-level domain registry. A process-wide shared CRT heap for all providers. Private state per importer on request.
- *Why not:* a registry is speculative before MEM.2a. A shared heap merges domains the guest keeps apart. Private state per importer splits domains the guest shares.
- *Consequences:* MEM.2a must allow allocations whose policy owner is outside core. It already plans to. Splitting a shared occurrence would be a compatibility transformation with its own qualification. None is specified.

**P4. Binding authority.**
- *Direction:* every imported callable requirement resolves to one of four callable targets, and every imported data requirement to one of three data targets. `ServiceBinding` stays the sole native service signature authority. A translated guest export binds by image occurrence and RVA with no invented native signature. PE import and export identities, slot ownership and stability validation, and the eager-import publication gate are unchanged.
- *Evidence:* the runtime architecture's rule against a second signature registry. The existing separate treatment of function slots and CRT data slots. The explicit-catalogue overload that already serves external native adapters at function level.
- *Alternatives:* one target list for functions and data. A provider manifest that carries signatures. A native signature for every guest export.
- *Why not:* a data requirement has no callable target, and the existing CRT cells already fall outside a callable-only list. The other two create a second source of truth for an ABI.
- *Consequences:* recovery needs image-qualified callable and data identities. No production variant, enumeration, ABI structure or catalogue extension is required until RTP.4a specifies one.

**P5. Guest-visible data identity.**
- *Direction:* exported mutable data has one authoritative guest storage identity. It is either guest-image storage at an image occurrence and RVA, or provider-owned guest-visible storage such as the existing CRT cells. Every importer's slot, every alias and every relocated pointer inside the image refer to that storage. No native mirror. `crtDataExport` behavior is unchanged.
- *Evidence:* the five MSVCRT cells. RTP.1's mutable-cell root rule.
- *Alternatives:* accessor functions in place of cells. Per-importer copies synchronized at call boundaries.
- *Why not:* direct guest reads and writes bypass both.
- *Consequences:* the `provider-pair` fixture tests this through three access paths: an importer's slot, a relocated pointer and a direct read.

**P6. Native adapter trust.**
- *Direction:* externally supplied native code needs an explicit trust decision that names the artifact. Trust is independent of admission and of behavioral assessment. No generic plugin loader.
- *Evidence:* native adapters execute with host-process privileges. Guest-memory checks do not sandbox them.
- *Alternatives:* treat a catalogue-valid adapter as trusted. Sandbox native adapters.
- *Why not:* a valid signature says nothing about what the code does. Sandboxing is a separate project with no consumer.
- *Consequences:* form D for managed executables stays unavailable until a consumer and a trust input exist.

**P7. Platform profiles and versioning.**
- *Direction:* a profile is a named set of the seven dimensions, independent of CRT family and provider identity. Implementations are shared where equivalence is established. Variants are explicit and selected in the plan. The first profile value appears with its first consumer.
- *Evidence:* A8. RTP.1a's separation of runtime versions from Windows versions.
- *Alternatives:* one implementation set per Windows release. A runtime switch on reported version.
- *Why not:* the first multiplies maintenance without evidence of difference. The second hides selection from the plan.
- *Consequences:* no version catalogue is created now. API-set resolution waits for an input that needs it.

**P8. Explicit external-provider selection.**
- *Direction:* an explicit selection names a requirement and an artifact by digest. It requests an implementation and takes precedence within its scope. It cannot change an observed ABI, drop a dependency, split a shared runtime occurrence or merge independent ones. It does not establish what behavior the application requires. Failure is reported and never falls back. Unqualified behavior needs an explicit acceptance and stays labeled. Demonstrated incompatibility is rejected and cannot be accepted.
- *Evidence:* A6 and A7. RTP.1a's provider walkthrough. RTP.2a's `strcmp` result.
- *Alternatives:* search-order selection. Fallback to a default when an explicit choice fails. A per-importer scope that creates private occurrences. An acceptance that covers any behavioral status.
- *Why not:* the first two make the result depend on something the user did not state. The third changes the application's state-sharing semantics on the strength of an implementation preference. The fourth turns a known contradiction into an apparent equivalence.
- *Consequences:* the configuration input is specified with Blueprint integration, not here. Conflicting selections are reported as composition conflicts.

**P9. Initialization, termination and retirement.**
- *Direction:* no guest code during registration. Guest initialization roots run inside the admitted run, before the original entry, in plan-resolved order. Guest-visible termination procedures, including future loader-controlled ones, run under an admitted contract before the final terminal result is published. A published terminal result ends guest execution, with no exception. Host resource retirement runs no guest code. A reported initialization failure is distinct from a host rollback, a guest fault, an unsupported outcome and a guest-requested termination. No generic lifecycle dispatcher and no new execution-result type.
- *Evidence:* the current registration and close contracts. `checkPendingExecution`. CRT `exit` dispatching its handlers before it publishes. EXEC.1's transition matrix. RTP.2b's retirement finding.
- *Alternatives:* run DLL initialization during registration. Run guest termination procedures after a returned or exited result. Classify every initialization failure as a fault. A runtime dispatcher that enumerates providers.
- *Why not:* registration has no admitted invocation and holds the lifecycle lock. Guest execution after publication contradicts the EXEC contract. A routine that returns a failure value has not faulted. A dispatcher duplicates what the plan already resolved.
- *Consequences:* attach order, attach failure, detach and loader cleanup need a Windows reference before the second RTP.4a slice. The native stream drain stays host cleanup and is not a precedent for guest execution.

**P10. Compilation-plan representation.**
- *Direction:* one immutable plan per compilation. One resolved composition yields one native artifact, and one process registers one artifact. Multi-image data arrives in a new artifact version. Each fact has one authoritative home among plan, artifact, provenance metadata, lockfile and live state.
- *Evidence:* the current one-artifact registration with all-or-nothing rollback. The versioned descriptor rule.
- *Alternatives:* register one artifact per image in a process.
- *Why not:* several registrations need cross-artifact binding at run time, a partial-registration state and a base assignment that no single artifact owns. The reuse it might offer does not depend on it: separately cached compilation results can feed one composed artifact.
- *Consequences:* the exact artifact representation and versioning are RTP.4a specification work. Compilation caching is a later optimization with its own evidence.

**P11. Qualification and provenance.**
- *Direction:* five separate assessments. Behavioral assessment has three outcomes per contract: qualified, unqualified and incompatible. An acceptance covers unqualified behavior only. A rights disposition has activity, disposition, basis and scope. The existing evidence model applies with no competing framework. A qualification record states the effects it compared.
- *Evidence:* RTP.2a's `fmax` and `strcmp` counterexamples. The #51 model. The audited applicability result for the musl specimen.
- *Alternatives:* a single "qualified" flag per provider. Two outcomes, qualified and unqualified. A provider-specific evidence format.
- *Why not:* one flag conflates five questions. Two outcomes cannot tell missing evidence from contradicting evidence. A second format divides the evidence.
- *Consequences:* a provider's qualification is tied to exact revisions and goes stale visibly. Historical integrity, applicability, behavioral assessment, admission, trust and rights are reported separately.

**P12. Initial implementation scope — accepted only for the frozen first pair (INT2-D07).**

- *Direction:* the first RTP.4a candidate is one EXE plus one purpose-built import-, entry- and TLS-free provider image with function and data bindings, using the `provider-pair` fixture. The fixture contains a relocation-dependent pointer and a deterministic need to rebase. No CRT, selection input, initialization roots or loader-controlled termination is admitted in this slice. The [actual consumer-specific prerequisites](#accepted-frozen-two-image-boundary) replace the earlier blanket MEM.4 dependency only for this pair; implementation and target qualification remain outstanding.
- *Evidence:* RTP.2a and RTP.2b produced no adoptable candidate. The existing generator already builds DLL fixtures.
- *Alternatives:* start with the MinGW table family. Start with a complete open-source CRT. Start with a selection framework. A fixture with RIP-relative code only.
- *Why not:* the first is deferred by its own qualification. The second hides binding defects behind unrelated dependencies. The third has no consumer. The fourth passes without any base-relocation processing.
- *Consequences:* the first slice proves identity, relocation and ownership and deliberately proves little compatibility.

### Tradeoffs and recommended resolutions

Each row preserves a recommended resolution for maintainer review, except the
bounded first-pair portions of U1, U3 and U5, which now record INT2-D07.

| # | Question | Recommended resolution | Status |
| --- | --- | --- | --- |
| U1 | One artifact, or several artifacts per process? | One resolved composition produces one native artifact and one process registration. This is the initial implementation direction. Separately cached compilation results remain possible later and do not require several independently registered runtime artifacts. | Accepted direction for the frozen pair under INT2-D07; wider composition scope remains proposed. The exact artifact representation and versioning remain RTP.4a specification work. |
| U2 | How is a failed guest initialization classified, and what cleanup follows? | Apply the [initialization outcomes](#initialization-outcomes): a reported failure is not a fault, and host rollback is not loader cleanup. The exact guest-visible attach-failure and cleanup behavior depends on Windows reference evidence. | Deferred to the reference-qualified second RTP.4a slice. |
| U3 | When must two function addresses be equal? | Preserve guest-observable equality where the resolved target identity and the selected contract require it. | Accepted for the frozen pair's exact named bindings and relocation identity under INT2-D07. API-set, forwarder and native alias resolution remain unimplemented and unspecified until an input needs them. |
| U4 | May an unqualified provider be used? | Keep an explicit acceptance route for insufficiently qualified alternatives, within the [acceptance limits](#acceptance-of-unqualified-behavior). Demonstrated incompatibility stays distinct and is rejected. Distribution rights need their own assessment. | Recommended. |
| U5 | May the `provider-pair` fixture and its references be prepared before MEM.4 completes? | Reference-only preparation already completed in RTP.4a.0 without enabling production DLL lifting or weakening admission. INT2-D07 now replaces the original blanket MEM.4 implementation prerequisite for the frozen pair with its actual memory, ownership and execution obligations. The historical separation of reference preparation from production qualification remains. | Accepted only within the [frozen-pair boundary](#accepted-frozen-two-image-boundary). All required target observations remain outstanding. |
| U6 | Is a per-symbol override of a guest image's export supported? | No production implementation until a concrete consumer demonstrates the need. Any future override must preserve the complete semantic and state-ownership closure. | Deferred. |
| U7 | Where does domain knowledge for native services live? | Alongside the existing binding authority, when an actual consumer requires it. No second service catalogue and no unused metadata structure. | Deferred to that consumer. |

## Staged implementation roadmap

The foundational sequence is preserved: **MEM.1b → MEM.2a → MEM.2b → MEM.3 → MEM.4.** At the audited revision MEM.1a is the accepted specification and MEM.1b.1 is merged. The rest of MEM.1b and MEM.2a through MEM.4 are pending. EXEC.1 and EXEC.2a are complete as research and qualification. CONC.1 is complete as research. These are the historical memory-track milestones; INT2-D07 neither reorders them nor makes the entire sequence a prerequisite of the frozen pair.

**Provider sequence within the accepted first-pair boundary.** Implementation
tasks are future work; later composition scopes remain proposed.

1. Apply accepted INT2-D07; obtain separate approval for any additional RTP.3 scope required by a later consumer.
2. Prepare the `provider-pair` fixture and capture independent Windows and Wine references. Reference-only. Done by RTP.4a.0. [Report](research/multi-image-reference-qualification.md)
3. Establish and qualify the frozen pair's actual memory, ownership and execution prerequisites.
4. Specify the bounded RTP.4a implementation.
5. Implement and qualify the first EXE-plus-DLL composition.
6. Qualify a separate DLL initialization and termination slice.
7. Proceed toward actual runtime preservation.

Step 2 is retained reference-only work, as recorded in
[U5](#tradeoffs-and-recommended-resolutions). Steps 3–5 use the accepted
[frozen-pair prerequisites](#accepted-frozen-two-image-boundary), with no blanket
MEM.4 dependency. Step 6 remains outside that acceptance and requires its actual
startup/stack/probe support and independent lifecycle evidence before admission.
RTP.2c remains conditional on an accepted provider that requires reproducible
packaging.

### Provider requirements mapped to existing work

| Existing work | What providers need from it |
| --- | --- |
| MEM.2a | Several image-typed allocations per address space. Allocations whose policy owner is outside core. |
| MEM.2b | Service summaries for callback, mapping mutation, blocking and retention. Scoped borrows that end before re-entry and do not exceed the semantic read extent. |
| MEM.3, MEM.4 | Stack probes and unwind-free recovery through ordinary instruction recovery where preserved embedded startup actually requires them. No blanket gate for the frozen D07 pair; no stack assumption a later runtime cannot meet. |
| EXEC | Terminal publication and propagation unchanged: no guest execution after a published result. An image-qualified site identity through a versioned diagnostic. An XMM and FP state boundary only for a justified FP consumer. No new execution-result type. |
| CONC qualification | Guest-thread-scoped runtime state. Retirement while another thread runs a provider callback. Lock-domain identity. All later. |

### Follow-up tasks

Task identifiers that do not already exist are proposals.

| Task | Concrete consumer | Prerequisites | Smallest reviewable scope | Acceptance criteria | Negative controls | Architectural risk | Intentionally excluded |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Provider-pair fixture and references** (reference-only; completed as RTP.4a.0) | RTP.4a. | Historical prerequisite: approval of P12 and U5. | The two fixture sources and their generator entries. PE-inspection assertions for the shared preferred base and the `DIR64` relocation. Windows and Wine receipts. An assertion that Forge still rejects the provider with `ENTRY_DLL` and does not publish the application. | Exit status 42 and consistent reported addresses on Windows and on Wine, with separate receipts. The stripped-relocation and decoy-pointer controls behave as specified on both. No production compiler or runtime file changes. Existing suites and gates unchanged. | Stripped relocations at the conflicting base. Decoy `provider_total_ref`. | A fixture encoding that the later implementation cannot meet. | DLL lifting. Any admission, publication or runtime change. The reference task itself changed no RTP.4a implementation prerequisites; the later INT2-D07 decision supplies the scoped replacement. |
| **RTP.4a — specification** | The frozen `provider-pair` composition. | Accepted INT2-D07 boundary and stable applicable memory ownership contracts; separate approval for any additional RTP.3 choice the specification needs. | A specification PR for the artifact version, image-qualified recovery, callable and data target representation, and registration changes. | Each fact in the [resolved plan](#resolved-compilation-plan) has one representation. One artifact, one registration. Existing descriptor versions unaffected. | — | A representation that cannot express two occurrences of one image content. | Implementation. Initialization roots. |
| **RTP.4a — first EXE-plus-DLL composition** | The frozen `provider-pair` composition. | The RTP.4a specification and the [accepted consumer-specific prerequisites](#accepted-frozen-two-image-boundary); no blanket MEM.4 dependency. | The implementation of slice one: one EXE and one import-, entry- and TLS-free provider. | The original entry executes. Every row of the [test requirements](#what-the-reference-and-forge-tests-must-establish) holds at baseline and O2. Host acquisition rollback and retry on registration failure. Existing suites unchanged. | All fixture negative controls. | Duplicate state. Missing or doubled relocation. Stale callable addresses. Image-ambiguous diagnostics. | Selection input. CRT providers. Cross-image callbacks. Forwarders, ordinals, API sets. Dynamic loading. Initialization roots, TLS and loader-controlled termination. |
| **RTP.4a — DLL initialization and termination slice** | A `provider-pair` variant with a DLL entry. | The first composition. A Windows reference for attach order, attach failure, detach and loader cleanup. | One DLL entry root with success and reported-failure variants, and the loader-controlled termination procedure the reference requires. | Each [initialization outcome](#initialization-outcomes) is observed and classified as specified. Termination procedures run before final publication. No guest code runs after a published result. | A routine that faults. A routine that requests process termination. A routine that returns failure. A termination procedure reached after a fault must not run. | Running guest code after publication. Treating host rollback as loader cleanup. | TLS callbacks. Thread attach and detach. Dynamic loading. General loader support. A generic lifecycle dispatcher. New execution-result types. |
| **RTP.4b — Original runtime preservation** | One licensed application whose runtime is embedded or app-local. | For an embedded runtime: MEM.4 and the instruction coverage the input needs. For an app-local runtime image: RTP.4a. In both cases the platform, callback and exception capabilities that application needs, and a rights disposition for the fixture. | Embedded runtime first, since it needs no multi-image support. An app-local runtime image second. | The same original startup and observations as the reference. Heap, data and TLS ownership preserved. The original sharing and isolation between images preserved. Per-stage receipts with the first concrete blocker. | A build with a recognized routine rebound, to show the mixed-ownership rejection. | Broadening into unbounded Windows compatibility. Inheriting Wine differences silently. | Any substitution of the original runtime. Distribution. |
| **RTP.2c — Conditional provider build reproducibility** | An accepted provider that requires reproducible packaging. **None exists.** | Such a provider, with its behavioral assessment and rights disposition established. | Not scheduled. | Two clean builds with explained differences. Import, export, data and root inventories. Notices. An update rehearsal. No downloads in ordinary builds. | A changed toolchain or header input must change the artifact identity. | Presenting a leaf subset as a full runtime. | Packaging a rejected or deferred RTP.2 candidate. |
| **RTP.5 — Optional guest-aware IR feasibility** | The same small component as native source, PE and guest-aware IR. | A precise access and effect contract after MEM.2b. | A comparison experiment. | An identified benefit over PE translation, or a recorded rejection. Baseline and O2 evidence. | Unsupported intrinsics, exception handling and undefined-behavior assumptions are rejected. | Optimizer assumptions that invalidate guest semantics. | A production IR frontend. |
| **Blueprint integration** | The first application that needs an explicit selection or exclusion. | RTP.4a. A CLI design under the design guide. | A specification of the input and lockfile, then the parser and its conflict diagnostics. | Every row of [difficult cases](#behavior-in-difficult-cases) has a test. Inputs that need no override still need no Blueprint. | Contradictory selections. Selections that split a shared occurrence. Digest mismatch. Unqualified provider without acceptance. Acceptance of a demonstrated incompatibility. | Duplicating ABI or platform definitions in configuration. Letting scope define state sharing. | A registry, downloader or package manager. Semantic overrides. |
| **Platform profile introduction** | The first input that imports through an API set, or needs a second behavior of one service. | That input and a Windows reference for the difference. | One named profile value and one resolution table or variant. | The plan records the profile and the resolution's provenance. Existing inputs are unaffected. | An API-set name with no mapping stays `unresolved_contract`. | A version catalogue without consumers. | Version reporting beyond what the input reads. |

No other task is justified by this specification. No RTP.2c work is manufactured.

## Memory and Resource Safety

This document changes no memory, lifetime or access behavior. The following
states how the architecture preserves existing guarantees; accepted first-pair
requirements remain unimplemented and unqualified where indicated.

| Area | Owner and borrowers | Why the architecture is sound | Evidence and limits |
| --- | --- | --- | --- |
| **Ownership** | Core owns reservations, backing lifetimes and mappings. Each image occurrence owns its writable backing. Each runtime occurrence owns its policy and objects. | The selection rule gives every mutable object and release obligation one owner. A selection cannot split a shared state domain or merge independent ones. Providers get no mapping registry. Exported data has one storage identity. | Current for one image and one native CRT occurrence. Frozen-pair ownership is accepted design under INT2-D07; its target implementation and qualification remain outstanding. |
| **Borrow lifetimes** | Services borrow guest memory through checked copies and the instruction-scoped resolver. | A provider uses only the existing access authority. A retained guest address is a value with no authority. A native pointer never outlives its scope. | Scoped contiguous borrows are planned for MEM.2b and are not relied on here. |
| **Callback transitions** | A callback borrows the current managed invocation. The dispatcher belongs to the compiled call site. | Borrows and low-level locks end before guest entry. The callback reacquires the current view. Targets are matched against proved sets. | Current for same-image initializer and termination callbacks. Cross-image and arbitrary-signature callbacks are excluded. |
| **Failure rollback** | The staged occurrence owns every registration-time acquisition. | Composition validation completes at compile time. Registration stays all-or-nothing, and a failed candidate is destroyed whole. That is host acquisition rollback. It is distinct from guest-visible loader cleanup, and it cannot undo guest initialization effects. A reported initialization failure, a guest fault, an unsupported outcome and a guest-requested termination are separate guest outcomes. | Current for registration. The retry-after-late-failure path is tested for one image and is a required negative control for RTP.4a. Guest initialization outcomes are unexercised and wait for a Windows reference. |
| **Termination and retirement** | Core publishes one terminal result and retires the invocation. Close retires mappings and thread records before owners destroy storage. | Guest-visible termination procedures run before the final result is published. No guest code runs after it: publication ends guest execution, the invocation is retired, and only host cleanup continues. Host retirement runs no guest code. A provider must be able to release everything it owns without a guest callback. | Current for `ExitProcess`, CRT `exit`, `_cexit`, faults, the native stream drain and close. Loader-controlled termination procedures, retirement with an outstanding detached batch, and retirement under concurrency are unqualified. |

No guest address is converted to a native pointer by anything specified here, no production source changes, and no admission or publication gate is weakened.

<a id="int2-proposed-provider-and-frozen-composition-amendment"></a>
<a id="int2-provider-and-frozen-composition-amendment"></a>

## INT.2 accepted provider and frozen composition amendment

**Accepted contract: INT2-D07; INT-R007/R020.** The maintainer approved the
coherent state-domain relationships and frozen first-pair boundary below on
**2026-12-09 (EST)** in the
[explicit approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
The [INT.2 decision register](research/architecture-integration/int2/decision-register.md)
records its conditions and remaining obligations. This supersedes the earlier
occurrence-wide cardinality proposal with the domain-level rule motivated by A4
and Component selection, and supersedes the blanket MEM.4 prerequisite only for
the frozen pair. The
[reviewed earlier wording](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/runtime-provider-architecture.md)
preserves those proposals, P12/U5 rationale and their provenance. The other
P-decision scopes remain proposed. Snapshot-representation and pending-result-
loop corrections remain factual corrections, not new provider behavior.

| Concept | Authoritative relationship |
| --- | --- |
| Provider implementation | Algorithm/adapter or translated guest implementation satisfying an exact contract; code identity is not state-sharing identity |
| Provider selection | Compile-time choice for a contract/domain and its compatible closure; cannot split or merge original guest state domains |
| Provider instance | Concrete initialized state/lifetime only where a consumer requires it; stateless services need no allocated instance |
| Runtime occurrence | Guest-required grouping/sharing of runtime state, determined from the original composition; may contain independent domains/services |
| Guest-visible state domain | Coherent mutable object/effect/release closure, with one semantic owner; all operations touching it use that owner or an explicit qualified transfer/borrow |
| Guest process/thread | Existing core/EXEC identities; provider occurrence is neither a process nor a thread, and provider TLS payload ownership does not allocate thread identity |
| Imported callable | One admitted guest target or existing catalogue-described native service, with origin, ABI/effects and guest-visible address |
| Imported data | One authoritative guest cell/range; every import/relocated alias observes that storage, never an independently mutable native mirror |
| Initialization | Managed composition stages native owners privately; guest initialization, when admitted, runs on the EXEC-authorized chain, never during locked registration |
| Finishing and retirement | Provider fulfills permitted native finishing through retained resource dependencies, then releases them; core/IO/HOST retire actual owners; no guest callback after seal |

Examples distinguish the cardinalities:

1. Stateless comparison service A and bounded checksum service B can use
   different implementations if each exact effect contract is qualified. No
   provider object is required solely to distinguish the function names.
2. Allocate, reallocate, free and a table family sharing one allocator/error/
   synchronization invariant must select one compatible domain closure. Multiple
   exports do not imply multiple owners. An explicit call into another domain's
   service borrows that owner's contract rather than taking its state.
3. Two original embedded CRT domains retain separate writable state and release
   obligations even if their implementation bytes are identical. No hash-based
   deduplication merges the domains.
4. An override selecting allocator A but free B for the same guest allocation
   domain rejects before publication unless an explicit qualified interoperability
   contract covers the exact objects, errors and release behavior. Do not silently
   duplicate the occurrence to satisfy the override.
5. Native initialization failure rolls back acquired owners without exposing a
   ready composition. A guest initializer's failure is an execution outcome with
   its already-observed effects, distinct from staging failure. The first frozen
   pair below has no provider initializer.
6. On retirement, seal guest execution first, settle ordinary operation users,
   preserve native finish-only endpoint dependencies until their provider
   finishes, then release those grants and native owners. A provider cannot wait
   for a grant it must itself relinquish. Failures follow
   [EXEC's accepted completion contract](runtime-architecture.md#int2-accepted-completion-and-retirement-contract),
   not a new provider terminal authority.

<a id="frozen-two-image-acceptance-candidate"></a>
<a id="frozen-two-image-contract"></a>

### Accepted frozen two-image boundary

The earlier blanket MEM.4 prerequisites for the frozen first pair are
**superseded within this scope** in Initial implementation boundary, P12, U5,
the staged roadmap and the RTP.4a first-composition table. Their historical
rationale is retained at the immutable reviewed link above. Actual
stack/probe/startup work remains necessary if a particular consumer needs it.
**The accepted consumer-specific requirements are** admitted immutable executable backing,
correct writable data aliases and relocations, one address-space authority,
bounded shared execution context, live owner/borrow scopes, fault propagation,
rollback and retirement, each qualified for the pair. General dynamic mapping,
retained access or concurrent mutation is unnecessary if this frozen profile
proves those conditions using the current mechanisms.

Keep the existing provider-pair as the first composition candidate: one EXE and
one additional guest DLL with no entry, TLS or imports; named callable and data
exports; fixed selected disjoint guest bases; exact original and dependency bytes;
eager binding and closure before publication; one managed chain. Code is sealed,
while exported writable data retains exactly one guest storage identity.
Bindings preserve guest function addresses and relocated pointer identity.
Missing exports, unsupported machine, conflicting placement, writable executable
alias and forbidden lifecycle/dependency roots reject before publication.

The retained Windows/Wine pair is reference evidence, not production Forge
support. Required target observations include baseline/O2, relocated data,
function-address decoy, shared mutable storage, image-qualified calls, fault
propagation, late registration rollback and retirement. Sensitivity controls
inside the profile must execute and report their intended failure; rejecting them
is not successful qualification.

The implementation may need a versioned artifact extension and small static
composition values. No generic package manager, Blueprint parser, provider
registry, dynamic load/unload/discovery, transitive provider system, cross-image
callback, ordinal/forwarder/API-set resolver or universal lifecycle dispatcher is
required. Those remain explicit unsupported expansions, not invisible future
work hidden behind the pair.

### Entry wording and snapshot status

Image content currently has owned bytes and physical publication identity, not
a stored snapshot digest. A future digest consumer must bind bytes/metadata and
preserve physical protection separately. It must not infer runtime occurrence,
state-domain or native-realization identity from that digest.

The zero result kind is pending execution. A nonzero terminal kind stops a
provider dispatch loop; callbacks cannot resume guest code after the seal.
CI.4c's raw-entry/thread-status hypotheses are distinct from selected-function
results and from complete process termination. C02–C04 remain provisional until
their retained native observations are reviewed and the maintainer explicitly
accepts the applicable decisions. This amendment does not turn a merged
research report or its input-production CI job into those observations.
