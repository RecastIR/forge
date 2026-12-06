# Runtime provider architecture and composition contracts

## Status and scope

**Status.** RTP.3, architecture specification. This document changes no compiler, runtime, CLI, ABI, admission or publication behavior. It was written against Forge `main` at [`b9feb779f6cc146fddf017b0db46f9b6fcebc2ac`](https://github.com/RecastIR/forge/commit/b9feb779f6cc146fddf017b0db46f9b6fcebc2ac), December 6, 2026. That revision includes RTP.1 (#43), RTP.1a (#45), RTP.2a (#46), RTP.2b (#47), MEM.1b.1 (#44), the prefixed-NOP follow-up (#48), the evidence-revision model (#51) and the multibyte NOP admission contract (#49).

**The question.** How can Forge compose a translated application with independently sourced runtime implementations without conflicting state ownership, ambiguous bindings, unsupported execution effects or unnecessary maintenance obligations?

**The answer in brief.**

1. Composition is decided before execution. Selection produces one immutable [resolved compilation plan](#resolved-compilation-plan). The runtime instantiates that plan and never selects a provider.
2. Every guest requirement resolves to exactly one of four [call and data dispositions](#how-a-guest-call-is-classified). An unresolved requirement blocks publication.
3. Every mutable object and release obligation has one [state owner](#state-ownership-matrix). Operations that share a state domain are selected together.
4. Provider code runs under contracts that already exist. Guest code is translated under ordinary admission. Native code sits behind the [service catalogue](../runtime/include/forge/service_signature.h). All of it uses one guest address space and one execution authority.
5. Nothing is built ahead of a consumer. Existing Forge services need no manifest, wrapper or provider object.

Every contract below carries one of these labels.

| Label | Meaning |
| --- | --- |
| **Current** | Implemented at the audited revision. A source or test anchor identifies the evidence. |
| **Planned (task)** | An accepted target of the named task. It is not implemented. |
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
| [`ImportBindings`, `ImportSlot`](../compiler/src/pe/image.h) | IAT slot ownership, lookup identity and stability under relocation and loader writes. | **Retain.** The slot is the binding site for every disposition. |
| [`ServiceBinding` and `services`](../runtime/include/forge/service_signature.h) | Native service contracts: DLL and export, native symbol, argument types, pointer direction and extent, last-error policy, process requirement, control flow, callback kind. 43 bindings: 22 `kernel32.dll`, 21 `msvcrt.dll`. | **Retain as the only native signature authority.** Extend it only for a concrete native adapter. |
| [`crtDataExport`](../compiler/src/lift/executable.cpp) | The four legacy MSVCRT data cells `_acmdln`, `__initenv`, `_fmode`, `_commode`. | **Retain.** It is the current data-export binding for form A. General data exports arrive with guest images. |
| [`validateEagerImports`, `validateReachableHandlers`](../compiler/src/lift/executable.cpp) | Publication gates: every eager import is satisfied, and no reachable function declares an unsupported handler. | **Retain unchanged.** Provider resolution adds ways to satisfy an import. It never waives the gate. |
| [`ExecutableReadiness`](../compiler/src/lift/lift.h) | Owned facts about recovery progress, imports, slots, tables and failures. [Readiness report](diagnostics.md#executable-readiness) | **Extend** with binding dispositions and provenance when the first non-native disposition exists. |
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
| One translated EXE per process, native KERNEL32 and legacy MSVCRT services, four CRT data cells, bounded same-image initializer and termination callbacks | **Current.** |
| Static dependency inspection across DLLs, including exports and forwarder strings | **Current**, inspection only. Export binding, forwarder resolution and API-set mapping are outside the resolver. [Inspection](inspection.md#dependency-resolution) |
| DLL lifting | **Current rejection.** `validateEntry` reports `ENTRY_DLL`. [Entry gate](../compiler/src/lift/recovery.cpp) |
| Executables with a TLS directory, an embedded manifest, delayed or bound imports | **Current rejection** as unsupported startup. [PE admission](../compiler/src/pe/pe.cpp) · [Import admission](../compiler/src/lift/executable.cpp) |
| Floating-point, vector, aggregate and general callback service signatures | **Current rejection** by the catalogue's `unsupportedType`. |
| Allocation identity, backing objects, unified access, scoped borrows, managed stacks | **Planned (MEM.2a–MEM.4).** MEM.1b is not complete. MEM.1b.1 is merged. [Roadmap](guest-memory-architecture.md#migration-roadmap) |
| Service summaries for mapping mutation, callbacks, blocking and retained borrows | **Planned (MEM.2b).** [Service memory effects](guest-memory-architecture.md#service-memory-effects) |
| Multi-image composition, export and data binding, provider selection | **Proposed here**, first implemented by RTP.4a. |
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

Nine identities are distinct. Most already have a representation.

| Identity | Meaning | Representation | Where it must exist |
| --- | --- | --- | --- |
| **Guest contract** | A required module or API-set name, symbol or ordinal, function or data kind, ABI and the behavior the consumer relies on. | **Current:** `Import`, `Symbol`, `ImportSlot`. For native boundaries, the matching `ServiceBinding`. | Plan. The artifact keeps the slot and what registration needs to publish its value. Today that is the catalogue DLL and symbol name. |
| **Platform profile** | Guest Windows capabilities and observable platform semantics. | **Current:** implicit. One unnamed profile is compiled into the catalogue and Win32 services. **Proposed:** a named value when a second profile exists. | Plan, once named. Never the live process as a lookup key. |
| **Runtime family** | Legacy MSVCRT, a versioned MSVC runtime, UCRT, or another ecosystem. | **Current:** implicit in the catalogue's `msvcrt.dll` rows. | Plan, as a property of a guest contract. |
| **Provider implementation** | The implementation selected to satisfy a contract. | **Current:** implicit. Forge's native adapters are the only implementation. | Plan and provenance metadata. |
| **Provider artifact** | Exact bytes, or a reproducible source and build identity. | **Current:** the application's snapshot digest and physical file identity. [PE snapshot](program-architecture.md#pe-snapshot-and-stage-policies) | Plan, provenance metadata and a future lockfile. |
| **Image occurrence** | One loaded guest image in one process: its reservation, base and private writable backing. | **Current:** `ProcessImage`, one per process. Claim words bind writable backing to one occurrence. | Plan, artifact and live process. |
| **Runtime occurrence** | One instance of runtime-specific state. | **Current:** the CRT members of `WindowsProcessState`, exactly one. For embedded guest runtimes, the guest bytes of the image that contains them. | Plan. The live process holds its state. An identifier appears only when two native occurrences coexist. |
| **State or allocation domain** | The authority for a coherent family of related resources. | **Current:** implicit. One CRT heap policy, one errno cell, one termination registry. | Plan, as an assignment. Live only when two domains of one kind coexist. |
| **Qualification record** | Evidence supporting specific compatibility claims. | **Current:** retained research receipts and differential references. | Provenance metadata. Never the artifact or the live process. |

```mermaid
flowchart LR
    GC["Guest contract"] -->|resolved under| PP["Platform profile"]
    GC -->|belongs to| RF["Runtime family"]
    GC -->|satisfied by exactly one| PI["Provider implementation"]
    PI -->|built or supplied as| PA["Provider artifact"]
    PA -->|guest forms instantiate| IO["Image occurrence"]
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
- A guest image form creates an image occurrence. A native form creates none.
- A runtime occurrence is served by one provider implementation. Several image occurrences can share one runtime occurrence. One image occurrence can contain a runtime occurrence that no other image sees.
- Each state domain belongs to exactly one runtime occurrence, or to platform compatibility, or to core.
- A qualification record supports a combination of contract, artifact, profile and environment. It is not a property of an upstream project name.

### What must not be assumed

| Assumption to avoid | Example |
| --- | --- |
| One DLL name corresponds to one state owner. | The MinGW onexit-table code imports `calloc`, `realloc`, `free`, `_lock` and `_unlock` from `msvcrt.dll`. Those imports are its allocator and lock dependencies. They do not make its table API a legacy MSVCRT contract. The selected contract is requested through `ucrtbase.dll` and `api-ms-win-crt-runtime-l1-1-0.dll`. [RTP.2b scope](research/runtime-stateful-qualification.md#decision-and-scope) |
| One provider implementation implies one runtime occurrence. | RTP.2b runs identical table code as independent runtime occurrences, each with its own ownership and error slot. [Ownership closure](research/runtime-stateful-qualification.md#ownership-closure-and-lifecycle) |
| One runtime occurrence corresponds to one PE image. | Forge's native MSVCRT occurrence has no PE image. Its state is `WindowsProcessState` plus guest cells in the parameter mapping. An EXE and a DLL that both import `msvcrt.dll` share one occurrence on Windows. |
| One Windows version determines the application CRT. | Windows Server 2022 build 20348 carries both system MSVCRT 7.0.20348.5756 and UCRT 10.0.20348.5756. `fmax` is exported by the second and absent from the first. [Contract B](research/runtime-leaf-qualification.md#contract-b-ucrt-binary64-fmax) |
| Identical implementation bytes imply shared mutable state. | Two images that statically embed the same runtime object code each get private writable backing. Their heaps, errno and exit tables are independent. Immutable bytes can still be shared. [Process mappings](runtime-architecture.md#process-mappings-and-lifecycle) |
| Aliased exports imply interchangeable ownership. | `KERNEL32.dll!lstrlenA` and `msvcrt.dll!strlen` share a checked NUL scan. They keep separate bindings, result types, null handling, scan limits and guest addresses. [Imported function addresses](runtime-architecture.md#imported-function-addresses) |

### What stays implicit

Identities are materialized when a consumer needs to tell two values apart.

- **Compilation plan.** The first multi-image composition needs image occurrences, per-slot dispositions and artifact identities. Profile, family and domain identities can be single implied values until a second one exists.
- **Generated artifact.** It carries resolved execution data: image extents and backings, slot targets, initialization order and the native services the linker resolved. It carries no provider names, digests or qualification.
- **Live process.** It holds image occurrences and state. A runtime occurrence identifier and a domain identifier are not introduced while a process has one native CRT occurrence.

No identifier hierarchy is introduced. An image is identified by its snapshot digest in the compiler and by its reservation in the runtime. A function is identified by its image and start RVA. [Ownership and platform boundaries](program-architecture.md#ownership-and-platform-boundaries)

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
| **C. Guest runtime image** | A Windows x64 PE32+ DLL: exact bytes and digest. | The image occupies its own reservation. Function exports bind to the export's guest address. Data exports bind to the exporting image's storage. | The image occurrence owns its writable backing. Its initialization and termination roots belong to the composition lifecycle. | The same guest admission and memory contracts as the application, applied to all reachable provider code. | **Not supported.** `ENTRY_DLL`. | RTP.4a. |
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
| **Runtime occurrence** | Every component that shares a domain with another is resolved to the same provider for that occurrence. | Legacy MSVCRT's heap, errno, streams and termination registry. |
| **Complete library or family** | A guest image is selected as a unit. Its own code owns all its state. | A provider DLL bound as form C. |

**The selection rule. Proposed.** A composition is valid only if, for every state domain, every operation in the composition that touches that domain within one runtime occurrence resolves to the same provider implementation and the same occurrence.

The rule has four corollaries.

1. **No provider object per stateless function.** Forge's native services are catalogue rows. In a plan they share one implied provider. Nothing is constructed for them.
2. **Independent occurrences stay independent.** Where the guest expects separate state, the composition keeps separate domains, even when the implementation bytes are identical.
3. **Legitimately shared state stays shared.** Importers that would share one DLL instance on Windows share one runtime occurrence.
4. **Mixed ownership is prohibited** unless an explicit, qualified transfer contract establishes compatibility. Copying a value across is not a transfer. Passing an object to another domain's `free` is.

Binding some exports of a guest image to a different provider is mixed ownership by default. It is admissible only for operations that meet the stateless test above.

### State ownership matrix

| State family | Operations that must resolve together | Current authoritative owner | Rule for a composed runtime |
| --- | --- | --- | --- |
| **Allocation, reallocation, release** | `malloc`, `calloc`, `realloc`, `free`, aligned variants, size queries, and runtime-internal object allocation. | CRT policy in [`process_heap.cpp`](../runtime/src/compat/crt/process_heap.cpp) with `heapUsage`. Backing and reservations in core. `realloc` is not bound. | One allocation domain per runtime occurrence. Core owns backing in every case. A block is released only through the domain that allocated it. |
| **FILE and descriptor ownership** | Stream objects, modes, buffers, locking, formatted output, flush, close, exit drain. | `CrtStandardStreams` owns FILE records and buffers. Win32 owns guest handles. Darwin owns descriptors. [Standard streams](runtime-architecture.md#standard-streams-and-process-exit) | A FILE belongs to one runtime occurrence. Its layout is that occurrence's. Windows handles stay with platform compatibility. |
| **Error state** | `errno` and related accessors, invalid-parameter and math-error policy. | One `crtErrno` cell for the primary thread. Last error is a core thread cell that Win32 defines. | Runtime error state follows the runtime occurrence and guest thread. Windows last error is platform state and is shared. Host `errno` is never guest state. |
| **Locale and encoding** | Locale handles, ctype tables, code pages, conversions. | None. ASCII contracts only. | **Deferred.** One occurrence and one version when introduced. |
| **Exported mutable cells** | Every direct access, every importer's slot and any accessor function. | `CrtParameters` cells in the parameter mapping. Each IAT slot holds the cell's guest address. | One guest storage identity. Adapters derive views. No second mutable copy. [Exported data](#exported-data-and-mutable-storage) |
| **Runtime TLS** | Slot allocation and per-thread payloads and destructors. | Win32 `DynamicTls` for the primary thread. Static TLS is rejected. | A runtime-owned TLS index does not make its payload platform-owned. Both outlive the detach that uses them. |
| **Argument and environment storage** | Command line, parsed argv, environment snapshots, their exported cells. | Win32 owns the command line. CRT owns parsing, `__initenv` and argv copies on the process heap. | Windows process inputs are platform state. Each runtime's mutable snapshot is its own. Distinct snapshots are legitimate. |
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
| Select | Guest contracts, explicit selections, defaults. | One provider per contract and one occurrence per domain. | **Proposed.** [Selection policy](#provider-selection-and-blueprint-integration) |
| Bind | Selected providers. | One disposition per slot. | **Current** for native services and the four data cells. **Proposed** for guest exports. |
| Close | Bindings and roots. | The transitive closure of code, data, initialization, TLS and callback targets. | **Current** within one image. **Proposed** across images. |

### How a guest call is classified

Every recovered call site and every bound slot has exactly one disposition.

| Disposition | Evidence required | Lowering | Guest-visible slot value |
| --- | --- | --- | --- |
| **Translated body in the current image** | A validated function start in the same snapshot. | Direct call to the translated body with the shared guest context. **Current.** | Not applicable. |
| **Translated body in another admitted image** | An export of an admitted image occurrence, resolved by name or ordinal, with a validated function start at its RVA. | Direct call to the translated body, with the same guest context and ABI. No native signature is invented for a guest export. **Proposed (RTP.4a).** | The export's real guest address: the exporting occurrence's base plus the export RVA. |
| **Qualified native compatibility service** | A `ServiceBinding` matching the resolved guest contract. | The existing ABI bridge. **Current.** | An opaque address in the reserved function-address range, derived from the catalogue index. **Current.** |
| **Unsupported or unresolved target** | None of the above. | No code is emitted. Recovery reports the site, slot and import identity. **Current.** | Not applicable. Nothing is published. |

`ServiceBinding` remains the authority for native service interfaces. Provider metadata references a binding. It does not redefine one. A guest export has no catalogue row, because its ABI is the machine code's.

### Function-pointer identity and IAT values

- A function address the guest can observe is a guest value. It is never a native function pointer. [When native pointers may exist](guest-memory-architecture.md#when-native-pointers-may-exist)
- Two slots bound to the same target hold equal values throughout a run. Slots bound to different targets hold different values. **Current** for native services.
- A slot bound to a guest export holds an address inside the exporting image's reservation. Reading that address as data follows the section's permissions. Calling it requires a compiler-proved target. **Proposed.**
- An export alias has the address of the code it names. A forwarder has the address of its final target. Two import names that the profile resolves to one guest contract therefore hold one value. **Proposed.** For native services this requires name resolution to precede the catalogue lookup, because the current identity is the catalogue index. No current input depends on it.
- An indirect call through a guest value is admitted only against a proved finite target set, as bounded table calls and retained callbacks are today. A value outside the set produces a control fault or a tagged unsupported result. A cross-image target set needs image-qualified targets.

### Exported data and mutable storage

The authoritative representation of an exported datum is one range of guest bytes with one owner.

- For a guest image, it is the bytes at the export's RVA in the exporting occurrence's backing.
- For a native provider, it is a process-owned guest cell that the provider's runtime occurrence owns, as the four MSVCRT cells are today.
- Every importer's slot holds that storage's guest address. An alias holds the same address.
- A provider alias never creates a second independently mutable copy. A native adapter that needs the value reads the guest cell through checked access. It does not cache a mirror.
- An accessor function does not replace a directly readable cell.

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

- An explicit selection takes precedence over a default for its declared scope.
- The default scope of a selection is the module occurrence: every importer of that module name shares the selected provider and one runtime occurrence, as the Windows loader would share one DLL instance. A per-importer scope is expressed explicitly and creates separate occurrences.
- An override cannot change an observed guest ABI. It cannot discard a required dependency.
- An explicit selection that cannot satisfy its requirement is reported as a conflict. Forge does not substitute another implementation.
- A default never conflicts silently with an explicit state owner. The conflict is reported.

### Behavior in difficult cases

| Situation | Outcome |
| --- | --- |
| Several compatible providers exist | Policy names at most one qualified default per guest contract and profile. Other providers are used only when selected explicitly. Two defaults for one contract are a policy defect and are reported as ambiguous. Search order never decides. |
| No qualified default exists | The requirement stays unresolved. The existing unsupported-import diagnostic identifies the module, symbol and slot. Nothing is published. |
| Multiple selections claim the same state | Conflict. Both selections and the contested domain are reported. |
| The required behavior cannot be inferred | The requirement is reported as ambiguous with the candidates and the evidence that would decide. An explicit selection resolves it. |
| A provider requires an unavailable capability | Unsupported capability. The diagnostic names the provider and the capability. The explicit choice is preserved in the report. |
| Explicit configuration contradicts observed PE evidence | Conflict. The observed fact and the override are both shown. The observation is not overwritten. |
| Behavior is technically admissible but unqualified | The selection is admitted only with an explicit policy acceptance. The plan and the provenance metadata record it as unqualified. No qualification record is issued. |

### Illustrative configuration

The following is an illustration of the information an explicit selection carries. It is not a Blueprint schema, a file format or a CLI input.

```text
# Illustrative only.
application   App.exe                     sha256:<application digest>

select        module      strings.dll                      # as the importer spells it
              provider    guest-image
              artifact    providers/musl.dll  sha256:01929d39…b78941
              scope       module-occurrence                # the default
              behavior    accept-unqualified               # explicit and recorded

platform      profile     <named profile>                  # only when a choice exists
```

A Blueprint expresses application-specific choices and requirements: which artifact satisfies which requirement, at what scope, with which accepted exclusions. It never restates an ABI, a service signature or a platform definition. Those stay in the catalogue and the profile.

## Resolved compilation plan

The plan is the single output of selection. **Proposed.** It is an immutable value the compiler owns for one compilation.

| Fact | Authoritative representation |
| --- | --- |
| Application and dependency identities: snapshot digests, roles, module names as referenced | **Plan.** Copied to provenance metadata and a future lockfile. |
| Selected platform profile and revision | **Plan.** Lockfile. Not the artifact, unless a service reads a profile parameter at registration. |
| Selected providers and exact artifact identities | **Plan.** Provenance metadata. Lockfile. |
| Image occurrences: guest base, extents, form | **Plan**, then the **artifact descriptor**. The live process realizes them. |
| Module to runtime-occurrence relationships | **Plan.** The artifact carries only what registration must construct. |
| Function and data binding decisions per slot, with provenance (observed, inferred, default, explicit) | **Plan.** The artifact carries the slot and its resolved target. Provenance goes to diagnostics. |
| State-domain assignments | **Plan.** Live state only when two domains of one kind coexist. |
| Required capabilities and how each is satisfied | **Plan.** Diagnostics on failure. |
| Dependency closure and initialization order | **Plan**, then the **artifact** as ordered resolved roots. |
| Qualification evidence and exclusions | **Provenance metadata**, referenced from the plan. Never the artifact. |
| Trust and licensing disposition | **Provenance metadata**, referenced from the plan. |
| Explicit overrides and where each came from | **Plan** and **diagnostics**. |
| Mutable runtime state | **Live runtime occurrence** only. |

**Rules.**

- Each fact has one authoritative representation. Others reference it.
- Runtime structures receive resolved execution data. They do not receive provider manifests.
- The plan is deterministic for the same inputs, policy and provider availability. Modules keep the deterministic discovery order inspection already defines.
- Byte-identical output across unqualified toolchain or host changes is not promised.
- A lockfile or equivalent reproducibility record is **Deferred** to Blueprint integration. Until then the plan's identity is its inputs.

**Proposed, with an open alternative.** One resolved composition yields one artifact, and one process registers one artifact, as today. A multi-image composition extends the artifact with an image table in a new descriptor version. The alternative, registering several artifacts in one process, is recorded in [P10](#proposed-decisions).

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
3. After each callback returns, inspect the execution result. If a result is pending, **stop dispatching**.
4. Release or transfer the resources the provider still owns, such as a detached batch, exactly once.
5. Return through ordinary native returns. The first terminal result is preserved and propagated by the generated callers.

[`initterm.cpp`](../runtime/src/compat/crt/initterm.cpp) and [`termination.cpp`](../runtime/src/compat/crt/termination.cpp) are the current instances: both test `result.kind` after each dispatch and break. Unmodified upstream source that cannot do this is not admissible as a native provider. It needs an effect-aware adaptation, or it runs as guest code where the propagation is the translated code's own.

No new control-transfer mechanism is introduced. The existing result types and invocation ownership serve provider consumers: `forge_rt_process_result`, `publishTerminalResult`, and the borrowed managed invocation. General exception propagation, unwinding, alternate stacks and nonlocal transfers stay **Deferred** until qualified. [Cleanup and continuation admission](research/guest-execution-state-research.md#7-cleanup-and-continuation-admission)

## Initialization, rollback and retirement

### Phases

| # | Phase | Current anchor | Provider extension |
| --- | --- | --- | --- |
| 1 | Resolve and validate the compilation plan. | Compile time: recovery, admission and publication gates. | Selection and composition validation join this phase. Nothing later can fail for a selection reason. |
| 2 | Construct process-owned resources. | `forge_rt_process_register` stages a `LoadedProcess` under the lifecycle lock. | Unchanged. |
| 3 | Establish image occurrences and backing. | `ProcessImage::prepare` materializes private storage and registers the image. | Every image occurrence is reserved before any is bound, so overlap checks see all of them. |
| 4 | Apply admitted relocations and binding. | Fragments carry relocated bytes. `bindImports` stages every slot, checks overlaps and aliases, then patches. | Guest-export slot values join the same staged, all-or-nothing patch. |
| 5 | Establish required platform and runtime state. | Import-driven selection of handles, parameters, CRT cells and streams. | Each native runtime occurrence is constructed here, from the plan's resolved data. |
| — | Publish. | `Ready` is published only after all bindings succeed. | Unchanged. |
| 6 | Execute admitted initialization roots in the required order. | None run by Forge. Guest startup code calls `_initterm` itself. | Guest initialization roots of provider images. See below. |
| 7 | Enter the original application startup path. | The artifact's entry thunk at the original PE entry. | Unchanged. The original entry is never replaced by a direct call into the application. |
| 8 | Execute normally or produce a terminal result. | Tagged result. | Unchanged. |
| 9 | Perform applicable guest-visible termination procedures. | CRT cleanup inside guest execution. The legacy stream drain after a returned or exited run. | Guest termination roots of provider images, only where the terminal outcome permits. |
| 10 | Retire host and guest resources. | Invocation and stack retire. Descriptors are released. Close runs `ProcessImage::retire`, then destroys owners. | Unchanged order, extended over every occurrence. |

This is a conceptual sequence. The constraints below are what the contracts require.

### Ordering constraints

- **No guest code runs during registration.** Registration holds the lifecycle lock and has no admitted invocation. **Current.**
- **Guest initialization roots run inside the admitted run.** They run on the primary guest thread, before the original entry, under the same checked memory and tagged-result propagation as any guest code. **Proposed.** The roots and their order are resolved in the plan and emitted in the artifact's entry path. No runtime dispatcher enumerates providers.
- **Dependencies initialize before their dependents.** The exact order, the position of TLS callbacks relative to a DLL entry, and the result of a failed attach are loader semantics of the selected profile. **Needs evidence:** a Windows reference before any such root is admitted.
- **Guest termination runs only where guest execution may continue.** After a normal return or a guest-requested exit, applicable guest-visible termination procedures run. After a fault, an unsupported result or a runtime failure, none run. The current stream drain already follows this rule. [Managed run](../runtime/src/managed_process.cpp)
- **Mappings retire before backing.** Close clears reservations and thread records, and drops the instance borrows, while storage is still live. **Current.**

### Distinct events

| Event | Kind | Rule |
| --- | --- | --- |
| Native provider construction | Host | Part of registration. Staged in the unpublished occurrence. No guest code. |
| Guest DLL initialization | Guest | An initialization root. **Deferred** beyond the first slice. |
| TLS callbacks | Guest | Separate roots with their own signature and admission. **Deferred.** Static TLS is rejected today. |
| CRT startup | Guest | Ordinary translated code of the application or provider image. It is not a Forge lifecycle step. |
| Runtime-specific registration | Guest call into a provider | `_onexit` and similar. State belongs to the runtime occurrence. |
| Normal guest termination | Guest | `exit`, `_cexit` and return from the entry are different operations with different effects. |
| Failure before process publication | Host | The staged candidate is destroyed with its registrations and captured descriptors. The process stays `Created` and retryable. **Current.** |
| Failure during initialization | Guest outcome | A terminal result of the run. Guest effects already made remain. Host retirement proceeds as for any terminal result. It is not a host rollback. |
| Host-side retirement | Host | Releases storage and registrations. Calls no guest code. |

### Obligations for partially initialized compositions

- Every acquisition during registration is owned by the staged occurrence from the moment it succeeds. Destroying the candidate releases it. A retry starts with fresh private storage and claims. **Current.**
- A native runtime occurrence releases its own state in its destructor without invoking guest code. Stored registrations are released, not delivered. **Current** for `TerminationRegistry`.
- **A host cleanup obligation must remain fulfillable when guest execution cannot safely continue.** A provider must therefore be able to release every resource it owns, including detached batches and active tables, without running a guest callback. A component whose only release path executes guest callbacks is not admissible as a native provider.
- Host destruction never invokes arbitrary guest cleanup code.

### Quiescence

Managed execution admits one run. The running state pins the occurrence, and close reports `BUSY`. That is the current quiescence guarantee and it is sufficient for single execution. Retirement while another guest thread executes a provider callback, and retirement with a detached batch outstanding, are unqualified. They wait for CONC's authority and retirement work. This document does not enable concurrent guest execution.

**No generic lifecycle dispatcher is assumed.** Forms A and B need none. Form C's roots are static and resolved in the plan.

## Qualification, provenance and distribution policy

Five assessments stay distinct. Each has its own evidence and its own statuses.

| Assessment | Question | Evidence | It does not establish |
| --- | --- | --- | --- |
| **1. Artifact identity and integrity** | Are these the exact bytes, or the exact source and build inputs? | Digests, source revision, ordered patches, configuration, toolchain identity. | Anything about behavior. |
| **2. Technical admission** | Can Forge represent, translate and compose it under the existing contracts? | Compiler admission and composition validation. | Behavioral compatibility. |
| **3. Behavioral qualification** | Does it match the selected contract, for the effects compared? | Retained observations bound to exact revisions and configurations. | Permission to distribute. |
| **4. Native-code trust** | May this native code run with host-process privileges? | An explicit decision naming the artifact. | Technical admission or qualification. |
| **5. Licensing and distribution rights** | May this artifact be used, transformed or distributed in the intended way? | File-level notices, dependency licenses and a disposition per intended activity. | Any technical property. |

An artifact can be technically representable without being officially qualified. A behaviorally matching artifact is not necessarily authorized for distribution.

**Sourcing.** Qualified open-source implementations are the supported default route (A3). Explicitly supplied alternatives stay representable (A6), including original proprietary runtime binaries where the user has the necessary rights. This document neither certifies nor categorically prohibits Microsoft runtime translation. [Microsoft-specific route](research/runtime-component-sourcing/provider-walkthrough.md#microsoft-specific-route-stays-open) · [Distribution policy](licensing.md#third-party-runtime-source-and-distribution)

**Rights disposition.** An unresolved rights question is recorded as such and is never reported as technical incompatibility. The record needs four fields.

| Field | Values |
| --- | --- |
| Activity | Local use. Local transformation. Distribution of the original. Distribution of a translated or combined artifact. |
| Disposition | Established. Unresolved. Not assessed. |
| Basis | A reference to the notices, terms or review that supports the disposition. |
| Scope | The exact artifact identity it applies to. |

Translation does not erase an input's license. Generated code is traced back to its source closure. [Generated artifacts](licensing.md#generated-artifacts)

**Evidence.** Provider qualification uses the existing model and adds no framework. [Evidence model](research/evidence-revisions.md)

- Bind each observation to exact revisions and configurations, including source, dependency, compiler and build configuration identities.
- Preserve historical receipts. Never rewrite one to satisfy a later check.
- Identify source changes that affect applicability. `unchanged` and `requalified` are necessary for applying an observation and are not sufficient for current qualification.
- Require a new observation for requalification.
- Record unexecuted stages and unsupported behavior as such.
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
| Binding | Call sites lower to `forge_rt_msvcrt_onexit`, `forge_rt_msvcrt_exit` and the generated dispatcher. | Disposition: qualified native service. |
| State | Registration stores `{site, target}` in `WindowsProcessState::termination`. | One runtime occurrence. One termination domain. No image occurrence for the provider. |
| Execution | `exit` pops and dispatches each handler, tests the result after each, then publishes `FORGE_RT_EXIT_PROCESS`. | The terminal-outcome contract above. |
| Retirement | Close destroys the occurrence. Stored registrations are released without guest calls. | Host retirement. |

**Implemented validation:** every step. [Executable tests](../tests/integration/test_executable.py) · [Termination references](../tests/differential/fixtures/startup/termination/README.md)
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
| Callback and terminal effects | Callbacks have the exact type `int (__cdecl *)(void)`. A terminal callback outcome must stop dispatch and release the detached batch once. The source loop cannot. |
| Why unrestricted substitution is rejected | Windows executes registrations made during dispatch in the current drain. MinGW and Wine defer them. Two same-table nested cases fault on the measured Windows runtime and return normally in MinGW and Wine. |
| Remaining prerequisites for a narrower integration | A concrete consumer and its profile. An admitted retained callback identity for table callbacks. A domain-qualified allocate, grow and release path. A lock-domain decision. An effect-aware dispatch adaptation. A release path that runs no guest code. A decision on guest versus native-private table storage. |

**Implemented validation:** none in Forge. Host, Windows and Wine observations are retained research. [RTP.2b](research/runtime-stateful-qualification.md)
**Proposed behavior:** the selection rule rejects any composition that binds part of this family to one owner and part to another.

### Composition D — Multiple runtime occurrences

**Model.** `App.exe` imports `msvcrt.dll`. `Plugin.dll` is a guest image that statically embeds its own C runtime. This is a model. No such fixture exists.

| Concern | Occurrence R1: native legacy MSVCRT | Occurrence R2: runtime embedded in `Plugin.dll` |
| --- | --- | --- |
| Implementation | Forge's native adapters (form A). | Translated guest code of the plugin image (form B inside form C). |
| Allocation | CRT policy and `heapUsage`. Core heap blocks. | The embedded allocator's own structures in guest memory, over whatever platform services it calls. |
| Error state | The `crtErrno` cell returned by `_errno`. | A location inside the plugin's own data or TLS. |
| Lifecycle | `TerminationRegistry`, drained by `exit` or `_cexit`. | The embedded runtime's own tables, drained by the plugin's termination root. |
| Windows last error | Shared platform thread cell. | The same cell. |

- **Implementation sharing differs from state sharing.** If a second plugin embedded the same runtime bytes, the two image occurrences would share immutable bytes and nothing else. Each has private writable backing, so each has its own heap, errno and exit table. No mechanism is needed to keep them apart. A mechanism would be needed to merge them, and none is offered.
- **Allocation isolation.** A block from R1 passed to R2's `free` is a cross-domain release. It is a defect of the guest program on Windows too. Forge neither repairs nor creates it. Forge must not manufacture the defect either: recognizing the plugin's embedded `malloc` and rebinding it to R1's would merge two domains the guest keeps apart.
- **Legitimate sharing.** If `Plugin.dll` instead imported `msvcrt.dll`, it would share R1 with the application, and one allocation domain would be correct.
- **Two native occurrences.** If two modules required different native runtime families, `WindowsProcessState` would need its CRT members once per occurrence. No consumer exists. The split is not made now.

**Implemented validation:** exclusive writable backing per occurrence, for one image.
**Proposed behavior:** domain assignment in the plan and rejection of mixed ownership.
**Current blockers:** `ENTRY_DLL`. No multi-image composition. No DLL initialization or termination roots. No platform heap or virtual-memory allocation services for an embedded allocator to call.

### Composition E — Explicit external provider

**Model.** A user selects the pinned musl `strcmp` component DLL of RTP.1a for a module the application imports, using the [illustrative configuration](#illustrative-configuration). The artifact is real: Windows AMD64 PE32+, SHA-256 `01929d3988b7b497764a063405dec02cbda0fefe53fd60f4888ff69b12b78941`, one export `strcmp`, no imports, no automatic initialization roots. [External evidence](research/runtime-component-sourcing/external-evidence.json)

| Check | What is compared | Result for this artifact |
| --- | --- | --- |
| Artifact identity | The supplied bytes against the selection's digest. | Must match. A mismatch is a conflict, not a search for another file. |
| Module identity | The module name the importer spells against the selection's scope. | Explicit: the selection names the module. |
| Guest architecture | Observed machine and format against the application's. | AMD64 PE32+. Compatible. |
| Exports | Each imported symbol or ordinal against the artifact's export table, with function or data kind. | `strcmp` is present. Any other symbol imported from that module is a missing export. |
| Dependencies | The artifact's own imports, resolved recursively. | None. |
| Roots | Entry point, TLS directory, exception records. | No initialization roots. |
| Capabilities | Multi-image binding. Instruction and control-flow admission of the reachable body. Any callbacks, FP state or loader events it needs. | Needs multi-image binding only. |
| Ownership | The state domains the exports touch. | None. A stateless leaf that declares that limited scope. |
| Behavioral qualification | The selected contract's compared effects. | Not qualified. Raw musl differs from the legacy MSVCRT result profile. It is admissible only with an explicit acceptance, and stays recorded as unqualified. |
| Rights | Notices and disposition for the intended activity. | The musl notice is recorded. Distribution is assessed separately. |

Had the user selected this artifact for `msvcrt.dll` at module scope, validation would fail: the application's other `msvcrt.dll` imports have no export in a one-export DLL. A per-symbol override would have to pass the stateless test and the behavioral acceptance above.

**Implemented validation:** PE inspection of machine, imports and exports through `forge inspect`. Search-order and ambiguity reporting.
**Proposed behavior:** every check in the table as a composition validation.
**Exact current execution blockers:** `validateEntry` rejects a DLL with `ENTRY_DLL`. A recovered group borrows one analyzed image. The artifact describes one image at one base. Registration accepts one artifact per process. No provider selection input exists. Import slots bind only to the catalogue or the four CRT cells.

### Composition F — Contradictory selection

Each row is a deterministic rejection before publication. None triggers a fallback.

| Contradiction | Rejection | Implemented or proposed |
| --- | --- | --- |
| Wrong guest architecture | The artifact's machine differs from the requirement's. The real ARM64 PE that exports `strcmp` (SHA-256 `959e6c45ed6a02c1016d16ce284be6bda999f782467200dc8e0024aa11e31f92`) cannot satisfy an x64 requirement. | **Implemented** as inspection: an incompatible file in the winning directory is reported as `incompatible`. **Proposed** as a provider rejection. |
| Missing export | A required symbol or ordinal is absent from the selected artifact. | **Proposed.** Inspection reads exports. It does not bind them. |
| Incompatible ABI | The required function or data kind, calling convention or layout differs from what the provider offers. | **Implemented** for native adapters: the catalogue rejects unsupported value types and conventions. **Proposed** for guest exports. |
| Conflicting state owners | Two selections claim one domain, or one family is split across owners. | **Proposed.** RTP.2b's metadata validator models the rule. It is research material, not a resolver. [Modeled cases](research/runtime-stateful-qualification/composition-results.json) |
| Unsatisfied required capability | The provider needs a capability Forge lacks: DLL lifting, a callback signature, FP state, a loader event. | **Implemented** for each individual gate, for example `ENTRY_DLL` and `unsupportedType`. **Proposed** as a composition diagnostic that names provider and capability together. |
| Explicit selection cannot satisfy the observed contract | The selected provider fails any check above. | **Proposed.** The conflict is reported with the observed requirement and the selection. No other implementation is tried. |
| Untrusted native adapter | Externally supplied native code without an explicit trust decision for that artifact. | **Proposed.** No external native adapter can be composed into a managed process today. |

## Initial implementation boundary

**Proposed.** The smallest useful production slice is one application image plus one bounded additional guest image, with explicit function and data bindings between them. It is the scope of RTP.4a.

The sequence follows the order the evidence supports.

1. Preserve the native service catalogue and every current behavior. Existing fixtures and references are the regression baseline.
2. Introduce only the identity and composition concepts this consumer needs: image occurrence, per-slot disposition, and artifact identity in the plan. Profile, family and domain identities stay implicit.
3. Enable one bounded additional guest image.
4. Support explicitly required function and data bindings. No ordinal-only, forwarder or API-set resolution.
5. Preserve process, image and runtime ownership. One `LoadedProcess`, one artifact, one registration.
6. Qualify establishment, failure rollback and retirement for the admitted subset.
7. Execute the original application entry path against the composition.

### The first additional image

The first image should be a small original, purpose-built, permissively licensed test provider, not a CRT. A CRT brings initialization, TLS, heap, locale and stream dependencies that would hide the binding and identity defects this slice exists to expose. The RTP.2 candidates are rejected or deferred and are not used to justify a framework.

**Proposed fixture: `provider-pair`.** Two SDK-free assembly sources under `tests/fixtures/`, Forge-authored under the project license, built by the existing generator, which already links DLLs with `lld-link`. [Fixture generator](../tests/fixtures/generate.py)

| Element | Content | Defect it exposes |
| --- | --- | --- |
| `ForgeProvider.dll` | No entry point. No imports. One writable exported DWORD `provider_total`. A function `provider_add(value)` that adds to `provider_total` and returns the sum. A function `provider_self()` that returns the address of `provider_add`. | — |
| `provider-app.exe` | Imports the two functions and the data export. Stores 40 to `provider_total` through its data slot. Calls `provider_add(2)`. Reads `provider_total` through the slot. Compares its IAT value for `provider_add` with `provider_self()`. Exits through `ExitProcess` with the value read, or a distinct code per failed check. Expected exit status 42. | — |
| Shared mutable exported object | The application writes it directly. The provider updates it. The application reads it directly. | **State duplication.** A provider copy and an importer copy would yield 40 or 2, not 42. |
| Cross-image call | Windows x64 call through an IAT slot into another image. | Missing image-qualified targets. Wrong guest context across images. |
| Function address identity | IAT value against the provider's own RIP-relative address. | A fabricated or native-derived function address. |
| Rebasing | Both images share one preferred base, so the provider must be placed elsewhere. | Unapplied relocations. Base-dependent code specialized to the wrong base. |

**Reference.** The pair runs unmodified on Windows and under the pinned Wine, with separate receipts, following the [whole-executable test design](../tests/differential/README.md).

**Negative controls.** A provider without the required export. A provider with stripped relocations at the conflicting base. An ARM64 provider. A provider with an entry point, a TLS directory or an import, which this slice does not admit. A slot whose backing a writable guest mapping aliases. A late registration failure followed by a successful retry on the same process handle. Each must fail before publication or leave the process `Created`, with a diagnostic that identifies the image and slot.

**Excluded from the first slice.** DLL entry points and attach or detach roots. TLS. Provider imports and transitive providers. Cross-image callbacks and indirect cross-image calls. Forwarders, ordinal-only imports and API sets. Any CRT. Any provider selection input: the pair is located by the existing dependency inspection.

A second slice adds one DLL entry root with a success and a failure variant. It waits for the Windows reference on attach order and failure results.

### Interfaces that stay internal

These stay private to the compiler or to managed process composition until a second genuine consumer establishes their generality: the plan's in-memory representation, the image-qualified function identity used by recovery, the per-slot disposition record, the image table of the new artifact version beyond what the runtime must read, and any occurrence or domain identifier. No public provider API, manifest format or registration entry point is part of this slice.

## Architectural decision register

### Accepted maintainer direction

A1–A11 in [accepted direction](#accepted-direction) are not proposals of this document and need no further approval here.

### Proposed decisions

Every decision below **requires maintainer approval**. None is an adopted contract.

**P1. Provider selection granularity.**
- *Direction:* the state domain is the unit of selection. A single operation is selectable only if it passes the stateless test. A guest image is selected whole.
- *Evidence:* RTP.2b's ownership closure. RTP.2a's retained `crtStrcmp`.
- *Alternatives:* selection per import name. Selection per whole library only.
- *Why not:* per-name selection splits allocator and table families across owners. Whole-library-only selection forbids keeping a Forge leaf where reuse has no benefit (A5).
- *Consequences:* a composition validator must know each operation's domains. For native services that knowledge sits beside the catalogue rows when the first second provider exists.

**P2. Runtime occurrence identity.**
- *Direction:* a runtime occurrence is a plan-level identity. It is materialized in the live process only when two native occurrences coexist. Embedded guest runtimes never receive one.
- *Evidence:* `WindowsProcessState` holds exactly one CRT occurrence. Composition D.
- *Alternatives:* introduce occurrence identifiers in the runtime now. Key state by DLL name.
- *Why not:* an identifier with one value has no consumer. DLL names do not identify state owners.
- *Consequences:* the first input with two native runtime families forces a split of `WindowsProcessState`'s CRT members.

**P3. State and allocation-domain ownership.**
- *Direction:* one authoritative owner per mutable object and release obligation. Core owns backing and mappings. A runtime occurrence owns policy and objects. Mixed ownership needs a qualified transfer contract.
- *Evidence:* the current CRT heap split. RTP.2b's allocation-domain finding.
- *Alternatives:* a core-level domain registry. A process-wide shared CRT heap for all providers.
- *Why not:* a registry is speculative before MEM.2a. A shared heap merges domains the guest keeps apart.
- *Consequences:* MEM.2a must allow allocations whose policy owner is outside core. It already plans to.

**P4. Binding authority.**
- *Direction:* `ServiceBinding` stays the only native signature authority. Guest exports bind by admitted image and RVA with no native signature. Every slot has exactly one of four dispositions.
- *Evidence:* the runtime architecture's rule against a second signature registry. The explicit-catalogue overload that already serves external native adapters at function level.
- *Alternatives:* a provider manifest that carries signatures. A native signature for every guest export.
- *Why not:* both create a second source of truth for an ABI.
- *Consequences:* recovery needs image-qualified call targets.

**P5. Guest-visible data identity.**
- *Direction:* an exported datum is one range of guest bytes with one owner. Every importer's slot and every alias hold its address. No native mirror.
- *Evidence:* the four MSVCRT cells. RTP.1's mutable-cell root rule.
- *Alternatives:* accessor functions in place of cells. Per-importer copies synchronized at call boundaries.
- *Why not:* direct guest reads and writes bypass both.
- *Consequences:* the `provider-pair` fixture tests exactly this.

**P6. Native adapter trust.**
- *Direction:* externally supplied native code needs an explicit trust decision that names the artifact. Trust is independent of admission and qualification. No generic plugin loader.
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
- *Direction:* an explicit selection names a requirement, an artifact by digest and a scope. It takes precedence within its scope. It cannot change an observed ABI or drop a dependency. Failure is reported and never falls back. Unqualified behavior needs an explicit acceptance and stays labeled.
- *Evidence:* A6 and A7. RTP.1a's provider walkthrough.
- *Alternatives:* search-order selection. Fallback to a default when an explicit choice fails.
- *Why not:* both make the result depend on something the user did not state.
- *Consequences:* the configuration input is specified with Blueprint integration, not here.

**P9. Initialization and retirement.**
- *Direction:* no guest code during registration. Guest initialization roots run inside the admitted run, before the original entry, in plan-resolved order. Guest termination runs only where guest execution may continue. Host retirement runs no guest code. No generic lifecycle dispatcher.
- *Evidence:* the current registration and close contracts. The existing rule for the legacy stream drain. RTP.2b's retirement finding.
- *Alternatives:* run DLL initialization during registration. A runtime dispatcher that enumerates providers.
- *Why not:* registration has no admitted invocation and holds the lifecycle lock. A dispatcher duplicates what the plan already resolved.
- *Consequences:* attach order and attach-failure results need a Windows reference before the second slice.

**P10. Compilation-plan representation.**
- *Direction:* one immutable plan per compilation. One composition yields one artifact, and one process registers one artifact. Multi-image data arrives in a new artifact version. Each fact has one authoritative home among plan, artifact, provenance metadata, lockfile and live state.
- *Evidence:* the current one-artifact registration with all-or-nothing rollback. The versioned descriptor rule.
- *Alternatives:* register one artifact per image in a process.
- *Why not, provisionally:* several registrations need cross-artifact binding at run time, a partial-registration state and a shared base assignment that no single artifact owns. It is not rejected outright: it would allow one provider translation to be reused across applications. RTP.4a's specification should confirm the choice.
- *Consequences:* a provider image is retranslated per composition. Reuse of translations is a later optimization with its own evidence.

**P11. Qualification and provenance.**
- *Direction:* five separate assessments. A rights disposition with activity, disposition, basis and scope. The existing evidence model with no competing framework. A qualification record states the effects it compared.
- *Evidence:* RTP.2a's `fmax` counterexample. The #51 model. The audited applicability result for the musl specimen.
- *Alternatives:* a single "qualified" flag per provider. A provider-specific evidence format.
- *Why not:* one flag conflates five questions. A second format divides the evidence.
- *Consequences:* a provider's qualification is tied to exact revisions and goes stale visibly.

**P12. Initial implementation scope.**
- *Direction:* RTP.4a implements one EXE plus one purpose-built provider image with function and data bindings, using the `provider-pair` fixture. No CRT, no selection input, no initialization roots in the first slice.
- *Evidence:* RTP.2a and RTP.2b produced no adoptable candidate. The existing generator already builds DLL fixtures.
- *Alternatives:* start with the MinGW table family. Start with a complete open-source CRT. Start with a selection framework.
- *Why not:* the first is deferred by its own qualification. The second hides binding defects behind unrelated dependencies. The third has no consumer.
- *Consequences:* the first slice proves identity and ownership and deliberately proves little compatibility.

### Unresolved tradeoffs

These are not decided here.

| # | Question | Recommendation |
| --- | --- | --- |
| U1 | One multi-image artifact, or several artifacts per process? | One, per P10. Confirm in RTP.4a's specification. |
| U2 | How is a failed guest initialization root classified in the process result, and does it leave the process `Exited` or `Faulted`? | Decide from a Windows reference in the second slice. |
| U3 | Should two import names that resolve to one native service hold one guest function address? | Yes, by resolving names before the catalogue lookup. No input needs it yet. |
| U4 | Is an explicitly selected, unqualified provider publishable with an acceptance, or only usable for local experiments? | Publishable with a recorded acceptance. The label must survive into provenance metadata. |
| U5 | May `provider-pair` authoring and its Windows and Wine reference capture precede MEM.4? | It changes no production behavior and would shorten RTP.4a. RTP.4a's implementation prerequisites, including MEM.4, are unchanged. Maintainers decide. |
| U6 | Is a per-symbol native override of a guest image's export ever needed? | Not until a consumer shows it. It stays prohibited except for stateless operations. |
| U7 | Where does the domain knowledge for native services live when a second provider first appears? | Beside the catalogue rows, as part of the same authority. Decide with that consumer. |

## Staged implementation roadmap

The foundational sequence is preserved: **MEM.1b → MEM.2a → MEM.2b → MEM.3 → MEM.4.** At the audited revision MEM.1a is the accepted specification and MEM.1b.1 is merged. The rest of MEM.1b and MEM.2a through MEM.4 are pending. EXEC.1 and EXEC.2a are complete as research and qualification. CONC.1 is complete as research. No provider requirement reorders these or expands the memory roadmap.

### Provider requirements mapped to existing work

| Existing work | What providers need from it |
| --- | --- |
| MEM.2a | Several image-typed allocations per address space. Allocations whose policy owner is outside core. |
| MEM.2b | Service summaries for callback, mapping mutation, blocking and retention. Scoped borrows that end before re-entry and do not exceed the semantic read extent. |
| MEM.3, MEM.4 | Stack probes and unwind-free recovery through ordinary instruction recovery, so preserved embedded startup code translates. No stack assumption that a later runtime cannot meet. |
| EXEC | Terminal propagation unchanged. An image-qualified site identity through a versioned diagnostic. An XMM and FP state boundary only for a justified FP consumer. |
| CONC qualification | Guest-thread-scoped runtime state. Retirement while another thread runs a provider callback. Lock-domain identity. All later. |

### Follow-up tasks

| Task | Concrete consumer | Prerequisites | Smallest reviewable scope | Acceptance criteria | Negative controls | Architectural risk | Intentionally excluded |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **RTP.4a — Multi-image binding and root qualification** | The `provider-pair` composition. | MEM.4, RTP.3 approval. | A specification PR for the artifact version, image-qualified recovery and registration changes. Then an implementation PR for slice one. Then slice two with one DLL entry root. | The original entry executes. Exit status matches Windows and Wine receipts at baseline and O2. One shared `provider_total`. Equal function addresses. Rebased provider. Registration rollback and retry. Existing suites unchanged. | Missing export. Stripped relocations at a conflicting base. Wrong machine. Unadmitted entry point, TLS or imports. Writable alias of a slot. Late registration failure. | Duplicate state. Missing roots. Stale callable addresses. Image-ambiguous diagnostics. | Selection input. CRT providers. Cross-image callbacks. Forwarders, ordinals, API sets. Dynamic loading. |
| **RTP.4b — Original runtime preservation** | One licensed application whose runtime is embedded or app-local. | For an embedded runtime: MEM.4 and the instruction coverage the input needs. For an app-local runtime image: RTP.4a. In both cases the platform, callback and exception capabilities that application needs, and a rights disposition for the fixture. | Embedded runtime first, since it needs no multi-image support. An app-local runtime image second. | The same original startup and observations as the reference. Heap, data and TLS ownership preserved. Per-stage receipts with the first concrete blocker. | A build with a recognized routine rebound, to show the mixed-ownership rejection. | Broadening into unbounded Windows compatibility. Inheriting Wine differences silently. | Any substitution of the original runtime. Distribution. |
| **RTP.2c — Conditional provider build reproducibility** | An accepted provider that requires reproducible packaging. **None exists.** | Such a provider, with its behavioral and rights disposition established. | Not scheduled. | Two clean builds with explained differences. Import, export, data and root inventories. Notices. An update rehearsal. No downloads in ordinary builds. | A changed toolchain or header input must change the artifact identity. | Presenting a leaf subset as a full runtime. | Packaging a rejected or deferred RTP.2 candidate. |
| **RTP.5 — Optional guest-aware IR feasibility** | The same small component as native source, PE and guest-aware IR. | A precise access and effect contract after MEM.2b. | A comparison experiment. | An identified benefit over PE translation, or a recorded rejection. Baseline and O2 evidence. | Unsupported intrinsics, exception handling and undefined-behavior assumptions are rejected. | Optimizer assumptions that invalidate guest semantics. | A production IR frontend. |
| **Blueprint integration** | The first application that needs an explicit selection or exclusion. | RTP.4a. A CLI design under the design guide. | A specification of the input and lockfile, then the parser and its conflict diagnostics. | Every row of [difficult cases](#behavior-in-difficult-cases) has a test. Inputs that need no override still need no Blueprint. | Contradictory selections. Digest mismatch. Unqualified provider without acceptance. | Duplicating ABI or platform definitions in configuration. | A registry, downloader or package manager. |
| **Platform profile introduction** | The first input that imports through an API set, or needs a second behavior of one service. | That input and a Windows reference for the difference. | One named profile value and one resolution table or variant. | The plan records the profile and the resolution's provenance. Existing inputs are unaffected. | An API-set name with no mapping stays `unresolved_contract`. | A version catalogue without consumers. | Version reporting beyond what the input reads. |

No other task is justified by this specification. No RTP.2c work is manufactured.

## Memory and Resource Safety

This document changes no memory, lifetime or access behavior. The following states how the proposed architecture preserves the existing guarantees.

| Area | Owner and borrowers | Why the architecture is sound | Evidence and limits |
| --- | --- | --- | --- |
| **Ownership** | Core owns reservations, backing lifetimes and mappings. Each image occurrence owns its writable backing. Each runtime occurrence owns its policy and objects. | The selection rule gives every mutable object and release obligation one owner. Providers get no mapping registry. Exported data has one storage identity. | Current for one image and one native CRT occurrence. Multi-image ownership is proposed and unexercised. |
| **Borrow lifetimes** | Services borrow guest memory through checked copies and the instruction-scoped resolver. | A provider uses only the existing access authority. A retained guest address is a value with no authority. A native pointer never outlives its scope. | Scoped contiguous borrows are planned for MEM.2b and are not relied on here. |
| **Callback transitions** | A callback borrows the current managed invocation. The dispatcher belongs to the compiled call site. | Borrows and low-level locks end before guest entry. The callback reacquires the current view. Targets are matched against proved sets. | Current for same-image initializer and termination callbacks. Cross-image and arbitrary-signature callbacks are excluded. |
| **Failure rollback** | The staged occurrence owns every registration-time acquisition. | Composition validation completes at compile time. Registration stays all-or-nothing, and a failed candidate is destroyed whole. A failed guest initialization is a terminal outcome, not a host rollback. | Current for registration. The retry-after-late-failure path is tested for one image and is a required negative control for RTP.4a. |
| **Retirement** | Close retires mappings and thread records before owners destroy storage. | Host retirement runs no guest code. A provider must be able to release everything it owns without a guest callback. Terminal outcomes stop provider dispatch and release detached resources once. | Current for the legacy termination registry. Retirement with an outstanding detached batch, and under concurrency, is unqualified. |

No guest address is converted to a native pointer by anything specified here, no production source changes, and no admission or publication gate is weakened.
