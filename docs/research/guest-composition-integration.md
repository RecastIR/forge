# Guest composition: cross-track integration and implementation gates

## Status and evidence boundary

This companion records the accepted ARCH.2 integration direction and the ARCH.3
reconciliation of the [guest composition architecture](../guest-architecture.md).
The maintainer's explicit ARCH.3 task on December 8, 2026 accepts ARCH.1
D-A1–D-A8 and ARCH.2 ARCH2-D01–D18 with their original scope, conditions and
deferrals. That instruction, not either PR's merge, supplies acceptance.
**New ARCH.3 recommendations remain subject to architectural review.** No other
track's proposal is adopted by reference, and no production behavior changes.
Windows x64 → macOS ARM64 remains the sole implementation target.

Sections 1–6 retain the ARCH.2 investigation at
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`; their source observations remain
historical. Section 7 reconciles current main
`49405676941d95289b7e6fd7d3993eed2519ae0f` and explicitly pinned pending heads.
The [inventory and evidence ledger](guest-composition-inventory.md) records those
inputs and acceptance separately. Walkthroughs and reconciliation are source-based
reasoning, not fresh native experiments or support claims.

| Input | Authority used here |
| --- | --- |
| ARCH.1 / ARCH.2 | Their scoped decisions are accepted by the explicit ARCH.3 task above. Historical source observations and owner-specific deferrals remain unchanged; merge status is not the acceptance authority. |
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

The following is ARCH.2's accepted scoped interpretation of ARCH.1 and the accepted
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

| ID | Evidence and classification | ARCH.2 disposition and owner gate |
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

This is the historical ARCH.2 sequence, now accepted within its stated scope.
Section 7 and the canonical ARCH.3 specification refine its first step without
changing other tracks' milestones or authorizing implementation of future targets.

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

1. **Profile representation and freeze point:** this ARCH.2 question is addressed
   by the ARCH.3 recommendation in section 7 and the canonical specification.
   Implementation still requires the stated acceptance and HOST integration
   prerequisites. No public configuration API is selected.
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

## 7. ARCH.3 current cross-track reconciliation

This section recommends the owner handoffs for ARCH.4. The
[canonical model and implementation specification](../guest-architecture.md)
own configuration selection, compatibility and the exact implementation scope;
the [decision ledger](guest-composition-decisions.md) records acceptance questions.
The following inputs retain their own dispositions. An inspected implementation
on an open branch is neither main behavior nor an accepted architectural contract.

### Contract inventory and owner handoffs

| Track | Status at the investigated main or pinned pending input | Reconciled handoff and retained authority |
| --- | --- | --- |
| **MEM** | D-P1–D-P7 retain their accepted dispositions; MEM.2a.1–4 are implemented. Pending #82 `4c2ebe6a6242d42754e1e0e47f81f49244395ad7` was inspected for reservation/envelope and backing changes. | CPU normalizes machine addresses; ABI encodes pointers; platform composition supplies operation-specific enforcement parameters. MEM alone owns allocation, binding, backing, access and retirement. No guest descriptor dependency enters core. MEM.3 owns first varying stack-policy materialization and artifact/bounds delivery. [MEM][MEM] [Pending MEM][MEM82] |
| **CPU** | CPU-D9 and CPU-QD1–QD12 are adopted; CPU.3d is on investigated main with bounded sequence claims and separately outstanding evidence requirements. | One frozen guest interpretation supplies decoder context; the recovered group carries it to shared operand/proof/lowering paths. CPU retains forms, effects, definedness, machine-specific memory/exception semantics and qualification applicability. Neither a descriptor nor extra host features expands instruction admission. [CPU][CPU] [CPU.3d][CPU3D] |
| **EXEC** | Current managed/legacy entry behavior is implemented. EXEC.1's broader state/resumption design remains proposed. Pending #84 `8defef4e0bee5b82d31ac74b3a2f870faa7a4ae2` qualifies existing terminal propagation, not a new state ABI. | Guest mode is separate from `EntryMode` and `LiftOutput`. CPU/ABI supply state and frame requirements; EXEC owns process/thread/invocation identity, admission, protected continuations, fault/terminal attribution and retirement. No universal context or managed-process requirement is added to legacy entry. [Entry contracts][LIFT3] [Pending EXEC][EXEC84] |
| **CONC** | Selected MEM event/lifetime obligations are adopted; detailed CONC.1 mechanisms remain proposed. Pending #87 `e23a4022a970f33e6359f0d4269a5929565a9be5` retains a conditional scalar candidate and blocked native qualification. | Composition constrains guest event/state requirements and required native facilities. CONC/CPU must qualify all ordinary, atomic, helper and alias routes; MEM retains mapping authority; HOST supplies native mechanisms. Keep one managed executing chain and existing callback/carrier restrictions. [CONC][CONC] [Pending scalar qualification][CONC87] |
| **RTP** | A1–A11 are accepted direction; `PlatformProfile`, `ResolvedCompilationPlan` details and broader composition mechanisms retain their proposed/planned status. | The conceptual guest profile is the guest member/projection of the future resolved plan. Until it exists, compiler admission owns the small selected value. Reuse RTP's platform semantic authority, provider provenance, runtime occurrence and state-domain assignment, and the sole native service catalogue. No complete RTP implementation prerequisite. [RTP][RTP] [Resolved plan][PLAN] |
| **IO** | IO.2a is merged but IO-A01–A24 remain explicitly pending acceptance. Current synchronous services are the production baseline. | Profile constraints cover platform, data layout/byte order and ABI family. Individual service/operation contracts own handle codecs, exact structures, error/probe ordering, partial effects, retention, cancellation and completion. MEM access/binding and EXEC delivery authority remain separate gates. [IO][IO] [I/O memory authority][IOMEM] |
| **HOST** | Pending #81 `8a13178853461d0887545ce5f9f8ee7a12ec4118` introduces `GuestInterpretation`, guest validation and resolved native target; it is not accepted main infrastructure. | Reuse its guest value after owner acceptance/integration; clarify guest admission as compiler authority and native resolution as HOST authority. A native-only result cannot attest guest admission. Guest recovery must not depend on `TargetMachine` lifetime. Preserve native ABI/layout, build environment, toolchain and runtime/startup compatibility owners. [Pending type][HOST81TYPE] [Pending resolver][HOST81IMPL] |
| **BUILD** | BUILD.1 identities/snapshots remain research proposals. Pending #80 `e6630280b45e3facab83b99061a39da76062c199` detaches publication/backend ownership. | Guest semantic facts are inputs to BUILD's image interpretation and configuration identity, not an ARCH key. BUILD retains snapshot closure, partition/unit identity, native compatibility, reuse and publication. Copy only facts actually needed after frontend release; do not retain image/MC/group/native-target borrows. [BUILD][BUILD] [Pending lifetime boundary][BUILD80] |
| **PATCH** | PATCH.0 is historical research; pending #88 `9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67` proposes bounded transformation contracts, not production support. | Original and derived images keep separate bytes, observations and provenance while using the same compiler guest-selection authority. Machine/ABI applicability cannot override CPU/REC admission. Conservatively regenerate dependent products through BUILD; retain every applicable G10 sealing gate. [Pending PATCH contract][PATCH88] |
| **REC** | Pending #89 `155d2eb1788212bff6c6d52e79fd224985de29c2` recommends D1–D11; its structural pilot grants no execution or CPU qualification. | Bind recovered facts to immutable image/decode context and exact entry evidence. Keep source instruction identity, graph/function views and native emission ownership distinct. Resolve its proposed BUILD amendment before shared-source identity implementation; defer recombination representation. [Pending REC contract][REC89] |

The inventory also inspects pending CI.4c #79 at
`0a70e08948a6480298886cc8f4bd8defcc4608b7`. Its PE-entry return-width/lifecycle
correction is proposed and native evidence is pending. ARCH.4 preserves current
full-RAX `RETURNED` behavior. An ordinary translated function, including a selected
function emitted as a managed artifact, is not an original PE-entry retirement
contract. EXEC/platform/startup owners must qualify any later correction at the
proper entry boundary; do not globally narrow results because the guest is x64.
[Pending lifecycle investigation][CI79]

### Minimum information for MEM.3

ARCH supplies provenance and compatibility constraints, not a new memory-policy
object ahead of D-P1's consumer. The current wide carriers, nonwrapping extents,
guest-page constant and separate native geometry remain. D-P2's canonical backing
view does not imply alias congruence; D-P5–D-P7 retain their allocation-class,
sparse-storage, decommit and reclamation limits. D-P4's tooling direction is
unchanged. In particular, placement, Win32 API admission and legacy descriptor
admission must not be collapsed into one address mask. [D-P1–D-P7][MEMDECISIONS]

| Required fact | Authoritative source | MEM.3 delivery and consumer |
| --- | --- | --- |
| PE stack reserve/commit and relevant executable characteristics | Immutable parser observation, validated under selected Windows platform/ABI rules | Compiler artifact requirements; runtime admission before stack allocation. ARCH.4 adds no metadata parser or invented defaults. |
| SP/return width, growth direction, alignment, home area and callback-frame obligations | Machine semantics and entry-specific guest ABI contract | Lowering/startup requirements; separate from host ABI and native stack geometry. |
| Guest page/granularity, envelope/exclusions, rounding, reserve/commit/guard policy and resource caps | Guest platform/process composition under D-P1 | Immutable enforcement data at the first varying consumer; core receives numeric/state-machine parameters, not an ISA/RTP/Win32 policy engine. |
| Stack base, live bounds, commitment, guard and incarnation | MEM/EXEC process/thread composition | Actual runtime allocation and generated-code bound delivery. D-P3 owns artifact evolution; live stack identity is not immutable compilation identity. |
| TIB StackBase/StackLimit | Windows ABI projection from authoritative stack context | Guest-visible fields updated consistently; guest writes do not change safety bounds. |
| Fault/effect phase, protected frame and retirement | CPU/EXEC contracts | Retry only uncommitted effects while preserving prior committed writes and metadata; no full context-capture prerequisite. |
| Native recursion limit | HOST/EXEC native continuation contract | Separately qualify native stack exhaustion; a larger guest reserve supplies no additional native stack. |

The compiler's current `GuestMemory` constants derive shared runtime constants;
these are valid projections of the fixed contract. GPR counts, return-slot widths
and ABI field offsets in specialized code are not independently selected profile
values. MEM.3 changes only its required consumers, with Windows geometry,
guard/effect, artifact, bounds-delivery and lifetime qualification. None of those
capability gates is a prerequisite for ARCH.4's compiler-local handoff.
[Current stack projection][STACK3] [Managed stack direction][MEMSTACK]

### Interpretation, native target and compiler lifetime

The recommended choice is **Alternative D: integrate through HOST's existing
candidate representation**, conditional on its acceptance and availability. The
conceptual `GuestExecutionProfile` does not become a companion production tuple.
The compiler's input/composition boundary selects and validates one immutable
guest value. HOST consumes that value and resolves the independent native target;
future RTP composition incorporates the same value rather than selecting it again.

Two specific integration gaps justify the narrow change:

1. `resolveTarget(image, request)` validates guest facts, but
   `resolveNativeTarget(request)` constructs the same native result with a default
   guest value and no image validation. The latter value cannot authorize guest
   recovery. Make validated-guest availability explicit without a second selector.
2. Recovery still privately selects `x86_64-pc-windows-msvc`, `generic` and empty
   decoder features. Consume the image-admitted value at recovered-group/decoder
   construction and derive those unchanged settings through the x86 frontend.
   Shared operands, proofs and lowering consume that same context; do not scatter
   separately mutable mode/triple/feature settings among them.

The pending request's `addressBits` is not pointer layout, platform envelope,
canonical-address validation, native pointer size or MEM's internal carrier.
Similarly, a COFF machine tag is observed format data, not a universal ISA
taxonomy. Preserve the current validated combination; defer generalized fields
until actual consumers need them. Keep existing x64 semantics and CPU-D9.
[HOST guest validation][HOST81IMPL] [Current decoder][RECOVERY3]

Bare recovery and input analysis need no native target-machine owner. A small
factory-controlled guest value/view or a narrow extraction of the guest seam can
establish this dependency direction; exact C++ form belongs to ARCH.4 review.
If the HOST seam is not accepted/available, retain current specialization and
defer the handoff, or obtain explicit acceptance for a coordinated extraction.
Do not independently recreate HOST's value while its contract is unsettled.

Freeze guest interpretation before decoding; converge discovered requirements,
recovery and dependent proofs before full compilation freeze. New compatible
imports/callbacks extend the worklist; contradictions reject or begin a new
attempt with dependent products discarded. Native resolution must precede the
first native-layout-sensitive consumer; preserve HOST's existing early ordering
when integrating its implementation. Changing native settings after populated
IR cannot be repaired by changing its triple. [Canonical lifecycle](../guest-architecture.md)

At pending BUILD.1a's detached boundary, `PublicationIdentity` protects physical
input/path identity; it is not a semantic snapshot. `NativeCompilation` owns its
backend inputs after frontend release. Copy only consumed immutable facts into
owned products when needed, and retain no `ParsedImage`, MC, recovery or native
target references there. Planned guest base/relocations and image roles can affect
compiled code; live process/image-occurrence tokens and native addresses cannot
become persistent compilation identity. BUILD owns encoding, invalidation and
compatibility, with no ARCH fingerprint or parallel artifact protocol.
[BUILD identity domains][BUILD] [Pending backend lifetime][BUILD80]

### Runtime capability constraints

Static compatibility grants no permission to access memory, execute a callback,
publish retained output or start a second guest chain. Current legacy and managed
entry paths retain separate context storage, admission, result and retirement
rules; artifact versions 1–8 retain their existing x64 interpretation. A register
array/diagnostic fault record is not a complete resumable machine context.
[Entry implementation][LIFT3] [Runtime architecture](../runtime-architecture.md)

For IO's proposed profile A, prove stability throughout admission, snapshot,
native operation and publication, covering host mutation, borrowed storage,
callbacks/reentry, mapping/permission changes and stack metadata. A single guest
chain or copied input alone is insufficient. Profile B binds the original
allocation/view/backing/extent/access and checks current authority at actual
access, ordered with mutation; MEM supplies it. Each output needs its own valid
authority. Cancellation request/acknowledgment, native completion, publication,
notification and retirement remain distinct. Guest ABI establishes representation;
operation contracts retain exact fields, sentinels, side-effect ordering and errors.
[I/O authority and gates][IOMEM] [Current scoped buffers][BUFFER]

For concurrency, a shared backing or host atomic operation does not establish the
guest memory model. CONC/CPU qualify the complete access population and execution
metadata before admission; HOST realizes required facilities. Additional native
CPU capabilities are compatible unless selected guest exposure or instruction
admission contradicts the guest policy. No feature advertisement, shared-event
lowering change or concurrency implementation is part of ARCH.4.
[MEM concurrency reconciliation][MEMCONC] [Pending scalar requirements][CONC87]

### Reconciliation findings and implementation dependency matrix

These findings distinguish actual overlapping proposals from absent future
mechanisms. The recommended dispositions require the scoped acceptance recorded
in the decision ledger; they do not amend another owner's decisions silently.

| Finding | Classification and evidence | Recommended owner resolution | Blocking scope |
| --- | --- | --- | --- |
| **ARCH3-X01 — guest selection ownership** | **Missing integration contract:** HOST candidate carries facts also described by conceptual ARCH composition. | One compiler-selected value; HOST consumes it, future RTP plan owns/projects it. No companion profile. | Settle before ARCH.4 materialization. |
| **ARCH3-X02 — native-only guest value** | **Compatible with clarification:** default guest fields exist without image admission in native-only resolution. | Make admitted-value availability explicit; native-only resolution cannot supply it. This is a pending API ambiguity, not a demonstrated main miscompilation. | ARCH.4 negative handoff test. |
| **ARCH3-X03 — selected guest versus decoder** | **Missing integration contract:** validated HOST request does not reach the actual decoder. | Pass the same admitted context to the group; derive unchanged guest MC settings. | ARCH.4's initial concrete consumer. |
| **ARCH3-X04 — policy/stack data** | **Compatible with clarification:** MEM D-P1/D-P3 define consumer timing and separate authority. | Deliver only the MEM.3 information above; preserve all D-P decisions and legacy range admission. | MEM.3 capability, not ARCH.4. |
| **ARCH3-X05 — instruction evidence** | **Compatible:** CPU-QD/CPU-D9 separate recognition, admission and qualification. | Retain current selectors and exact evidence applicability; no profile-wide pass or new feature promises. | Any support expansion; current representation wiring preserves the gate. |
| **ARCH3-X06 — entry versus machine mode** | **Compatible with clarification:** legacy, managed and PE-entry contracts differ under the same guest. | Preserve entry/output identity and live EXEC authority, including unresolved CI.4c lifecycle work. | ARCH.4 behavior preservation; lifecycle correction remains owner work. |
| **ARCH3-X07 — shared events and retained I/O** | **Deferred capability-specific requirement:** CONC native qualification and IO A/B/settlement gates remain open. | Preserve access, synchronization, retention and delivery gates; no new runtime dependency for naming guest interpretation. | Future concurrency and operation profiles only. |
| **ARCH3-X08 — RTP plan prerequisite** | **Compatible with clarification:** full provider composition is proposed. | Current compiler owns the small value; retain PlatformProfile/state-domain/catalogue authorities for future composition. | No complete RTP prerequisite for ARCH.4. |
| **ARCH3-X09 — BUILD identity/lifetime** | **Compatible with clarification:** semantic guest identity differs from physical publication protection and live occurrence identity. | Feed BUILD inputs without an ARCH key; retain owned detached backend products. | Integrate with #80 if landed; no partition/cache prerequisite. |
| **ARCH3-X10 — PATCH applicability and G10** | **Deferred capability-specific requirement:** pending PATCH requires complete reachable/access-path sealing. | Revalidate derived interpretation; preserve G10 for roots, ordinary callees, direct/checked accesses, aliases and retained native borrows. PE-entry root rejection alone is insufficient; data-only edits retain the gate. | PATCH production admission, not the ARCH.4 handoff. |
| **ARCH3-X11 — REC/BUILD instruction identity** | **Concrete architectural conflict between proposals:** BUILD includes body identity; REC proposes shared image/context source anchors. | Explicit owner-reviewed amendment before REC identity adoption; keep function membership/entry proofs and unique native-definition ownership separate. | REC production identity/recombination, not ARCH.4. |
| **ARCH3-X12 — alignment and extra native facilities** | **Deferred capability-specific requirement:** G9 alias congruence remains distinct from canonical backing and native features. | MEM/CPU/HOST retain guest/native alignment checks and qualify each required view/access contract. | Affected accesses or new profiles; no incidental restriction change. |

| Dependency or integration | Needed before ARCH.4? | Owner and concrete sequencing rule |
| --- | --- | --- |
| ARCH.3 representation/lifecycle decisions | **Yes** | Explicit architectural acceptance of this narrow integration and its tests. |
| HOST guest-admission seam | **Yes, conditionally** | Accept/land the relevant #81 seam, or separately accept a coordinated narrow extraction. Retain Alternative A while unsettled; never duplicate selection. |
| Current parser, recovery and entry contracts | **Yes; already present** | Preserve observed facts, current success/rejection behavior and independent entry modes; wire one admitted value before decoding. |
| CPU qualification and actual native preservation | **Yes, as applicable** | Existing CPU-D9 remains; exact affected decoder/IR/native integration must pass its required current-target checks. No second host or new form is required. |
| Pending BUILD.1a ownership change | **Integration if landed; not a capability prerequisite** | Preserve detached owned products and publication protections; rebase against its actual accepted interface. |
| Full RTP plan/provider registry or BUILD units/cache/schema | **No** | Keep future owner contracts and state domains; introduce none to serve this handoff. |
| MEM.3 policy/stack/versioned bound delivery | **No** | MEM/EXEC own its varying-data consumer and qualification; ARCH supplies provenance constraints only. |
| EXEC.2b / CI.4c wider lifecycle decisions | **No** | Preserve current entry/result/retirement behavior; do not import pending corrections or claim their qualification. |
| CONC.2a shared-event qualification / IO A/B and completion | **No** | Those owners continue independently; retain their enablement gates without changing lowering or runtime admission. |
| G9 congruence / G10 sealed-code enforcement | **No for unchanged ARCH.4 behavior** | Remain required for affected new accesses, transformed artifacts and recombination capabilities. ARCH does not close either gap. |
| REC source-identity amendment and partial recombination | **No** | REC/BUILD/CPU/EXEC reconcile source/view/emission identity and incoming-state, effect, fault and continuation obligations before new admission. |

Independently recovered regions must bind their own image/decode context and
metadata/load assumptions, and agree on shared entry/ABI/state/effect contracts. A new
entry can invalidate incoming-state or absence proofs even when bytes and source
instruction identities remain equal. REC may retain structural facts without
granting execution; BUILD owns dependency/reuse decisions and native definitions.
Source deduplication does not mandate native deduplication, cross-function LLVM
branches or one object per block. Concrete recombination representation remains
deferred. These are integration constraints, not an implementation in this task.
[REC identity amendment and partial-translation gates][REC89] [BUILD snapshots][BUILD]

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
[MEM82]: https://github.com/RecastIR/forge/blob/4c2ebe6a6242d42754e1e0e47f81f49244395ad7/runtime/src/core/address_space.h
[CPU3D]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/docs/research/cpu3d-implementation.md
[EXEC84]: https://github.com/RecastIR/forge/blob/8defef4e0bee5b82d31ac74b3a2f870faa7a4ae2/docs/research/managed-fault-retirement-qualification.md
[CONC87]: https://github.com/RecastIR/forge/blob/e23a4022a970f33e6359f0d4269a5929565a9be5/docs/research/shared-scalar-memory/semantics.md
[HOST81TYPE]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.h
[HOST81IMPL]: https://github.com/RecastIR/forge/blob/8a13178853461d0887545ce5f9f8ee7a12ec4118/compiler/src/target/configuration.cpp
[BUILD80]: https://github.com/RecastIR/forge/blob/e6630280b45e3facab83b99061a39da76062c199/docs/research/compilation-backend-lifetimes.md
[PATCH88]: https://github.com/RecastIR/forge/blob/9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67/docs/binary-transformation.md
[REC89]: https://github.com/RecastIR/forge/blob/155d2eb1788212bff6c6d52e79fd224985de29c2/docs/research/block-oriented-code-recovery.md
[CI79]: https://github.com/RecastIR/forge/blob/0a70e08948a6480298886cc8f4bd8defcc4608b7/docs/research/entry-lifecycle-semantics.md
[LIFT3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/lift.cpp
[RECOVERY3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/recovery.cpp
[STACK3]: https://github.com/RecastIR/forge/blob/49405676941d95289b7e6fd7d3993eed2519ae0f/compiler/src/lift/memory.h
