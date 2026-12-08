# Guest composition: cross-track integration and implementation gates

## Status and evidence boundary

This is the ARCH.2 integration companion to the proposed
[guest composition architecture](../guest-architecture.md). Its new dispositions
are **recommendations awaiting architectural acceptance**. It changes no other
track's decision, source, public ABI, supported configuration or qualification.
Windows x64 → macOS ARM64 remains the sole implementation target.

The source baseline is `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` on December 8,
2026. Source observations below mean that revision. Historical investigations
retain their own audit revisions, which are not silently advanced to this one.
The [inventory and evidence ledger](guest-composition-inventory.md) records the
package's inspected revisions. The design walkthroughs are reasoning, not native
experiments or support claims.

| Input | Authority used here |
| --- | --- |
| ARCH.1 | Merged investigation; D-A1–D-A8 remain labelled recommendations. Their address/lifecycle distinctions inform this proposal; the merge alone does not adopt them. |
| MEM | The memory specification and its explicit MEM.1b.3 dispositions are accepted milestone contracts. MEM.2a.1–2a.4 implementation is present. Open PR #82 is not an implemented baseline. |
| CPU | CPU-D9 and CPU-QD1–QD12 are adopted by the current qualification contract. Other research recommendations keep their status; bounded observations do not certify a whole ISA or profile. |
| EXEC / CONC | Existing runtime ownership/admission is implemented. EXEC.1 and CONC.1 mechanisms remain proposals. MEM explicitly incorporates selected authority, event and metadata requirements without adopting a lease, carrier or scheduler implementation. |
| RTP | A1–A11 are explicit accepted direction. Provider/profile/plan details labelled Proposed remain proposals. Older MEM status rows in RTP describe its historical baseline, not current memory implementation. |
| IO | IO.2a is merged but explicitly pending architectural acceptance. Its operation profiles and implementation gates are inputs to reconciliation, not supported APIs. |
| HOST / BUILD / PATCH | Merged research supplies proposed boundaries. Open HOST.1 #81 and BUILD.1a #80 are separate work, not accepted baseline contracts. PATCH relies on the adopted MEM sealed-image rule but records its enforcement gap. |

Sources: [ARCH.1][ARCH1], [MEM status and decisions][MEM],
[CPU qualification][CPU], [EXEC status][EXEC], [CONC status][CONC],
[RTP direction and decision register][RTP], [IO status][IO], [HOST.0][HOST],
[BUILD.1][BUILD], [PATCH.0][PATCH].

## 1. Integration matrix

The conceptual guest profile supplies semantic constraints to existing owners.
It is not a new memory manager, execution engine, provider resolver, native
target resolver or cache. A projection contains the facts its consumer needs;
it does not become independently editable configuration.

### Contracts exchanged and responsibility overlap

| Track | Contracts ARCH depends on | Contracts ARCH supplies | Potential overlap and recommended owner |
| --- | --- | --- | --- |
| **MEM** | One process-owned address space; allocation/backing/view identity; checked extents; commitment/permissions; scope, revocation and retirement; D-P1 policy-as-data and D-P3 stack direction. | Machine address constraints and ABI pointer representation, composed with platform address policy into a validated enforcement projection. | ARCH explains where constraints originate; platform compatibility chooses guest policy; MEM alone enforces and mutates authoritative memory state. The projection carries no decoder, calling-convention engine or Win32 callback. [MEM][MEM] [ARCH.1][ARCH1] |
| **CPU** | Form/obligation admission, definedness, instruction effects, effective-address semantics and applicable independent qualification. | Explicit guest machine/mode and feature-policy identity, distinct from host ISA/features and platform API availability. | CPU owns instruction semantics and qualification. ARCH composes the selected policy; it cannot derive support from a decoder accepting bytes or a host feature bit. The same CPU-owned policy constrains future feature advertisement. [CPU][CPU] [CPU architecture][CPUA] |
| **EXEC** | Process/thread/invocation admission, tagged results, native continuations, guest frame protection, selected state-publication boundaries. | Machine-specific state schema and ABI call/return requirements bound to the admitted execution profile and entry contract. | Machine semantics define registers/effects; ABI defines boundary obligations; EXEC owns active state, continuation authority and retirement. A profile ID grants neither a complete captured context nor permission to resume one. [EXEC][EXEC] [Execution representation][EXECSTATE] |
| **CONC** | Current managed-chain restriction; accepted MEM event/lifetime/metadata requirements; separately qualified future shared access and carrier protocols. | Selected guest memory-model/access requirements and architectural state requirements, plus required host capabilities through HOST. | CPU defines guest events; CONC qualifies their synchronization/LLVM composition; MEM owns mapping authority; HOST realizes native mechanisms. Neither host ISA equality nor a shared context layout enables concurrent execution. [CONC][CONC] [MEM reconciliation][MEMCONC] |
| **RTP** | One native service-signature authority; coherent provider/state domains; accepted A1–A11; proposed immutable resolved compilation plan and platform profile. | Guest machine/mode/ABI compatibility constraints and per-boundary ABI requirements used by existing binding resolution. | RTP retains provider selection, binding and state-owner assignment. Its Windows PlatformProfile is the platform member of guest composition, not a second profile to synchronize. The resolved plan owns selected facts; guest composition is its semantic projection, not another selector. [RTP identities][RTPIDENTITY] [Resolved plan][PLAN] |
| **IO** | Existing checked services and resource lifetimes; proposed IO.2a family semantics, acquisition/settlement and memory A/B gates. | Pointer/layout/handle encoding constraints, platform service requirements and admitted execution/retention capabilities. | Platform I/O owns guest resource/operation semantics; ABI owns encoding; MEM owns access authority; EXEC owns delivery admission; HOST owns concrete native resources. A retained guest VA or host owner never creates permission to publish completion. [IO][IO] [Typed buffers][BUFFER] |
| **HOST** | Separate build machine and execution host; native target/ABI/layout/toolchain selection and capability qualification; narrow native mechanism owners. | Guest-semantic requirements independent of the native target, to be satisfied or rejected during composition. | HOST selects and validates native execution configuration. ARCH references that result and checks guest requirements against it; it does not define a competing native-target schema, fallback policy or resource interface. [HOST boundaries][HOST] |
| **BUILD** | Guest interpretation/snapshot/execution-contract identities; coherent unit assembly, runtime requirements, target/toolchain identity and conservative reuse. | The semantic dimensions a guest interpretation and artifact compatibility check must bind, with one canonical provenance for each. | BUILD owns identity encoding, cache keys, dependency closure, manifests, linking and publication. ARCH adds required inputs to that contract; it does not own a new hash, cache or compatibility verdict. [BUILD identities][BUILD] |
| **PATCH** | Original/derived content and transformation provenance; ordinary admission after changes; CPU obligations, sealed-image requirements and BUILD invalidation. | Machine/mode/ABI/platform interpretation of patch targets and replacement boundaries. | PATCH owns applicability and declared transformations. CPU/REC own admitted instruction/control semantics; RTP owns provider replacement; BUILD owns resulting snapshots and reuse. No patch annotation overrides profile incompatibility. [PATCH contracts][PATCH] |

### Present assumptions, future integration and blocking scope

| Track | Current architecture-specific assumption or limit | Required future integration and whether it blocks ongoing work |
| --- | --- | --- |
| **MEM** | A 4 KiB guest page, bounded x64 placement constants and fixed stack geometry; registration admission is broader than the placement helper. Native backing and internal address carriers are already separate from guest pointers. | D-P1 introduces a typed policy only with its first consumer, currently MEM.3 PE stack geometry. A second guest needs qualified address exclusions and operation-specific admission. **No new prerequisite for current MEM.2 work.** Do not tighten old descriptor admission as incidental profile cleanup. [Memory gaps][MEMGAPS] [Range code][RANGE] |
| **CPU** | x64 frontend, explicit admitted instruction forms, incomplete architectural state and no general feature-advertisement implementation. | Bind semantics/qualification to machine+mode+features, extend state with concrete instruction/ABI consumers, qualify future advertised features. **Blocks a new form/profile when its required evidence is absent; does not freeze unrelated current work.** [CPU][CPU] |
| **EXEC** | Native calls plus a hybrid register/flag representation; fixed 4 KiB guest stack and synchronous same-thread callbacks. Fault reporting is not full context capture. | Preserve entry-kind distinctions, explicit stack/frame incarnations for MEM.3, and versioned attribution for new consumers. Materialization, context editing or another continuation requires its own gate. **No dispatcher or complete CPU-context ABI prerequisite for ARCH.2 or current MEM.** [EXEC requirements][EXECCONSUMERS] |
| **CONC** | One managed executing chain per occurrence; low-level host APIs retain separate caller obligations. Internal locks do not serialize all generated accesses. | CPU/LLVM/host shared-event qualification, original-binding authority, thread/stack ownership and callback admission precede a second executing guest thread. **Blocks concurrency enablement, not current single-chain development.** [CONC][CONC] |
| **RTP** | `win64::ServiceBinding`, one native legacy CRT occurrence and eight-byte imported-slot writes; guest DLL execution is not implemented by inspection. | Add ABI-compatible bindings/adapters with real consumers, preserve shared state domains, and version artifacts when a new composition needs it. **Blocks incompatible ABI/provider selection or multi-image execution; no registry prerequisite for existing services.** [Catalogue][CATALOGUE] [Registration][REGISTRATION] |
| **IO** | Current typed buffer helpers use the x64 catalogue and a little-endian native scalar representation. Rechecking a numeric VA does not pin its original binding. | For the proposed first file/socket consumers, prove IO.2a stability A or obtain MEM binding-preserving B. Qualify guest layouts/errors separately from native operations. **A/B and lifecycle gates block the relevant new IO profile; they do not make a general async engine an ARCH dependency.** [IO memory authority][IOMEM] [Buffers][BUFFER] |
| **HOST** | ARM64 macOS target and native C layouts are selected in current emission/output; Darwin mechanisms are concrete. | An additional native target needs HOST-owned layout/ABI/startup/mechanism evidence and matching runtime binaries. **Blocks that target's admission; does not change guest semantics or require HOST.1 to merge before this documentation.** [HOST][HOST] |
| **BUILD** | Current lowering embeds selected guest VAs and native target-sensitive IR. Separate native objects/caches do not exist merely because their research is merged. | Bind profile facts into BUILD's existing interpretation/configuration domains; reject mismatched snapshots, context layouts and runtime contracts before assembly. **Blocks unsafe reuse and incompatible assembly, not serial compilation of the current target.** [BUILD][BUILD] |
| **PATCH** | PE-entry rejects writable executable sections, but other entry paths have the documented sealed-code enforcement gap G10. | Select an entry profile with established seals or close the applicable enforcement gap before a production patch relies on them. Preserve original/modified interpretation and qualification identities. **Blocks affected patch admission; ARCH.2 does not claim to fix G10.** [PATCH coherence][PATCHCOHERENCE] |

## 2. Address and data-model handoff

The following is ARCH.2's recommended interpretation of ARCH.1 and the accepted
MEM boundaries, not a replacement memory specification.

| Value or operation | Owner and handoff | Excluded inference |
| --- | --- | --- |
| Internal guest address | Keep the current unsigned 64-bit carrier and checked start/length representation. Frontend/adapters normalize an architectural guest value before handing it to MEM. | Carrier width does not choose ISA mode, pointer size, native address or permitted range. |
| Effective-address arithmetic | CPU frontend and proof transfer functions agree on instruction width, wrapping, extension, segment interpretation and mode. | A final mask cannot repair proofs computed under different arithmetic. Address-size override does not change the whole process policy. |
| Guest pointer representation | ABI defines storage width, byte order and permitted conversions under machine constraints; format-specific fields retain their own schema. | Guest pointers do not follow native `sizeof(void*)`; pointer width does not narrow every guest integer, length, handle or memory event. |
| Guest integer/machine word | Each instruction operand, ABI type and field has its own width and signedness. | A future 32-bit ABI can still pass 64-bit integers; opaque tokens and pseudo-handles are not automatically pointer conversions. |
| Memory extent | MEM checks a complete non-wrapping range, including overflow-safe rounding and backing bounds. `GuestRange` permits a final byte at `UINT64_MAX`. | Do not require an unrepresentable exclusive `2^64` endpoint or wrap each byte of an out-of-envelope request. |
| Guest address policy | Platform selection, executable characteristics and machine constraints yield admitted bounds, exclusions and placement requirements. Core consumes enforcement data. | Nominal capacity or representability does not mean every address is accessible. A placement ceiling is not automatically the validity rule for every legacy descriptor. |
| Guest-memory serialization | ABI or executable-format codec reads/writes the exact guest width and byte order through MEM. An adapter checks representability before publishing a pointer. | Copying a host structure or narrowing a native pointer is not guest serialization. Instruction-defined truncation remains a CPU operation. |
| Native bytes | HOST/backing owner supplies a native storage span; MEM relates it to guest addresses through backing views and scoped access. | A native address above 4 GiB does not prevent a future x86 guest mapping below 4 GiB. Native page size does not determine guest pages. |
| Access width and progress | CPU/API contract specifies event width, intent, order and partial effects; MEM checks the requested event under its admitted contract. | Pointer size does not imply event size; whole-range validation does not establish universal instruction atomicity or Windows fault equivalence. |

Sources: [ARCH.1 width and arithmetic findings][ARCH1], [range implementation][RANGE],
[memory principles and access contract][MEM], [service buffer implementation][BUFFER].

For example, a four-byte guest pointer `0xf1234567` can normalize to the carrier
value `0x00000000f1234567` and serialize to exactly four little-endian bytes in a
future x86 ABI. A hypothetical full-32-bit-envelope range beginning at
`0xfffffff0` with length `0x30` must not become a low-address range through
wrapping. An instruction whose specified effective-address sum wraps to `0x20`
is a different operation; the memory request begins at that normalized value
after machine-specific checks. These are representation examples, not evidence
for an admitted Windows x86 profile or its boundary exception behavior.

**Minimal information for core.** An enforcement projection can carry validated
bounds/exclusions, guest page geometry, alignment/granularity and resource
limits needed by its operations. It does not carry a Windows version selector,
ISA decoder, guest calling convention or service implementation. Public API
rounding/error precedence remains with the platform adapter. Preserve D-P1's
timing: this document specifies provenance and responsibility, not a new policy
class before MEM's named consumer. [D-P1 and D-P3][MEMDECISIONS]

## 3. State, lifetime and effect integration

### Frozen configuration does not freeze guest state

The resolved guest composition is immutable for its admitted execution scope.
Mutable mappings, stack commitment, registers, TLS values, last error, resource
state and future guest current-directory state remain owned by their existing
semantic components. Their legal transitions do not select a new ISA, ABI or
platform implementation. A per-call convention is selected from admitted
boundary contracts; it is not permission to mutate the process ABI midway
through execution. [RTP plan][PLAN] [MEM][MEM] [IO ownership][IO]

Machine mode and ABI availability are process-wide constraints in the proposed
initial model. Future per-thread architectural control state may affect an
instruction only under the CPU contract that owns it. Native TLS routing,
guest-thread identity, invocation identity, stack incarnation and image/runtime
occurrence remain separate. Current dynamic TLS values live in the primary
Windows process-state member, while the core `Thread` holds last error and
invocation association. Their present placement does not establish a general
thread model. [Thread source][THREAD] [Windows state][WINDOWSSTATE] [CONC thread ownership][CONC]

### Stacks and continuations

MEM owns allocation/page/backing authority; EXEC owns active stack/frame
association and retirement; machine/ABI contracts supply SP interpretation,
return-slot width, alignment, home area, preserved registers and origins.
Platform loading policy supplies the guest reserve/commit requirements from
validated metadata. HOST owns the native stack and native ABI. These are
cooperating responsibilities with distinct state owners, not several owners
for the same stack. MEM.3 determines dynamic bound delivery and artifact
evolution. [Managed stacks][MEMSTACK] [EXEC consumer requirements][EXECCONSUMERS]

The existing native continuation carries state that the execution record does
not continuously materialize. A future memory-only quiescence point therefore
cannot be advertised as a guest context-inspection or edited-RIP resumption
point. Likewise, a future larger guest reserve does not establish safe unlimited
native recursion. Windows unwind metadata, a guest fault record and host-native
unwind facilities each describe different contracts. [EXEC state/publication][EXEC]

### Runtime providers and I/O

A reusable semantic algorithm can sit behind two qualified ABI adapters when
both satisfy its complete state/effect contract. Keep the algorithm's semantic
state owner, the single native signature catalogue and the original allocation
domain. Selecting the same implementation does not imply shared runtime state;
selecting a different ABI does not permit mixing incompatible state layouts.
Guest-compiled provider code still passes ordinary instruction/admission and
memory rules; native services still use explicit catalogue adaptation.
[RTP selection and effects][RTP] [Catalogue][CATALOGUE]

For platform structures, RTP's proposed PlatformProfile owns the required
observable fields/behavior; ABI specialization determines their concrete guest
layout and marshals them. This refines responsibility without creating another
Windows-profile catalogue. A host `struct`, fd or pointer is not a portable
guest representation. The current `GuestBuffer` intentionally assumes matching
little-endian native integers for its current x64 target; expansion needs an
explicit codec or a qualified retained fast path. [RTP profiles][RTPPROFILES]
[Buffers][BUFFER]

Retained owner references preserve storage, not permission or admission. For
IO.2a's proposed initial synchronous consumers, memory profile A requires the
whole-call stability proof specified there; current `GuestBuffer` alone cannot
provide original-binding profile B. A later async or retained operation needs
MEM authority for the original binding and EXEC delivery/cutoff rules. An
immutable architecture profile neither supplies those capabilities nor makes
already committed native I/O reversible. [IO memory authority][IOMEM]
[EXEC retained operations][EXEC]

## 4. Leakage and reconciliation ledger

These findings describe limits or overlaps, not all defects in the current
supported target. None requires reopening accepted MEM decisions. ARCH.2
records the owner of the next decision and its enablement boundary.

| ID | Evidence and classification | Proposed disposition and gate |
| --- | --- | --- |
| **ARCH-X1** | **Naming/authority overlap:** RTP already proposes PlatformProfile and ResolvedCompilationPlan; HOST already proposes native target selection. | Reuse these owners. Guest composition is a semantic projection/member of the same resolved plan and references the HOST target result. Review exact representation with the first consumer; no second profile registry. [RTP][RTP] [HOST][HOST] |
| **ARCH-X2** | **Current policy leakage:** core placement uses `0x00007fffffffffff`; Win32 VM uses `0x7ffffffeffff`; fixed stack constants are public and consumed by the compiler. The constants describe different operations. | Normalize provenance and deliver needed enforcement data at the accepted consumer boundary. Do not replace every constant with one limit or tighten descriptor admission implicitly. MEM owns the integration. [Placement][PLACEMENT] [VM policy][VMPOLICY] [Execution constants][EXECSTATE] |
| **ARCH-X3** | **Current ABI specialization:** eight-byte import writes, fixed x64 entry geometry and little-endian scalar buffer helpers. | Keep current contract explicit. Add field-width/layout adapters only with a second admitted ABI; version artifact/runtime representation before admission. RTP/EXEC/MEM/HOST jointly validate their own boundary. [Registration][REGISTRATION] [Buffers][BUFFER] |
| **ARCH-X4** | **Future thread-ownership pressure:** primary TLS is process-owned storage, architectural state is hybrid, and callback routing uses host TLS. | Preserve present single-chain scope. CONC/EXEC own future thread-state migration and context publication; ARCH supplies schema/requirements, no universal CPU structure. [Thread source][THREAD] [Windows state][WINDOWSSTATE] [EXEC][EXEC] |
| **ARCH-X5** | **Existing alignment limit:** one canonical backing view does not prove guest/native congruence for every admitted alias; atomic admission still checks both alignments. | Preserve G9 and current outcomes. Another guest/host profile cannot claim host-independent alignment results before MEM/CPU/HOST qualify its view/access contract. [Memory congruence][MEM] |
| **ARCH-X6** | **Existing sealed-code enforcement gap:** G10 remains outside PE-entry admission. Runtime code changes would invalidate translation/proofs even if bytes remain accessible. | PATCH and the owning compiler/MEM track close or exclude the affected entry paths before new patch admission. ARCH records profile limitations; no support inference from writable code metadata. [PATCH coherence][PATCHCOHERENCE] |
| **ARCH-X7** | **Future retention gap:** current buffers resolve a numeric VA on each access; IO.2a A/B selection remains proposed and gated. | Execution/IO capabilities in a profile must bind the actual memory/settlement guarantee. MEM supplies B only if a real consumer cannot establish A; IO cannot mint it locally. [IO][IO] [Buffers][BUFFER] |
| **ARCH-X8** | **Artifact identity overlap:** BUILD already defines image interpretation, semantic snapshot and native/execution configuration; current output embeds target data layout and guest placement. | Feed composition facts into those identities. No ARCH-specific cache or claim that current LLVM IR is host-neutral. Exact dependency-based reuse remains BUILD work. [BUILD][BUILD] |
| **ARCH-X9** | **Historical status drift:** RTP/EXEC/CONC audit inventories predate implemented MEM.2a; current IO document still labels its new decisions pending acceptance. | Preserve historical reports; use current code and explicit adoption records for baseline claims. Neither an old “planned” row nor a recent merge silently changes acceptance. [MEM status][MEM] [RTP status][RTP] [IO status][IO] |

## 5. Staged implementation recommendation

This is a recommended sequence after ARCH.2 acceptance, not a change to other
tracks' milestones or authorization to implement future targets.

| Stage | Smallest useful change | Review/validation gate |
| --- | --- | --- |
| **ARCH.3: resolve current-target identity** | Audit and name the current guest machine/mode, platform subset, ABI contracts and entry-profile distinctions at existing compiler/registration seams. Specify how those facts are owned by the resolved compilation plan and consume HOST/BUILD values. Select one concrete consumer before adding a type. | Preserve current successful and rejected inputs, legacy entry semantics, native C layout and artifact v1–v8 meaning. Negative composition examples cover contradictory machine/format/ABI, provider and native target. If no consumer needs a production value yet, deliver the bounded integration contract first. |
| **First policy consumer** | MEM.3 supplies its accepted immutable enforcement/stack data and owns artifact/bounds delivery. ARCH provides provenance from admitted machine/ABI/platform and PE metadata. | Dynamic stack and address-policy evidence remains MEM-owned. No incidental descriptor rejection, pointer narrowing or native-stack guarantee. |
| **Provider/ABI consumer** | RTP's next real provider or boundary adds explicit compatibility constraints through the shared catalogue/plan. | Coherent state domains, exact guest data layout, effect/return/callback rules, memory scope and unsupported selection tests. No unused ABI registry. |
| **Native target consumer** | HOST supplies another qualified target/layout/mechanism implementation while retaining guest composition. BUILD binds the new native configuration. | Native layout/runtime/startup/toolchain evidence plus the required guest differential observations. Same ISA is no exemption. |
| **Second guest consumer** | Only after a separately authorized target task: specialize decoding/state, executable metadata, ABI codecs and platform policy; retain common memory/lifetime mechanisms. | Independent guest-reference observations, CPU-D9, correct pointer/range boundaries, matching provider/artifact contracts and explicit rejection of mixed or unsupported modes. |
| **Broader state/retention consumers** | EXEC/CONC/IO introduce context capture, threading or retained completion only for their named capability. | Their existing lifetime, event, original-binding, progress and terminal gates. Profile declaration cannot substitute for implementation evidence. |

ARCH.3 should **not** implement x86, another OS, a generic CPU context, a plugin
registry or a new persistent artifact schema. Its useful result is agreement on
the first current-target consumer and a testable, single-authority handoff.

## 6. Precise open investigations

1. **Profile representation and freeze point:** choose the minimal current-target
   consumer with RTP/BUILD/HOST, then specify how observed image facts, explicit
   selections and resolved execution data are frozen without duplicate plan
   ownership. No public configuration API is selected here.
2. **Windows x86 policy:** before admission, qualify exact supported address
   envelopes/exclusions, large-address-awareness behavior, segment/address-size
   boundary exceptions, pointer/handle layouts and ABI variants. ARCH.1's
   mathematical examples are not that qualification.
3. **Data-layout division:** identify the first platform structure or new ABI
   whose required fields differ, and validate an ABI codec against the selected
   platform contract; do not infer all guest layouts from a target data layout.
4. **State publication:** with EXEC's first diagnostic/resumption consumer,
   define the exact machine state, validity/origin and effect-phase information
   needed. Do not turn the existing register array into an async context API.
5. **Feature policy:** CPU must bind any future advertised feature to admitted
   instruction/state/memory requirements and independent evidence, including
   vendor-specific exclusions. Host capabilities satisfy implementation needs;
   they do not select guest-visible promises.
6. **Reuse and schema:** BUILD/RTP/HOST must review the first compatibility
   consumer and versioned boundary. No cross-profile reuse or artifact-schema
   amendment is established by this document.
7. **Existing gaps:** G9, G10 and IO memory A/B remain explicit gates for the
   expansions that depend on them. Their investigation belongs to their owners;
   no new blocker is added to unrelated current work.

## Memory and Resource Safety

This package makes no production acquisition, transfer, access or release change.
The review preserves the managed occurrence as process owner, MEM as
allocation/view/backing authority, EXEC as continuation/admission owner, platform
and provider components as semantic-state owners, and concrete host objects as
native resource owners. Compiler and service consumers borrow only within their
existing contracts. Pending configuration is not access authority; retained
storage is not continuation or completion permission. No new sanitizer workload
or native execution result is claimed; document validation checks structure and
traceability only.

[ARCH1]: guest-architecture-extensibility.md
[MEM]: ../guest-memory-architecture.md
[MEMDECISIONS]: ../guest-memory-architecture.md#reconciled-decisions
[MEMCONC]: ../guest-memory-architecture.md#reconciliation-with-conc1
[MEMGAPS]: ../guest-memory-architecture.md#current-implementation-gaps
[MEMSTACK]: ../guest-memory-architecture.md#managed-guest-stacks
[CPU]: ../instruction-qualification.md
[CPUA]: guest-cpu-architecture.md
[EXEC]: guest-execution-state-research.md
[EXECCONSUMERS]: guest-execution-state-research.md#9-requirements-by-consumer
[CONC]: concurrent-guest-execution-research.md
[RTP]: ../runtime-provider-architecture.md
[RTPIDENTITY]: ../runtime-provider-architecture.md#identity-model
[RTPPROFILES]: ../runtime-provider-architecture.md#windows-compatibility-profiles
[PLAN]: ../runtime-provider-architecture.md#resolved-compilation-plan
[IO]: ../guest-io-architecture.md
[IOMEM]: ../guest-io-architecture.md#memory-authority
[HOST]: host-platform-portability.md
[BUILD]: compilation-unit-contracts.md
[PATCH]: binary-modification-contracts.md
[PATCHCOHERENCE]: binary-modification-contracts.md#3-executable-coherence-adopted-rule-and-enforcement-limits
[RANGE]: ../../runtime/include/forge/guest_range.h
[EXECSTATE]: ../../runtime/include/forge/process.h
[THREAD]: ../../runtime/src/core/instance.h
[WINDOWSSTATE]: ../../runtime/src/compat/process_state.h
[CATALOGUE]: ../../runtime/include/forge/service_signature.h
[BUFFER]: ../../runtime/include/forge/service_memory.h
[REGISTRATION]: ../../runtime/src/managed_process.cpp
[PLACEMENT]: ../../runtime/src/core/address_space.cpp
[VMPOLICY]: ../../runtime/src/compat/win32/virtual_memory.h
