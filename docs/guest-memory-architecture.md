# Guest virtual memory architecture

This document specifies how Forge represents and accesses the memory of a translated Windows guest. It defines one authoritative guest address space, the state it holds, who owns that state, how generated code and runtime services may access it, and how the compiler and runtime agree on what an optimization may assume. It is the contract for the MEM milestones: experiments (MEM.1b), the common foundation (MEM.2a and MEM.2b), managed stacks (MEM.3) and stack-balanced startup recovery (MEM.4). [Research input](research/guest-memory-investigation.md) · [Concurrency research (CONC.1)](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md) · [Program architecture](program-architecture.md#guest-invocation-and-memory) · [Runtime architecture](runtime-architecture.md#guest-process-and-address-space)

## Status and scope

**Status.** Architecture and semantic contracts, written as MEM.1a and reconciled by MEM.1b.3. Those two revisions changed no compiler or runtime behavior. Implementation stages update this document as they land. [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities), [MEM.2a.2](#mem2a2--explicit-backing-ownership-and-canonical-views), [MEM.2a.3](#mem2a3--authoritative-sparse-page-state) and [MEM.2a.4](#mem2a4--transactional-publication-and-resource-accounting) have landed. The MEM.1a text was written against Forge `cf96dde`, the revision audited by the research report and the head of `main` at that time, and it re-audits the runtime and compiler sources at that revision. [Reconciliation with the research](#reconciliation-with-the-research)

The MEM.1a text also incorporates the bounded memory requirements of the concurrent-execution investigation (CONC.1). It separates access resolution and authority from memory-event semantics, scopes direct-access proofs to their observers, and states the interoperability, conformance and stack-metadata obligations that future concurrency must meet. It does not enable concurrent execution or select a shared-memory implementation. [Reconciliation with CONC.1](#reconciliation-with-conc1)

**MEM.1b.3 reconciliation.** This revision closes the exploratory phase, subject to maintainer acceptance, and is the implementation baseline for MEM.2a and MEM.2b. It was prepared against `main` at [`d291a0a`](https://github.com/RecastIR/forge/commit/d291a0a20f0a46abf77f4e060b669fd4cf5c6b67), which includes CONC.1 (#40), EXEC.1 (#41), EXEC.2a (#42), MEM.1b.1 (#44), MEM.1b.2 with its corrections (#50) and RTP.3 (#52). It is a documentation change only. It adds:

- the reconciled [decision ledger](#reconciled-decisions) and the disposition of every [maintainer question](#questions-for-maintainers);
- the [initial backing strategy](#initial-backing-strategy) and the [initial access strategy](#initial-access-strategy);
- the [mutation transaction contract](#mutation-transaction-contract);
- the [execution and concurrency contracts](#contracts-preserved-through-mem2-and-mem3) that MEM.2 and MEM.3 preserve, and [fault attribution](#fault-attribution-in-mem2b) for MEM.2b;
- the [deferred investigation ledger](#deferred-investigations) and the [research evidence ledger](#research-evidence-ledger);
- the staged [MEM.2a implementation plan](#mem2a-implementation-plan).

[Reconciliation at MEM.1b.3](#reconciliation-at-mem1b3) records what was audited and what remains unverified.

**MEM.2a.1 implementation.** The core [address space](../runtime/src/core/address_space.h) now owns the allocation index and gives each allocation an identity, a type, an owner and a release rule. It started from `main` at [`6700d3d`](https://github.com/RecastIR/forge/commit/6700d3dac500ba4aece0c6bed683693155948e29). That revision relabeled only what that stage implements. [What MEM.2a.1 implements](#implemented-boundary)

**MEM.2a.2 implementation.** The address space now also records each backing object with a non-recycled backing identity and each published row as a view, and core readers resolve guest bytes through those views. It started from `main` at [`c132822`](https://github.com/RecastIR/forge/commit/c132822cc94e363bc4d6167fc7e714a1b109095e). That revision relabeled only what that stage implements and left page-state ownership to MEM.2a.3. [What MEM.2a.2 implements](#implemented-backing-and-view-boundary)

**MEM.2a.3 implementation.** The address space now also owns logical page state, as sparse runs of commitment and guest permission inside each allocation, and write realization, keyed by backing identity and backing-relative range. `ProcessImage` keeps only immutable source facts. It started from `main` at [`9f19919`](https://github.com/RecastIR/forge/commit/9f19919e39b1c236339aaa8182a42477f34cd2a6). This revision relabels only what that stage implements, plus one reviewed contract change for [alias realization](#alias-realization-contract-change). It left commit accounting, the counted failure sweep and the reference model to MEM.2a.4. [What MEM.2a.3 implements](#implemented-page-state-boundary)

**MEM.2a.4 implementation.** The address space now also keeps a guest commitment account, which publication checks against a named ceiling. `VirtualQuery` and `VirtualProtect` decide every result that discards realization before staging it. Counted failure sweeps, an independent reference model, versioned traces and seeded property sequences qualify every MEM.2a mutation. It started from `main` at [`b2a44e5`](https://github.com/RecastIR/forge/commit/b2a44e51a89b0093dcbe1584e7ca401eb0993846). This revision relabels only what that stage implements, and it replaces the planned ceiling claim with a [documented limitation](#commit-ceiling). [What MEM.2a.4 implements](#implemented-transactional-boundary)

Every contract below carries one of four labels.

| Label | Meaning |
| --- | --- |
| **Current** | Implemented and exercised at the reviewed revision. A source or test anchor identifies the evidence. |
| **Planned (MEM.x)** | An accepted target for the named milestone. It is not implemented. |
| **Deferred** | Outside the initial VM milestones. It needs its own task and consumer. |
| **Needs evidence** | Waits on measurements from representative workloads, Windows reference probes or a concrete consumer. |

Decisions are recorded in the [decision log](#decision-log). An *established* decision follows from the task's principles, the research and the source. A *reconciled* decision was a recommendation until MEM.1b.3 and carries one of four dispositions: accepted, accepted with a stated limitation, deferred to a named consumer, or still blocking. Maintainer approval of the MEM.1b.3 revision establishes the adoption of every reconciled disposition. No other act adopts them. An accepted decision is a target for its milestone, not implemented behavior.

### What this document owns

This document owns the guest memory model, the distinctions between ownership, permission, commitment and residency, the access-strategy contracts, the compiler/runtime memory contracts, the managed stack architecture, the difficult-case support boundaries and the conformance strategy. The [program architecture](program-architecture.md#guest-invocation-and-memory) continues to describe how the compiler currently lowers stack and image accesses. The [runtime architecture](runtime-architecture.md#guest-process-and-address-space) continues to describe the current C ABI, registration, checked guest buffers and the Win32 memory adapters. Where those documents describe current behavior that this document plans to change, they are labelled as the current contract and link here.

[Guest architecture extensibility (ARCH.1)](research/guest-architecture-extensibility.md) audits these contracts against a hypothetical Windows x86 guest. It distinguishes internal address carriers, architectural arithmetic and guest ABI widths, and records proposed clarifications for maintainer review. It changes no accepted decision, implementation milestone or supported guest architecture.

### Execution modes in scope

Forge has more than one execution mode, and they own guest memory differently today. The address-space model applies to managed processes first.

| Mode | Current memory ownership | Relationship to this model |
| --- | --- | --- |
| Managed process artifact (`forge_rt_process_*`, standalone executables) | One process occurrence owns private writable image backing, borrows immutable artifact bytes, owns its stack and execution context, and its core instance owns the address space and heap blocks. [Resource ownership](runtime-architecture.md#resource-ownership-and-borrowing) | **Governed.** The address space, page state, stacks and access strategies in this document target this mode. |
| Checked function entry (`--checked-memory`) | The generated module owns its image backing globals. Each outer activation owns a 4 KiB stack at the same fixed guest VA. A host can lend its own backing through a `forge_rt_image` descriptor. [Function-level entry ownership](runtime-architecture.md#function-level-entry-ownership) | **Legacy mode.** Its current contracts remain. Host-lent storage is the *borrowed external backing* kind below. This mode keeps its existing contract and does not migrate during the initial managed-memory work ([Q1](#questions-for-maintainers)). |
| Plain and runtime-only function entries | Module globals and a per-activation stack, with no runtime registration. | **Legacy mode**, outside the address-space model. It shares the instruction semantics and the verification corpus. |

## Architectural principles

| # | Principle | Consequence |
| --- | --- | --- |
| P1 | **One authoritative, process-owned guest address space.** | Every guest-visible fact about an address has one owner. Generated code, services and caches consume it. No service keeps a second address map, which could accept a stale mapping after free or detach. [Guest-memory features](design-guide.md#adding-a-runtime-service) |
| P2 | **Guest addresses are independent of native host pointers.** | Guest VAs, RVAs, file offsets and native pointers keep separate types and widths. A native pointer exists only as a scoped derivation. Guest registers, guest memory, comparisons, callbacks and ABI exchange carry guest VAs. |
| P3 | **Guest virtual-memory semantics are independent of host memory mechanisms.** | Reservation, commitment, protection, guard and copy-on-write state are defined over guest pages. A host mapping, host protection or host residency state never defines them. |
| P4 | **Guest and host page granularity are independent.** | The guest page is 4 KiB under the Windows x64 policy. The host page size is discovered, never assumed. Logical state is enforced in software wherever a host page is coarser. |
| P5 | **Compiler analysis and specialization are preferred over repeated runtime work when correctness permits.** | A proof removes work only within the scope it covers. A proof that cannot be established falls back to checked execution. |
| P6 | **All access strategies operate over the same authoritative memory state.** | Proven, cached and general access are code-generation choices, not separate memory subsystems. |
| P7 | **The checked general access path is the semantic reference.** | Every optimized path must produce the result, fault and side effects the general path would produce within its supported contract. |
| P8 | **Host-specific facilities are optional capabilities.** | The baseline uses ordinary native allocation. An advanced facility is selected by discovered capability and has a tested fallback. |
| P9 | **Platform-specific semantics belong at defined policy boundaries.** | Guest platform policy, the common memory core and the host backend have separate responsibilities. See [boundaries](#guest-platform-memory-core-and-host-backend). |
| P10 | **Correctness and observable guest behavior take precedence over speculative performance.** | An optimization that cannot preserve values, fault order, side effects and ordering is not admitted. Performance results never relax a semantic gate. |

**Derived invariant: backing congruence.** The long-term goal is that native bytes are congruent to their guest addresses modulo at least 16 bytes, so that every alignment-dependent outcome depends only on the guest address. This follows from P3 and P7. Congruence is a property of a view: a view is congruent when the native address of its first byte, its backing's canonical start plus its backing-relative offset, is congruent to its guest start. One canonical native view per backing does not make every view of that backing congruent. Two views of one backing whose guest starts and backing offsets differ by different amounts modulo 16 cannot both be congruent, whatever the canonical start. **Current:** the 64-bit atomic lowering checks `(native | guest) & 7` and reports an unsupported result if either address is misaligned, heap blocks align their guest address to 16 bytes without checking native alignment, and admitted descriptors may contain aliases that no canonical start makes congruent. [Atomic lowering](../compiler/src/lift/memory.cpp) · [Heap placement](../runtime/src/core/heap.cpp) **Planned (MEM.2a.2):** canonical placement of existing backing preserves the native alignment its storage has today, so no existing alignment-dependent outcome changes, and congruence is guaranteed only for the views that this placement makes congruent. Choosing a new phase that changes an outcome requires an explicitly reviewed and qualified contract change, and it is not part of the ownership migration. A compiler or runtime path relies on congruence only where the applicable allocation and view contract establishes it, and every other path keeps its native-alignment check. MEM.2a does not establish universal congruence, and [G9](#current-implementation-gaps) stays open for the views it does not cover. [Congruence compatibility boundary](#congruence-compatibility-boundary)

### Non-requirements

The portable baseline must not require any of the following. A future concrete use case may evaluate them as optional capabilities, but they never define the baseline. [Research §5](research/guest-memory-investigation.md#5-macos-capabilities-and-a-portable-baseline)

- Hardware virtualization, Hypervisor.framework or Virtualization.framework.
- Hypervisor or virtualization entitlements.
- A single host arena covering the entire guest address space.
- A specific macOS page size.
- The native ARM64 4 KiB process mode or the restricted cross-architecture entitlements it is reported to need.
- Dynamic binary translation or a JIT fallback.

## Terminology

| Term | Meaning | Not to be confused with |
| --- | --- | --- |
| Guest address space | The guest VAs of one guest process together with their authoritative memory state. A managed process occurrence owns it. | A runtime instance used by a function-level host, or the host address space |
| Guest VA | An unsigned 64-bit guest virtual address. | A native pointer or an RVA |
| Guest platform policy | The guest OS's address validity, page size, allocation granularity, reservation and commitment rules, protection flags, guard semantics, API rounding and validation, errors, query results and stack growth rules. Windows x64 is the first policy. | Host page size or host protections |
| Registration (current) | The publication of one allocation record, which borrows a descriptor and its rows, together with the backing records and views of those rows. It covers an image, an active stack, a heap block, the process-parameter mapping, CRT stream storage or the imported-function address range. [Address space](../runtime/src/core/address_space.h) | A Windows reservation |
| Row (current) | A contiguous guest range with one native start and an R/W/X ceiling, in an image descriptor or region template. Generated code and runtime documents also call it a mapping row or interval. | A backing object |
| Allocation | A guest-visible reservation with a stable allocation ID, base, size, type, allocation protection, owner and release rules. The ID identifies a guest address-space extent and its lifecycle, not storage. Through its views, an allocation relates to no backing object, one or several. **Current (MEM.2a.1 and MEM.2a.2):** the ID, extent, type, owner and release rule of every registration, and its views. **Planned (MEM.2a):** allocation protection. | A heap object, a host mapping or a backing object |
| Guest page | The 4 KiB unit of commitment and protection under the Windows x64 policy. | A host page |
| Commitment | Guest page state promising that contents exist and are charged against the guest commit budget. A newly committed anonymous page reads as zero. | Host residency or accessibility |
| Accessibility | Whether an access of a given kind is permitted now. It combines commitment, permission, modifiers and execution-safety state. | Commitment |
| Guest permission | Read, write and execute rights plus modifiers such as guard and copy-on-write, for one guest page in one view. | Host mapping protection |
| Backing object | The owner of guest byte contents, identified by a stable backing ID. Each ID corresponds to one actual backing object: distinct objects have distinct IDs, and every view of one object carries its ID. Kinds: anonymous private, image template, borrowed external and, later, shared or file backed. **Current (MEM.2a.2):** a backing record with a non-recycled ID. What an ID establishes depends on the record's category. Runtime-owned storage, including an occurrence's writable template copy, is an identified storage object. An immutable image template and a borrowed external record identify only a declared or lent native byte range, which can be identical to or overlap the range of another record. Distinct IDs are therefore not, by themselves, evidence that two records' bytes are disjoint. [What an identity establishes](#implemented-backing-and-view-boundary) | A guest VA range or an allocation |
| Backing view | A `(backing, offset, length)` placed at a guest range. A second view of the same bytes is an alias. **Current (MEM.2a.2):** one view record per published row, with that row's permission ceiling. | A host mapping |
| Canonical host byte view | The one native address range through which all CPU accesses to a backing's bytes are made. **Current (MEM.2a.2):** the start and size recorded with each backing. | A guest VA |
| Host mapping | A backend-owned native VM range with its host protection and release mechanism. | Guest allocation or commitment |
| Host residency | Whether host physical pages back a range. The host OS manages it and it is never guest-visible. | Commitment |
| Effective access run | **Derived.** A maximal contiguous guest range with one access class, contiguous canonical native bytes and one lifetime. | An allocation |
| Mapping revision | A version of the address space's view and permission state, recorded by derived caches and proofs so that a mapping change makes them unusable. | Backing identity or stack incarnation, which a mapping change does not alter |
| Execution-safety metadata | Forge guarantees that are not OS page state: stack identity and incarnation, protected return slots, byte origin marks and callback stack ceilings. | Page protection |
| Machine-defined byte | A byte whose value machine or OS semantics define, such as a byte of a newly committed zero page. | An application-initialized byte |
| Application-initialized byte | A byte that guest instructions or a service on the guest's behalf have written. It is a diagnostic dimension. | A machine-defined byte |
| Opaque origin | The identity of an incoming nonvolatile register byte (marks 1–64) whose value Forge deliberately withholds. | An uninitialized byte |
| Proof | Compile-time or side-effect-free runtime evidence that a span satisfies every access obligation for a stated scope. | Resolution |
| Resolution | Effectful processing of one access at its original instruction, which may fault or change state. | A proof |
| Memory event | One guest-visible read, write or indivisible read-modify-write of a guest range, with its width, ordering and fault rule. One instruction can perform several. See the [access contract](#guest-memory-access-contract). | A guest instruction, or a runtime helper call |
| Borrow | A scoped native pointer to contiguous canonical bytes with a declared extent, access and lifetime. | A guest VA |
| Lease | **Deferred.** A bounded execution scope holding the mapping authority for direct and cached accesses under concurrent execution. It covers authority and lifetime, not the ordering of guest data events or stack metadata. | A borrow, or a shared-memory protocol |

## Memory model

### State categories and owners

The model separates ten categories of state. Each has one authoritative owner. Everything else is derived and must be recomputed or invalidated when its source changes.

| Category | Authoritative owner | Derived representations | Must not imply | Current state |
| --- | --- | --- | --- | --- |
| Address-space identity | Process occurrence, through its core instance | The instance borrowed by each invocation | Host process identity | **Current:** one core instance per managed occurrence. [Resource ownership](runtime-architecture.md#resource-ownership-and-borrowing) |
| Guest platform policy | Selected by managed process composition. Win32 owns API semantics. | Enforcement parameters held by core | Host page size | **Current:** constants scattered across the public header, core, Win32 and the compiler. Since MEM.2a.3, core and the Win32 `VirtualProtect` adapter use one guest page definition. See [gaps](#current-implementation-gaps). |
| Allocation identity and ownership | Core address space | Query results, placement hints | Commitment or backing ownership | **Current (MEM.2a.1):** the [address space](../runtime/src/core/address_space.h) is the only writer of the allocation index. Each record has a non-recycled ID, a type, an owner and a release rule. [Tests](../tests/unit/runtime_address_space.cpp) |
| Commitment | Core page-state runs inside an allocation | Query coalescing, caches | Host residency | **Current (MEM.2a.3):** the address space's page-state runs record commitment. Registered bytes are committed, measured image-header padding is reserved, and bytes that no source describes are unknown. [Page-state boundary](#implemented-page-state-boundary) |
| Guest permissions and modifiers | Core page-state runs, per view | Effective access runs, row ceilings in generated tables | Host protection | **Current (MEM.2a.3):** page-state runs hold each byte's guest permission, and each view keeps its ceiling. Effective access is their intersection. Stack marks stay execution-safety metadata. No modifier exists yet. |
| Backing objects and contents | Core address space for identity and lifetime. The host backend provides native storage. | Canonical host byte view | That a guest VA is unique | **Current (MEM.2a.2):** the address space records each backing's identity, kind, storage owner, canonical byte view, guaranteed alignment and claim word. The storage stays where it was: writable vectors per occurrence, heap block vectors, linked artifact constants, Windows-state storage and host buffers. [Inventory](#implemented-backing-and-view-boundary) Since MEM.2a.3 the address space also records which backing-relative bytes writes have realized. **Current (MEM.2b.1):** a sparse private reservation's backing is the first storage that core owns: one anonymous host mapping, returned exactly once. [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing) |
| Backing views and aliases | Core address space | Descriptor rows, kept as ABI projections | Identical permissions for every alias | **Current (MEM.2a.2):** the address space records every published row as a view, and core readers resolve through views. Writable section aliases are views of one backing and share its claim word. |
| Host mappings | Host backend | None | Guest allocation or commitment | **Current (MEM.2b.1):** one anonymous private `mmap` per sparse private reservation, owned by the address space through a move-only backend owner and returned with `munmap`. All other backing is ordinary C++ storage or linked constants. [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing) |
| Host residency | Host OS | Statistics only | Any guest state | **Current:** never observed. |
| Execution-safety metadata | Core stack context | Inline checks in generated code | Page protection | **Current:** per-byte stack marks in the execution context. |

Byte contents, write versions and dirty state belong to the backing. Permissions belong to each view. Execution-safety metadata belongs to the stack backing and its incarnation, so a non-stack alias of stack bytes cannot bypass a protected return slot. [Research §9.3](research/guest-memory-investigation.md#93-cow-aliases-and-metadata-ownership)

### Required distinctions

| Distinction | Rule | Current state |
| --- | --- | --- |
| Reserved versus committed | A reserved page belongs to an allocation but has no contents. Every access to it faults. Committing it produces zero contents. | **Current:** no reservation API. Only measured image-header padding is reported as `MEM_RESERVE`. [VirtualQuery](runtime-architecture.md#managed-windows-x64-virtualquery) |
| Committed versus accessible | A committed page can be `PAGE_NOACCESS` or guarded. Accessibility also depends on permission, modifiers and execution-safety state. | **Current (MEM.2a.3):** a page-state run can make committed, admitted image data read-only. |
| Guest commitment versus host residency | Commitment is a guest content and accounting promise. Residency is OS-managed and never guest-visible. Host advice such as `madvise` never publishes a decommit. | **Current:** no host VM facility is used. |
| Guest permission versus host mapping permission | Guest permission is enforced by proof, cache check or resolver. Host protection is a ceiling or an optimization. | **Current:** software enforcement only. |
| Allocation ownership versus backing ownership | An allocation names guest VAs. A backing owns bytes. Release retires a view. Destruction of bytes waits for every borrower. | **Current:** the occurrence owns writable backing, immutable bytes are borrowed from the linked artifact, and claim words bind writable backing to one occurrence. |
| Heap objects versus VM allocations | `malloc` objects are CRT records inside VM allocations. Instructions see page accessibility, not requested object size. Stricter object diagnostics are a verification policy. | **Current:** every heap block is its own registration, so object bounds define accessibility. See [Q7](#questions-for-maintainers). |
| Guest execute permission versus native executable mapping | Guest execute permission governs guest instruction fetch. Translated ARM64 code lives in the Mach-O text, never in guest backing, and no guest backing is host-executable. | **Current:** code rows carry R and X ceilings. No guest backing is executable on the host. |
| Machine-defined versus application-initialized bytes | A byte can have a defined machine value without having been written by the application. | **Current:** stack marks conflate the two under the strict profile. See [byte state](#byte-state-dimensions). |

### Invariants

1. **Single owner.** Each category above has exactly one authoritative owner. Derived state records its source and is invalidated or recomputed before it can disagree.
2. **Range arithmetic.** Guest ranges are a start and a length with overflow-safe checks, so a byte at `UINT64_MAX` is representable. Guest-policy validity, such as the Windows user VA range, is a separate check. **Current.** [Guest range checks](../runtime/include/forge/guest_range.h)
3. **Disjoint allocations.** Allocations in one address space are disjoint, and page state exists only inside an allocation. **Current** for allocations and, since MEM.2a.3, for page-state runs, which partition their allocation byte-exactly. [Publication](../runtime/src/core/address_space.cpp)
4. **Access rule.** An access is permitted only if every byte lies in a committed page whose current permission, modifiers and execution-safety state allow that access kind. **Current (MEM.2a.3)** for commitment, permission and stack marks on every checked path. [Access validation](#implemented-page-state-boundary)
5. **Backing outlives users.** Backing bytes stay valid while any borrow, lease or external user can reach them. Releasing a view never frees bytes a borrower can still use. **Current** for published views: a view and its backing record leave the address space before the owner releases the bytes, and a detach waits for an in-progress checked copy. [Retirement](#implemented-backing-and-view-boundary)
6. **Revocation before success.** A mutation that removes or narrows access reports success only after no previously admitted authority can still perform an access the new state denies.
7. **Derived state never grants.** Caches, runs and proofs never invent commitment or permission. They describe a subset of the authoritative state for their validity scope.
8. **Proofs are pure.** A proof has no guest-visible access, fault, commitment, copy-on-write, guard transition or dirty-tracking effect. Internal lifetime bookkeeping is allowed.
9. **Backing congruence.** Native bytes are congruent to guest addresses wherever the allocation and view contract establishes it, and only there may an alignment decision depend on the guest address alone. Universal congruence is the long-term goal, not a MEM.2a guarantee. See the [derived invariant](#architectural-principles) and the [compatibility boundary](#congruence-compatibility-boundary).
10. **Outcome separation.** A host failure is never reported as a guest fault, and a guest fault is never reported as a host failure. See [outcome classification](#outcome-classification).
11. **Clean reuse.** A reused allocation, page or stack never inherits obsolete origin marks, protected return marks, realization state or dirty state. **Current (MEM.2a.3)** for page state and realization, which leave with their allocation.
12. **Determinism.** The same operation sequence produces the same guest-visible state, including VA placement for a given policy and seed.

### Address-space ownership and backing

```mermaid
flowchart TD
    AS["Guest address space, owned by the process occurrence"] --> POL["Guest platform policy parameters"]
    AS --> AL["Allocations: ID, extent, type, allocation protection"]
    AL --> PG["Guest page-state runs: commitment, permission, modifiers"]
    PG --> VW["Backing views: backing ID, offset, length"]
    VW --> BK["Backing objects: contents, lifetime, dirty state"]
    BK --> CV["Canonical host byte view"]
    HB["Host memory backend"] -->|provides and retires| CV
    HB --> HM["Host mappings and residency"]
    AS --> ES["Execution-safety metadata: stack contexts, return slots, origins"]
    PG -.->|derives| RUN["Effective access runs and caches"]
    ES -.->|scopes| RUN
    RUN -->|checked offset| CV
    SVC["Services and future device users"] -->|scoped borrow| CV
```

Solid arrows are ownership or authority. Dotted arrows produce derived state. The backend never decides guest permissions, and derived runs never own bytes.

### Allocation versus heap object

A `VirtualAlloc` reservation, a heap arena and a `malloc` object are different things. A future CRT allocator can suballocate small objects inside page-backed arenas while keeping its own object records. Windows memory instructions do not consult `malloc` metadata, so the requested object size is not the machine-level definition of accessibility. Forge's stricter per-object diagnostics can remain an explicit verification policy. Likewise, reservation boundaries constrain some Windows APIs but do not by themselves forbid a CPU access spanning two adjacent accessible allocations. [Research §3.2](research/guest-memory-investigation.md#32-allocation-versus-heap-object)

**Current:** each CRT allocation is a 16-byte-aligned heap block with its own vector, registration and claim, and freeing it removes the registration before releasing the bytes. Several blocks can share one guest page, so a heap registration is not a Windows reservation. Free lowers the placement hint, so a later allocation can reuse a freed guest VA. [Core heap](../runtime/src/core/heap.cpp) · [CRT heap policy](runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage) The per-block behavior stays through the initial milestones ([Q7](#questions-for-maintainers)).

### Evolving the current registrations

The model refines existing structures rather than replacing them. The sorted vector stays as the allocation index. MEM.1b measured it on synthetic layouts only, so another index waits for measured scaling on translated workloads. [Deferred investigations](#deferred-investigations)

| Current structure | Role in the model | Migration note |
| --- | --- | --- |
| Sorted, disjoint vector of allocation records, private to `AddressSpace` and searched with `upper_bound` (`address_space.h`, `guest_memory.cpp`) | Allocation index | Keep the sorted vector until evidence favors a tree or radix index. **Current (MEM.2a.1):** each record has an allocation ID and type. |
| Image rows and region templates (`forge_rt_image_region`, `forge_rt_region_template`) | Backing views with permission ceilings | A row becomes `(guest range, backing ID, offset, ceiling)`. **Current (MEM.2a.2):** core records that view for each published row and keeps the row as an ABI projection. |
| `PageProtections`: source section table plus `readOnly` and `privatePages` interval overlays keyed by guest VA (`page_protection.h:20-37` at the reviewed revision) | First page-state runs | **Current (MEM.2a.3):** replaced. The address space owns runs for every allocation and realization keyed by backing. `ProcessImage` keeps the immutable source facts as `ImagePageFacts` ([Q10](#questions-for-maintainers)). [Page-state boundary](#implemented-page-state-boundary) |
| `WritableBacking` vectors, `HeapBlock` vectors, linked immutable artifact bytes, Windows-state storage | Backing objects: anonymous private, image template, borrowed | Claim words become the backing's exclusive-ownership mark. Shared writable backing would be a new, explicit backing type. **Current (MEM.2a.2):** each is a backing record, and its owner keeps the storage. |
| Stack allocation published at entry and released at leave (`registration.cpp`, `address_space.cpp`) | Stack allocation within a stack context | **Planned (MEM.3).** |
| Image query over source sections and overlays (`image_query.cpp`) | Query over page-state runs | Queries keep reporting guest structure only, never backing chunks, heap bins or host mapping splits. **Current (MEM.2a.3):** the query reads runs and realization, and source facts still decide which geometry it can describe. |

Inside an allocation, page state is stored as sorted runs of identical state. A uniform allocation has one run. A sorted allocation vector and per-allocation runs are compatible: the vector answers which allocation owns a VA, the runs answer what that allocation's pages currently allow, and a derived cache answers repeated accesses quickly. [Research §6](research/guest-memory-investigation.md#6-architectural-options-and-tradeoffs)

### Memory state transitions

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Reserved: reserve
    Reserved --> Committed: commit, contents read as zero
    Committed --> Reserved: decommit, contents discarded
    Reserved --> Free: release whole allocation
    Committed --> Free: release whole allocation
    state Committed {
        [*] --> Normal
        Normal --> NoAccess: protect no access
        NoAccess --> Normal: protect readable
        Normal --> Guarded: protect with guard
        Guarded --> Normal: first access clears guard
        Normal --> CopyOnWrite: map a private view of shared bytes
        CopyOnWrite --> Normal: first write forks the guest page
    }
```

`Normal` stands for any readable permission (R, RW, RX or RWX). Changing between those permissions, or committing an already committed page, keeps its contents. Rules that apply to every transition:

- Guard and copy-on-write are modifiers with their own transitions, not separate commitment states. A guard access clears the guard even when it delivers a fault. A managed stack guard is handled by the [stack growth policy](#target-stack-contract), not by generic guard delivery.
- Recommitting a decommitted anonymous page must produce zero contents. Committing an already committed page must not erase it.
- Release applies to a whole allocation. Decommit applies to pages and keeps the allocation identity.
- A private copy-on-write event does not erase the original mapping type. Guest queries keep reporting image or mapped-file type.
- Win32 owns rounding, flag validation, allocation granularity, query coalescing and error ordering. Core owns the validated transition. The backend stages resources before publication, and a partial host failure leaves the guest state unchanged.

**Current:** none of these transitions exists as a general operation. The image-only subset changes RW to RO and back in the address space's page-state runs, and records first writes as backing-relative realization. [Managed guest page protection](runtime-architecture.md#managed-guest-page-protection) **Planned:** the core transitions in MEM.2a and MEM.2b. Guard handling for managed stacks in MEM.3. Generic guard delivery and copy-on-write are [deferred](#difficult-cases).

### Commitment accounting and resource failure

Windows separates reserving address space from committing charge and guarantees zero-filled newly committed memory, while physical pages need not be resident. [Research §5.4](research/guest-memory-investigation.md#54-commitment-and-host-resource-failure)

- **Current (MEM.2a.4):** each managed process has an explicit guest commitment account, charged at publication and released at removal and retirement, independent of host residency. Publication checks it against a [named ceiling](#commit-ceiling). **Planned (MEM.2b):** commit and decommit charge and release it too. [Account contract](#commitment-account)
- **Current** budgets are different limits and remain so. The compiler limits emitted artifacts to 32 MiB of embedded initialized bytes, 32 MiB of immutable extent, 256 MiB of writable virtual extent and 8 MiB per executable section mapped as data (`image_memory.cpp:18-20`). The CRT limits its heap to 64 MiB including a 256-byte charge per allocation (`process_heap.cpp:11-13`). Neither is a guest commit budget. The CRT budget stays CRT policy, and the bytes of each heap block are also charged to the guest account. The image budgets stay compiler limits.
- A host allocation failure during commit or publication is a runtime status (`FORGE_RT_RESOURCE_EXHAUSTED`), or a Windows API error where the guest policy defines one and Win32 maps it. Resources are staged before publication, so failure leaves no partial state.
- **Current (MEM.2a), qualified by MEM.2a.4:** every fallible step of a transaction happens before publication. That includes bookkeeping allocation and capacity reservation as well as native acquisition and host protection changes. Publication neither allocates nor fails. A step that can fail after publication begins cannot be rolled back without loss, because earlier steps may already have cleared contents or published state. The [mutation transaction contract](#mutation-transaction-contract) states the phases, the rollback rule and the failure classes. [MEM.1b.2 follow-up](research/backing-storage-measurements.md#follow-up-corrections)
- Three accounts stay separate: guest commitment, retained backing and host residency. None is derived from another. Retained backing is storage that [D-P7](#initial-backing-strategy) keeps after a decommit. Host residency is a statistic only.
- Darwin's overcommit and memory-pressure behavior does not reproduce Windows commit accounting. Forge does not claim precise Windows out-of-memory behavior, and host termination under extreme memory pressure is outside what the runtime can guarantee.

### Mutation transaction contract

**Current (MEM.2a.1)** for the mutations that exist today: image, stack and heap-block publication and their removal. MEM.2a.3 adds page-state runs to publication and applies the contract to protection changes and write realization. MEM.2a.4 adds the commitment account and qualifies each of these mutations. Its [transaction inventory](#transaction-inventory) records their phases. **Planned (MEM.2b onward)** for the rest. Every operation that changes authoritative memory state is a transaction: registration and removal, reserve, commit, decommit, protect, release, view creation and stack publication. The contract applies from the first production mutation that [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities) introduces. [Publication phases](../runtime/src/core/address_space.cpp) It uses the corrected [MEM.1b.2 findings](research/backing-storage-measurements.md#follow-up-corrections). That evidence comes from a research harness and does not establish the contract for production code, which is qualified by [MEM.2a.4](#mem2a4--transactional-publication-and-resource-accounting).

Every mutation distinguishes five phases, in this order.

| # | Phase | What it does | Can fail | State after a failure |
| --- | --- | --- | --- | --- |
| 1 | Validation | Checks the request against range arithmetic, guest policy, allocation ownership, the [sealed set](#sealed-image-contract), the commit budget and [outstanding ownership](#commit-during-outstanding-ownership). | Yes | Unchanged. Nothing was staged. |
| 2 | Fallible preparation | Performs every bookkeeping step that can fail: reserves capacity in each table that publication will touch, builds staged runs and records, and lists what will be retired. | Yes | Unchanged. Staged bookkeeping is discarded. |
| 3 | Resource acquisition | Acquires native storage and performs any other host operation the new state needs. | Yes | Unchanged. Every resource this transaction acquired is returned. |
| 4 | Publication | Installs the new allocation state, page state, backing identities, views, accounting and mapping revision. Initializes contents where the new state requires it. | No | — |
| 5 | Retirement and cleanup | Retires replaced views and identities, returns storage whose ownership and lifetime obligations have ended, and discards staging. | Must not undo publication | The published state stands. See rule 6. |

Rules:

1. **Fallible bookkeeping precedes publication.** Publication runs within capacity that preparation reserved. It allocates nothing and cannot fail. Code on the publication path that is declared non-throwing performs no allocation.
2. **Content and host-access changes are publication.** Clearing a page, widening host access and recording storage as backed are observable or irreversible. They never run between two fallible steps. An allocation placed after such a step is the defect the [MEM.1b.2 follow-up](research/backing-storage-measurements.md#range-store-commit-path) found in its range store.
3. **A failed transaction exposes nothing.** Allocation state, permissions, commitment, backing identity, mapping revision and every account equal their values before the transaction. Contents and permissions of neighboring pages are unchanged. No identity is published or consumed in a way a later operation can observe.
4. **Rollback is confined to what the transaction exclusively owns.** Undoing phase 3 returns only resources that this transaction acquired and that nothing else has observed. Acquisitions are ordered so that restoring the previous state never needs a fallible host operation to succeed and never needs an allocation.
5. **Host operations are not assumed infallible.** Each host operation a transaction uses is classified when it is introduced. Either it cannot fail under stated preconditions that the code checks, or it can fail and therefore belongs to phase 3. A release operation, such as `munmap`, is used in rollback and retirement only under preconditions that make its failure a defect: an exact range that this owner acquired and still holds.
6. **An unrecoverable host failure is a runtime failure.** If a release in rollback or retirement still reports failure, the logical guest state stays exactly as rule 3 or phase 4 defines it. The affected native storage is never reused, lent again or counted as reclaimed. The failure is reported in the host and runtime failure domain, as `FORGE_RT_INTERNAL_ERROR`. The initial classification is conservative: it ends the managed run, because the runtime can no longer account for that storage. It is distinct from recoverable exhaustion in phases 2 and 3, which reports `FORGE_RT_RESOURCE_EXHAUSTED` and leaves the process usable. Neither is ever reported as a guest fault, as a Windows API error that no guest policy defines, or as success. [Outcome classification](#outcome-classification)
7. **Accounting is published with the state.** Validation checks the commit budget. Publication charges or releases it. A failed transaction charges nothing.
8. **One transaction at a time.** Under single managed execution, a transaction runs under the address-space lock on the guest's host thread. No concurrent mutation protocol is implied or selected.

#### Deterministic failure injection

Production transactions are qualified with deterministic failure injection for both kinds of fallible step.

| Requirement | Native acquisition | Bookkeeping allocation |
| --- | --- | --- |
| Injection point | A test seam at the host backend boundary fails a chosen acquisition. | A test seam fails every ordinary allocation after a chosen number of successes. |
| Coverage | The first, a middle and the last acquisition of each multi-step transaction, and a failed acquisition for each single-step one. | Every allocation point of each transaction kind, swept in turn. |
| Required result | The operation reports a failure in the host and runtime domain. State, contents and permissions of neighbors, every account and the count of live native acquisitions equal their previous values, checked against the independent reference model. The same operation then succeeds when retried. Teardown leaves no native acquisition. | The same. |

- Injection is counted and reproducible. It never depends on real host exhaustion or on timing.
- A sweep that finds nothing to inject fails. It never passes vacuously.
- A planted partial-publication defect is detected, as a negative control.
- The seam exists only in test executables and changes no production behavior.
- The [admission tests](../tests/unit/runtime_process_admission.cpp) reject allocations through replaced allocation functions. MEM.2a.1 to MEM.2a.3 use that technique for each mutation they add.
- **Current (MEM.2a.4):** shared test support replaces the global allocation functions and fails one counted ordinal. No host backend exists yet, so a native acquisition is an owner allocation, classified by the backing bytes its block holds. The sweeps fail every ordinal, not only the first, a middle and the last native acquisition. **Current (MEM.2b.1):** a test-only seam at the host backend fails one counted `mmap`, refuses one `munmap` or reports another host page size, and the sweeps of reservation fail every host-mapping ordinal as well. [Failure injection](#failure-injection-and-native-acquisitions) · [Native seam](#native-acquisition-seam)

#### Commit during outstanding ownership

A commit can name pages that were decommitted while a borrower still holds the previous incarnation of their storage. With one canonical view per backing ([D-P2](#reconciled-decisions)) and retained storage ([D-P7](#initial-backing-strategy)), serving that commit would either zero and expose bytes the borrower still uses, or need second storage for the same backing-relative range.

**Initial policy: bounded refusal.** Validation rejects the commit at once. It changes nothing, it does not wait for the borrow, and it never reuses the storage.

- The refusal is an internal ownership outcome of core. It is not a guest fault and not a host failure.
- Under the initial supported execution model, guest code is not expected to reach it: a scoped borrow ends before any mutation-capable service or callback runs. MEM.2b verifies the refusal with a test that holds a borrow across a decommit and a commit.
- Its guest-facing translation stays undecided until a concrete guest-facing API contract determines it. No current service commits memory, and each future adapter decides its translation with its own evidence.
- The research harness returns `Busy` for this case. That is a harness outcome. It is not Windows behavior and is not adopted as one.
- Waiting for the borrow, and giving the pages a new backing identity, remain alternatives for a later consumer that needs them. Implicit waiting is excluded from the initial model because a mutation started by the executing guest must never wait on a scope that the same execution holds. [Forward-progress rules](#deadlock-and-forward-progress-rules)

### Mixed page granularity

These quantities are distinct even when they happen to be equal on one machine.

| Quantity | Owner | Value |
| --- | --- | --- |
| Guest page | Guest platform policy | 4 KiB for Windows x64. **Current:** `FORGE_RT_GUEST_PAGE_SIZE` (`process.h:22`). Since MEM.2a.3 core enforces it through one definition, `guestPageSize` in the [address space](../runtime/src/core/address_space.h), which is never derived from the host page size. |
| Guest allocation granularity | Guest platform policy | 64 KiB for Windows x64. **Current (MEM.2b.1):** one core definition, `guestAllocationGranularity`, which reserve enforces. Other uses of the literal remain ([G3](#current-implementation-gaps)). |
| Host page and remap granularity | Host backend, discovered at launch | Typically 16 KiB on Apple Silicon. Never assumed. |
| Backing chunk size | Host backend choice | **Measured by [MEM.1b.2](research/backing-storage-measurements.md).** Chunks of 4 KiB, one host page and 64 KiB all satisfy the contract. The initial strategy is no chunking: an ordinary private anonymous allocation's backing spans its reservation ([D-P5](#initial-backing-strategy)). |
| Cache line | Performance only | Never a semantic unit. |
| Device alignment | Future device backend | **Deferred.** |

A 4 KiB guest page must stay meaningful on a 16 KiB host. Four problems follow. [Research §5.3](research/guest-memory-investigation.md#53-logical-4-kib-pages-inside-16-kib-host-storage)

1. **Protection.** One host protection cannot express four guest permissions. The host page may carry the union of its guest pages' permissions only behind software enforcement. Taking the intersection causes false host faults and still needs a correct slow path.
2. **Decommit.** Decommitting one guest page must leave its neighbors intact. Guest access can be revoked while the backend keeps the larger host allocation, and recommit must restore zero contents. Host advice alone does not.
3. **Copy-on-write.** A 16 KiB private copy can wrongly detach three untouched guest pages from a shared alias. Copy or redirect at the guest page unless a larger copy is observationally equivalent.
4. **Contiguity.** Redirecting one guest page can split a previously contiguous canonical range. Caches and optimized spans must be shortened or invalidated.

**Baseline:** host mappings stay at least as permissive as any accessible guest page they contain, and every translated or service access enforces the logical guest state through a proof, a cache check or the resolver. Host protection may be tightened only when every guest page sharing the host page agrees, and then only as an optimization, never as the sole enforcement. Unchecked native dereferences by third-party code are not covered, so services use validated borrows or staging buffers.

**Current:** no host VM facility is used. All backing is ordinary C++ storage or linked constants, and protection is enforced in software per guest page, so nothing assumes a 4 KiB host page. Immutable artifact templates are LLVM constant globals and therefore host read-only; a guest write to them is always rejected before reaching host memory, and making them writable requires private backing. [Image storage](../compiler/src/lift/image_memory.cpp)

**Optional capability:** the native ARM64 4 KiB process mode reported for macOS 26.5 remains an unqualified optimization candidate. Qualification needs the installed SDK declaration, a properly signed disposable child, the effective page size, protection and remapping behavior, and the fallback without the capability, for both standalone Mach-O and app-bundle distribution. [Research §5.2](research/guest-memory-investigation.md#52-the-two-newer-4-kib-capabilities-are-different)

## Guest platform, memory core and host backend

| Layer | Responsibilities | Current location | Must not |
| --- | --- | --- | --- |
| Guest platform policy (Windows x64 first) | Address validity, page size, allocation granularity, reservation and commitment rules, protection flags and legal combinations, guard semantics, API rounding and validation, guest-visible errors, query results and coalescing, system-information reporting, stack reserve, commit, guard and growth rules | Win32 compatibility: [virtual_memory.h](../runtime/src/compat/win32/virtual_memory.h), VirtualProtect and VirtualQuery adapters. Page size and stack constants in the [public process header](../runtime/include/forge/process.h). PE alignment rules in the compiler's [PE parser](../compiler/src/pe/pe.cpp). | Own backing or host mappings |
| Common memory core | Address-space ownership, allocation identity, validated page-state transitions, backing lifetime and aliases, access validation, common fault representation, transactional publication and rollback, stack contexts and execution-safety metadata, borrow scopes | `runtime/src/core/`: address space, registration, guest memory, page protection, image query, heap and process | Depend on Win32 or CRT implementations, or interpret Windows API flags |
| Host memory backend | Native reservations, anonymous and other backing allocations, native mappings and their destruction, host alignment and page size, native protection and reclamation, capability discovery | None yet. Backing is allocated as C++ storage inside core. Future Mach and POSIX VM adapters belong in `runtime/src/platform/darwin/`. [Runtime boundaries](runtime-architecture.md#runtime-component-boundaries) | Expose or decide guest semantics |

The runtime boundary already requires core to stay independent of Win32 and CRT. The guest policy therefore cannot be a core call into Win32. **Accepted with a limitation ([D-P1](#reconciled-decisions)):** core receives enforcement parameters as data and applies transitions and stack growth mechanically from them. Win32 keeps API flag translation, rounding, errors and query coalescing.

- **Planned (MEM.2a):** the immediate enforcement parameters have one definition in core, starting with the guest page size that page-state runs enforce. The allocation granularity and the valid VA range join that definition when MEM.2b's reserve operation first enforces them. **Current (MEM.2b.1):** they have joined it, as `guestAllocationGranularity`, `guestUserFirst` and `guestUserLast`, and Win32's user-range constants are those values. This replaces the scattered constants of [G3](#current-implementation-gaps). No policy type and no platform abstraction is added, because one guest platform exists.
- **Planned (MEM.3):** stack reserve, commit and guard geometry reach core as an immutable typed value that managed process composition selects. PE stack geometry is the first parameter that varies per artifact, so it is the first consumer of a typed value ([Q5](#questions-for-maintainers)).

The baseline backend uses ordinary native allocation. Whether MEM.2 needs host VM facilities such as `mmap` or `mach_vm_allocate` for lazy commit, large sparse reservations or stable addresses was a MEM.1b question.

**Measured by [MEM.1b.2](research/backing-storage-measurements.md):**

- Host VM facilities are not needed for correctness. Ordinary chunks and bounded arenas pass the same conformance checks as a mapped range.
- Ordinary chunks and arenas hold a multi-gigabyte reservation without allocating anything. They do it by splitting an allocation's bytes into separately allocated pieces.
- Keeping one contiguous canonical range for a sparse reservation needs storage that the host materializes on first use. An anonymous `mmap` provides that directly.

Avoid destructive fixed host mappings as an address-collision workaround: guest VAs stay stable while host bytes live at any safe address. [Research §5.1](research/guest-memory-investigation.md#51-native-process-mechanisms)

### Initial backing strategy

**Accepted ([D-P5 to D-P7](#reconciled-decisions)).** These are the backing decisions for the first implementation. None is a measured property of production. **Current (MEM.2b.1):** D-P5 and D-P6 are implemented for sparse private reservations, whose pages all stay reserved until commit exists. D-P7 is not implemented. [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing)

| Decision | Initial strategy | Introduced by |
| --- | --- | --- |
| **D-P5.** Contiguous private anonymous backing | An ordinary private anonymous allocation has one contiguous canonical native backing range that covers its reservation. Commitment and permission stay sparse logical state in core. | [MEM.2a.2](#mem2a2--explicit-backing-ownership-and-canonical-views) for the ownership model. MEM.2b for the first sparse reservation, implemented by [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing). |
| **D-P6.** Native backing mechanism | Storage that is committed in full when created keeps ordinary native allocation. A sparse private reservation takes its range with anonymous private `mmap` and returns it with `munmap`. | MEM.2b, with the first actual sparse-reservation consumer. Implemented by [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing) for the core reservation operation. |
| **D-P7.** Logical decommit with retained backing | Decommit removes guest accessibility and keeps the native storage. | MEM.2b, with the first decommit. |

**D-P5 is a policy for one allocation class.** The general distinction is unchanged:

- allocations own guest address-space extents;
- backing objects own native storage;
- views associate guest ranges with backing-relative byte ranges;
- mapping revisions describe the validity of derived access state.

Allocations and backing objects are not in a one-to-one relationship. An allocation can have no backing, one or several: the imported-function address range is registered with no byte-backed rows, and one managed image reservation has rows over several distinct backings. [Image binding](../runtime/src/core/process.cpp) · [Publication](../runtime/src/core/address_space.cpp) Existing PE image backing, its several views of one backing and its claim words keep their organization. Shared, file-backed and copy-on-write mappings may relate allocations to backings differently under their own qualified contracts.

**D-P6 limits the mechanism.** MEM.2a makes no native VM call. Every allocation it handles is committed in full when created, as today, so MEM.2a does not need one merely to establish its ownership and page-state abstractions. [MEM.1b.2 question 4](research/backing-storage-measurements.md#question-4-does-mem2a-require-native-vm-facilities) Anonymous private `mmap` and `munmap` need no entitlement and no fixed address, and they leave the guest address envelope alone. Accepting D-P6 places those two calls inside the ordinary-allocation baseline of [P8](#architectural-principles) for sparse reservations. They are not an optional capability, so no fallback implementation is required. 64 KiB chunks remain the measured alternative, and every contiguous-region consumer would then handle spans that end at a chunk. Not adopted:

- backing arenas or chunk pools;
- fixed-address host mappings;
- host protection as the guest permission authority;
- Mach VM facilities;
- explicit host reclamation hints, such as `madvise`;
- entitlement-dependent facilities.

**D-P7 requires:**

1. Immediate logical removal of guest accessibility under the supported execution model. An access admitted after the decommit reports success cannot reach the page.
2. Explicit zeroing before previously decommitted storage becomes accessible again. The host is never relied on to zero a guest page.
3. Preservation of neighboring guest pages, including those that share a host page.
4. Separate accounting of guest commitment, retained backing and host residency.
5. Retirement of native storage only after outstanding ownership and lifetime obligations finish.

Retained storage grants no access authority. Keeping it changes when storage is physically reclaimed. It does not reduce what a decommit must revoke. [Preserved contracts](#contracts-preserved-through-mem2-and-mem3)

**Known tradeoffs.** These follow from the decisions and are recorded as such. The figures were measured on synthetic workloads on one host. [MEM.1b.2 limits](research/backing-storage-measurements.md#limits)

| Tradeoff | Consequence | When to revisit |
| --- | --- | --- |
| Scattered commitments | A guest that commits many isolated pages across a very large reservation pays more with a mapped range than with chunks or arenas: 1.6 to 2.7 times more to bring each page into use, about 4 times the resident memory, and milliseconds to release. No input is known to do this. [MEM.1b.2 recommendation](research/backing-storage-measurements.md#recommendation) | When representative workloads show the pattern |
| Retained storage and host footprint | Logical decommit does not explicitly reclaim the retained native storage, so it guarantees no reduction in resident memory or host footprint, and guest commitment can fall while the host footprint does not. Retaining storage does not guarantee that it stays physically resident either. Host residency remains under host OS control. D-P7's retention policy and its zeroing before recommit are unchanged. | When a concrete footprint requirement exists |
| Host virtual-address consumption | A sparse reservation holds host virtual address space equal to its guest reservation for its whole lifetime. | When reservations approach the host address envelope |

## Access strategies

Three access strategies serve guest memory instructions. They are code-generation choices over the one authoritative state. The compiler selects a strategy per access, and some instructions always use the general path. Stack accesses can keep a specialized path that consumes the common state without a generic translation cache. [Research §1](research/guest-memory-investigation.md#1-recommendation)

```mermaid
flowchart TD
    I["Guest memory instruction"] --> C{"Compiler proof covers range, permission, lifetime, alignment, ordering and safety for this scope?"}
    C -->|yes| A["A. Proven direct access to canonical bytes"]
    C -->|no| G{"Valid runtime span proof or cache entry for this access?"}
    G -->|hit| B["B. Cached access: canonical start plus checked offset"]
    G -->|miss, special state or crossing| R["C. General checked resolution at the original instruction"]
    R -->|allowed| E["Instruction-specific load, store, RMW or atomic, with gather and scatter across backing"]
    R -->|guard, growth or copy-on-write| T["Effectful transition, then revalidate"]
    T --> R
    R -->|denied| F["Structured guest fault: first failing VA, access, reason"]
    R -->|not supported| U["Tagged unsupported result"]
    A --> S["Authoritative state: allocations, page runs, backing views, safety metadata"]
    B --> S
    R --> S
```

### A. Proven direct access

Generated code may access canonical bytes directly when the compiler, or a scoped side-effect-free runtime proof, establishes every obligation below for the whole optimization scope. A known guest address alone is not sufficient.

| Obligation | What must hold for the scope | Typical evidence |
| --- | --- | --- |
| Range and arithmetic | Every accessed byte lies in one effective access run. Address arithmetic is evaluated at the guest width, including wrap-around. | Address facts, loop induction ranges evaluated at guest width |
| Permission | The access kind is permitted for every byte, including modifiers. | A sealed immutable contract, or a runtime span proof |
| Backing stability and contiguity | The canonical bytes are contiguous and are not remapped, forked or redirected. | Sealed image, stack context, stable per-allocation backing |
| Lifetime | The backing outlives the scope. | Single managed execution today. In future, a qualified authority scope such as the [lease candidate](#bounded-execution-leases-conceptual-evaluation). |
| Alignment | The access satisfies any instruction alignment rule, evaluated on the guest address. | Congruence that the allocation and view contract establishes for the accessed view, plus guest address facts. Without it, the native-alignment check remains. |
| Observers and ordering | The transformation preserves every observation that a relevant observer can make during the scope, or the access uses a qualified shared-memory representation whose permitted transformations are compatible with it. | Single managed execution and program-order aliases today. A privacy proof or a qualified shared-access contract in future. See [proof scope and observers](#proof-scope-and-observers). |
| Execution-safety metadata | No protected return byte, callback ceiling or origin rule is violated, or the inline checks remain. | Stack marks checked inline |

If a proof cannot be established, the original checked code runs. A failed proof never raises a guest fault itself, and a proof never commits, grows a stack, forks a copy-on-write page or records a dirty write. [Invariant 8](#invariants)

#### Proof scope and observers

The evidence a direct access needs depends on the access and on the transformation applied to it. Relevant observers are other guest threads, other guest mappings of the same backing, runtime helpers and compatibility services, native callbacks and, where admitted, retained external operations. [CONC.1 §3.5](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#35-what-establishes-privacy)

- The absence of another writer can support read-side reasoning, such as reusing a loaded value. It does not justify deleting, merging, delaying, widening or splitting a store that another observer may read.
- Stack-derived provenance does not establish permanent privacy. A stack slot is private only until its address escapes.
- A pointer can escape through guest memory, through integer representations and arithmetic, or across a service boundary.
- A mapping proof establishes range, permission and backing stability. It does not establish that the contents stay unchanged.
- Hoisting address or permission validation does not by itself authorize hoisting a load whose value another observer can change.
- Calls, callbacks, publication of an address to another observer and mapping changes can end a proof scope.

Direct optimization remains available for genuinely private memory, for immutable shared memory under the [sealed-image contract](#sealed-image-contract), and for separately qualified shared accesses. The existence of another observer does not by itself prohibit direct access. The proof shows that the transformation preserves every relevant observation for its scope, or the access uses a qualified shared-memory representation with compatible transformations.

**Current:** single managed execution leaves no concurrent observer. Aliases, services and callbacks observe guest memory in program order, and services and callbacks run only at calls. No cross-instruction direct-access proof exists apart from the sealed-image contract. **Deferred:** privacy proofs and shared representations for concurrent execution.

### B. Cached access

A cache entry is derived state describing one effective access run. It contains the address-space identity, guest start and length, canonical native start, the permitted access class and the revision of the mapping state it was derived from, valid within the current execution scope. A hit requires:

```text
same address space and valid execution scope
guest_address >= cached_start
access_width <= cached_length
guest_address - cached_start <= cached_length - access_width
requested access allowed and no special handling pending
```

Only then may the access derive `native_start + (guest_address - cached_start)`. A backend may lower the equivalent addend form, but the formula proves neither coverage, permission nor lifetime. The compiler's semantic representation keeps pointer-plus-checked-offset. [Research §8.2](research/guest-memory-investigation.md#82-cached-dynamic-access)

An entry never grants access beyond its range, permission, backing lifetime or execution scope. Execution-safety state can change inside a mapping scope, because calls install and remove protected return slots and ordinary stores change origins. A cache either describes only address and permission state and leaves safety checks inline, or carries a separately maintained safety revision.

| Event | Required invalidation |
| --- | --- |
| Narrowing protection, decommit, release or remap of a range | Affected entries become unusable before the operation reports success. |
| Setting a guard, establishing a copy-on-write view or resetting dirty tracking | Affected entries route the next access to the general path. |
| Backing reuse or allocation reuse | Entries cannot match the new backing: revisions or IDs are never recycled within a scope. |
| Protected-slot or origin changes | Covered by inline safety checks or a separate safety revision. |
| End of execution scope, service call or callback that may mutate mappings | Entries derived in the scope expire. |
| Widening protection | No invalidation is required for correctness. Entries may be refreshed. |

**Current:** no cache exists. **Deferred:** adoption of any cache. This document selects no size, associativity or page-TLB design. [MEM.1b.1](research/region-cache-measurements.md) measured region caches under single managed execution. On its synthetic workloads it recommends pursuing a one-entry last-run cache, not 8 or 16 entries, and leaves the choice between one and four entries to real access traces. That makes a one-entry last-run cache the leading experimental candidate, not a selected mechanism. See the [initial access strategy](#initial-access-strategy).

### C. General checked access

The general path is the authoritative resolution for an access at its original guest instruction. It handles:

- unknown addresses and failed optimization guards;
- special page states such as guard, copy-on-write and first-write tracking;
- accesses crossing pages, runs, allocations or separate backings, by producing a bounded segment plan and gathering or scattering bytes in little-endian order;
- guard transitions and managed stack growth;
- future copy-on-write transitions;
- unsupported and faulting accesses, reported with the first failing VA, access and reason.

It runs in program order and may perform effects, such as clearing a guard, growing a stack, forking a page or recording a private write. A proof may do none of these. An effectful transition that needs a mapping mutation saves the instruction state it needs, performs the transition, revalidates and then completes or retries the access.

**Instruction semantics versus service-transfer semantics.** Checked service transfers preflight the whole span and either transfer everything or nothing. That is a service contract, not an ISA rule. Instruction semantics follow the architecture: some split accesses can have visible partial effects, string instructions report progress in registers and memory, and masked vector lanes suppress accesses. Before enabling a crossing store, RMW or vector form, establish its fault and effect model from Windows and instruction-set references. Initial crossing support can cover loads separately from stores and atomics. A general-path load must not read past the guest bytes the instruction accesses merely because a wider host load is convenient. [Research §9.2](research/guest-memory-investigation.md#92-cross-page-cross-region-and-unaligned-operations)

### Equivalence requirement

Within its supported contract, every strategy produces the same guest-visible outcome as the general path: loaded values, register and flag effects, memory contents, side effects, fault address, access and reason, fault order and unsupported results. An optimized strategy may decline and fall back. It may never succeed where the general path faults, fault where the general path succeeds, or fault at a different point.

This exact comparison applies to deterministic traces, where the contract defines one result: single managed execution, and controlled schedules where a test fixes the interleaving. The existing deterministic conformance strategy stays unchanged.

**Concurrent conformance (Deferred).** Under future concurrent execution, an uncontrolled run need not reproduce one observed reference result. Correctness requires that every admitted execution fits the behavior the selected guest model permits, and that it preserves the required memory events, faults, partial effects, safety guarantees and supported progress. Tests compare observations against the permitted histories and invariants. A conservative serialized reference can exhibit fewer outcomes than the guest model permits. It remains useful as a semantic control, but its observed outcomes do not enumerate the allowed behavior. Consequently, a different permitted outcome is not a mismatch, matching one reference outcome does not establish concurrency correctness, and failing to observe an allowed outcome does not prove that it is forbidden.

### Interoperability across access routes

The compiler may choose a resolution strategy for each access. The shared-memory implementation behind those accesses is a separate obligation. Once agents can access the same bytes concurrently, **accesses to overlapping canonical backing bytes must use compatible semantics across every admitted access route**: generated native accesses, checked helpers, aliases, callbacks, runtime and compatibility services, and retained users. Compatibility is classified by canonical backing bytes, not by guest VA. [CONC.1 §3.7](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#37-fastslow-interoperability-is-an-enablement-gate)

A mutex taken only inside an exceptional helper, such as one for an unaligned compare-exchange, excludes only other holders of that mutex. A generated native load, store or atomic on the same bytes does not take it, so the helper's read-modify-write can interleave with that access or tear against it. The same holds today for checked copies: the instance mutex they hold does not serialize direct translated accesses. [Current guarantees](#current-guarantees)

CONC.1 considered three coherent arrangements. This document selects none of them.

1. **Fully coordinated checked population.** Every access to the relevant bytes uses the reference event protocol.
2. **Qualified compatible native population.** Every route touching the bytes uses separately qualified, mutually compatible accesses. An uncommon form is rejected unless it has a compatible path.
3. **Qualified exclusive episode.** An exceptional operation closes execution admission, drains old authority, performs its event with the required ordering and resumes execution.

A transition between incompatible access modes accounts for in-flight accesses before it publishes the new mode. This document prescribes no global mutex, rendezvous implementation, cache policy or per-region synchronization mechanism. Those are qualification and implementation decisions. **Current:** one guest thread runs, so no two routes access the same bytes at the same time. **Deferred:** the arrangement, selected by concurrency qualification.

### How the current paths classify

| Current path | Strategy | Limits |
| --- | --- | --- |
| Fixed immutable image read in a v5 artifact or a function module. Immutable templates are LLVM constant globals reached through the internal resolver, so LLVM may fold the load. [Image storage](../compiler/src/lift/image_memory.cpp) | A, under the permanent [sealed-image contract](#sealed-image-contract) | Valid only while the bytes and their permission are sealed |
| Proven stack path (`stackOnly`): inline bounds, outer-slot, ceiling and mark checks against the fixed stack array. [Stack lowering](../compiler/src/lift/memory.cpp) | Specialized checked path. Range and backing are proven, and safety metadata is checked inline. | Fixed 4 KiB stack at a compile-time VA |
| Generated image resolver `forge_image_address`: binary search over compile-time constant rows | A compile-time sealed table. It is neither a cache nor a general path, and it has no invalidation. | Sound only because rows and permissions are fixed. Not emitted for v6 and later artifacts. |
| Runtime scalar resolver `forge_rt_resolve_process_scalar` (`guest_memory.cpp:382-431`) | An incomplete general path. It is **effectful**: a write records private realization. | At most eight bytes in one row, no stack, no cross-reservation access. A fully accessible cross-row scalar reports unsupported. |
| Checked service transfers `forge_rt_read_guest`, `forge_rt_write_guest`, `forge_rt_validate_guest` | General path for service transfers | All-or-nothing preflight under the instance lock |

There is therefore no complete instruction-level general path yet. The semantic reference that P7 requires is **Planned (MEM.2b)**. Until then, the runtime resolver plus the scalar-boundary report define current behavior for nonstack scalars in managed processes. [Generated memory contract](program-architecture.md#limits-and-access-checks) · [Scalar boundaries](runtime-architecture.md#12f--process-lifecycle-integration)

### Initial access strategy

[MEM.1b.1](research/region-cache-measurements.md) is the evidence for this direction. A *selected mechanism* is what the named milestone implements. An *optimization candidate* is a promising design that no milestone is required to adopt.

| Concern | Initial decision | Kind | Owner |
| --- | --- | --- | --- |
| Allocation index | Retain the sorted vector. | Selected mechanism | [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities) |
| Page-state representation | Sparse sorted runs inside each allocation. | Selected mechanism | [MEM.2a.3](#mem2a3--authoritative-sparse-page-state) |
| Semantic reference | The general checked access path. | Selected mechanism | MEM.2b |
| Direct access | Preserve the existing justified compiler specializations: the [sealed-image contract](#sealed-image-contract) and the proven stack path. No new direct-access proof is added. | Selected mechanism, **Current** | Unchanged |
| Region cache | A one-entry last-run cache is the leading experimental candidate. Adoption is not required. | Optimization candidate | After MEM.2b's general path, with its own qualification |
| Cache capacity | Deferred until representative access traces exist. | Deferred | [Deferred investigations](#deferred-investigations) |
| Invalidation | Start with the simplest correct scope. Process-wide invalidation through one address-space mapping revision is an acceptable initial candidate. | Optimization candidate for the scope. The [invalidation events](#b-cached-access) themselves are contract. | With the first derived access state |
| Page TLB | Deferred. | Deferred | [Deferred investigations](#deferred-investigations) |
| Hoisted span validation | Deferred. | Deferred | [Deferred investigations](#deferred-investigations) |

The research cache timings are not production performance guarantees. They come from host-compiled C++ on synthetic workloads, on one host, under single managed execution. [MEM.1b.1 limits](research/region-cache-measurements.md#limits)

MEM.2b establishes a correct general access path before it introduces any cache optimization. Adopting a cache requires separate qualification against the complete [access contract](#guest-memory-access-contract), including:

- **Write realization.** A writable entry never hides the first write to a page whose realization is tracked. How an entry guarantees that is part of its qualification, because MEM.1b.1 measured realization on the production path only.
- **Scope validity.** An entry is valid only for its address space, its mapping revision and its execution scope. It expires at every mutation-capable service call and callback.
- **Equivalence.** Hits and misses are forced in tests and produce the outcomes of the general path on the shared conformance traces. [Equivalence requirement](#equivalence-requirement)

## Compiler and runtime contracts

### Guest memory access contract

Address resolution, access authority, backing lifetime, memory-event semantics and execution-safety metadata are related parts of a correct guest memory access, and each needs its own justification. A resolved native pointer establishes only the first. [CONC.1 §3.2](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#32-memory-event-interface)

| Part | Question | Authoritative source | Not established by |
| --- | --- | --- | --- |
| Resolution | Which canonical backing bytes does this guest range address? | Allocations and backing views in the address space | A guest VA alone, or a native pointer derived for another scope |
| Authority | May this access intent proceed on these bytes now, within this scope? | Page state, through a proof, cache entry, borrow or resolution. In future, a qualified authority scope. | A native pointer that was valid earlier, or retained backing |
| Lifetime | Do the backing and the identities the access relies on stay valid through the access? | Backing ownership, borrows and retained handles | A current page-state entry without an owner reference |
| Event semantics | Which reads and writes occur, with what width, indivisibility, ordering, fault and progress rules? | The instruction's semantics, with the general path as reference | Authority or lifetime |
| Execution safety | Which stack checks and metadata updates accompany the access? | The stack context and its incarnation | Page permission or the mapping revision |

The conceptual contract for one access can express:

- the address space and the guest instruction identity;
- the guest range and the access intent;
- the width, the relevant alignment facts and the admitted memory class;
- the required indivisibility and ordering;
- the fault behavior and any architecturally defined partial progress;
- the resolved backing identity and incarnation, where applicable;
- the scope of the mapping authority;
- the execution-safety obligations.

These are semantic responsibilities. They do not define an exported ABI, a concrete event structure, a per-access allocation or a mandatory runtime helper call. A compile-time proof can discharge any of them, and each specialization names the facts that justify it and the changes that invalidate it. The admitted memory class is ordinary cached write-back guest memory. Non-temporal, uncached, write-combining, device and persistence semantics need separate contracts and are **Deferred**.

**Current:** every guest access uses a checked route or the [sealed-image contract](#sealed-image-contract). A memory fault carries address, access and reason, but no general guest instruction address or progress state (G11). Aligned 64-bit `LOCK CMPXCHG` and `XCHG` lower to sequentially consistent operations. With one guest thread, no other agent's event can fall between an instruction's events. **Planned (MEM.2b):** the general path takes each part explicitly for single managed execution. **Deferred:** indivisibility and ordering relative to other guest threads, and the authority scope that concurrent execution needs.

#### Instruction scope and event atomicity

A guest instruction can perform several memory events. Instruction scope, meaning the identity, target, authority and fault attribution of one instruction, is distinct from event atomicity, meaning which of its events are indivisible.

- An unlocked memory read-modify-write, such as `ADD [m], r`, performs a read event and a write event. Another agent's event may fall between them. Both events address the same target incarnation, so reuse of the guest VA between them never redirects the write to a different allocation.
- A locked read-modify-write, or a memory `XCHG`, which is implicitly locked, is one indivisible event with locked ordering and write intent. A compare-exchange whose comparison fails still requires write permission.
- A multi-event instruction, such as a string instruction or an access split across backing segments, keeps its target identity and its architecturally defined progress across its admitted scope. Each event commits once. Guard growth, retry or callback resumption revalidates but never replays a committed store.
- Instruction semantics remain distinct from service-transfer semantics. Whole-buffer preflight is a service contract, not a universal instruction fault model. See [general checked access](#c-general-checked-access).

#### Optimization remains permitted

The contract preserves required observable events and effects. It does not keep every guest memory instruction as a runtime event. The compiler may eliminate, merge, hoist or specialize accesses when it proves that the transformation preserves the admitted guest behavior for its scope: values, faults and their order, partial effects, safety checks, and every event that a relevant observer can see. See [proof scope and observers](#proof-scope-and-observers) and the required-access rule in the [LLVM assumptions](#llvm-pointer-aliasing-and-memory-model-assumptions). Without that proof, the event stays.

### Address provenance

**Current:** an address fact carries up to eight concrete VAs, up to eight symbolic return continuations, an optional frame displacement relative to entry RSP, and a process-storage offset with allocation size for `malloc` and `calloc` results and CRT data-import pointers. More alternatives, unknown inputs or recursion widen the fact to unknown. [Address facts](../compiler/src/lift/address_fact.h) · [Address selection](program-architecture.md#address-selection) Provenance selects routes and the image bytes to materialize. On its own it never proves permission, lifetime or ordering. Provenance is not privacy either: a frame-relative fact says where an address points, not which observers can reach those bytes. See [proof scope and observers](#proof-scope-and-observers). **Planned:** richer range facts feed span proofs.

### Proofs, resolution and borrows

The following names describe responsibilities. They are not proposed exported symbols. MEM.1a adds no ABI.

| Operation | Contract |
| --- | --- |
| Reserve, release | Stable allocation identity and guest extent. Guest policy controls rounding and legal combinations. |
| Commit, decommit, protect | A transaction on page state with a defined error and publication order. |
| Query | Describes semantic state of the target range only. It never grants a borrow or commits a page. Writing the query's guest output buffer is an ordinary effectful access, which is why the current VirtualQuery output probe can realize image pages. [VirtualQuery](runtime-architecture.md#managed-windows-x64-virtualquery) |
| Prove span | Side-effect-free success or failure for an optimization guard. Failure runs the checked path. |
| Resolve access | Effectful resolution at the original instruction, including guard and copy-on-write handling and structured faults. |
| Borrow contiguous | A canonical pointer, valid extent, permitted access and an explicit execution or service scope. |
| Load, store and atomic slow paths | Instruction-specific access across backing discontinuities without leaking temporary pointers. |
| Copy in, copy out | The existing service-buffer contract, with its own all-or-nothing transfer rule. |
| Device pin and completion | **Deferred.** Backing-relative external use, independent of CPU view lifetime. |

- Validation and lifetime admission form one operation: validate under an execution scope already held, or revalidate after acquiring it. A successful proof followed by an unsynchronized pin leaves a validation-to-dereference race.
- The current runtime scalar resolver records private writes and must never be used as a proof.
- A borrow never escapes its scope. A pointer that a host library retains needs an explicit retained handle or a service-owned copy.
- A borrow supplies resolution, authority and lifetime for its scope. It does not define event semantics: an access through it to memory that another agent can observe still needs a qualified shared-memory representation. See the [access contract](#guest-memory-access-contract).

### Service memory effects

Service memory effects are declared with the binding in the [shared service catalogue](../runtime/include/forge/service_signature.h), never in a second list inside memory lowering. **Current:** each pointer argument declares input, output or in/out direction and its extent, and analysis invalidates stack-pointer facts that a bounded output may overwrite. [Managed service data addresses](runtime-architecture.md#managed-service-data-addresses) **Planned (MEM.2b):** the binding also states whether a service may change mappings, call back into guest code, block, or retain a borrow. A service without a summary is conservative: it ends every proof scope, cache scope and borrow.

### Calls and callbacks

**Current:** guest calls invalidate volatile address facts and stack spills a callee may overwrite. Calls with admitted initializer or termination callbacks invalidate caller spills that could change through guest aliases, and a callback frame carries its stack ceiling. [Call analysis](design-guide.md#forge-specific-decisions) · [Initializer callbacks](runtime-architecture.md#crt-initializer-callback-design) **Contract:** any call, service or callback that may mutate mappings ends proof scopes and borrows before it runs. A native callback re-enters guest code through normal admission and reacquires the current view. It never inherits host pointers from the frame that called out.

### Loop specialization and validation hoisting

- A pure span proof in the preheader selects an optimized loop version. If the proof fails, the original checked loop runs.
- Hoisting never raises a fault early. If iteration 80 touches a guard page after 79 iterations with writes or calls, the fault and any stack growth happen at iteration 80, after those effects.
- A hoisted proof never grows a stack, forks a copy-on-write page or marks pages dirty merely because an access is possible.
- A hoisted span proof covers range, permission and lifetime. It does not by itself authorize hoisting or caching a value load that another observer can change, or sinking a store that another observer can read. That needs the [observer proof](#proof-scope-and-observers) or a qualified shared representation.
- Revalidate after any mutation-capable call, callback, publication of an address that ends a privacy proof, or scope boundary. Under future concurrency, a loop of unbounded duration needs bounded chunks with safe points.
- Guest arithmetic wraps at its defined width unless separately proven not to.
- Vectorization must not introduce accesses on untaken paths, across denied pages or beyond a valid tail.

**Current:** no guest memory validation is hoisted. Every access is checked per instruction or covered by the sealed-image contract. **Deferred:** hoisted span validation and its break-even point, until the general resolver exists. [Deferred investigations](#deferred-investigations)

### Mapping-changing operations

Protect, decommit, release, remap and copy-on-write establishment are mapping mutations. Before reporting success, a mutation invalidates caches and borrows over the affected range and ends the proof scopes that depend on it. A mutation that would invalidate a proof compiled code still depends on must fail with a tagged unsupported result unless Forge has a valid execution strategy for the new state. See the [sealed-image contract](#sealed-image-contract).

### Guest fault ordering

A guest fault belongs to its original instruction in program order. Effects of earlier instructions remain, and later instructions do not run. A fault descriptor carries the guest instruction address, the effective VA of the first failing byte, the width, the read, write or execute intent, the architectural reason and, for instructions that permit partial effects, the progress made. Guest fault, unsupported instruction or semantic case, host resource failure and invalid runtime use stay distinguishable. **Current:** `forge_rt_memory_fault` carries address, access and reason, and bounded table calls add the instruction RVA and table origin. A general guest RIP and progress state are not carried. [Failure domains](runtime-architecture.md#checked-guest-buffers) **Planned:** extend the descriptor through a versioned interface when a consumer needs it.

[EXEC.1](research/guest-execution-state-research.md#9-requirements-by-consumer) investigates the state, instruction-effect and cleanup boundaries that MEM.2b and MEM.3 must preserve. Its proposed transition contracts distinguish terminal diagnostics, memory quiescence and resumable guest context without changing this milestone sequence or enabling exception dispatch. [EXEC.2a](research/managed-fault-effect-qualification.md#diagnostic-assessment) measures today's terminal behavior: earlier effects survive and later effects do not run, but the production result lacks the instruction address, width and refusal kind, and REP progress is visible only to private test observation.

#### Fault attribution in MEM.2b

**Planned (MEM.2b).** The general path carries forward [EXEC.2a's recommendation](research/managed-fault-effect-qualification.md#recommendation-for-mem2b). Each terminal memory failure is attributed with the following information.

| Information | Kind | Supplied by |
| --- | --- | --- |
| Instruction identity and access-site identity: the image-relative instruction RVA and the access site within that instruction | Static | A constant, read-only site record that the compiler emits |
| Access width and requested intent, including a saved-register read | Static | The site record |
| Instruction or memory-event class, such as a scalar access or a repeated-string iteration | Static | The site record |
| Actual failure classification, selected by the operation that failed: a guest memory condition (unmapped, permission or overflow), a protected-return refusal, an uninitialized or opaque byte, or stack-domain bounds | Dynamic | The failing producer |
| First failing guest address | Dynamic | The failing producer |

- Static site metadata stays separate from dynamic failure information. A site record never predicts a failure, and the classification is never inferred from the site.
- The existing result ABI is preserved. `forge_rt_process_result` has no trailing-extension contract and does not grow in place. Existing `memory.reason` values and the bounded-table `value` annotation keep their meanings.
- Any diagnostic extension uses an explicitly versioned mechanism: a separately named, size- or version-checked query, with new helper entry points or a new artifact descriptor version. Version 1–8 artifacts keep linking and report attribution as unavailable.
- No native pointer becomes diagnostic payload.
- **Deferred until a qualified consumer requires them:** complete register-context publication, and retry-specific progress state such as REP `RCX` and `RDI`, the direction flag and arithmetic flags. Terminal diagnosis needs only the site's event class, because a repeated-string site may already have committed iterations.

Attribution is a terminal diagnostic. It does not make the instruction restartable. [Preserved contracts](#contracts-preserved-through-mem2-and-mem3)

### LLVM pointer, aliasing and memory-model assumptions

LLVM attributes and metadata are promises, not optimization requests. Forge emits them only when it has proved the promise.

| Feature | Rule | Current |
| --- | --- | --- |
| `inbounds` | Only within one proven contiguous canonical allocation | Used only on the fixed stack arrays and the resolver tables |
| `noalias` | Never derived from distinct guest ranges, because two guest ranges can view the same backing. Only for Forge-private storage with proven isolation. | Not emitted |
| `dereferenceable`, `nonnull` | Only with a lifetime and permission proof for the scope | Not emitted |
| `invariant.load`, constant globals | Only for content under the sealed-image contract | Immutable templates are constant globals in v5 artifacts and function modules |
| Ordinary non-atomic loads and stores | Only where single execution or proven isolation excludes races. Proven isolation means the [observer proof](#proof-scope-and-observers) for the scope. Shared memory needs deliberate lowering, because a racing non-atomic LLVM load can yield `undef`. | Plain `Align(1)` accesses under single execution |
| Atomics | `LOCK CMPXCHG` and `XCHG` on aligned 64-bit operands use sequentially consistent operations | [Atomic lowering](../compiler/src/lift/memory.cpp) |
| `volatile` | `volatile` alone does not establish the guest access contract. It constrains elimination and reordering of volatile accesses, but it supplies no atomicity, inter-thread ordering, mapping authority or lifetime, guest fault semantics, helper interoperability or execution-safety coordination. Volatile atomic IR is a candidate representation for shared accesses, to be qualified by CONC.2a. It is neither required nor ruled out. | Not emitted |
| Required accesses | LLVM must not delete a guest access whose fault, guard, dirty or realization effect is observable. An identity read-modify-write is still a write. | Each guest access goes through a checked route |

Guest x86 ordering is a separate obligation from address translation. Aligned ARM64 loads and stores do not by themselves preserve every guest ordering, and shared accesses need an explicit contract covering scalar, vector, floating-point, string, locked and non-temporal cases. **Deferred** with concurrent execution. [Research §8.5](research/guest-memory-investigation.md#85-shared-access-and-x86-ordering)

The LLVM semantics behind any shared-access representation are a separate correctness boundary. CONC.1 inspected the LLVM 23.1.0 language reference. Forge provisions LLVM 23.1.5, and qualification of that exact version's semantics and optimized lowering is **Needs evidence** (CONC.2a). This document performs no such qualification. [CONC.1 §3.4](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#34-llvm-is-a-separate-correctness-boundary)

### When native pointers may exist

A native pointer may exist in generated code only as a derivation inside a proof, borrow or cache scope. It is never stored to guest memory or guest registers and never becomes a guest-observable value. When guest arithmetic, storage, comparison or ABI exchange needs the value, the guest VA is used. Services receive guest VAs, and callback identities are guest VAs. A native function pointer and a guest callback VA are never interchangeable. [Research §9.5](research/guest-memory-investigation.md#95-guest-pointers-and-native-services)

### Interface evolution

The compiler and runtime keep their versioned interfaces. The runtime ABI handshake stays at `forge_rt_create`, and artifact descriptors remain versioned layouts (currently versions 1–8). [Native C ABI](runtime-architecture.md#native-c-abi-v1) · [Artifact versions](../runtime/include/forge/process.h) A new memory contract arrives as a new descriptor version or a separately named entry point. For example, carrying PE stack reserve and commit sizes needs a new artifact version, because the current artifact carries no stack configuration and both sides share header constants.

## Immutable image and executable memory

Existing recovery and code generation rely on image bytes that cannot change. Introducing general virtual-memory operations must account for every such assumption. Four properties are distinct.

| Property | Meaning |
| --- | --- |
| Content-stable | The bytes never change for the process lifetime, through any alias. |
| Mapping-stable | The relation from guest VA to backing view does not change. |
| Currently readable | A read is permitted now. A constant address does not imply this. |
| Execute-valid | Guest instruction fetch is permitted, and the recovery proof of the compiled code covering these bytes still holds. |

A value can be content-stable while a later access to it faults. A mapping can be stable while another alias changes its bytes. An initially read-only PE section does not prove content stability once general `VirtualProtect`, writable aliases or shared file views exist. Guest execute permission covers instruction fetch, including sequential fallthrough and instructions spanning pages, so checking only branch targets is insufficient. Guest x64 bytes never need to be host-executable, because the translated ARM64 code lives elsewhere. [Research §8.4](research/guest-memory-investigation.md#84-immutable-contents-and-executable-bytes)

### Inventory of image assumptions

Anchors are relative to `compiler/src/` unless stated. *Trusted* means generated code relies on the assumption with no run-time check. *Guarded* means generated code checks a live value at run time and fails stop on mismatch, so only the admitted target set is assumed. *Selection* means the assumption only chooses which bytes are materialized and every access is still checked.

| # | Assumption | Anchors | Property relied on | Run-time check | Enforcement today | Migration requirement |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | A signed `JLE` with a provable outcome becomes an unconditional branch, using pointer cells loaded through RIP-relative operands | `lift/branch_proof.cpp`, `lift/guarded_call.cpp`, `lift/cfg.cpp` | Content-stable cells and code | Trusted | Cells must be read-only, non-executable data with one exact DIR64 fixup and no loader writes. No dynamic relocations. | Seal the cells and the code window. Any operation granting write access to them, aliasing them writably or remapping them reports unsupported. |
| 2 | Caller-input constant comparisons select one successor | `lift/call_inputs.cpp`, `lift/cfg.cpp` | Content-stable code in callers and callee, complete call graph | Trusted | Stable code windows. Proofs are revoked when new edges appear during recovery. | Seal code. |
| 3 | Jump-table destinations are the recovered entries | `lift/jump_table.cpp`, `lift/lift.cpp` | Table content defines the admitted set | Guarded: live load and switch over recovered targets, control fault otherwise | Read-only, non-executable table without fixups or loader writes | Already fail-stop. Keep the table sealed while the image is sealed. |
| 4 | Guarded pointer calls and RIP-relative LEA register calls | `lift/guarded_call.cpp`, `lift/operands.cpp`, `lift/lift.cpp` | Initial cell values, code | Guarded: target equality at the call | Cells read-only with exact DIR64 relocations | Fail-stop. A patched LEA displacement is code modification (row 10). |
| 4a | [Adjacent writable local pointer call](program-architecture.md#writable-local-pointer-cells) from PE entry | `lift/local_call.cpp`, `lift/frame_store.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Private writable cell with one exact DIR64 initializer, and either a proven prefix free of interference or, experimentally, an [image scan](program-architecture.md#guarded-initial-target) of content-stable code that finds no named reference to the cell | Guarded: checked qword read and live 64-bit target equality before frame writes | A proved cell: all admitted predecessor and caller paths must preserve it. A [frame store](program-architecture.md#frame-stores-during-recovery) needs a nonwrapping stack interval on every incoming path. A checked return alone grants no image effect. A guarded initial target: every executable section is immutable and no instruction, literal or relocation names the cell. The cell is not proved constant. A store through a computed alias is fail-stop at the call, including one that installs another legal function pointer, which Windows would call. | Keep the cell writable and the stack reservation separate. Revisit disjointness before admitting shared backing, concurrent writers or new service effects. |
| 5 | Bounded, forward and cursor table calls | `lift/bounded_table.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Initial target set. The cursor cell is writable by design. | Guarded: slot range and alignment, target membership, count bound | Targets in immutable executable code with stable unwind data | Fail-stop. No change. |
| 6 | `_initterm` initializer and `_onexit` termination targets | `lift/initializer_table.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Initial target set and endpoint cells | Guarded: range equality and target dispatch | Endpoint cells read as immutable pointers | Fail-stop. Endpoint cells stay sealed. |
| 7 | `jmp [rip+IAT]` thunks and `call [rip+IAT]` bind a service from import metadata without reading the slot | `lift/recovery.cpp`, `pe/pe.cpp` | The slot never changes. Descriptor, name and lookup bytes are stable. | Trusted | IAT bytes are excluded from writable data rows. Published slot rows are read-only. | Keep IAT rows read-only. Supporting guest IAT patching would require reading the slot at the call, as the register-call form already does. |
| 8 | Register-held import calls | `lift/guarded_call.cpp`, `lift/lift.cpp` | — | Guarded: equality with the live slot value | Read-only slot rows | Fail-stop. No change. |
| 9 | Tail, table, local pointer and callback targets have stable unwind metadata | `analysis/analysis.cpp`, `lift/recovery.cpp` | Content-stable `.pdata` and `.xdata` | Trusted, admission only | Not relocated and not loader-written | Seal the metadata. |
| 10 | Decoded instruction bytes, direct targets and non-returning classification | `lift/cfg.cpp`, `lift/recovery.cpp`, `lift/leaf_recovery.cpp`, `lift/lift.cpp` | Content-stable, execute-valid code | Trusted | Executable sections are read from the snapshot. Every lift mode admits instruction bytes only from executable sections that are not writable, and the runtime refuses writable aliases of executable rows. PE-entry executables also reject any writable executable section. [Executable-content stability](#executable-content-stability-contract) | Seal code pages, including against execute-permission removal. |
| 11 | Executable bytes read as data, such as return continuations and address-taken sections | `lift/image_memory.cpp` | Content-stable code snapshot | Selection, with read-only R+X rows | The runtime refuses a writable row over immutable backing | Seal code. |
| 12 | Constant return VAs and the selected load base | `lift/lift.cpp`, `lift/operands.cpp` | Mapping-stable image at one base | Return-slot identity checks | The image is never remapped within a process | Never move an image inside a running process. A different base needs a different artifact. |
| 13 | Immutable templates are LLVM constant globals that LLVM may fold in v5 artifacts and function modules | `lift/image_memory.cpp` | Content-stable, host read-only | Trusted in v5. In v6 and later, accesses go through an opaque runtime call. | v6 is selected whenever `VirtualProtect` or `VirtualQuery` is imported | Promoting immutable bytes to writable requires private backing and invalidating every fold. Report unsupported. |
| 14 | The v5 generated resolver checks static row permissions | `lift/image_memory.cpp` | Permission stability | Trusted | Emitted only when no protection service is imported | Any artifact that can change permissions keeps the runtime path. |
| 15 | Fixed writes to non-writable sections fail lifting, and computed writes select only writable data | `lift/image_memory.cpp` | PE characteristics are permanent | Compile-time | Lifting diagnostic | A write made legal by a future protection change has no backing. It stays unsupported until the compiler selects backing for promotable pages. |
| 16 | Format-string NUL extents and executable literals | `lift/image_memory.cpp` | Content-stable literals | Selection. The service checks at run time. | Fail-stop | No change. |
| 17 | A known non-stack VA never aliases the stack in spill tracking | `lift/address_fact.cpp`, `lift/image_memory.cpp` | A fixed, disjoint stack | Registration rejects overlap with `MAPPING_CONFLICT` | Compile-time and registration checks | Dynamic stacks (MEM.3) must keep disjointness provable or revise spill invalidation. |
| 18 | Computed and unknown-pointer accesses select candidate sections | `lift/image_memory.cpp`, `lift/group_analysis.cpp` | Nothing beyond the current mapping | Selection. Every access is checked. | Runtime resolver or generated resolver | No change. |

**Why this is sound today.** The runtime admits `VirtualProtect` only between `PAGE_READONLY` and `PAGE_READWRITE`, only on claimed, private, non-executable writable PE data. No trusted assumption above lives in such data. Writable cells that recovery uses, such as the cursor cell and writable initializer slots, are guarded. [Managed guest page protection](runtime-architecture.md#managed-guest-page-protection) · [VirtualProtect adapter](../runtime/src/compat/win32/virtual_protect.cpp)

### Sealed-image contract

**Current, and preserved through MEM.2 and MEM.3:**

1. Bytes and permissions that a trusted assumption depends on (rows 1, 2, 7, 9, 10, 11, 12, 13, 14 and 15) are sealed for the process lifetime. No guest operation may make them writable, change their contents, remap them, alias them writably or remove execute permission from translated code.
2. An operation that would break a sealed assumption returns a tagged unsupported result and changes nothing. It must not report success unless Forge has a valid execution strategy for the resulting state.
3. General VM operations over image allocations check the sealed set before changing state. The initial sealed set is derived from immutable rows and source section attributes. Whether the compiler must publish a finer set is **Needs evidence** from the first consumer.

**Deferred:** writable code, self-modifying code, JIT-generated code and arbitrary dynamic code recovery are separate compiler and runtime milestones. They need execute-validity scopes for compiled blocks, translation invalidation, or an AOT variant with fewer assumptions. They are not hidden inside MEM.2.

### Executable-content stability contract

**Implemented contract; MEM.G10a production qualification remains outstanding.** Every admitted compiled guest instruction depends on executable content whose stability is guaranteed for its complete applicable execution lifetime. For registered images this includes the whole registration, even between activations, until detach or retirement. Runtime-free function modules retain their compiler-owned immutable content for the module's execution lifetime. Where the applicable owner cannot establish this guarantee, recovery, compilation or registration rejects the configuration. Borrowed storage relies on the explicit trusted-host guarantee below. Forge adds no invalidation, recompilation, interpreter fallback, JIT or runtime detour. [Qualification evidence and remaining gates](research/mem-g10-executable-coherence.md)

The contract reuses existing identities. It adds no separate executable-content authority.

| Dependency fact | Authority |
| --- | --- |
| Guest image | The validated PE snapshot (`ParsedImage`) and the artifact's selected guest base. Another base or snapshot needs another artifact. |
| Executable region | The recovered function extent: the unwind record of a root or recorded callee, or the bounded window of an inferred leaf. Each lies in one section. |
| Content | The snapshot bytes of that extent. Admission already rejects base-relocation overlap and loader-written bytes, so the translated bytes equal the loaded bytes at every base. Code read as data uses relocated image bytes of immutable sections only. |
| Backing | The artifact's immutable template in a process artifact, an LLVM constant global in a function module, or immutable storage explicitly lent by the trusted host. An RX view over mutable storage is insufficient, even without a published writable alias. |
| Lifetime | The complete applicable module or registration borrow. Detach and retirement keep the existing stop-and-drain and running-process rules. |

Enforcement:

| Owner | Boundary | Rule | Failure |
| --- | --- | --- | --- |
| REC | `validateFunction` in `lift/recovery.cpp`, shared by roots and recorded callees, including LEA, guarded-pointer and writable local pointer register-call targets | No instruction bytes from a writable executable section (`Section::writableCode`) | Root: `ENTRY_WRITABLE_CODE`. Callee: `LIFT_UNSUPPORTED_CONTROL_FLOW` at the call site |
| REC | `LeafRecovery::window` in `lift/leaf_recovery.cpp` for inferred leaves and return probes | Same rule | `LIFT_UNSUPPORTED_CONTROL_FLOW` at the call site |
| REC | Existing gates for tail, bounded-table, initializer and termination targets, import thunks and jump-table dispatch | `Section::immutable()`, unchanged | Their existing diagnostics |
| PE-entry startup | `validateExecutableSections` in `pe/pe.cpp` | The whole image: any writable executable section | `EXECUTABLE_UNSUPPORTED_STARTUP`. It runs after recovery, so recovered writable code reports its own region first. |
| MEM | `AddressSpace::admit` and `validLayout` for host registration, lazy checked entry, `forge_rt_enter` and managed process images | Executable borrowed rows require the immutable representation: no writable permission and a null writable claim. Internal layouts additionally require `ImageTemplate` backing owned by `Artifact`, with a null claim and matching backing-relative extent. Occurrence-owned mutable storage is incompatible regardless of current views. | Incompatible external descriptors: `FORGE_RT_INVALID_ARGUMENT`. Contradictory internal source/layout: `FORGE_RT_INTERNAL_ERROR`. Rejection precedes claims, record publication, commitment and stack publication. |
| MEM | Existing native-byte overlap check in `AddressSpace::admit` | No executable row overlaps a writable row, live view or lent stack in the same instance. Backing classification and alias exclusion are complementary. Adjacent nonoverlapping ordinary writable storage remains valid. | `FORGE_RT_INVALID_ARGUMENT` within one request, `FORGE_RT_MAPPING_CONFLICT` against a live view. Nothing is claimed or published. |
| MEM | `ProcessImage::bindRegions` | An executable artifact row names immutable template backing, the bytes the compiler translated | `FORGE_RT_INVALID_ARGUMENT` |
| MEM | View ceilings, and page protection that only narrows them. `VirtualProtect` changes only exact read-write data sections. | No write authority reaches an executable view | Guest permission fault before any byte changes |

After admission no supported guest route can write executable bytes. The scalar resolver, checked copies, service output buffers, `VirtualQuery` output, heap, Windows state and stack all gate on a view's write ceiling. Generated modules never give code a writable row, so no compiler-proven direct access writes code.

Backing kind identifies the storage representation; ownership identifies who keeps it alive.
Neither is a view permission. A writable claim binds mutable backing to its loaded occurrence;
it does not identify the backing or grant access through a row. Read-only non-executable views
of mutable backing retain that claim. Effective page permissions can narrow a view's ceiling
but cannot convert mutable content into immutable backing. Internal admission validates both
the source representation and each row's offset, native bytes and claim.

**Region-specific policy.** Function lifts and process artifacts reject only the regions that recovery would translate. An unrelated writable executable section stays admitted, because compiled code never depends on it. The image plan gives such a section no row, so a guest access to it faults as unmapped. PE-entry executables keep the stricter whole-image rule as an additional startup requirement.

**Compatibility.** No structure, ABI or artifact version changes. At baseline the compiler emitted executable rows only over non-writable backing and never a writable executable row, so valid Forge artifacts are unaffected. A hand-built descriptor that violates the rules is rejected for every version. It is not grandfathered.

**Trusted-host obligations and limits:**

- A null claim promises immutable backing throughout every applicable registration and execution borrow; Forge does not make arbitrary lent storage physically read-only. The host must prevent external mutation of admitted executable bytes.
- The host must prevent incompatible writable aliases across runtime instances and through distinct native mappings of the same underlying storage. Native-range comparison detects overlapping byte addresses in one instance; it does not discover every physical-storage alias. No cross-instance registry or operating-system mapping inspection is provided.
- Descriptors, rows, backing and claim words remain live at stable addresses. Stack bytes and marks remain disjoint from each other, image backing, other active stacks and registration metadata across instances. Before freeing any borrowed storage, stop new users, drain outstanding users and retire every registration that borrows it.
- Arbitrary trusted native code modifying Forge-private or artifact memory is outside this enforcement contract.
- Writable or self-modifying code, shared mappings and general VM. They stay unsupported. A future VM operation must check this contract before changing state ([rule 3](#sealed-image-contract)).

**PATCH.2 handoff.** A validated derived snapshot enters exactly the same recovery, image-planning and applicable runtime admission paths as an original image. PATCH.2 needs no separate stability tracker, writable-code rejection, runtime alias checker or dynamic invalidation. It keeps BUILD identities bound to the derived snapshot and adds no runtime replacement of compiled instructions. It may consume this implementation contract in function, checked-function, embedded-process and PE-entry modes, but must retain an explicit production exclusion until the corresponding fresh G10a native qualification is complete. G10 qualification is one prerequisite; it does not qualify transformation support itself. [Mode-by-mode handoff](binary-transformation.md#10-executable-content-coherence-and-memg10)

## Ownership, mutation and concurrency

### Current guarantees

The initial VM milestones keep Forge's single managed execution model. These **current** properties make a native backing pointer valid from resolution until the end of the guest instruction that uses it.

- A managed process admits exactly one run from `Ready`, with one guest thread. Running pins the occurrence, and its core instance rejects host registration, detach and thread management. [Process lifecycle](runtime-architecture.md#12f--process-lifecycle-integration) · [Managed process](../runtime/src/managed_process.cpp)
- Mapping mutation is synchronous through the active invocation. Services run on the guest's host thread and take the instance mutex. No other host thread mutates the address space during a run.
- Published backing is owned by the occurrence and does not move. Writable vectors are not resized after registration, heap blocks live in `std::map` nodes, and resolved pointers address backing rather than the registration vector.
- Freeing a heap block removes its allocation, view and backing record before releasing its bytes, so the next guest access re-resolves and faults.
- The runtime scalar resolver therefore returns its pointer after releasing the mutex, relying on registration and admission to pin backing through the instruction (`guest_memory.cpp:428-430`).
- Checked copies hold the instance mutex through preflight and transfer. A concurrent detach waits for an in-progress copy, which a test build proves by pausing a copy after preflight. [Transfer race test](../tests/unit/runtime_memory.cpp)
- The copy lock does not serialize direct translated accesses. That is safe only because a managed process has one guest thread. [Concurrency boundary](runtime-architecture.md#guest-memory-concurrency-boundary)
- Function-level hosts keep their stop-and-drain precondition before destroying an instance or releasing lent storage. [Process mappings and lifecycle](runtime-architecture.md#process-mappings-and-lifecycle)

**Planned (MEM.2 and MEM.3):** any cache or borrow introduced by these milestones is invalidated at mapping-changing service transitions and at the end of its scope. No cached pointer survives a service call that may mutate mappings.

### Contracts preserved through MEM.2 and MEM.3

MEM.2 and MEM.3 keep single managed execution. They neither implement nor select a concurrent reclamation, lease, rendezvous or shared-access protocol. The contracts below are the minimum that CONC.1, EXEC.1 and EXEC.2a identify. Each binds the first implementation although only one guest thread runs, so that later concurrency and execution work extends the implementation instead of undoing it.

| # | Contract | What it requires of MEM.2 and MEM.3 | Source |
| --- | --- | --- | --- |
| 1 | Access authority is independent of backing lifetime. | Authoritative memory state and the applicable execution-safety metadata decide whether an access may proceed. Page state establishes commitment and permission. Protected-return rules, byte-origin rules and other applicable safety checks can still refuse an access that page state permits. Owning, retaining or borrowing storage grants no access authority. | [Invariants 4 to 6](#invariants) · [CONC.1 §5.1](research/concurrent-guest-execution-research.md#51-four-independent-obligations) |
| 2 | Retaining native storage does not eliminate revocation requirements. | Decommit, protection narrowing and release advance the mapping revision and invalidate derived access state before they report success, although [D-P7](#initial-backing-strategy) keeps the storage. | [Obligations per operation](#requirements-for-future-concurrent-execution) · [MEM.1b.2 follow-up](research/backing-storage-measurements.md#follow-up-corrections) |
| 3 | Mapping identity and revision are independent of stack incarnation and execution-safety metadata. | A mapping revision never versions byte marks or protected return slots. A stack incarnation never stands in for a backing identity. Allocation identity, backing identity, mapping revision and stack incarnation are four separate values. | [Stack bytes and metadata](#stack-bytes-and-metadata-under-concurrency) · [EXEC.1 constraints](research/guest-execution-state-research.md#accepted-constraints-this-investigation-preserves) |
| 4 | Resolved native pointers cannot escape their admitted scopes. | A resolved pointer is used inside the instruction, borrow or service scope that admitted it. It is never stored in guest state, kept across the end of its scope, or carried as diagnostic payload. | [Native pointers](#when-native-pointers-may-exist) · [Proofs and borrows](#proofs-resolution-and-borrows) |
| 5 | Mutation-capable services and callbacks invalidate affected access assumptions. | Proofs, cache entries and borrows that depend on affected mappings end before such a call runs. A service without a summary is mutation-capable. A callback reacquires the current view. | [Service memory effects](#service-memory-effects) · [Calls and callbacks](#calls-and-callbacks) |
| 6 | Memory quiescence does not imply a complete recoverable guest context. | A point where an execution has relinquished memory authority is not a point where guest registers or flags may be inspected, edited or resumed through another continuation. No MEM.2 or MEM.3 mechanism treats it as one. | [EXEC.1 §3](research/guest-execution-state-research.md#3-four-different-execution-point-categories) |
| 7 | Terminal fault observations do not establish instruction restartability. | A fault result and its attribution are terminal diagnostics. An internal retry, such as guard growth in MEM.3, qualifies its own effect boundary and progress record and never replays a committed store. | [EXEC.2a limits](research/managed-fault-effect-qualification.md#limits) · [EXEC.1 §4.1](research/guest-execution-state-research.md#41-fault-information-is-not-a-resumption-token) |

The provider architecture adds two requirements for MEM.2a, each demonstrated by a current consumer, and one boundary for MEM.3 to keep open. An address space can hold more than one image-typed allocation, each with exclusive writable backing and shared immutable bytes. An allocation's policy owner can be outside core, as the CRT heap's already is. Stack ownership does not presume one permanently fixed stack for every runtime. [Provider requirements](runtime-provider-architecture.md#provider-requirements-the-mem-milestones-must-preserve)

The MEM.1b.3 review found no conflict between the memory, execution, concurrency and provider contracts at `d291a0a`. [Reconciliation at MEM.1b.3](#reconciliation-at-mem1b3)

### Requirements for future concurrent execution

**Deferred.** These requirements must be met before concurrent guest execution is admitted. Nothing here is implemented, and MEM.2 and MEM.3 must not depend on any of it.

| Requirement | Contract |
| --- | --- |
| Validation-to-dereference safety | A reader validates under an execution scope it already holds, or revalidates after acquiring it. A writer cannot revoke, unmap, free or reuse backing between a reader's validation and its access. A second generation check after the access cannot undo a store to reused storage. |
| Mapping revocation | A revoking mutation prevents new admissions to affected scopes, waits for existing ones to finish their current instruction, publishes the new state and only then reports success. |
| Backing retirement | Physical destruction waits until every CPU scope, borrow and external user of the backing has finished. Retirement is separate from revocation. |
| Allocation reuse and ABA | Allocation IDs, backing IDs and revisions are not recycled while anything can observe them. Heap VA reuse already exists today (`heap.cpp:44-63`) and is safe only under single execution. |
| Reader admission | Closing admission and publishing state are atomic with respect to new readers, so no reader enters between the final quiescence check and publication. |
| Mutation completion | A guest mutation is complete when no old authority can execute an access the new state denies. |
| Cache invalidation | Old cache entries are unusable before a revoking mutation completes. Process-wide invalidation is acceptable first. Finer invalidation needs measurements. |
| Blocking calls and callbacks | Release scopes before blocking, waiting on guest synchronization or entering uncontrolled native code. Callbacks re-enter through admission. |
| External I/O and device users | Asynchronous users retain a backing range with its own completion. A guest VA reused for new storage must never redirect an outstanding operation. |
| Shared-access semantics | Each admitted shared access class has a reviewed guest, LLVM and ARM64 contract, and accesses to overlapping canonical bytes are compatible across routes. See [interoperability](#interoperability-across-access-routes). |
| Execution-safety metadata | Stack bytes and their protected-return and origin metadata are coordinated, or an enforced restriction excludes cross-thread stack access on every route. See [stack bytes and metadata](#stack-bytes-and-metadata-under-concurrency). |

Permission revocation and backing lifetime are separate obligations. Keeping old storage alive prevents use-after-free, but it does not stop a stale write that a completed protection change should have denied. Retaining an owner reference therefore never retains access permission. Track mapping authority, backing liveness, reuse eligibility and mutation completion separately. [Research §7.2](research/guest-memory-investigation.md#72-the-validation-to-dereference-race) · [CONC.1 §5.1](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#51-four-independent-obligations)

Each mutation therefore carries two obligations, and a stable backing changes only the second:

| Operation | Access-authority obligation | Backing-lifetime obligation |
| --- | --- | --- |
| Protection narrowing | Revoke incompatible old authority before reporting success | Storage may remain alive |
| Decommit | Revoke access before reporting success | Storage may remain retained |
| Recommit | Coordinate initialization, publication and new access admission | Existing storage may be reused when permitted |
| Release | Revoke access and retire the guest view | Reclaim storage after outstanding owners and borrowers finish |

Stable contiguous backing, as accepted in [D-P5 to D-P7](#initial-backing-strategy), simplifies physical retirement and reclamation because ordinary decommit does not release native storage. It does not eliminate the need to revoke old access authority, invalidate derived access state such as caches, proofs and resolved views, and coordinate mapping mutations. Every revoking operation remains subject to the mapping revocation and mutation completion rows above and to the [CONC.1](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#51-four-independent-obligations) and [EXEC.1](research/guest-execution-state-research.md#accepted-constraints-this-investigation-preserves) contracts. Reuse eligibility is separate again: retained storage serves only its own backing identity, and only after it is cleared.

Three identities stay distinct. A backing ID that is never recycled while anything can observe it is the backing's incarnation, so non-stack backing needs no separate incarnation field. A [mapping revision](#terminology) versions view and permission state and changes without changing backing identity. A stack incarnation identifies one use of a stack context and its safety metadata. Reusing a guest VA is likewise distinct from reusing the bytes behind it. A VA can be reused with new backing while an external user still retains the old backing, but the old bytes and their execution-safety identity are reused only after every reference to them ends.

The mapping revocation and mutation completion rows are an explicit Forge contract. Windows documents the guest-visible effects of `VirtualProtect` and `VirtualFree`, but no protocol for accesses already in flight on other threads. Forge adopts the stronger completion rule deliberately and does not attribute it to Windows.

These rows cover memory. CONC.1 lists the other gates for enabling concurrency, including guest-thread state, waits and diagnostics for unsupported forms, which are outside this document. [CONC.1 enablement gates](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#before-enabling-concurrent-execution)

<a id="int2-proposed-shared-access-boundary"></a>
<a id="int2-shared-access-boundary"></a>

### INT.2 accepted shared-access boundary

**Accepted contract: INT2-D04, INT-R004.** The maintainer accepted these
invariants and owning responsibilities on **2026-12-09 (EST)** in the
[explicit approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
They are normative requirements on a future mechanism; acceptance selects no
mechanism and enables no additional managed guest execution chain. The existing
[current guarantees](#current-guarantees) remain the production admission rule.
The [INT.2 decision register](research/architecture-integration/int2/decision-register.md)
records the exact scope, exclusions and remaining obligations. CONC.1 and CONC.2a remain
historical investigations with their original decisions and evidence intact.

**Accepted invariant.** For each potentially conflicting physical byte range,
every admitted participant must use one compatible, qualified access discipline
throughout its actual access. That discipline must preserve the selected guest
events, atomicity and ordering; valid LLVM/native object semantics; current MEM
access authority; and backing lifetime. If complete participation, lifetime or
access semantics cannot be established, sharing that range is rejected. Separate
logical backing IDs, a retained allocation, a helper-local lock, or an atomic
instruction on one route does not establish this invariant.

This is a contract over the existing memory owners and consumers, not a
requirement for a new persistent population registry or an atomic mirror of
guest memory. A bounded implementation may enforce a closed population with
immutable profile facts and existing admission state. It must still demonstrate
how all access routes obey those facts.

| Authority | Accepted responsibility at the shared-access boundary |
| --- | --- |
| MEM | Own canonical allocation/backing/view and page authority; identify each alias and offset; enforce permission, revocation, incarnation and storage-retirement requirements. Coordinate a transition with CONC and EXEC instead of independently making a range shareable. |
| CPU | Specify each admitted event's width, range, alignment, atomicity, order, partial effects and compiler-preservation requirements. Emit only operations compatible with the selected population; preserve truthful alias, alignment and call-effect metadata. |
| CONC | Own the selected all-participant discipline and its admission/transition protocol, including private-to-shared changes. Define coordination with guest synchronization; an ordering or visibility experiment does not establish scheduling fairness. |
| EXEC | Own guest-thread and activation admission, effect publication, quiescence acknowledgement and refusal of reentry after the seal. Acknowledgement must exclude subsequent access under old authority without claiming a resumable CPU context. |
| IO and RTP | Declare every native copy, helper, callback and retained user that can touch the bytes; use the selected discipline or private staging. A service lock cannot protect generated accesses that bypass it. Retained native work keeps original bindings and settles before its grant expires. |
| HOST and storage lender | Supply true native storage-object lifetime, alignment and compiler-ABI facts. Disclose or prevent physical aliases outside MEM's view. Arbitrary external native writers remain inadmissible unless the profile can enforce their participation. |

The participant set includes direct LLVM accesses, runtime checked accesses,
bulk copies, diagnostics that read live bytes, aliases at other guest VAs and
external native users. Guest synchronization operations must publish the required
data and metadata effects through the same discipline. Stack return/origin marks
must remain coherent with their bytes under the
[stack metadata contract](#stack-bytes-and-metadata-under-concurrency); atomic
data alone does not establish it.

**Accepted transition rule.** Before changing a private population to shared, or
changing its width/alias/representation assumptions, close incompatible access
admission and invalidate dependent direct-access proofs. EXEC must establish
quiescence of existing consumers; IO/RTP must settle or safely stage any native
users; MEM/HOST must establish the destination storage-object and alias contract.
Only then may the new population be published and access re-admitted. A consumer
must not retain an old pointer or a still-valid-looking private proof across this
transition. An external participant that cannot be stopped or bound to the new
discipline prevents the transition. No protocol may wait for its own unreleased
grant, or hold a lock required by a participant reporting quiescence.

| Candidate | What it could establish | Remaining boundary and present disposition |
| --- | --- | --- |
| Homogeneous direct atomic population | The existing CONC.2a candidate preserves declared aligned same-range, same-width scalar events when every helper uses the qualified implementation. | Requires enforced all-alias membership, native object lifetimes, compiler/ABI interoperation and applicable native evidence. It excludes arbitrary mixed-width overlap and copies; it is not a general byte-memory representation. Conditional research candidate only. |
| Fully mediated shared accesses | A common serialization protocol over owned byte storage could include overlapping sizes, runtime copies and metadata without racing ordinary native accesses. | Every bypass must be excluded; guest event/fault granularity, atomic operations, ordering, blocking/progress and cost need specification and observation. A function call or private helper lock alone is insufficient. Candidate, not an implemented fallback. |
| Hybrid private/direct and mediated shared populations | Proven private accesses can stay direct; a shared population can use a mediated discipline, with a later proved homogeneous direct subset if useful. | Requires the transition protocol, complete alias and consumer accounting, and compatibility at every boundary. No concurrent ordinary-byte/direct-atomic mixture is assumed sound. Candidate pending the distinguishing experiments. |
| Narrow compiler-specific byte-storage bridge | A documented pinned-compiler contract might permit efficient direct/runtime interoperation beyond typed scalar storage. | Requires an exact object-lifetime, overlap and lowering argument plus native qualification; casts and identical generated instructions are insufficient. Investigate only for a concrete consumer that the simpler candidates cannot serve. |

The smallest useful next comparison uses one small canonical backing, two alias
views and a controlled sequence of aligned scalar accesses, an overlapping byte
or dword access, and a runtime copy. For each candidate, first prove which routes
can be admitted and inspect the pinned O0/O2 lowering; then observe only its
admitted schedules on the required native and independent guest-reference
environments. A forced pause between validation and dereference, followed by
transition/revocation, distinguishes a complete authority protocol from a
validation-only check. A private-to-shared transition with an outstanding helper
and an unregistered external alias must reject or drain before publication.
Result accounting must preserve guest-permitted tearing and ordering outcomes,
not invent universal mixed-width atomicity.

These are proposed experiments, **not executed by INT.2**. Their detailed scope,
prerequisites and resource ceilings belong in the
[decision register](research/architecture-integration/int2/decision-register.md).
A successful homogeneous scalar capture can satisfy its own prerequisite; it
cannot discharge the all-alias, mixed-width, object-lifetime or retirement gates.

### Coverage of CONC.1 memory requirements

CONC.1 names eight requirements that current memory work must preserve without implementing concurrency. Each maps to existing contracts below. *Covered* means the contract already stated it. *Clarified* means this revision made it explicit. [CONC.1 requirements](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#requirements-current-mem-work-should-preserve)

| ID | Requirement | Authoritative contract | Coverage | Later responsibility |
| --- | --- | --- | --- | --- |
| MEM-C1 | Address-space owner independent of invocation and host thread. Guest VA independent of native pointer. | [P1, P2](#architectural-principles), [state owners](#state-categories-and-owners), [native pointers](#when-native-pointers-may-exist) | Covered. **Current** for managed processes. | Multiple guest threads: CONC.4a, CONC.5 |
| MEM-C2 | Backing ownership and identity, aliases, guest permissions and mapping revision | [State owners](#state-categories-and-owners), [required distinctions](#required-distinctions), [cache invalidation](#b-cached-access), [identities](#requirements-for-future-concurrent-execution) | Covered. Clarified: backing ID as incarnation, distinct from mapping revision. | Backing IDs: **Planned (MEM.2a)**. Concurrent page state and reclamation: CONC.3a, CONC.3b |
| MEM-C3 | Semantic access boundary. Explicitly scoped native pointers. | [Access contract](#guest-memory-access-contract), [proofs and borrows](#proofs-resolution-and-borrows), [native pointers](#when-native-pointers-may-exist) | Clarified | General path: **Planned (MEM.2b)**. Shared lowering: CONC.2a–CONC.2c |
| MEM-C4 | Separate authority, lifetime, reuse eligibility and mutation completion | [Invariants 5 and 6](#invariants), [future requirements](#requirements-for-future-concurrent-execution) | Covered. Clarified: VA reuse versus byte reuse, and completion as a Forge contract. | Rendezvous and retirement: CONC.3a, CONC.3b |
| MEM-C5 | Identifiable mutation and invalidation boundaries. Borrows relinquished before mutation. | [Mapping-changing operations](#mapping-changing-operations), [cache invalidation](#b-cached-access), [service effects](#service-memory-effects), [forward progress](#deadlock-and-forward-progress-rules) | Covered | Service summaries: **Planned (MEM.2b)**. Safe points and leases: CONC.3a, CONC.3b |
| MEM-C6 | Short access borrows distinct from retained ownership across callbacks, blocking and external operations | [Proofs and borrows](#proofs-resolution-and-borrows), [calls and callbacks](#calls-and-callbacks), [future requirements](#requirements-for-future-concurrent-execution), [difficult cases](#difficult-cases) | Covered | Scoped borrows: **Planned (MEM.2b)**. Foreign callbacks and asynchronous I/O: **Deferred** |
| MEM-C7 | Stack identity and incarnation, independent safety metadata, scoped privacy proofs | [Target stack contract](#target-stack-contract), [stack bytes and metadata](#stack-bytes-and-metadata-under-concurrency), [proof scope](#proof-scope-and-observers) | Clarified | Stack identity: **Planned (MEM.3)**. Shared-stack policy: CONC.4c |
| MEM-C8 | Existing managed admission restriction and embedding obligations | [Current guarantees](#current-guarantees), [runtime concurrency boundary](runtime-architecture.md#guest-memory-concurrency-boundary), [native C ABI](runtime-architecture.md#native-c-abi-v1) | Covered. **Current.** | Lifting the restriction: CONC.5 |

The table assigns the CONC.1 memory requirements to owners; it does not establish
that a complete shared-access mechanism has been selected. The **Planned** items
remain implementation gaps, while all-alias participation, native object
lifetime and population transitions retain the unresolved mechanism and
qualification questions described above. No historical milestone label in this
table authorizes concurrent execution.

### Bounded execution leases (conceptual evaluation)

The research proposes bounded execution leases. This document evaluates them as a candidate protocol and does not adopt them. [Research §7.3](research/guest-memory-investigation.md#73-initial-execution-policy-and-future-concurrency)

1. A translated segment enters with a mapping view and holds the backing authority its direct and cached accesses need.
2. A revoking mutation blocks new affected leases, requests quiescence and waits for existing accesses to finish.
3. Threads quiesce at compiler-inserted safe points, including bounded loop polls and native, service and callback boundaries.
4. The writer publishes the new state, advances revisions and makes old caches unusable before access resumes.
5. The guest operation reports success only after no old authority can execute. Physical retirement also waits for permitted external users.

| Aspect | Assessment |
| --- | --- |
| Strengths | It makes validation-to-dereference safety, revocation completion and retirement explicit, and it composes with caches whose validity is tied to the lease. A process-wide rendezvous is a simple first form. |
| Costs and risks | Safe-point polls in loops, pauses proportional to the slowest thread, invalidation of unrelated caches under a global rendezvous, and code-size growth. |
| Unresolved | Lease and chunk duration, global versus per-region leases, the interaction with blocking services, and the shared-memory ordering contract. These are **Needs evidence**. |
| Limits | An internal rendezvous cannot pause external shared writers, other guest processes, unrelated host code or a GPU. Those need a separate access and coherence contract. A lease covers mapping authority and backing lifetime only. It does not order guest data events between holders, and it does not coordinate stack bytes with their safety metadata. |

### Deadlock and forward-progress rules

These apply to any future mutation synchronization.

- Release leases and borrows before blocking, waiting on guest synchronization or entering uncontrolled native code.
- A mutation started by the executing guest never waits for its own unreleased lease. An effectful general-path access that needs a mapping mutation, such as copy-on-write or guard growth, saves its instruction state, releases or upgrades its scope, performs the transition, reacquires and revalidates.
- Never hold the mapping lock while waiting for a thread that needs it to report quiescence.
- Spin loops need safe points even when they make no calls. Long-running runtime loops follow the same rule.
- Waiting for all device users while blocking guest execution can deadlock if completion needs a guest callback. Detach the view and keep the old backing instead, where the service contract allows it.

### Mapping revocation and backing retirement

```mermaid
sequenceDiagram
    participant T as Translated thread
    participant AS as Address space
    participant M as Mutating thread
    participant D as External user
    T->>AS: Enter bounded lease for view V1
    AS-->>T: Backing authority for V1
    D->>AS: Pin backing range for asynchronous I/O
    M->>AS: Protect or release a range in V1
    AS->>AS: Close admission to affected leases
    AS-->>T: Request quiescence
    T->>T: Finish the current instruction
    T->>AS: Safe point releases the lease
    AS->>AS: Publish V2 and invalidate caches and borrows
    AS-->>M: Mutation complete
    T->>AS: Re-enter with view V2
    AS-->>T: New permission or guest fault
    D->>AS: I/O completes and unpins
    AS->>AS: Retire old backing once no lease or pin remains
```

This diagram shows the future contract. Revocation completes when the mutating thread is told the mutation is complete. Retirement of old bytes happens later, when the external user unpins.

## Managed guest stacks

A managed stack is a consumer of the common virtual-memory mechanisms, not a separate memory manager. It is an ordinary guest allocation plus an execution contract owned by a stack context.

### Current stack contract

The program architecture defines the current behavior in detail. [Stack layout and access](program-architecture.md#stack-layout-and-access) · [Calls, returns, and saved registers](program-architecture.md#calls-returns-and-saved-registers) Its memory-relevant facts are:

- **Fixed geometry.** One downward-growing 4 KiB stack at `[0x70000000, 0x70001000)` with entry RSP `0x70000fd8`. The constants are public (`process.h:25-28`) and repeated by the compiler (`memory.h:18-22`) and by the Windows process state that reserves around the stack (`process_state.cpp:60-62`). The artifact carries no stack configuration, and the PE stack reserve and commit fields are not used.
- **Lifetime.** A managed process registers its stack at invocation entry and removes it at leave. It owns one stack, so it admits at most one published stack per process. Function-level entries allocate a stack per activation at the same VA.
- **Marks.** Each byte has a mark: 0 for uninitialized, 1–64 for opaque incoming register bytes, `0xfd` for a callback return, `0xfe` for a nested return and `0xff` for concrete. [Mark definitions](../runtime/include/forge/runtime.h)
- **Strict reads.** A read requires every byte to be concrete, and a live nested return address reads as concrete. A saved-register read accepts any nonzero mark. A write may not overlap a live return slot. A read-modify-write requires **every byte to be concrete** (`memory.cpp:79-81`).
- **Frames.** The outer synthetic return slot is inaccessible. A callback frame installs a `0xfd` return and clears a 40-byte home area, and the callback's accessible stack ends at that home area.
- **Exhaustion.** An access outside the 4 KiB range faults on the executed path.
- **Storage.** Managed stack storage is zero-initialized, but its bytes are semantically uninitialized. Function-level stacks are uninitialized native storage whose marks alone are cleared (`memory.cpp:20-24`).
- **TIB.** The TEB row holding `StackBase` and `StackLimit` is guest-writable and owned by Win32 process state (`process_state.cpp:70-76`).

### Target stack contract

**Planned (MEM.3)** unless stated otherwise.

| Concern | Contract |
| --- | --- |
| Stack context | A stable record with stack ID and incarnation, owning guest thread, allocation, committed usable extent, guard state, current bounds, entry and callback frames, protected return slots and byte-state metadata. The address-space owner performs commitment and protection. |
| Reservation and commitment | PE `SizeOfStackReserve` and `SizeOfStackCommit` travel from parsing to the runtime in a new artifact descriptor version, are validated and rounded by guest policy, and are capped by explicit resource ceilings. They are not replaced by one large fixed allocation. [PE stack fields](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) |
| Dynamic bounds | Generated code takes stack bounds from the execution context instead of compile-time constants. MEM.3 designs the delivery mechanism and the artifact version along the accepted direction of D-P3 ([Q3](#questions-for-maintainers)). |
| Guard and growth | An access to the managed stack guard commits the next page or run, moves the guard, updates the bounds and the guest-visible TIB fields consistently, and then completes the instruction. An access that skips the guard into reserved space faults, never silently committing a hole. A generic `PAGE_GUARD` on other memory is a one-shot alarm, not a growth request. Core owns the bounds and the growth mechanism, and MEM.3 designs how growth policy reaches core ([Q4](#questions-for-maintainers)). |
| Windows geometry | Initial guard placement, `StackLimit`, any overflow reserve and failure ordering are **Needs evidence** from Windows probes for the admitted configuration. |
| Exhaustion | When growth cannot proceed, a structured stack-exhaustion fault or unsupported result. Delivering `STATUS_STACK_OVERFLOW` through SEH is **Deferred**. |
| Thread association and identity | One stack context per guest thread. Allocation ownership alone does not forbid a legitimate pointer from another thread to an accessible stack buffer, which still needs lifetime and safety enforcement. See [stack bytes and metadata](#stack-bytes-and-metadata-under-concurrency). |
| Entry and callback frames | The startup adapter builds the initial frame, alignment, shadow space and synthetic outer continuation inside the committed area. Callback frames are created on the same stack and respect current commitment. |
| Protected return slots | Protection belongs to the stack backing and incarnation, so no alias can bypass it. The initial milestone rejects aliases of stack backing. |
| Incoming-register provenance | Opaque origins 1–64 keep their current rules. A probe or other access never turns opaque saved-register bytes into a concrete value. |
| TIB and TEB | The stack context stays authoritative for memory safety. TIB and TEB fields are a guest-visible view of current bounds. Guest writes to them never become authority for deriving host pointers. Fibers and stack switching must update both, and are **Deferred**. |
| Lifetime and reuse | A stack's backing is retired after its thread and every scope using it finish. A reused stack range starts with reset safety metadata. Reused accessible stack memory keeps its previous bytes unless a decommit and recommit resets them. Function entry does not zero old bytes. |

#### Stack bytes and metadata under concurrency

Stack identity and safety metadata are already separate from page state. The concurrency consequence is that **a mapping lease or a valid mapping revision does not coordinate concurrent changes to stack bytes and their protected-return or origin metadata**. Mapping authority covers permission and lifetime. It says nothing about two admitted agents changing bytes and metadata within a mapping that stays valid. [CONC.1 §5.6](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#56-execution-metadata-needs-its-own-contract)

If another agent can access a stack:

- CALL installs the return value and its protection as one coherent operation relative to competing writes.
- A store that passed a protection check never overwrites a slot that became protected after the check. A recheck after the store cannot undo it.
- RET validates the return slot and captures the continuation coherently before retiring its protection, so a later write cannot redirect the captured continuation.
- Origin marks and their bytes are observed and updated under one consistent contract. Making each mark individually atomic is not such a contract.
- An alias resolves metadata by canonical backing and stack incarnation, so another guest VA sees the same protection.

Two future policies remain open, both **Deferred** to concurrency qualification (CONC.4c). Forge can qualify coordinated access to shared stack bytes and their metadata, or it can enforce an explicitly restricted initial concurrency profile through every route, including generated code, helpers, aliases and retained host operations. A restriction on cross-thread stack access excludes some valid guest programs that publish stack addresses to other threads. It is a Forge compatibility restriction, not Windows behavior.

**MEM.3 remains responsible for stack ownership, incarnation and metadata boundaries under the supported execution model. It does not implement a concurrent stack protocol.**

### Byte state dimensions

Three questions are distinct: can an instruction access the page, do the bytes have a defined machine value, and has application code initialized them. Origins are a fourth dimension.

| Dimension | Question | Current | Target |
| --- | --- | --- | --- |
| Accessible | May this instruction access the byte now? | Inside the fixed range, outside the outer slot and callback ceiling | Page state plus stack bounds |
| Machine-defined | Does the byte have a defined machine value? | Not represented. Uninitialized is the only state for unwritten bytes. | Newly committed stack pages are zero and machine-defined. |
| Application-initialized | Has guest code written the byte? | Mark `0xff` versus `0` | A separate diagnostic dimension |
| Origin and protection | Is it an opaque incoming byte or a protected return? | Marks 1–64, `0xfd`, `0xfe` | Unchanged |

**Policy.** The long-term normal execution contract allows Windows-compatible reads of machine-defined storage. The current strict behavior, where a read before any guest store traps, remains available as an explicit verification profile. Changing the default is a contract change with its own tests, not a mass update of failing expectations. Strict verification behavior is preserved, and MEM.3 qualifies machine-defined behavior before it is enabled for startup ([Q2](#questions-for-maintainers)). Adding a machine-defined mark state also changes the current mark contract. Forge never reads uninitialized native storage or emits LLVM poison to model unspecified guest bytes. A machine-defined profile for function-level stacks would therefore need to initialize their native bytes.

### Stack probes

The GCC 12.2 `___chkstk_ms` helper used by the pinned MinGW startup takes the size in RAX, saves RCX and RAX, descends in 4 KiB steps and probes each page with `ORQ $0,(RCX)`. [GCC source](https://github.com/gcc-mirror/gcc/blob/2ee5e4300186a92ad73f1a1a64cb918dc76c8d67/libgcc/config/i386/cygwin.S)

- Probes are supported through ordinary instruction recovery and guest memory semantics, never a symbol-specific runtime shortcut. Recovering the helper needs bounded recovery of stack-balanced functions without unwind metadata, which is **Planned (MEM.4)**. **Current:** recovery rejects it as an inferred leaf that modifies RSP. [Startup boundary](../tests/differential/fixtures/startup/README.md#persistent-destructor-cursor)
- The probe is a read-modify-write. It needs write permission, performs guard and growth effects and sets flags. LLVM must not delete it because the stored value equals the loaded one.
- Under the current strict profile a read-modify-write needs every byte concrete, so a probe of fresh stack faults. MEM.3 needs either the machine-defined profile or an access-only exemption proved for values that do not escape. The exemption must keep access, origin and return-slot protection, and must never manufacture initialization or concrete provenance. MEM.3 qualification makes this choice ([Q2](#questions-for-maintainers)).
- Fixtures include equivalent unnamed helpers, inline probes, read probes and read-modify-write probes, plus unbalanced and conflicting-origin negative cases.

### Native host-stack limit

Recovered guest calls lower to native calls, so deep guest recursion consumes the native thread stack as well as the guest stack. A larger guest reserve does not enlarge the native stack. **Planned (MEM.3):** bound or detect native recursion depth and report it as a runtime limit distinct from guest stack exhaustion. A dispatcher or different call lowering can be evaluated later. A guest stack reserve is never presented as a guarantee of arbitrary recursion depth.

### Managed stack organization

```mermaid
flowchart TD
    TH["Guest thread"] --> SC["Stack context: ID, incarnation, current bounds"]
    SC --> AL["Stack allocation in the guest address space"]
    AL --> CU["Committed usable pages"]
    AL --> GD["Guard page"]
    AL --> RV["Reserved growth range"]
    SC --> FR["Entry frame and callback frames"]
    SC --> MD["Return slots, origins and byte state"]
    SC -->|publishes bounds| TEB["Guest-visible TIB and TEB fields"]
    INS["Translated stack access"] --> CHK["Stack path or general resolver"]
    CHK --> CU
    CHK --> MD
    CHK -->|guard touched| POL["Stack growth policy parameters"]
    POL -->|commit next page and move guard| RV
    POL -->|update bounds| SC
    CHK -->|beyond reserve| EX["Stack exhaustion result"]
```

The diagram shows relationships, not exact Windows guard-placement formulas.

## Difficult cases

Each case is classified as **Supported** today, planned for the **initial VM foundation** (MEM.2a, MEM.2b or MEM.3), **Deferred**, or **Needs evidence**.

| Case | Required behavior | Current behavior | Classification | Extension requirement |
| --- | --- | --- | --- | --- |
| Cross-page access within one row | Allowed only if every byte's page allows it. Report the first failing byte. | Row checks cover the full width, and page-state runs deny access byte-exactly (MEM.2a.3). | Supported | Runs keep first-failing-byte reporting. |
| Cross-row or cross-allocation load | Gather bytes from each segment in little-endian order, or fault at the first failing byte. | A fully accessible crossing scalar reports unsupported. A partly inaccessible one faults at the first failing byte. [Scalar boundaries](runtime-architecture.md#12f--process-lifecycle-integration) | Initial VM foundation (MEM.2b) | General-path segment plans. Turning unsupported into success is an explicit, observable contract change that MEM.2b makes for loads ([Q11](#questions-for-maintainers)). |
| Cross-row store, read-modify-write or atomic | Follow the instruction's partial-effect and fault rules. | Same as loads. | Needs evidence. The existing restrictions stay until instruction-specific evidence justifies expansion. | Windows and instruction-set records of split effects. |
| Unaligned scalar | Little-endian byte order at any address. | Supported through byte-aligned accesses. | Supported | Backing congruence. |
| Unaligned or split atomic | Split-lock behavior depends on CPU and OS policy. | Reports unsupported (`memory.cpp:190-192`). | Needs evidence, and deferred with concurrency | Machine-policy records and a shared-access protocol. |
| Partial instruction effects | Preserve the instruction's progress and partial effects, including string progress and masked lanes. | Scalars fail before any data transfer. `REP STOSQ` checks each iteration and keeps the progress of completed iterations. [Supported x86-64 forms](lifting.md#supported-x86-64-forms) | Needs evidence | Per-instruction effect model before enabling crossing or vector forms. |
| Read-modify-write | Requires write permission, performs guard effects and sets flags. An identity write is still a write. | Supported for concrete bytes. On the stack, every byte must be concrete. | Supported. Fresh-stack read-modify-write is initial VM foundation (MEM.3). | MEM.3 qualification of the stack byte-state policy (Q2). |
| Guard-page access | A managed stack guard grows the stack. A generic `PAGE_GUARD` is a one-shot violation. | Not supported. | Stack guard: MEM.3. Generic guard: Deferred, pending exception delivery. | Exception delivery for generic guards. |
| Commit, decommit and recommit | Commit reads as zero. Recommitting a committed page keeps it. Decommit discards contents. Works per 4 KiB guest page on a 16 KiB host. | Not supported. `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` have no bindings. | Core transitions: MEM.2a and MEM.2b, with the stack as first consumer. Win32 adapters: Deferred until an input needs them ([Q6](#questions-for-maintainers)). | Windows probes for rounding and errors. |
| Allocation release and reuse | Release whole allocations. Reuse resets metadata and avoids ABA confusion. | Heap free and reuse are supported under single execution. | Heap: Supported. General allocations: MEM.2a. | Allocation IDs are non-recycled (MEM.2a.1). Backing IDs before concurrency. |
| Shared backing and aliases | The same bytes through every alias, with per-view permissions and one canonical host view. | Writable aliases inside one process are views of one backing record and share its claim. Since MEM.2a.3, realization is keyed by backing, so every writable alias of realized bytes reports them private ([contract change](#alias-realization-contract-change)). | Same-process aliases: Supported. Cross-occurrence and file-backed sharing: Deferred. | Backing-keyed realization state: implemented in MEM.2a.3. One canonical view per backing identity is required (D-P2, [Q8](#questions-for-maintainers)). |
| Copy-on-write | Fork at guest-page granularity. Keep the original mapping type. Invalidate read and write caches. | `PAGE_WRITECOPY` is reported for pristine image data. Backing is already private to each process, so no bytes fork. | Reporting: Supported. Generic and subpage copy-on-write: Deferred. | Sharing domains and per-page overlays. |
| Shared-memory ordering | Preserve guest x86 ordering for shared accesses. | One guest thread. Aligned 64-bit `LOCK CMPXCHG` and `XCHG` use sequentially consistent operations. | Deferred | Shared-access lowering contract and litmus tests. |
| Native service borrows | A scoped contiguous borrow, or a copy for longer-lived use. | Checked copies. `WriteFile` pins its output through write-back. | Copies: Supported. Scoped borrow: MEM.2b. Long-lived borrow: Deferred. | Borrow scope tied to the execution scope. |
| External asynchronous users | Retain backing through completion. VA reuse never redirects an outstanding operation. | None. Every service is synchronous. | Deferred | Device pin and completion contract. |
| Graphics dirty tracking | Track dirty ranges by backing and offset from every writer, including services and the GPU. | None. | Deferred | A concrete graphics consumer. |

## Verification strategy

Every memory implementation shares one conformance strategy. It extends the existing runtime contract tests, integration suites, differential harness and stage receipts rather than adding a parallel runner. [Testing Forge](testing.md) · [Differential regression CI](../tests/differential/README.md#regression-ci-and-local-reproduction)

### Shared conformance corpus

| Element | Requirement |
| --- | --- |
| Independent reference model | A deliberately simple model using byte arrays, per-page state and a linear scan, sharing no index or resolution code with the implementation it checks. **Current (MEM.2a.4)** for the memory core, with [stated domain limits](#reference-model-and-traces). |
| Operation traces | A versioned trace format covering reserve, commit, protect, decommit, release, alias, scalar and string access with width and kind, and service transfers. Each trace states the required values, bytes, fault address, access and reason, progress, status and any permitted platform variation. The same trace runs on the reference model, the checked runtime, each host backend, and generated baseline and O2 code. **Current (MEM.2a.4)** on the reference model and the checked runtime, for publication, release, checked access, scalar resolution, protection, query, heap, ceiling, identity and failure operations. VM transitions, host backends and generated code join as they exist. |
| Checked and optimized equivalence | Proven, cached and general paths produce identical outcomes on every shared trace. Shared traces are deterministic: single execution or a controlled schedule. See the [equivalence requirement](#equivalence-requirement). |
| Forced access-path selection | Test builds force each strategy, including cache hits, misses, specialized loops and crossing slow paths. Counters show that the intended path ran, so a test cannot pass because every candidate fell back to the same path. |
| Deterministic boundary and failure tests | Address arithmetic at zero length, the final representable byte, policy-rejected addresses and sparse gaps. Every VM transition. Queries independent of host layout and residency. Alias and copy-on-write behavior. Width, alignment and boundary sweeps with flags and first fault. Stack geometry, guard sequence, skipped guard, exhaustion, callbacks, reuse and return integrity. Lifetime under validation, protection, release and reuse. [Research §13.2](research/guest-memory-investigation.md#132-required-deterministic-tests) |
| Property-based state transitions | Generated valid and invalid operation sequences checked against the reference model, with recorded seeds, shrinking and addresses biased toward boundaries rather than uniformly random faults. **Current (MEM.2a.4).** |
| Metamorphic tests | Rebasing equivalent traces to several guest bases, including values unrelated to host layout and values near policy limits. Splitting and merging homogeneous runs. Adding read-only aliases. None of these changes supported observations. |
| Mixed page granularity | The same traces with 4 KiB and 16 KiB host page models, fragmented backing and alternating subpage states. |
| Failure injection | Allocation and publication failures at each step of a transaction leave the previous state intact. Allocation failures include bookkeeping growth, not only native acquisition. This extends the existing admission rollback tests. **Current (MEM.2a.4)** as counted sweeps of every transaction. [Admission tests](../tests/unit/runtime_process_admission.cpp) · [Counted sweeps](#failure-injection-and-native-acquisitions) |
| Windows differential verification | Windows Server 2022 is the primary OS-behavior oracle, recorded with OS build, producer toolchain, options, hashes and raw observations through the existing reference workflows. [Wine and Windows workflows](testing.md#wine-and-windows-reference-workflows) |
| Pinned Wine | Wine 8 is a supplementary oracle, with each difference from Windows recorded rather than adopted. |
| Instruction-level verification | The existing function-level `differential` CTest and Intel architectural references distinguish instruction behavior from OS API behavior. [Function-level verification](testing.md#function-level-verification) |
| Controlled concurrency and lifetime tests | **Deferred** with concurrency. Schedule barriers after validation and before publication, extending the existing transfer-race probe, plus ordering litmus tests, progress tests under spin loops and a thread sanitizer where practical. Uncontrolled concurrent outcomes are classified against the selected guest model's permitted histories and invariants, not against one reference run. Native Windows runs can expose a counterexample but cannot enumerate the allowed outcomes. See [concurrent conformance](#equivalence-requirement). |
| Sanitizers | Run `make sanitize` on the runtime and compiler paths that change. Report which components were both instrumented and exercised. Sanitizers do not prove guest permissions, ordering, alias coherence or fault attribution. |

### Outcome classification

Every test outcome uses the existing representations. No new result kinds are needed. [Process result ABI](../runtime/include/forge/process.h) · [Diagnostics](diagnostics.md)

| Outcome | Representation |
| --- | --- |
| Reference compilation or reference execution failure | The differential stage receipt for that stage |
| Translation failure | A lift diagnostic with stage, category and code, such as `LIFT_IMAGE_MEMORY` or `LIFT_UNSUPPORTED_CONTROL_FLOW` |
| Native build failure | The differential or integration stage receipt |
| Guest memory fault | Result kind `FORGE_RT_EXECUTION_FAULT` with fault class `FORGE_RT_FAULT_MEMORY` and a `forge_rt_memory_fault` (address, access, reason). Checked operations return `FORGE_RT_GUEST_FAULT`. |
| Unsupported behavior | Result kind `FORGE_RT_UNSUPPORTED`, with an `FORGE_RT_UNSUPPORTED_*` status when a service supplies one |
| Host or runtime failure | Result kind `FORGE_RT_RUNTIME_FAILURE` with a runtime status such as `FORGE_RT_RESOURCE_EXHAUSTED` or `FORGE_RT_INTERNAL_ERROR` |
| Timeout | The harness timeout, recorded separately from every result above |
| Semantic mismatch | A completed comparison whose observations differ from the reference. For a concurrent case, an observation outside the permitted set or a violated invariant. |

An unsupported result or host failure is never recorded as a guest fault, and the reverse. An enabled case that becomes unsupported is a regression. A skipped stage is reported as not run.

### Performance is separate

Performance measurements never gate semantic correctness, and a correctness gate never depends on timing. The existing runtime benchmarks are informational and excluded from the default build. [Native call benchmark](runtime-architecture.md#reproduce-the-native-call-benchmark)

## MEM.1b investigation scope

MEM.1b measures access-strategy candidates against the contracts above and selects the simplest strategy on the measured correctness and performance frontier. It does not change the production default until a later milestone adopts the result.

**Evidence so far.** [MEM.1b.1](research/region-cache-measurements.md) compared the production scalar resolver, a sorted-region ladder, a last-run cache and 4-, 8- and 16-entry associative caches, all qualified against an independent oracle and production traces. It answers the cache questions for the current single-execution, nonstack scalar profile on synthetic workloads.

[MEM.1b.2](research/backing-storage-measurements.md) ran ordinary chunks of three sizes, bounded arenas, one mapped range per allocation and two whole-allocation controls under one logical layer, all qualified against an independent reference model. It answers the backing questions below for single managed execution on synthetic workloads. Its recommendations became [D-P5 to D-P7](#initial-backing-strategy).

**Closure (MEM.1b.3).** MEM.1b.1 and MEM.1b.2 supply the evidence the first implementation needs. Every remaining question is an optimization or belongs to a later consumer, and the [deferred investigation ledger](#deferred-investigations) assigns each one. None blocks MEM.2a. MEM.1b is ready for architectural closure when maintainers accept this revision. One research-verification obligation remained open at architectural closure: [native verification of the MEM.1b.2 follow-up](#outstanding-research-verification). MEM.1b.2-V subsequently completes it with separately recorded native evidence. The questions, candidates, workloads and method below are kept as the record of what MEM.1b set out to do.

Measurements apply to a named semantic and execution profile. MEM.1b measures single managed execution. Its results can inform the initial resolver and backing strategy, but they do not qualify future shared-memory behavior or establish its performance. Shared-access qualification is a separate track, starting with CONC.2a when capacity permits. **CONC.2a is not a prerequisite for MEM.1b, MEM.2a, MEM.2b or the single-execution managed-stack work in MEM.3.**

### Questions

1. How does the current generated resolver compare with the runtime resolver, with each candidate below, and with equivalent native access?
2. Does a last-run cache or a small associative cache cover realistic working sets, and at what point does a page TLB become necessary?
3. Do stable per-allocation backings or bounded offset arenas reduce translation cost enough to justify their reservation and reclamation costs?
4. What is the break-even trip count for compiler-hoisted span validation, including code growth?
5. How many live allocations and page runs do representative programs create, and how often do they mutate? This decides whether the sorted vector remains adequate.
6. Does MEM.2 need host VM facilities at all, or does ordinary allocation with software page state suffice?
7. What do runtime-selected stack bounds and a machine-defined mark state cost compared with the current constant compare?
8. Is process-wide invalidation adequate, or do unrelated misses justify per-region revisions?

### Candidates

Current generated image resolver; current runtime scalar resolver; sorted-region lookup; last-region cache; associative region caches of 4, 8 and 16 entries; direct-mapped and set-associative page TLBs; stable per-allocation backing; bounded offset arenas; compiler-hoisted span validation; and native loads and stores with equivalent ordering as a lower bound. The native baseline omits Forge's semantics and is never a substitute for them.

### Workloads

| Workload | Variations | What it distinguishes |
| --- | --- | --- |
| Sequential arrays | Read, write and read-modify-write. L1, L2 and RAM-sized sets. 1 to 32-byte widths. Scalar and vectorized loops. | Per-access checks versus amortized validation |
| Pointer chasing | Dependent random chains, independent chains, one allocation versus many, adversarial cache-index collisions | Latency, working set, region versus page caching |
| Heap allocation | Small size classes, medium and large blocks, mixed lifetimes, free and reuse, fragmentation | Registration overhead, pooling benefit, retirement cost |
| Sparse reservation | Very large logical ranges with a fixed touched fraction, holes at high VAs | Metadata scaling, lazy backing, host reservation failure |
| Stack use | Deep calls, large frames, probe loops, callbacks and guard growth | Stack path, mark cost, native-stack limits, first-touch latency |
| Mapping mutation | Protect, decommit, remap and release while hot ranges are accessed | Publication, invalidation and recovery cost |
| Boundary access | Every offset around guest page, host page and run boundaries, with contiguous and separate backing | Slow-path frequency and precise-access overhead |
| Mixed 4 KiB and 16 KiB state | Uniform host pages versus alternating R, RW, no-access, reserved and guard subpages | Run splitting and logical protection cost |
| Images | Large immutable and writable sections, sparse zero tails, relocated pointers | Startup materialization, footprint, constant folding |
| Hoisted loops | Fixed and runtime bounds, early exits, calls, late faults, short and long trip counts | Guard overhead, break-even, code growth, fault preservation |

Multithreaded, shared and copy-on-write, and GPU workloads from the research matrix belong to the later milestones that introduce those features. [Research §12.2](research/guest-memory-investigation.md#122-workload-matrix)

### Correctness controls

- Every candidate runs the shared conformance traces before any timing run, using the same access traces, data, widths and valid and invalid outcomes.
- Inspect IR and disassembly to confirm the intended work survived optimization. Use checksums and controlled dependencies instead of making data `volatile`, which would prevent the optimizations under evaluation.
- Measure translation, permission checks, safety checks, ordering and dirty tracking separately. A fast read-only array test does not measure ordering or stack-origin cost.

### Methodology

- Pin and record the Forge revision, LLVM version, optimization and LTO settings, machine and CPU, OS and SDK, effective host page size, power mode and run configuration. Record thermal and load conditions and the limits of P-core and E-core scheduling rather than claiming exact CPU pinning.
- Measure cold allocation, first touch and warmed access separately. Warm up, alternate candidate order, and repeat in multiple independent processes.
- Report distributions and variation, not a single favorable sample. Keep instrumented builds that collect cache statistics separate from clean timing builds.
- Do not set numerical thresholds before noise and a stable baseline are established. The decision is comparative.

### Result artifacts

A machine-readable record per run with case, seed, source and configuration hashes, the sample list and summary statistics, plus access latency and throughput, hit and miss distributions, general-resolver calls per operation, emitted instruction counts and code size, available hardware counters, allocation and mutation costs, peak metadata, virtual size, resident footprint, first-touch faults and guest committed bytes. Retain disassembly and artifact identities. A research report under `docs/research/` records the revision, inputs and observations that establish each result.

### Decision criteria

Choose the simplest candidate on the measured correctness and performance frontier for the named workloads. Keep slower candidates that remain correct as semantic controls in tests. Describe any near-native claim only for a named workload and semantic profile with its measured distribution.

### Tooling

New orchestration tooling for MEM.1b uses Go by default unless a concrete technical requirement justifies another language. The repository's other tools are Python and shell, so MEM.1b must justify the new toolchain, pin its version, keep it out of default builds and CI until justified, and reuse the existing Python infrastructure rather than rewriting it. MEM.1b.1 adds [`tools/region-cache`](../tools/region-cache/README.md). It pins `go1.27.4`, uses only the standard library and is outside every build and CI job. It drives the existing CMake build and C++ harness and replaces no Python tooling. MEM.1b.2 adds [`tools/backing-storage`](../tools/backing-storage/README.md) under the same constraints. Both tools share one module, [`tools/go.mod`](../tools/go.mod), and the [`internal/research`](../tools/internal/research/) package. **Accepted (D-P4, [Q9](#questions-for-maintainers)):** new research orchestration continues in Go under the same constraints, and the existing C++ harnesses and Python infrastructure continue where they fit.

### Deferred investigations

Each outstanding investigation is classified by what actually depends on it. A deferred optimization is not an architectural blocker. The investigation catalog is not reopened: an item returns only through the trigger and owner named here.

| Investigation | MEM.1b question | Disposition | Trigger or owner |
| --- | --- | --- | --- |
| Representative allocation counts, page-run counts, mutation rates and access traces | 5 | Deferred | When enough translated workloads exist to be representative. The owner is the first optimization task that needs the traces. |
| Larger region caches, and the choice between one and four entries | 2 | Deferred | Representative access traces. Not before MEM.2b's general path. |
| Alternative allocation indexes | 5 | Deferred | Measured scaling of the sorted vector on translated workloads |
| Page TLBs | 2 | Deferred | Evidence that region caching is insufficient |
| Loop validation hoisting and its break-even point | 4 | Deferred | After the general resolver exists in MEM.2b |
| Fine-grained invalidation, including per-region revisions | 8 | Deferred | Measured mutation behavior that shows process-wide invalidation costs too much |
| Comparison of the generated image resolver with the candidates | 1 | Deferred | With the first cache or resolver optimization task. MEM.1b.1 did not run it. |
| Runtime-selected stack bounds | 7 | Assigned | MEM.3 |
| Machine-defined stack-byte semantics | 7 | Assigned | MEM.3 qualification, before it is enabled for startup |
| Guard-growth retry boundaries, including `PUSH` and `LEAVE` state | — | Assigned | MEM.3, under [preserved contract 7](#contracts-preserved-through-mem2-and-mem3) |
| Host reclamation policy for decommitted pages | 6 | Deferred | A concrete footprint requirement |
| Whether real inputs scatter isolated commits through large reservations | 3 | Deferred | Representative workloads. It is the case [D-P5](#initial-backing-strategy) serves worst. |
| Where the needs-clear record of retained pages lives | — | Assigned | MEM.2b, with the first decommit. The record is keyed by backing identity and backing-relative range. |
| A size threshold below which an allocation keeps ordinary storage | — | Not pursued | D-P6 splits by kind, fully committed or sparse, and proposes no threshold. |
| Shared and file-backed memory | — | Deferred | Future consumer-driven qualification |
| Whether the compiler must publish a finer [sealed set](#sealed-image-contract) | — | Deferred | The first general VM operation over an image allocation, in MEM.2b |
| Crossing stores, read-modify-writes and atomics | — | Deferred | Instruction-specific Windows and instruction-set evidence |
| Concurrent access lowering | — | Assigned | The existing CONC track, starting with CONC.2a. It is not a MEM prerequisite. |

**Blocking decisions.** The MEM.1b.3 review looked for a semantic or safety decision that a conservative implementation could not proceed without. It found none for [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities). Two decisions are bounded inside later tasks instead of being left open:

- **Alias realization reports (MEM.2a.3).** Keying realization by backing can change what an alias of a written page reports. The task treats any such change as an explicit contract change. **Resolved:** a writable alias of realized bytes now reports `PAGE_READWRITE`. See [the contract change](#alias-realization-contract-change).
- **Commit budget ceiling (MEM.2a.4).** The budget needs an initial value. The task planned one that admits everything the existing compiler and CRT limits admit. **Resolved with a limitation:** 16 GiB admits every compiler-emitted artifact and every CRT workload, and no finite ceiling admits every hand-made descriptor accepted before. MEM.2a.4a derives the bound from the enforced limits, process parameters included. See [the commit ceiling](#commit-ceiling).

### Research evidence ledger

The measurements below are historical observations at their measured revisions. MEM.1b.3 changed none of them and reran none. The subsequent [MEM.1b.2-V qualification](#outstanding-research-verification) adds separate native evidence. [Historical evidence and current applicability](research/evidence-revisions.md)

| | [MEM.1b.1](research/region-cache-measurements.md) | [MEM.1b.2](research/backing-storage-measurements.md) |
| --- | --- | --- |
| Starting revision | `main` at [`0f5c345`](https://github.com/RecastIR/forge/commit/0f5c3459935a69b7bf609a48b7413ff116f83263) | `main` at [`b494ba6`](https://github.com/RecastIR/forge/commit/b494ba60bb0566d7a9c1b868f1930521dca59068) |
| Harness revisions | [`7e71c8c`](https://github.com/RecastIR/forge/commit/7e71c8cb9adc228c7034fba766c0d7706572e559) | [`41225c5`](https://github.com/RecastIR/forge/commit/41225c58ddd7f6bbe5be681c98e1ab566996421e) shared support, [`1a7d977`](https://github.com/RecastIR/forge/commit/1a7d977a53a321698b2b935c251ec58e3f9991c5) harness, [`099449d`](https://github.com/RecastIR/forge/commit/099449de2c63dc1ca4cceb00023fc654fd38bb01) orchestrator. The measurement taken at `099449d` was discarded. |
| **Measured revision** | [`8f2e36b`](https://github.com/RecastIR/forge/commit/8f2e36b12ebae68ca0acf5cf9eea44ac0656c2a9), clean tree | [`e5f94ac`](https://github.com/RecastIR/forge/commit/e5f94aca21477e74b1ac968c4a8a23263eee83e8), with one unrelated untracked directory |
| Report revision | [`d1d5a4e`](https://github.com/RecastIR/forge/commit/d1d5a4e7f6be0e52c318a6554d958aaa4803ea8d) | [`523fe3b`](https://github.com/RecastIR/forge/commit/523fe3b8b8dedb3d011d7c7bc979ad6402d0b5a9) |
| **Corrected report revision** | [`47802c8`](https://github.com/RecastIR/forge/commit/47802c8d197d153cca066b0ba0ff90813bcbbc36) corrects the interpretation of component attribution and invalidation overhead. Documentation only. No value changed and nothing was rerun. | [`7dd18fd`](https://github.com/RecastIR/forge/commit/7dd18fdf20b5f48bc239e79924839e5be0726bf2) corrects the revocation wording, the range-store commit path and the scope of D-P5. It changes harness code and adds allocation-failure injection. No recorded measurement changed and none was rerun on the measurement host. |
| Merged to `main` | [`b494ba6`](https://github.com/RecastIR/forge/commit/b494ba60bb0566d7a9c1b868f1930521dca59068) (#44) | [`3817756`](https://github.com/RecastIR/forge/commit/38177567a1013e6b0e83177bedc475a22017230d) (#50) |
| Host | An Apple M2 Max (`Mac14,6`), macOS 26.7.3, 16 KiB host pages, on AC power | An Apple M2 Max (`Mac14,6`), macOS 26.7.3, 16 KiB host pages, on battery power |
| Evidence limits | Single managed execution. Synthetic workloads. Host-compiled C++ stands in for generated code. No hardware counters. The ladder is approximate. The mutation comparison sets no upper bound on invalidation overhead. The generated image resolver was not run. | Single managed execution. Synthetic workloads. A standalone model, because production has no commit path. No hardware counters, and ratios below 1.5 are not established. No memory pressure. One arena configuration. Aliases, file mappings, guard pages and concurrency were not run. |

The pull-request head commits were read from `refs/pull/44/head` and `refs/pull/50/head`. They are not ancestors of `main`, which holds the squash merges. At `d291a0a` the harness tree `tests/benchmarks/backing_storage` is identical to its tree at `7dd18fd`.

#### Outstanding research verification

**Completed by MEM.1b.2-V, December 7, 2026.** The original follow-up at `7dd18fd` qualified its new allocation-failure paths on a Linux x86-64 stand-in. The later native capture at [`ce690b00501f07989d7c9b9906cfc4b5c64f7eb2`](https://github.com/RecastIR/forge/commit/ce690b00501f07989d7c9b9906cfc4b5c64f7eb2) explicitly builds and executes the excluded target on Darwin ARM64 with actual 16 KiB pages. Its harness tree remains identical to `7dd18fd`. [Native report and exact commands](research/backing-storage-measurements.md#native-darwin-qualification-mem1b2-v) · [Retained evidence](research/backing-storage-native-qualification.json) · [Capture run](https://github.com/RecastIR/forge/actions/runs/47834031218)

| Check on the follow-up harness | Historical status at `d291a0a` | MEM.1b.2-V disposition |
| --- | --- | --- |
| `backing_storage_bench --verify`, Release, on native macOS | Not run | **Complete.** 568 comparisons and 67 properties passed; 6/6 controls detected; documented exclusions retained. |
| `backing_storage_bench --verify`, ASan + UBSan, on native macOS | Not run | **Complete.** Supported runtime-only Debug sanitizer configuration; 571 comparisons and 68 properties passed, 6/6 controls detected, no sanitizer report. All 14 harness units instrumented. This does not claim a full managed `make sanitize` run. |
| Focused confirmation of affected timings | Not run; unchanged recommendation remained a hypothesis | **Completed, limited precision.** Paired original/corrected builds on one new native host; only `dense-16m`, `recommit-single` and `recommit-runs`. Variation prevents precise attribution of a speedup or proof of identical performance. No evidence warrants changing the accepted recommendation. |
| Rerun on the original M2 Max measurement host | Not run | **Not performed.** The bounded same-host paired comparison used a hosted Apple M1 macOS VM instead. The original measurements retain their original provenance. |

The native host was `VirtualMac2,1`, Apple M1 (Virtual), 3 vCPUs and 7 GiB, macOS 26.7.2 (25G332), Xcode 26.6 and Apple Clang 21.0.0. Both corrected configurations passed 39/39 mixed-page runs and all 32 bookkeeping allocation-failure properties. Eight host-step properties are not constructible because those candidate operations acquire no native resource. The Release eager-vector exclusions and the sanitizer's existing 256 MiB reservation limit are recorded explicitly in the report.

- The target remains `EXCLUDE_FROM_ALL` and outside CTest. Ordinary hosted CI is not substituted for the explicit native runs.
- The capture retains exact revisions, build flags, command exits, raw verification and timing output, host identities and executable digests. Historical results are unchanged. The full benchmark matrix was not repeated.
- D-P5–D-P7 and the accepted backing strategy remain unchanged. Native conformance is decisive for this harness; noisy fragmented timings do not establish performance equivalence.
- Production does not reuse the research harness. The [mutation transaction contract](#mutation-transaction-contract) remains a requirement on production, and [MEM.2a.4](#mem2a4--transactional-publication-and-resource-accounting) qualified it independently. No production memory files were changed by MEM.1b.2-V.

This closes the outstanding native research-verification obligation. The original-host rerun and a more precise performance-effect estimate are recorded limitations, not blockers for MEM.2a or MEM.2b.

## Decision log

### Established decisions

These follow from the task's principles, the research evidence and the current source.

| Decision | Alternatives considered and rationale |
| --- | --- |
| One authoritative, process-owned guest address space. The model governs managed processes first, and function-level modes remain legacy modes. | Per-service or per-mode address maps would duplicate state and could accept stale mappings. Migrating function modes now would broaden MEM.2 without a consumer. |
| Separate state categories: identity, policy, allocation, commitment, permission, backing, views, host mappings, residency and execution safety. | A combined region record cannot express a committed no-access page, a nonresident committed page or aliases with different permissions. |
| The checked general path is the semantic reference, with one conformance corpus across strategies and backends. | Testing each optimization on its own outputs would let shared fallbacks hide divergence. |
| The baseline is ordinary native macOS allocation with 4 KiB guest pages enforced in software. Newer platform facilities are optional and unqualified. | Requiring HVF, Virtualization.framework, the native 4 KiB mode or one giant arena would add entitlement, distribution or address-envelope constraints that the baseline does not need. |
| Keep single managed execution as the lifetime basis through MEM.3, and specify the future revocation contract before admitting concurrency. | Building concurrency to land stacks would expand MEM.2 and MEM.3 without a consumer. |
| Preserve the sealed-image contract. No mutation reports success while a compiled proof it would invalidate is active. | Generalizing protections first would silently invalidate branch elimination, import binding and constant folding. |
| Proofs are side-effect-free and separate from effectful resolution. The current runtime resolver is never a proof. | An effectful check used as a proof could commit, grow or record writes before the guest instruction would. |
| Each process keeps exclusive writable backing. Shared writable backing would be a new, explicit backing type. | Relaxing the claim word would allow accidental sharing across occurrences. [Program decision log](program-architecture.md#decision-log) |
| No `noalias` or `invariant.load` derived from distinct guest ranges, and `inbounds` only within a proven canonical allocation. | Distinct guest ranges can alias the same backing. |
| Machine-defined, application-initialized and origin state are separate dimensions, and the current strict profile is preserved as an explicit profile. | Treating machine-defined reads as initialization would hide uninitialized-use diagnostics. Treating strict traps as Windows semantics would reject valid programs. |
| Stack probes are supported through ordinary instruction recovery, not a named runtime shortcut. | A shortcut would miss inline and unnamed probes and bypass RMW semantics. |
| The outcome taxonomy maps onto existing result kinds and statuses. MEM.1a adds no ABI. | New kinds before a consumer would be speculative. |
| Native bytes are congruent to guest addresses modulo at least 16 bytes. This is the long-term goal. MEM.2a.2 guarantees it only where outcome-preserving placement establishes it, and code relies on it only there. [Compatibility boundary](#congruence-compatibility-boundary) | Otherwise a host allocation detail could turn an aligned guest atomic into an unsupported result. Requiring it for every view now would reject admitted descriptors whose aliases of one backing have different phases, or would split or duplicate shared storage. Moving existing backing to a new phase could change an alignment-dependent outcome. |
| Keep the sorted registration vector until measured scaling on translated workloads justifies another index. | Choosing a tree or radix index now has no measured live-region or mutation profile behind it. MEM.1b measured synthetic layouts only. |
| Logical page state is one sorted vector of runs, each naming its allocation, with byte-exact boundaries and coalesced neighbours. Source facts stay immutable with their image and establish only the initial state. [MEM.2a.3](#implemented-page-state-boundary) | A vector per allocation adds an allocation and an owner per publication for no measured gain. A per-page table cannot keep one record for a uniform allocation. Leaving mutable state with `ProcessImage` keeps a second authority outside the address space. |
| Write realization is keyed by backing identity and backing-relative range. A page is private when one of its writable views places a realized byte on it. Permissions stay per run and per view. [Alias contract](#alias-realization-contract-change) | Keys by guest VA let aliases of the same bytes disagree. Realizing whole backing pages would make partial and noncongruent aliases private for bytes no write touched. Propagating realization from alias to alias would realize pages no write reached. Letting realization raise a read-only page or view would widen access. |
| A query derives each private stretch from the boundaries of realized ranges, projected through writable views, and of realized omitted ranges. [Sparse queries](#implemented-page-state-boundary) | Testing each page in turn costs one step per guest page of a uniform realized range. A per-page table or a derived index of private stretches would be a second record of realization that every write and removal must keep valid. |
| A guest memory access has separately justified resolution, authority, lifetime, event-semantics and execution-safety parts. The [access contract](#guest-memory-access-contract) states them as semantic responsibilities without an ABI. | Treating a resolved pointer as the whole contract loses indivisibility, ordering, fault progress and safety obligations. A concrete event structure or mandatory helper call now would add per-access cost and constrain shared-access qualification without a consumer. |
| A direct-access proof preserves every relevant observation for its scope, or the access uses a qualified shared representation. | A no-concurrent-writer rule admits store transformations that another reader can observe. Forbidding direct access whenever another observer exists would also forbid immutable and qualified shared accesses. |
| Accesses to overlapping canonical bytes use compatible semantics across every admitted route. Qualification selects the arrangement. | A mutex private to an exceptional helper does not exclude generated accesses to the same bytes. Selecting a global mutex, rendezvous or per-region mechanism now has no qualification behind it. |
| Deterministic traces keep exact comparison. Future concurrent conformance compares against the guest model's permitted histories and invariants. | Exact comparison of uncontrolled concurrent runs would reject permitted outcomes, and agreement with one reference run would not establish correctness. |

<a id="proposed-decisions"></a>

### Reconciled decisions

D-P1 to D-P7 were recommendations until MEM.1b.3. Each row records the disposition that maintainer approval of the MEM.1b.3 revision adopts. Earlier documents link to this table as the *proposed decisions*. No decision is still blocking implementation.

| Decision | Disposition | Reconciled statement | Alternatives considered and rationale |
| --- | --- | --- | --- |
| **D-P1.** Guest policy | Accepted with a limitation | Core stays independent of Win32 and receives enforcement parameters as data. Win32 keeps API semantics. **Limitation:** MEM.2a consolidates the immediate enforcement parameters in one core definition and adds no policy type or platform abstraction. An immutable typed value selected by composition arrives with its first consumer, PE stack geometry in MEM.3 ([Q4](#questions-for-maintainers), [Q5](#questions-for-maintainers)). | A core call into a Win32 policy interface would break core's independence from compatibility code. Leaving Windows constants scattered blocks dynamic stacks. Consolidated named constants are the minimal alternative if no policy type is wanted yet. A policy type before a parameter varies per artifact would be a speculative abstraction. |
| **D-P2.** Canonical native byte view | Accepted | One canonical host byte view per backing identity is required ([Q8](#questions-for-maintainers)). It does not by itself make every view of that backing congruent ([compatibility boundary](#congruence-compatibility-boundary)). **Current (MEM.2a.2):** each backing record holds its canonical view, and every view's native start derives from it. [Implemented boundary](#implemented-backing-and-view-boundary) | Distinct native aliases of one backing would need an optimizer-aware coherence contract. |
| **D-P3.** Stack geometry | Deferred to MEM.3, with the direction accepted | Stack reserve and commit are PE-derived, and stack bounds are selected at run time. MEM.3 designs the artifact version and how bounds reach generated code ([Q3](#questions-for-maintainers)). Nothing in MEM.2 depends on it. | Keeping compile-time stack constants cannot express PE-sized or per-thread stacks. Selecting bounds only in the runtime without compiler cooperation leaves the compiler's stack recognition wrong. |
| **D-P4.** Research orchestration | Accepted | New research orchestration uses Go, pinned and outside default builds and CI. Existing C++ harnesses and Python infrastructure continue where they fit ([Q9](#questions-for-maintainers)). | The repository had no Go toolchain before MEM.1b.1. Both MEM.1b tools now share one pinned module and the standard library only, and they replaced no Python tooling. |
| **D-P5.** Contiguous private anonymous backing | Accepted | An ordinary private anonymous allocation initially uses one contiguous canonical native backing range covering its reservation. Sparse commitment and permissions remain authoritative logical state in the common memory core. This is the initial backing policy for that allocation class, not a universal cardinality constraint between allocations and backing objects. Allocations own guest address-space extents, backing objects own native storage, and [backing views](#terminology) associate guest ranges with backing-relative byte ranges. Each backing identity has one [canonical host byte view](#terminology) (D-P2). Existing PE image backing and its views are not reorganized ([Q12](#questions-for-maintainers)). [Initial backing strategy](#initial-backing-strategy) | Chunks of 4 KiB, one host page or 64 KiB and bounded arenas pass the same conformance checks. They end every effective access run at a storage boundary, add a table per allocation, and free or re-lend storage at decommit, which adds a physical reclamation point to every decommit. A contiguous range is reclaimed only at release. It does not reduce revocation: protection narrowing, decommit and release revoke access authority under every candidate, as [lifetime and revocation](#requirements-for-future-concurrent-execution) requires. [MEM.1b.2 recommendation](research/backing-storage-measurements.md#recommendation) |
| **D-P6.** Native backing mechanism | Accepted | Existing fully committed storage keeps ordinary native allocation. A sparse private reservation uses anonymous private `mmap` and `munmap`, introduced with the first actual sparse-reservation consumer in MEM.2b. MEM.2a makes no native VM call. Backing arenas, chunk pools, fixed-address host mappings, host protection as permission authority, Mach VM facilities, explicit host reclamation hints and entitlement-dependent facilities are not adopted ([Q13](#questions-for-maintainers)). | Ordinary allocation of a whole reservation either zero-fills it eagerly or depends on allocator behavior that Forge does not control. Host protection adds system calls without a semantic gain while 4 KiB state is enforced in software. Production makes no host VM call today, so accepting this decides that anonymous `mmap` belongs inside the established ordinary-allocation baseline for sparse reservations. 64 KiB chunks are the measured fallback if it does not. [MEM.1b.2 recommendation](research/backing-storage-measurements.md#recommendation) |
| **D-P7.** Logical decommit with retained backing | Accepted with a limitation | Decommit removes guest accessibility at once and retains the native storage. Retained storage grants no access authority. Previously decommitted storage is zeroed explicitly before it becomes accessible again. Neighboring guest pages are preserved. Guest commitment, retained backing and host residency are accounted separately. Storage is retired after outstanding ownership and lifetime obligations finish. **Limitation:** scattered commitments, the host footprint of retained storage and host virtual-address consumption are [known tradeoffs](#initial-backing-strategy), and host reclamation waits for a concrete footprint requirement. | Host advice cannot zero a guest page that shares a host page with a committed neighbor, and no advice mode guarantees zero contents on this host. [MEM.1b.2 reclamation](research/backing-storage-measurements.md#host-reclamation) |

### Open decisions

No decision is open against the start of MEM.2a. Optimizations and consumer-driven questions are assigned in the [deferred investigation ledger](#deferred-investigations). Windows observations that later milestones need are listed under [Windows reference probes](#questions-for-windows-reference-probes).

## Open questions

### Questions for maintainers

Each question keeps its number. The disposition is the one that maintainer approval of the MEM.1b.3 revision adopts.

| # | Question | Disposition | Reconciled answer |
| --- | --- | --- | --- |
| Q1 | Does the address-space model govern checked function entries and their host-lent backing, or do function-level modes stay separate legacy modes? | Accepted | Legacy function-level execution keeps its existing contract. It is not migrated during the initial managed-memory work. Revisit when a function-level consumer needs VM operations. |
| Q2 | What is the MEM.3 default stack profile, strict or machine-defined reads, and how does a fresh-stack probe pass under it? | Accepted with a limitation | Strict verification behavior is preserved. Machine-defined behavior gets its own tests and is qualified against Windows in MEM.3 before it is enabled for startup executables. How a fresh-stack probe passes is part of that qualification. |
| Q3 | How do runtime-selected stack bounds reach generated code, given that the public stack constants are used by the compiler and Win32 process state? | Deferred to MEM.3 | Along D-P3: a new artifact version plus bounds in the execution context. |
| Q4 | Who owns stack growth policy and the guest-visible TIB bounds once growth updates `StackLimit`, which today lives in a Win32-owned guest-writable row? | Deferred to MEM.3 | Default direction: core owns authoritative bounds and the growth mechanism. Win32 owns the TIB layout and refreshes it from core's bounds. |
| Q5 | Should a guest policy type exist before a second guest needs it? | Accepted with a limitation | Not before its first consumer. MEM.2a consolidates the immediate enforcement parameters. MEM.3 introduces the typed value for PE stack geometry (D-P1). |
| Q6 | Should MEM.2b add `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` adapters without an input that uses them? Their absence is currently asserted by a test. | Accepted | No. Each Win32 VM adapter arrives with the first fixture or input that needs it. |
| Q7 | Should the CRT heap move to suballocation inside VM allocations? That would change the [design guide's](design-guide.md#adding-a-runtime-service) rule that freed memory becomes inaccessible through every guest access path. | Accepted | No. The current per-block behavior is preserved. Suballocation waits for a measured heap cost, and object-level inaccessibility stays a verification profile if it arrives. |
| Q8 | Is one canonical host view per backing required, or only preferred? | Accepted | Required per backing identity (D-P2). |
| Q9 | May MEM.1b add a pinned Go toolchain? | Accepted | Yes, scoped to research tooling and outside default builds (D-P4). |
| Q10 | Should `PageProtections` ownership move from `ProcessImage` to the address space, and realization state from guest VA to backing? | Accepted | Yes. Authoritative page-protection state moves into the common address space. Write realization is associated with backing identity and the relevant backing-relative range. Both happen in [MEM.2a.3](#mem2a3--authoritative-sparse-page-state). **Implemented** ([page-state boundary](#implemented-page-state-boundary)). |
| Q11 | Should a fully accessible cross-row scalar load change from unsupported to success in MEM.2b? | Accepted for loads. Deferred for stores and atomics. | Crossing scalar loads arrive through MEM.2b's checked general path, with existing boundary tests updated as an explicit contract change. Crossing stores, read-modify-writes and atomics keep their existing restrictions until instruction-specific evidence justifies expansion. |
| Q12 | Is one contiguous native range covering the reservation, neither chunked nor pooled, the initial backing for an ordinary private anonymous allocation, without constraining how other allocation classes relate to backing objects? | Accepted | Yes (D-P5). |
| Q13 | May the Darwin host backend use anonymous `mmap` and `munmap` when MEM.2b admits the first sparse reservation, with decommitted storage retained until release? | Accepted | Yes, limited to those two calls and introduced with the first sparse-reservation consumer (D-P6, D-P7). |

### Questions for MEM.1b

Every question is answered or assigned. The [deferred investigation ledger](#deferred-investigations) is authoritative for the owners.

- Sorted vector, interval tree or radix index for allocations and runs. **Decided:** the sorted vector stays. Alternatives are deferred.
- Last-run cache, small associative cache or page TLB, including code size and register pressure. **Deferred.** A one-entry last-run cache is the leading candidate.
- Per-allocation backing, bounded arenas and backing chunk size. **Decided** by D-P5, on the [MEM.1b.2](research/backing-storage-measurements.md) evidence.
- Whether MEM.2 needs host VM facilities. **Decided** by D-P6 and D-P7: none in MEM.2a, and two calls with the first sparse reservation in MEM.2b.
- Process-wide versus per-region invalidation. **Deferred.** Process-wide invalidation is an acceptable initial candidate.
- Break-even for hoisted span validation. **Deferred** until the general resolver exists.
- Cost of runtime stack bounds and of a machine-defined mark state. **Assigned** to MEM.3.

### Questions for concurrency qualification

Shared-access lowering, execution leases and their duration, shared-stack policy, thread carriers and wait coordination are not MEM.1b questions. They belong to the concurrency qualification plan, which runs independently of MEM.1b through MEM.4 and does not reorder them. [CONC.1 staged plan](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#11-staged-follow-up-plan)

### Questions for Windows reference probes

- Initial guard placement, `StackLimit`, overflow reserve and failure ordering for PE-configured stacks.
- `VirtualAlloc` and `VirtualFree` rounding, flag combinations and error ordering.
- Recommit contents and `VirtualQuery` coalescing after decommit and recommit.
- Partial effects of split stores, read-modify-writes and string instructions at page boundaries.
- Split-lock behavior of unaligned atomics on the reference machine.

### Questions requiring a consumer

- Native 4 KiB process mode, fault-assisted checks, GPU no-copy buffers and file-backed views each wait for a concrete use case and platform qualification. [Research §15](research/guest-memory-investigation.md#15-decisions-to-make-now-and-decisions-to-defer)

## Migration roadmap

| Milestone | Responsibility | Scope | Exit evidence |
| --- | --- | --- | --- |
| **MEM.1a** | Architecture and semantic contracts | This document, the committed research input and links from existing architecture documents | Reviewed decisions, explicit unsupported cases, trace and test schema |
| **MEM.1b** | Performance experiments and access-strategy selection | Standalone research harness for the candidates above on an ordinary 16 KiB host, under single managed execution. MEM.1b.1 measured resolvers and region caches, MEM.1b.2 measured backing storage, and MEM.1b.3 reconciled the architecture. | Reproducible measurements and the simplest justified initial strategy for that profile: the [initial backing](#initial-backing-strategy) and [access](#initial-access-strategy) strategies. The native 4 KiB mode remains unqualified. The [native research-verification obligation](#outstanding-research-verification) was subsequently completed by MEM.1b.2-V. |
| **MEM.2a** | Common address space, page state and backing foundation | Allocation identity and type independent of backing cardinality, sparse page-state runs, explicit backing objects and views, congruence where the allocation and view contract establishes it, commit budget, transactional publication, reference model and traces. The single-run lifetime model and existing descriptors stay. It is staged as MEM.2a.1 to MEM.2a.4 in the [implementation plan](#mem2a-implementation-plan). MEM.2a.1 to MEM.2a.4 are implemented. | Existing tests preserved. Model, transaction, alias and rollback tests. Each stage has its own exit evidence. |
| **MEM.2b** | Unified access resolution and minimal VM operations | One general path for service and scalar access, supported crossing loads, scoped borrows, core reserve, commit, decommit and release with only the adapters a consumer needs | Checked and optimized equivalence, Windows reference cases and mixed-subpage tests |
| **MEM.3** | Managed guest stacks and guard growth | PE stack geometry, runtime-selected bounds, sparse commitment, guard growth, separated byte-state dimensions, native recursion limit | Fixtures with already recoverable probe instructions, exhaustion and callback tests at several guest bases, return and origin guarantees preserved |
| **MEM.4** | General stack-balanced recovery and startup verification | Recovery of stack-balanced functions without unwind metadata, ordinary probe lowering, rerun of the original startup inputs | The exact new boundary for each startup input, with independent native receipts where reached. Stack support alone is not claimed to finish startup. |

Later milestones, each with its own consumer and evidence: qualified concurrency, following the [CONC.1 staged plan](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#11-staged-follow-up-plan) with a shared-access contract, an authority protocol such as bounded leases or rendezvous, and a bounded two-thread profile no earlier than MEM.4; shared, file-backed and copy-on-write backing with subpage copy-on-write; device leases and dirty tracking for graphics; and optional native 4 KiB or fault-assisted backends. Shared-access qualification, starting with CONC.2a, may run in parallel when capacity permits. It is not a prerequisite for any MEM milestone, and concurrency implementation follows the memory and stack work.

MEM.2 needs enough generic mechanism that the stack is not another disconnected allocator. It does not need every Win32 flag, remote-process VM APIs or general exception delivery. MEM.3 validates stack memory effects with fixtures whose recovery is already supported, and MEM.4 then qualifies the unmodified GCC helper and the original startup binaries. After MEM.4, conventional startup work resumes. Speculative future requirements do not expand the first implementation. [Startup comparison results](../tests/differential/fixtures/startup/README.md#startup-comparison-results)

## MEM.2a implementation plan

MEM.2a is four small, independently reviewable tasks. **MEM.2a.1 to MEM.2a.4 are implemented.** The order follows the dependencies in the current source: identities come first, because backing objects, page state and accounting all refer to them. The existing sequence then continues unchanged: MEM.2b (unified memory access and minimal VM operations), MEM.3 (managed guest stacks and guard growth) and MEM.4 (stack-balanced recovery and original startup verification).

These rules apply to every task:

- **Transactions from the first mutation.** A task applies the [mutation transaction contract](#mutation-transaction-contract) to every mutation it adds or changes, and it ships a failure test for each. MEM.2a.4 completes the systematic qualification. It is not the first task to enforce the contract.
- **No behavior change by default.** The public C ABI, artifact descriptor versions 1–8, generated code, service results and existing guest-visible outcomes stay as they are, unless the task names an explicit contract change.
- **One authority.** A task that moves authority removes the previous owner in the same change. No task leaves two authoritative copies of a fact.
- **Preserved contracts.** The [seven preserved contracts](#contracts-preserved-through-mem2-and-mem3), the [sealed-image contract](#sealed-image-contract) and single managed execution hold throughout.
- **Evidence.** A task runs `make test CONFIG=Debug`, `make sanitize`, `make format-check` and `make lint`. It keeps the function-level `differential` CTest unchanged. It reports which components were both instrumented and exercised, and its completion report has a Memory and Resource Safety section.
- **Outside all of MEM.2a:** native VM calls, guest reserve, commit, decommit and release operations, Win32 VM adapters, the general access path, caches, crossing accesses, dynamic stacks, concurrency and migration of the function-level modes.

### MEM.2a.1 — Authoritative address-space ownership and identities

**Status: implemented.** The table records the task as planned. [Implemented boundary](#implemented-boundary) describes what the runtime now does.

**Starting point.** At `6700d3d`, `forge_rt_instance` held the sorted `reservations` vector, the heap block table and the placement hint. A `Reservation` had no identity and no type. Its kind was implicit in which pointers it set ([G1](#current-implementation-gaps)). Managed processes and function-level hosts both registered through the same core paths, and `registration.cpp`, `heap.cpp` and `process.cpp` each wrote the vector directly. [Instance records](../runtime/src/core/instance.h) · [Registration](../runtime/src/core/registration.cpp)

| Aspect | Content |
| --- | --- |
| Dependencies | Maintainer acceptance of this revision. No code dependency. |
| Owned invariants | [Single owner](#invariants) for allocation identity and extent. [Disjoint allocations](#invariants). Identity non-recycling: an allocation identity is never reused within an address space, including when a guest VA is reused. [Determinism](#invariants): the same operation sequence yields the same allocation identities. Allocation identity is independent of backing cardinality. |
| Expected changes | Introduce the process-owned address-space boundary as one core type, owned by the core instance. It is the only writer of the allocation index. Each allocation record gains a stable allocation identity, an explicit type, its owner and its release rule. The allocation identity identifies the allocation's guest address-space extent and lifecycle. It does not identify storage, and an allocation may relate to no backing, one or several. The imported-function address range is registered with no byte-backed rows, and one managed image reservation has rows over several distinct backings ([`bindRegions`](../runtime/src/core/process.cpp), [`AddressSpace::publish`](../runtime/src/core/address_space.cpp), [`reserveImportAddresses`](../runtime/src/core/process.cpp)). Those relationships stay expressed through the current descriptors, `forge_rt_image` and its region rows, until MEM.2a.2. The types cover every current registration kind: image, active stack, heap block, process-parameter mapping, CRT stream storage, imported-function address range and borrowed external storage. An allocation's policy owner can be outside core. Retain the sorted vector as the index. |
| Preserved behavior | Existing registration and resolution: statuses including `FORGE_RT_MAPPING_CONFLICT`, lookup results, heap placement and guest VA reuse, stack registration at entry and removal at leave, the function-level registration and detach contract and its stop-and-drain precondition. |
| Non-goals | No page state. No backing identity, backing object or view representation, and no requirement that an allocation have exactly one backing. No backing is invented for an address-only reservation, distinct backings are not collapsed under one identity, and no existing allocation is split. No new index structure. No new C ABI. No commit accounting. No parallel authoritative map: no second structure answers which allocation owns a guest VA, and the heap block table is not consulted to resolve a guest access. |
| Exit evidence | 1. Existing unit, integration and differential tests pass with no expectation changed. 2. Ownership and lifecycle tests: every registration kind records its type and owner, each type's existing release rule is enforced through the recorded owner, and identities stay stable when the index grows or reorders. 3. Allocation identities are unique across registration, release and reuse of the same guest VA, and the same operation sequence yields the same identities. 4. Cardinality: the imported-function address range and a managed image reservation whose rows use several backings are each recorded as one allocation, with their descriptors and rows unchanged. 5. A failed registration leaves the index, the identities and the claims unchanged when allocations are rejected. 6. The allocation index has one writer. 7. A sanitizer run exercises the registration, heap and process-admission paths. |

#### Implemented boundary

**Current (MEM.2a.1).** [Address space](../runtime/src/core/address_space.h) · [Publication and removal](../runtime/src/core/address_space.cpp) · [Tests](../tests/unit/runtime_address_space.cpp) · [Allocation-failure tests](../tests/unit/runtime_process_admission.cpp)

**Owner.** `forge_rt_instance` owns one `AddressSpace` by value. It holds the sorted allocation vector privately and is the only code that inserts, changes or erases a record. Every other component reads through `allocations()`, a read-only view, or through `find` and `findVacant`. The instance mutex guards every member, as it guarded the vector before. An occurrence that is not yet published, or is quiescent, uses the address space without the lock, as before. The heap block table and the placement hint stay in the instance. The table owns block storage and resolves no guest address.

**Identity.** Each address space issues identities from its own counter. An identity is assigned when a record is published and never again in that address space: not after removal, not when a later allocation occupies the same guest VA, and not after retirement. A repeated registration of a live descriptor keeps the recorded identity and consumes none. Vector growth, insertion and reordering leave it unchanged, because it is stored in the record. The same operation sequence yields the same identities in any fresh address space. A rejected or failed publication consumes none. When no identity is left, publication reports `FORGE_RT_RESOURCE_EXHAUSTED` before it claims or publishes anything, and the counter never wraps. Identities are internal. They are not thread tokens, invocation tokens, ownership-claim values or stack incarnations, and the process-wide token counter is unchanged. No descriptor, C ABI function or guest-visible value carries one.

**Type, owner and release rule.** The publishing call site supplies all three. Nothing infers them from an address, a permission, a row shape or a null field.

| Publication site | Type | Owner | Release rule |
| --- | --- | --- | --- |
| `forge_rt_register_image`, and the image of a host `forge_rt_enter` | Borrowed external storage | Host | Detach |
| The stack of an entry | Active stack | Host, or the occurrence in a managed run | Leave |
| `ProcessImage::prepare` | Managed image | Occurrence | Retirement |
| `ProcessImage::reserveImportAddresses` | Imported-function address range | Occurrence | Retirement |
| `WindowsProcessState::mapParameters` | Process-parameter mapping | Occurrence | Retirement |
| `CrtStandardStreams::initialize` and each later stream buffer | CRT stream storage | Occurrence | Retirement |
| `allocateHeapBlock` | Heap block | Heap block table | Heap free |

The owner is the party that keeps the descriptor and the lent storage alive until release. There are three, matching today's lifetimes: an embedding host with its stop-and-drain obligation, the managed occurrence with its Windows state, and the core heap block table, whose allocation policy stays with the CRT. The release rule names the one operation that removes the record. Detach and heap free remove a record only if it was published for that operation, a stack leaves only with its own thread's activation, and an occurrence's allocations leave only at retirement. A mismatch removes nothing. No public call reaches a mismatch today, so the refusal is exercised through the internal interface. There is no provider registry and no generic destruction mechanism.

**Cardinality.** The imported-function address range is one allocation with no rows. A managed image is one allocation whose rows use several backings. Descriptors and rows are unchanged, and no backing identity exists yet.

**Transactions.** Publication follows the [phases](#mutation-transaction-contract): it validates the image and the stack, prepares index capacity and checks identity availability for every record it will add, claims writable backing, and only then inserts within the prepared capacity. An entry prepares its image and its stack together, so a failure publishes neither. An attached image keeps its identity while the new stack receives its own. Nothing can allocate or fail after the claim. A failed publication leaves the records, the identities, the claims, the heap table, the placement hint and the guest-visible outputs as they were. Removal never allocates and never resets a claim: a consumed writable claim survives detach and retirement. Managed registration still prepares the primary stack's slot before `Ready`.

**Borrowing.** A record borrows its descriptor, rows, bytes, claim words and, for a managed image, the occurrence's `PageProtections`, whose ownership is unchanged until MEM.2a.3. MEM.2a.3 replaced that borrow with the occurrence's immutable `ImagePageFacts`. A stack record borrows its thread record. A view from `allocations()` and a pointer from `find` are valid until the next mutation of that address space and are not retained across one. Planning inputs are not allocations: the image and stack ranges that parameter placement avoids are `PlannedRange` values with no identity, and nothing keeps them.

**Limits.** Allocation-failure coverage is targeted at the changed mutations. The counted sweep and the reference model were left to [MEM.2a.4](#implemented-transactional-boundary). Function-level hosts use the same interface and gain no new semantics.

### MEM.2a.2 — Explicit backing ownership and canonical views

**Status: implemented.** The table records the task as planned. [Implemented backing and view boundary](#implemented-backing-and-view-boundary) describes what the runtime now does.

**Starting point.** Backing is `WritableBacking` vectors in `ProcessImage`, the vector inside each `HeapBlock`, immutable bytes borrowed from the linked artifact, and Windows-state storage. A row is `forge_rt_image_region`: guest start, size, native bytes, permissions and a claim word. Heap blocks align only their guest address ([G9](#current-implementation-gaps)). [Process image](../runtime/src/core/process_image.h) · [Heap](../runtime/src/core/heap.cpp)

| Aspect | Content |
| --- | --- |
| Dependencies | MEM.2a.1. |
| Owned invariants | [Backing outlives users](#invariants). Backing identity correspondence: one identity per actual backing object. **Implemented as:** one identity per runtime-owned storage object, and one per declared immutable range or lent external range, which need not be disjoint ([what an identity establishes](#implemented-backing-and-view-boundary)). Backing identity non-recycling and [determinism](#invariants): a backing identity is never reused within an address space, and the same operation sequence yields the same backing identities. [Backing congruence](#invariants) within the [compatibility boundary](#congruence-compatibility-boundary). One canonical host byte view per backing identity (D-P2). The distinction between allocation ownership and backing ownership, with no cardinality constraint between them. Exclusive writable backing per occurrence, through the existing claim rule. |
| Expected changes | Represent backing ownership independently of guest allocation extent: a backing record with its identity, kind (anonymous private, image template or borrowed external), size, canonical host byte view and exclusive-ownership mark. Existing writable image storage, heap block storage, borrowed artifact bytes and Windows-state storage become backing objects without moving bytes. Each identity names one actual backing object: every backing template of an occurrence, every heap block's storage, every borrowed immutable byte range and every Windows-state storage object. Distinct objects in one image keep distinct identities, and the views of one object share its identity. Core represents each row as a view: guest range, backing identity, backing-relative offset, length and permission ceiling. An allocation keeps however many backings its rows use, including none. Preserve and record the native alignment that each existing backing kind's storage receives, and record per view whether that preserved placement establishes congruence, as the [compatibility boundary](#congruence-compatibility-boundary) states. The address space admits several image-typed allocations, each with exclusive writable backing and shared immutable bytes. |
| Preserved behavior | Current image aliases, where several views of one backing share its claim. Ownership claims and their binding to a non-recycled occurrence identity. Heap behavior: one block per allocation, the registration removed before the bytes are released, and guest VA reuse. The `forge_rt_image_region` layout that descriptors and generated code use. PE image backing is not reorganized. Descriptor admission: every currently admitted descriptor, including noncongruent aliases, is still admitted with its shared storage, permissions, claims and access behavior. Alignment-dependent outcomes: canonical placement keeps the native alignment each existing backing receives today, and the atomic lowering keeps its native check, so every existing view keeps its current result. |
| Non-goals | No native VM call. No sparse reservation. No chunking or pooling. No shared or file-backed backing. No heap suballocation. No new borrow interface. No change to descriptor admission or descriptor requirements. No new phase or alignment for existing backing. No blanket compiler or runtime assumption of congruence. The compiler's native-alignment check in the atomic lowering stays, and removing it, even for views whose congruence is established, is a separate compiler change. |
| Exit evidence | 1. Existing tests pass unchanged, including the alias, claim and page-protection tests. 2. Retirement: a view is removed before its bytes are released, and bytes outlive an in-progress checked copy. 3. Replacement: an allocation at a reused guest VA has a new backing identity, and nothing derived from the old one validates. 4. Occurrence isolation: two occurrences of one artifact have distinct writable backing, share immutable bytes and cannot claim each other's backing. 5. Aliases: a write through one view is read through another, and each view keeps its own permission ceiling. 6. Cardinality: the managed-process fixture's image reservation records two backing identities, one per backing template, and its writable view and read-only alias share one of them. The imported-function address range has no backing. 7. Congruence: the native alignment of each existing backing kind is recorded and unchanged from the starting point, and the alignment-dependent outcomes of existing descriptors are unchanged. A view is recorded as congruent only where that preserved placement makes it congruent. Heap block views qualify only if the recorded native alignment of heap storage is at least 16 bytes. The managed-process alias fixture is admitted unchanged, its read-only alias is recorded as not congruent, and its lifecycle and isolation tests pass unchanged. No path relies on congruence for a view whose contract does not establish it. 8. A failed backing creation leaves the index, identities and claims unchanged. 9. A sanitizer run exercises backing creation, retirement and the alias paths. |

#### Congruence compatibility boundary

MEM.2a.2 moves backing ownership into core. Moving ownership does not by itself make every view congruent, and neither an existing admitted layout nor an existing alignment-dependent outcome is given up to claim it.

1. **Existing descriptors and aliases stay admitted.** A noncongruent view keeps its shared byte storage, permissions, ownership claim and current access behavior.
2. **Current alignment-dependent outcomes stay.** The compiler's native-alignment checks remain, and MEM.2a.2 does not promise that every alignment decision can now depend on the guest address alone. Where the current contract reports an unsupported result, it still does.
3. **Congruence is guaranteed only where compatible placement establishes it.** For a view, the *phase* is its guest start minus its backing-relative offset, modulo 16. Views of one backing are *compatible* when their phases agree. For existing descriptors and existing backing kinds, canonical placement preserves the native alignment that the storage receives today, so every existing alignment-dependent outcome stays the same. A view is congruent by contract only where that preserved placement puts the canonical start in the view's phase. A heap block has one view at offset 0 and a guest start aligned to 16 bytes, so it is congruent exactly when its preserved native alignment is at least 16 bytes. Backing of a kind that no existing descriptor or registration uses, such as the sparse reservations of MEM.2b, has no existing outcome to preserve, and its own contract may place it congruently from the start. Borrowed bytes whose placement MEM.2a.2 does not control, such as immutable artifact constants and borrowed external storage, are not congruent by contract. A single canonical native view does not prove congruence for every view of the backing.
4. **A new phase is a separate contract change.** Moving existing backing to a different phase, or raising its alignment, so that a different set of views becomes congruent can change an alignment-dependent outcome. That requires an explicitly reviewed and qualified contract change. It is not a required part of this ownership migration.
5. **Stronger assumptions need evidence.** A compiler or runtime path relies on congruence only where the applicable allocation and view contract establishes it. MEM.2a.2 creates no blanket compiler assumption, and every other path keeps its native-alignment check.
6. **Broader admission changes are separate.** A rule that rejects a previously admitted descriptor, or that strengthens descriptor requirements to force congruence, needs its own reviewed compatibility decision and qualification.
7. **Actual storage identity is preserved.** Shared byte storage is not split, relabeled or duplicated to claim congruence. Genuinely distinct backing objects still receive distinct identities. The converse does not hold for borrowed ranges: two identities can name the same bytes ([what an identity establishes](#implemented-backing-and-view-boundary)).

**Why the existing alias fixture stays valid.** The [managed-process fixture](../tests/unit/runtime_process.cpp), used by the managed lifecycle and isolation tests, declares one image at `0x2100` with two backings. Backing 0 is four writable bytes. It is viewed read-write at guest `0x2100` with offset 0, and read-only at guest `0x2108` with offset 2. Backing 1 is one immutable byte viewed at `0x2109`. For a canonical start `P` of backing 0, the writable view needs `P % 16 == 0` and the alias needs `(P + 2) % 16 == 8`, so no `P` satisfies both. Under this boundary the image remains one allocation with two backing identities. Both views of backing 0 keep one storage object and one claim, so a write at `0x2102` is still read back at `0x2108`, a write to the alias still faults on permission, and the alias row still blocks a contending registration. Backing 0 keeps its current native placement, so at most one of the two views is congruent, and nothing relies on congruence for the other. The fixture reaches these views through the runtime's checked copy, validation and boundary-report paths, whose results depend on permissions and row extents rather than native alignment. Backing 1 is borrowed artifact bytes, so its view is not congruent by contract. No admission rule, fixture or test expectation changes. This explanation rests on source inspection, not on a run. **Current (MEM.2a.2):** the writable copy is a byte vector whose contract guarantees no alignment, so neither view of backing 0 is recorded as congruent. The fixture is otherwise as described, and [the address-space tests](../tests/unit/runtime_address_space.cpp) check its two backing identities, the shared claim, each view's offset and native start, and that both guest names of the aliased byte resolve to one native byte.


#### Implemented backing and view boundary

**Current (MEM.2a.2).** It started from `main` at [`c132822`](https://github.com/RecastIR/forge/commit/c132822cc94e363bc4d6167fc7e714a1b109095e). [Address space](../runtime/src/core/address_space.h) · [Publication and retirement](../runtime/src/core/address_space.cpp) · [Tests](../tests/unit/runtime_address_space.cpp) · [Allocation-failure tests](../tests/unit/runtime_process_admission.cpp)

**Records.** The address space keeps three sorted vectors and is the only writer of each: allocations by base, backing records by identity and views by guest start. A `Backing` holds its identity, kind, storage owner, canonical byte view, guaranteed alignment, exclusive-ownership mark and the allocation whose publication introduced it. A `View` holds its guest range, backing identity, backing-relative offset, permission ceiling and native start, which is the backing's canonical start plus the offset. Views are disjoint and each lies inside one allocation, so the views of an allocation form one contiguous block. Every record is trivially copyable, so insertion within prepared capacity neither allocates nor throws.

**Ownership inventory.** Core borrows every backing. It never allocates or destroys backing storage, and no bytes moved. **Current (MEM.2b.1):** the one exception is a sparse private reservation, whose mapping the address space acquires, owns and returns ([MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing)).

| Storage | Native object | Kind | Storage owner | Views | Claim word | Published by / retired by |
| --- | --- | --- | --- | --- | --- | --- |
| Writable PE template | `WritableBacking::bytes` | Image template | Occurrence | Every row that names the template, including read-only aliases | `WritableBacking::claim`, shared by those views | `ProcessImage::prepare` / retirement |
| Immutable PE template | `forge_rt_backing::immutableBytes` | Image template | Linked artifact, shared by every occurrence | Every row that names the template | None | `ProcessImage::prepare` / retirement. Each occurrence keeps its own record of the shared bytes. The record covers the template's declared range. Another template may lend identical or overlapping bytes and keeps its own record. |
| Heap block | `HeapBlock::bytes` | Anonymous private | Heap block table | One, at offset 0 | `HeapBlock::claim` | `allocateHeapBlock` / `freeHeapBlock`, before the block is erased |
| Primary stack of a managed run | `ExecutionContext::bytes` | Anonymous private | Occurrence | One, read-write | None | Managed entry, within prepared capacity / leave |
| Stack of a host entry | `forge_rt_stack::bytes` | Borrowed external | Host | One, read-write | None | `forge_rt_enter` / `forge_rt_leave` |
| Process parameters | The stack bounds, the self pointer, the errno cell, the command-line strings, each startup string and the reserved buffer | Anonymous private | Occurrence | One each | `tibClaim` for the first three, which remain three backings. None for the others. | `WindowsProcessState::mapParameters` / retirement |
| CRT startup data | `CrtParameters::bytes` | Anonymous private | Occurrence | One | `CrtParameters::claim` | `mapParameters` / retirement |
| CRT streams | The `FILE` array, the stdin bytes and each later buffer | Anonymous private | Occurrence | One each | None | `CrtStandardStreams::initialize` and `prepareBuffer` / retirement |
| Host registration | Each lent row | Borrowed external | Host, under its stop-and-drain obligation | One | The row's claim word | `forge_rt_register_image` or a host entry / detach or instance destruction |
| Imported-function addresses | None | — | — | None | None | An address-only allocation |
| Sparse private reservation, since MEM.2b.1 | One anonymous private host mapping | Anonymous private | Address space | One, at offset 0, unrestricted | None | `AddressSpace::reserve` / `releaseReservation` or retirement |

Stack marks are not backing. They remain execution-safety metadata of the thread's stack.

**Identity.** Each address space issues backing identities from its own counter. They are unrelated to allocation identities, thread and invocation tokens, claim values, guest VAs and native addresses. An identity is issued once: not again after release or retirement, when a guest VA is reused, or when the same bytes are published again. Records are created in source order, so the same operation sequence yields the same identities in any fresh address space. A repeated registration of a live descriptor creates no record and consumes no identity, and neither does a rejected or failed publication. Preparation checks that every identity the publication needs is available and reports `FORGE_RT_RESOURCE_EXHAUSTED` before anything is claimed. The counter never wraps.

**Correspondence.** An internal owner describes its storage when it publishes. It supplies one source per storage object, and for each row the source and the row's backing-relative offset. Each source becomes one record, whether or not a row views it. A managed image has one record per backing template, so the alias fixture's writable view and read-only alias share one identity. Three Windows-state cells share a claim word and remain three backings, because a claim word never identifies storage. Publication validates the layout before any state changes:

- one placement per row and each source index in range;
- each source has non-null bytes, a nonzero size and a power-of-two alignment that its native start satisfies;
- each row lies inside its source, checked without overflow;
- each row's native start and claim word equal its source's start plus the offset, and its source's claim word.

An internal owner whose rows have no layout, or whose layout disagrees with them, receives `FORGE_RT_INTERNAL_ERROR` and nothing changes.

**Legacy borrowed storage.** A host descriptor states only which native range each row lends. Core does not know where the lent storage object begins or ends, or whether two rows lend the same bytes. Each host row and each host stack therefore becomes its own *borrowed external* record covering exactly the lent range, with alignment 1 and the row's claim word. Such a record identifies a lent range, not a storage object. Two rows over the same bytes receive two identities, and neither identity establishes that its bytes are distinct from another record's. Admission, claims and access for host descriptors are unchanged.

**What an identity establishes.** A backing identity names one record, and each record keeps one canonical native byte view. What the record corresponds to depends on its category:

| Backing category | Kind and storage owner | Established identity | Distinct from every other record's bytes |
| --- | --- | --- | --- |
| Runtime-owned private storage | Anonymous private. Occurrence or heap. | An identified native storage object | Yes. Each is its own runtime-owned object. |
| Writable image template | Image template. Occurrence. | The occurrence's private materialized storage | Yes. Each occurrence materializes its own copy. |
| Immutable image template | Image template. Artifact. | The declared immutable native byte range | Not established. Another template, in this or another occurrence, may declare identical or overlapping bytes. |
| Legacy external descriptor | Borrowed external. Host. | The lent native byte range | Not established. Another row or stack may lend identical or overlapping bytes. |

A distinct backing identity is not, by itself, proof that two borrowed native ranges are disjoint. The canonical views of two records can overlap when either record borrows its range. The artifact contract has never required immutable templates to be disjoint, so overlapping templates stay admitted. Nothing deduplicates records by native pointer, merges them by overlap or copies immutable bytes to separate them. Immutable records hold no claim. Realization in MEM.2a.3, future shared-memory work and any compiler optimization must not treat distinct identities as non-aliasing evidence. Disjointness needs a separate fact, such as both records describing runtime-owned storage. The [address-space tests](../tests/unit/runtime_address_space.cpp) register an artifact whose three immutable templates lend one array, twice the identical eight bytes and once an overlapping range, and check that each record keeps its own identity and extent, that every guest name of a shared byte resolves to that byte, that a write is refused on the read-only ceiling, and that retirement leaves the array in place.

**Canonical views and readers.** Each backing has one canonical byte view, its recorded start, and every view reaches its bytes at that start plus its offset. Core readers resolve guest bytes through views: checked copy, validation, boundary reports, write probes, `forge_rt_resolve_process_scalar`, the omitted-page probe and `VirtualProtect` eligibility, which requires writable views of a claimed backing. Each reaches the same native pointer that the row holds, because publication requires the row's start to equal the view's. Descriptor rows remain the ABI. Generated code reads `execution.view.regions`, and Windows state reads its own rows. Core reads rows only during publication, and the [public contract](../runtime/include/forge/runtime.h) keeps them immutable while borrowed, so views and rows cannot disagree. There is no second mutable mapping authority.

**Alignment and congruence.** A record's alignment is the one its storage's type or allocation contract guarantees, never an observed address. An observed address can disprove a declared guarantee but never establishes a stronger one: publication rejects a source whose native start is not a multiple of its declared alignment with `FORGE_RT_INTERNAL_ERROR`, before any claim, identity or record, and storage that happens to be more aligned keeps the alignment its contract declares. Typed storage records `alignof` of its element type, and untyped bytes record 1. No existing storage type guarantees more than 8 bytes. Byte vectors, which hold writable templates, heap blocks and CRT data, guarantee only their element alignment: a replacement `operator new`, such as the one the admission test installs, may return less than a particular allocator happens to. No existing view is therefore congruent by contract, including heap blocks and both views of the alias fixture. Congruence is derived per view, not stored: [`establishesCongruence`](../runtime/src/core/address_space.h) holds when the backing guarantees the 16-byte modulus and the view's guest start minus its offset is a multiple of 16. Its test lends 16-byte-aligned storage both as an object and as bytes. The declared-alignment test offers 2-, 8- and 16-byte declarations for a start at phase 1 modulo 16, and values that are not powers of two. It checks that each is rejected with the records, claims and both identity sequences unchanged, and that a later valid publication receives the identities of a control without the failures. Native placement is unchanged, nothing relies on congruence, the compiler's native-alignment check stays, and [G9](#current-implementation-gaps) stays open for every existing view.

**Alignment-dependent atomic outcomes.** `test_atomic_backing_alignment` in the [process integration test](../tests/integration/test_process.py) qualifies the execution outcome of the atomic lowering's native-alignment check, not only the check's presence. Its [harness](../tests/support/process.cpp) copies the linked artifact for the `stack` fixture's `atomic_readonly` and appends four writable templates. Each is viewed by one row in the final 256 bytes of the image, after every linked row. The generated table finds no row there, so the generated `LOCK CMPXCHG` takes its pointer from `forge_rt_resolve_process_scalar`, which reads views. The row's guest start and backing-relative offset choose the two phases:

| Guest address | Native address | Outcome |
| --- | --- | --- |
| Aligned | Aligned | Stores RDX and returns all ones |
| Aligned | Four bytes past alignment | Unsupported, target unchanged |
| Four bytes past alignment | Aligned | Unsupported, target unchanged |
| Four bytes past alignment | Four bytes past alignment | Unsupported, target unchanged |

The harness reads each native phase from the materialized template rather than assuming one from the allocator. It records the target before and after the run, and prints each successful resolution, so a boundary report cannot pass for the alignment check. Appending rows is a test-only adaptation. The artifact contract requires the entry and its tables to come from one translation, but generated code indexes only the linked rows, and the appended rows reach it only through the runtime resolver that the test examines. The same harness and fixture gave the same four outcomes on [`c132822`](https://github.com/RecastIR/forge/commit/c132822cc94e363bc4d6167fc7e714a1b109095e), before MEM.2a.2. That comparison was run on x86-64 Linux with LLVM 23.1.5, by retargeting the lifted IR to the host, not on the reference ARM64 host. Hosted CI runs it on ARM64 macOS as part of `guest_process`. The compiler's check is unchanged and G9 stays open.

**Transactions.** Publication validates the descriptor and then its layout, checks occupancy, prepares capacity in all three vectors and checks both identity counters, and then claims writable backing. Insertion follows within the prepared capacity and cannot fail. A failure at any reservation leaves the records, both identity sequences and every claim unchanged. The admission test fails the first, second and third reservation of a host entry in turn and compares each retry with a run that had no failure. Managed registration prepares one allocation, one backing and one view for the primary stack, so managed entry stays allocation-free.

**Retirement.** A backing record retires with the allocation whose publication introduced it, and that allocation's views are its only views. Detach, heap free, leave and retirement remove the views, the backing records and the allocation together, without allocating, before the owner releases the storage. A checked copy holds the instance mutex from validation through transfer. A detach therefore waits for the copy, then removes the records before the host frees its buffers. A record or view read from the address space is valid until its next mutation and is not retained across one. There are no leases or epochs.

**Starting point for MEM.2a.3.** Views carry the backing identity and backing-relative offset that realization needs. Realization keyed by backing identity must still allow two borrowed records to name the same native bytes. `PageProtections` stays with `ProcessImage` and remains the authority for page state, and realization stays keyed by guest VA.

**Limits.** Host descriptors keep the legacy boundary above, and immutable templates identify declared ranges rather than storage objects. Allocation-failure coverage remains targeted at the changed mutations. The counted sweep and the reference model were left to [MEM.2a.4](#implemented-transactional-boundary).

### MEM.2a.3 — Authoritative sparse page state

**Status: implemented.** The table records the task as planned. [Implemented page-state boundary](#implemented-page-state-boundary) describes what the runtime now does, and [alias realization](#alias-realization-contract-change) records its one contract change.

**Starting point.** `ProcessImage` owns `PageProtections`: the source section table plus `readOnly` and `privatePages` interval overlays keyed by guest VA. Row ceilings and stack marks hold the rest of the permission state ([G4](#current-implementation-gaps)). Every registered byte is treated as committed, and queries report measured image-header padding as reserved. [Page protection](../runtime/src/core/page_protection.h) · [Image query](../runtime/src/core/image_query.cpp)

| Aspect | Content |
| --- | --- |
| Dependencies | MEM.2a.2. Realization needs backing identities and backing-relative offsets. |
| Owned invariants | The [access rule](#invariants). [Derived state never grants](#invariants). Single owner for commitment and permission. Page state exists only inside an allocation. [Clean reuse](#invariants) of realization state. The [sealed-image contract](#sealed-image-contract). |
| Expected changes | Represent logical commitment and guest permission as sparse sorted runs inside each allocation. Migrate the existing page-protection authority from `ProcessImage` to the address space. Associate write realization with backing identity and the relevant backing-relative range. Queries read the runs. Every currently registered byte is committed, and measured image-header padding stays reserved. Core gets one definition of the guest page size it enforces, and the public header constant keeps its name and value (D-P1). |
| Preserved behavior | Existing guest-visible query and protection behavior: `VirtualQuery` results and coalescing, the admitted `VirtualProtect` transitions between `PAGE_READONLY` and `PAGE_READWRITE` on claimed private non-executable writable PE data, unsupported results elsewhere, first-failing-byte reporting and `PAGE_WRITECOPY` reporting for pristine image data. General VM APIs stay deferred. |
| Contract change to resolve | Today realization is keyed by guest VA, so two aliases of the same bytes can report different private state. Keyed by backing, every alias of a written page reports the same state. Nothing changes for a backing with one view. For aliased writable backings, the task inventories each existing expectation that would change and establishes which behavior is authoritative. An expectation changes only as a reviewed contract change, never to obtain a passing result. |
| Non-goals | No reserve, commit, decommit or release operation. No new protection transition. No guard or copy-on-write behavior. No Win32 adapter. No cache. No change to stack marks, which remain execution-safety metadata. |
| Exit evidence | 1. Existing query, protection and admission tests pass, with only the reviewed alias-realization changes, if any. 2. `ProcessImage` owns no protection or realization state. 3. Run tests: a uniform allocation has one run, runs never extend outside their allocation, and splitting or merging homogeneous runs changes no observation. 4. Realization agrees across the views of one backing, and permissions stay per view. 5. A failed protection update leaves runs, realization and the mapping revision unchanged when allocations are rejected. 6. Query results do not depend on host layout, checked with the same trace at several guest bases. 7. A sanitizer run exercises the query, protection and write-realization paths. |

#### Implemented page-state boundary

**Current (MEM.2a.3).** It started from `main` at [`9f19919`](https://github.com/RecastIR/forge/commit/9f19919e39b1c236339aaa8182a42477f34cd2a6). [Address space](../runtime/src/core/address_space.h) · [Runs and realization](../runtime/src/core/address_space.cpp) · [Initial state and protection](../runtime/src/core/page_protection.cpp) · [Image query](../runtime/src/core/image_query.cpp) · [Checked access](../runtime/src/core/guest_memory.cpp) · [Page-state tests](../tests/unit/runtime_page_state.cpp) · [Alias regression](../tests/unit/runtime_page_protection.cpp) · [Allocation-failure tests](../tests/unit/runtime_process_admission.cpp)

**Ownership.** The address space is the only writer of three more sorted vectors: page-state runs, realized backing ranges and realized omitted pages. `ProcessImage` keeps only immutable source facts. `PageProtections`, with its `readOnly` and `privatePages` overlays, no longer exists.

| Fact | Owner and record | Written by | Read by |
| --- | --- | --- | --- |
| Commitment and guest permission of each byte | Address space: `PageRun` | Publication, which sets the initial state; `assignPages`, for `VirtualProtect`; removal | Checked copies, the scalar resolver, write probes, boundary reports, `VirtualQuery`, `VirtualProtect` |
| Backing bytes that an applicable write or write probe realized, as logical private-image state | Address space: `RealizedRange`, a backing identity and inclusive backing-relative offsets | `publishRealization`; removal | `VirtualQuery`, `VirtualProtect` old protection |
| Committed image pages without backing that a write probe realized | Address space: `OmittedRealization`, an allocation identity and page-aligned guest VAs | `publishRealization`; removal | `VirtualQuery`, `VirtualProtect` old protection |
| Section extents and attributes, measured header extent, loader-write pages | `ProcessImage`: `ImagePageFacts`, immutable after registration and borrowed through `Allocation::facts` | Registration | Initial state, query geometry, loader uncertainty, `VirtualProtect` eligibility |
| Permission ceiling of each lent byte | Its view | Publication | Every access path |
| Protected return slots and byte origins | Stack marks of the thread | Unchanged | Unchanged |

Allocations, backings, views, page state, realization and execution-safety metadata remain separate records, and none derives its authority from another. Core still depends on no compatibility code: Win32 maps `PAGE_*` values, rounding and errors onto core page intervals and states.

**Runs.** A `PageState` is a commitment, `Unknown`, `Reserved` or `Committed`, and a set of guest permissions. One vector, sorted by guest VA, holds every `PageRun`, and each run names its allocation.

- The runs of an allocation are contiguous in the vector and partition its extent exactly. Boundaries are byte-exact. A heap or parameter block that shares a guest page with another allocation has state for its own bytes only. Nothing is rounded outward.
- Adjacent runs of one allocation differ in state, so a uniform allocation has one run. Runs of different allocations never merge, even with equal state.
- An access is admitted only where the run is committed, its permissions include the access and the view's ceiling includes it. Bytes that a view lends but that no source protection describes are committed with *unrestricted* permissions, R, W and X, so the ceiling alone governs them. Unrestricted permissions grant nothing that a view does not.
- `Unknown` means that no source establishes the Windows state. It is distinct from reserved and from committed, and a query reports it as unsupported.
- Removal erases the allocation's runs, and retirement clears them all. A later allocation at the same VAs starts from its own initial state.

**Initial state.** Publication derives the runs from source facts and rows, in a counting pass before any claim and an emitting pass within prepared capacity.

| Bytes | Initial state |
| --- | --- |
| Managed image, v6 header page | Committed, R. Further bytes before the first section are `Unknown`, because v6 cannot tell header pages from padding. |
| Managed image, v7 and v8 headers | Committed, R, through the page-rounded `SizeOfHeaders`. The measured padding up to the first section is `Reserved`, with no permissions. |
| Managed image whose first section starts within the first page | `Unknown` before that section. |
| Section | Committed, with the section's R, W and X attributes, from its RVA through its page-rounded end, bounded by the next section and the image. A committed page may lack byte mappings: its bytes were omitted from the artifact, not decommitted. |
| Bytes between sections that no source describes | `Unknown`, except bytes that a row lends, which are committed and unrestricted. |
| Host-registered image, heap block, parameter and CRT storage, stack | Committed and unrestricted where a row lends bytes, and `Unknown` elsewhere. One view covering the allocation gives one run. |
| Imported-function address range | One `Unknown` run. No backing and no view are fabricated. |

A row on `Reserved` bytes contradicts its own descriptor. Admission rejects it with `FORGE_RT_INTERNAL_ERROR` before any claim, identity or record. Registration already rejects such rows, so this is a defect check. Query support still comes from source geometry: a fixed-protection section, an unaligned or overlapping section, or a header extent that the descriptor version cannot establish reports unsupported, whatever its run holds.

**Guest page geometry.** Core enforces one guest page size, `guestPageSize` in the [address space header](../runtime/src/core/address_space.h). It is defined as `FORGE_RT_GUEST_PAGE_SIZE`, 4096, and is never derived from the host page size. Core and the Win32 `VirtualProtect` adapter use it. The compiler and the stack geometry keep their existing constants ([G3](#current-implementation-gaps), D-P1).

**Access validation.** `AddressSpace::deniedAccess` returns the first byte whose run is missing, is not committed or lacks the access. Checked copies and their boundary reports, the scalar resolver, write probes and the `VirtualProtect` output check use it together with view ceilings and stack marks. Previously only writes to managed image bytes consulted the read-only overlay. Reads now consult the runs too, which changes no read outcome. Registration requires each row of an image with page metadata to lie within a section and its attributes, or within the read-only headers, and every other lent byte is unrestricted.

**Protection changes.** `queryProtection` reads the state of the first requested page. A run that denies writes reports `PAGE_READONLY`. A realized page reports `PAGE_READWRITE`. Otherwise a page that loader writes may have made private is unsupported, and a pristine page reports `PAGE_WRITECOPY`. `assignPages` gives whole guest pages of one allocation a single committed state, R or RW. It replaces the covered runs with at most three coalesced runs, so a change adds at most two records, and restoring the original access merges the runs back. Eligibility is unchanged: complete pages of private, non-executable writable PE data, backed throughout by writable views of claimed storage.

**Backing-relative realization.** Realization is logical private-image state that an applicable write or write-probe effect establishes for backing bytes. It does not say that native contents changed. An admitted write probe, a write of the existing value, a scalar write resolution that a later atomic-alignment check reports unsupported, and a Windows service that fails after a successful output probe all realize bytes. Realization is not dirty tracking, physical copy-on-write, commitment or residency, and it does not record that a machine store completed. The scalar resolver publishes it when it resolves the write, before the generated store.

1. A write or a write probe through a writable view realizes, for each guest page it touches, the backing bytes that this view places on that page. Only that view's backing changes. Another backing on the same guest page is unaffected.
2. A page of a managed image is private when one of its writable views places a realized backing byte on it, or when it is a realized omitted page. A private page reports `PAGE_READWRITE`.
3. Permissions stay per run and per view. A page whose run is R or RX reports that protection first. A read-only view never makes a page private. Realization never widens access.
4. Realization does not propagate. A page becomes private only through bytes that its own views place, and observing a page realizes nothing.
5. Ranges coalesce within one backing and never merge across backings. They leave with the allocation whose publication introduced their backing.

Where each backing byte has one guest VA, this agrees with the previous overlay keyed by guest VA: a page is private exactly when a write touched it. Every compiled artifact has that shape. The compiler's rows of one backing translate guest VAs to offsets by one constant, and import slots are read-only rows of their own backing. The [alias contract change](#alias-realization-contract-change) covers views that place the same bytes at different VAs.

**Omitted pages.** A committed image page can have no byte mapping. A `VirtualQuery` output probe beyond the 48 result bytes can still reach it, and Windows makes such a page private. Core records it as an `OmittedRealization` of page-aligned guest VAs in one allocation. It lends no bytes, adds no view or backing and grants no access. A probe that crosses from a materialized page to an omitted one realizes the materialized part through its view and the omitted part by page. The probe's pending realization is visible to the query that follows it.

**Sparse queries.** A query derives a private stretch from interval boundaries. For one page it takes the furthest realized omitted range on that page, and for each writable view on the page the furthest realized backing range that the view places there, projected back through the view and rounded to its page end. Published and pending entries both count. Every page up to that end is private, because one view lends contiguous realized bytes to each, so the stretch continues from the next page. The projection clips the realized range to the bytes the view places before rounding, so a partial or noncongruent alias becomes private only on the pages its realized bytes reach. Adjacent or overlapping contributions of different views, backings, and published or pending entries join, because each step starts on the page after the previous reach. The stretch ends at the first page that no contribution reaches. The steps grow with the realization records and views the stretch crosses, not with its guest pages. The stretch stays within the run, source geometry and allocation that the query already bounds it by, so permission, commitment, unsupported geometry and loader-write uncertainty end it exactly as before. Read-only and execute-read runs report first, so realization never widens them. A pristine stretch ends before the first realized byte of a writable view or the first realized omitted page. Nothing caches the derived extents, and a query changes no record.

**Transactions.** Every mutation validates, then stages, prepares capacity, and finally publishes without allocating. Validation allocates nothing, so a guest fault or unsupported result that validation can establish takes precedence over a resource failure of later staging.

| Operation | Validation | Staging and preparation | Publication, `noexcept` |
| --- | --- | --- | --- |
| Image or stack publication | Descriptor, layout and occupancy checks. A counting pass sizes the initial runs and rejects contradictions. | Capacity for allocations, backings, views and runs. Identity checks. | Claims, then records and runs |
| Checked copy, multi-output service | Preflight of every byte of every output | Each write's realization, then realization capacity for every staged entry of the operation | Realization, then the byte transfer |
| Scalar resolver write | Resolution and access check | Realization and its capacity | Realization, then the returned pointer |
| `VirtualProtect` | Arguments and output admission, the zero-size and range checks, then, since MEM.2a.4, `queryProtection` with the output's pending realization | The output's realization, two run slots and the output's realization capacity | Output realization, old-protection store, `assignPages` |
| `VirtualQuery` | A probe traversal that only classifies, then, since MEM.2a.4, the target description, which reads the pending probe, and admission of the 48 result bytes | The probed realization and realization capacity | Realization, then the 48 result bytes |

- A staged entry names its backing or allocation only by identity and borrows no record, so it stays valid across unrelated mutations. Publication skips an entry whose backing or allocation has retired. Identities are never recycled.
- Each staged entry adds at most one record however entries merge, so one slot per entry suffices.
- Preparation reallocates only the vectors that publication writes, and nothing holds a pointer into them across it. A checked copy's cursor and the scalar resolver's segment borrow allocations and views, which preparation leaves in place.
- No mapping revision exists, and none is added, because no cache or proof consumes page state yet. A failed update therefore leaves the runs, realization and guest bytes unchanged.
- Windows realizes a probed output page on two failing paths: a zero-size `VirtualProtect`, and a `VirtualQuery` whose output probe or target fails after a successful probe prefix. Each prepares and publishes only that realization before reporting the error. A resource failure while preparing it is an internal failure instead: it publishes nothing and leaves the result and last error unchanged.
- A `VirtualQuery` result that discards the probed prefix is decided by allocation-free validation before the prefix is staged: an unsupported page start of the probe, an unsupported byte inside the 48 result bytes, which the page-start probe does not sample, or a target outside every describable image. Only published allocations decide that last result, so no realization can change it. A `VirtualProtect` range rejection likewise precedes staging of the output.
- **Precedence gap, closed by [MEM.2a.4](#validation-precedence).** Two results depend on the staged realization itself: the `VirtualQuery` target description and the `VirtualProtect` previous protection, where realization can resolve loader-write uncertainty. Where those report unsupported and allocation fails while staging, the call reports `FORGE_RT_RESOURCE_EXHAUSTED`, while `9f19919`, whose probe interval did not allocate, reported unsupported. A guest fault in the result bytes outside a describable image page, with a target inside an image, follows that target's description and is displaced in the same way. It is reachable: a heap block that ends within the page directly below an image's writable first page, queried with a length that carries the probe onto that page. Both outcomes publish nothing. Preserving that precedence without allocation needs either an allocation-free staged representation or a second query that derives probe realization implicitly, so it is an acceptance requirement of [MEM.2a.4](#mem2a4--transactional-publication-and-resource-accounting). MEM.2a.4 reads the realization pending from the classified traversal without allocating, and both adapters decide these results before staging.

**Failure coverage.** The [admission tests](../tests/unit/runtime_process_admission.cpp) exercise these allocation paths:

- **Realization staging and capacity.** Each bookkeeping allocation in turn of a `VirtualProtect` call whose output lies on a pristine image page. An earlier successful protection call in the same occurrence may already have grown the runs, so this sweep does not establish that it reaches run growth. Every failure reports `FORGE_RT_RESOURCE_EXHAUSTED`, consumes the injected failure, and leaves the result, the output DWORD, the realized ranges and the page states unchanged. The next attempt succeeds.
- **Page-run capacity in `prepareAssignment`.** A fresh 64-page occurrence protects alternate pages until the runs leave fewer than two free slots, which a test-only read of the run capacity confirms without assuming a growth factor. The output DWORD is on the stack, so the call stages no realization, and the only allocation of an uninjected call is the growth of the runs. With the first allocation failed, the call reports `FORGE_RT_RESOURCE_EXHAUSTED` and consumes the failure. It leaves the result sentinel, last error, the output DWORD and its stack marks, the runs, write permission, realization, allocations, backings and views unchanged. Run capacity is not part of that contract and is not compared. The retry makes exactly one allocation, grows the runs, returns 1 and stores `PAGE_WRITECOPY`. The writable run around the page splits into three, with the page read-only between writable neighbours, and every other run and record is unchanged. Moving the preparation after the DWORD store fails the test.
- **Host-entry admission** fails four reservations in turn, one more for runs, and each failure leaves no runs behind. A contradictory row is rejected with nothing published.

The same tests register an image with a writable page, a read-only page, a page materialized only in its second half, a committed page without a row, a pristine writable page and a sealed read-only byte. With every allocation rejected:

- a checked write from the writable page into the read-only page, `__getmainargs` with `argv` on the writable page and the environment output on the read-only page, and two `VirtualQuery` output probes whose pristine prefix meets an unsupported output page each report the result of an ordinary call, including the first failing VA and the reason, and change no byte, run or realization;
- a `VirtualQuery` whose first output byte lies on a writable row that ends 32 bytes before its page end reports unsupported, as an ordinary call does, although its result bytes fault only past the probed byte. The header-page target is described the same with or without the staged probe, and the target on the probed page is supported either way. The fault output, result and last error are unchanged. A query whose result lies inside that row still reports `FORGE_RT_RESOURCE_EXHAUSTED`, and without rejection it succeeds and realizes only the row's bytes;
- a `VirtualQuery` whose output is a heap block ending 32 bytes before the page below an image's writable first page, with a length that probes that page, reports unsupported for a heap target, as an ordinary call does, before staging the probe. With an image target an ordinary call reports the output fault. Under rejection it reported either that fault or `FORGE_RT_RESOURCE_EXHAUSTED`, the gap above, and changed nothing. Since MEM.2a.4 it requires the fault;
- a fully accessible write still reports `FORGE_RT_RESOURCE_EXHAUSTED`, and its retry realizes exactly the bytes its view places on the page.

Ported to `9f19919` with the realization checks removed, the three precedence cases pass. Against the MEM.2a.3 head before this correction, `71f1131`, each fails under rejection with `FORGE_RT_RESOURCE_EXHAUSTED`. The result-byte case also failed that way after `1551502`, which staged the probe before deciding the result bytes. Ported to `9f19919` with only public observations, the result-byte case and its supported and exhausted follow-ups give the results the tests require. On the heap-output layout, `9f19919` reported unsupported for the heap target and the output fault for the image target, with and without rejection. Before the target check moved ahead of staging, the heap target reported `FORGE_RT_RESOURCE_EXHAUSTED` under rejection.

Systematic sweeps of every allocation point and native acquisition of each transaction kind, comparison with a reference model, versioned traces and commitment accounting were left to MEM.2a.4, which [adds them](#implemented-transactional-boundary).

A `VirtualQuery` through the public service probes from the materialized half page into the page without a row. One call realizes exactly the bytes the partial row places on its page and the omitted page, and its own result describes both pages as one `PAGE_READWRITE` region of two pages. No backing or view is added, the pristine page stays pristine, and the omitted bytes still fault. An invalid target after the same probes publishes the same realization, returns zero and sets error 87. Each of the seven allocations of the successful call is failed in turn, each in a fresh occurrence, so that capacity retained by an earlier attempt cannot bypass a later point. Each reports `FORGE_RT_RESOURCE_EXHAUSTED` and leaves the result, the output bytes, last error, runs, realization, allocations, backings and views unchanged. The sweep ends exactly one ordinal after the allocation count of an uninjected call.

**Tests.** The [page-state tests](../tests/unit/runtime_page_state.cpp) check the partition invariants after each publication, assignment and removal, and cover:

- initial runs for headers, measured padding, rounded section tails, holes and lent bytes inside holes, and one run for a uniform 64-page allocation;
- byte-exact runs of two sub-page allocations on one guest page, where protection stays unsupported;
- splitting and merging by assignment back to the initial runs, with equal neighbours of different allocations kept apart;
- partial and noncongruent aliases at guest bases `0x10000`, `0x140000000`, `0x123457000` and `0x7ffffffe0000`, with identical results at each;
- two backings on one guest page, which realize independently;
- a probe across materialized and omitted pages;
- private stretches at 32 pages and at 3.75 GiB with the same records: a realized range with pristine gaps, an interior query, repeated queries and a read-only run; a realized omitted interval, staged and then published; and a materialized first page followed by an omitted tail. A step is one evaluation of a page's privacy in a test-only copy of the query. Every query takes at most three steps, the same at both extents, while the per-page walk of `71f1131` takes 983,040 for the whole 3.75 GiB region. Repeated and staged queries change no record;
- an execute-read section aliasing realized bytes, which stays execute-read and ends the writable stretch before it;
- adjacent coverage from two backings, published and staged ranges of one backing that abut, half-page and congruent aliases, and a loader-write section that realization resolves only where it covers every page;
- release, stale staged entries, reuse of the same VAs with a new identity, and retirement;
- a stack, whose runs leave with it and which realizes nothing.

Through the public service, the [query tests](../tests/unit/runtime_memory_query.cpp) register a 256 MiB writable section whose first page alone has a row. One `VirtualQuery` with its output on that page and a length covering the section realizes the page and one omitted interval through the section end. Later queries with a 48-byte stack output at the first, middle and last page report `PAGE_READWRITE` through the section end and leave both realization records unchanged.

**Limits.** Allocation-failure coverage targets the changed mutations. The counted sweep, the reference model and the versioned traces were left to [MEM.2a.4](#implemented-transactional-boundary). No reserve, commit, decommit or release operation exists, and stack marks are unchanged.

#### Alias realization contract change

**Contract.** Realization belongs to backing bytes, not to guest VAs. A page reports `PAGE_READWRITE` when one of its writable views places backing bytes that any view's write has realized. Previously a write recorded only the guest VAs it touched, so a writable alias of written bytes still reported `PAGE_WRITECOPY`. Permissions do not change: a read-only alias reports its run's protection and cannot be written. This is the only intended guest-visible change in MEM.2a.3. It applies the established rule that contents and dirty state belong to the backing ([research §9.3](research/guest-memory-investigation.md#93-cow-aliases-and-metadata-ownership)) and closes the alias part of [G4](#current-implementation-gaps).

**Why the backing is authoritative.** No Windows observation decides this case: a Windows image does not map one section page at two VAs. The alias exists only in Forge descriptors, where both views share native storage, so a write through one is read back through the other. Reporting the other view's page as pristine contradicts the bytes that view returns.

**Inventory.** Each existing fixture with aliased backing was checked.

| Fixture | Aliases | Effect |
| --- | --- | --- |
| Compiled PE artifacts, emitted by [image memory](../compiler/src/lift/image_memory.cpp) and used by the integration and differential tests | None at different VAs. Rows of one backing share one VA-to-offset translation, and import slots are read-only rows of their own backing. | None |
| The page-protection sequence in [`runtime_page_protection.cpp`](../tests/unit/runtime_page_protection.cpp) | A writable view of a two-page backing and a writable alias of its first page | None. Its existing expectations pass unmodified. |
| The managed-process fixture in [`runtime_process.cpp`](../tests/unit/runtime_process.cpp) | A writable view and a read-only alias of one four-byte backing | None. Version 1 carries no page metadata, so nothing realizes or queries it. |

**Before and after.** A program using only the public process ABI registered the page-protection layout: one RW section of four pages, a two-page backing viewed read-write at the image base, and a writable alias of the backing's first page at base + 2 pages. Scenario C makes the base view read-only. The program ran against `9f19919` and against this change, built on x86-64 Linux with LLVM 23.1.5. Each value is the protection that `VirtualQuery` reports, or the old protection that `VirtualProtect` stores.

| Scenario | Observation | Before, `9f19919` | After |
| --- | --- | --- | --- |
| A. Write through the alias | Query of base page 0 | 8, region 0x2000 | 4, region 0x1000 |
| | Query of page 1 and of the alias | 8 and 4 | 8 and 4 |
| | Old protection when page 0, then page 1, becomes read-only | 8, then 8 | 4, then 8 |
| B. `VirtualProtect` of page 1, output on the alias page | Query of base page 0 | 8 | 4 |
| C. Read-only base view, write through the alias | Query of base page 0 and of the alias | 8, region 0x2000, and 4 | 8, region 0x2000, and 4 |
| D. Write through base page 0 | Query of base page 0 | 4 | 4 |
| | Query of the alias | 8, region 0x2000 | 4, region 0x1000 |

The [alias regression](../tests/unit/runtime_page_protection.cpp) asserts scenarios A, B and D and the read-only case. Built against `9f19919`, it fails at its first changed expectation, where base page 0 reports 8 instead of 4. It passes after the change.

### MEM.2a.4 — Transactional publication and resource accounting

**Status: implemented.** The table records the task as planned, except for the bounded decision, which the implementation amended. [Implemented transactional boundary](#implemented-transactional-boundary) describes what the runtime and its qualification now do, including the MEM.2a.4a completion of the qualification.

**Starting point.** The compiler and the CRT each enforce their own limits, and neither is a guest commit budget. The [admission tests](../tests/unit/runtime_process_admission.cpp) reject allocations with a switch, not with a counted sweep. No reference model exists outside the research harness. [Commitment accounting](#commitment-accounting-and-resource-failure)

| Aspect | Content |
| --- | --- |
| Dependencies | MEM.2a.1, MEM.2a.2 and MEM.2a.3. |
| Owned invariants | Every rule of the [mutation transaction contract](#mutation-transaction-contract). [Outcome separation](#invariants). [Clean reuse](#invariants). [Determinism](#invariants). Commitment accounting that is independent of host residency. |
| Expected changes | Establish explicit commitment accounting: a guest commit budget for each process, charged at publication and released at release, kept apart from the retained-backing and host-residency accounts. The CRT heap budget stays CRT policy and is also charged. Qualify transactional mutation and rollback for every mutation of MEM.2a.1 to MEM.2a.3. Introduce deterministic failure injection for native acquisition and for bookkeeping allocation. Complete the independent reference model and the versioned operation traces. Verify clean reuse and retirement. |
| Bounded decision | The budget needs an initial ceiling. The task selects one that admits everything the existing compiler and CRT limits admit, so no input that is accepted today newly fails. The ceiling is a named enforcement parameter. It is not claimed to match a Windows commit limit. **Amended:** no finite ceiling admits every hand-made descriptor accepted before MEM.2a.4, so the ceiling admits every compiler-emitted artifact and every CRT workload instead. See [the commit ceiling](#commit-ceiling). |
| Preserved behavior | The compiler image limits and the CRT heap limit remain separate limits with their current values. Result kinds and statuses are unchanged. |
| Non-goals | No general VM API. No host VM call. No new result kind and no ABI change. No performance gate. No concurrent schedule test. The injection seam changes no production behavior. |
| Exit evidence | 1. A counted sweep fails every allocation point and every native acquisition of each transaction kind. After each failure the state equals the previous state by comparison with the reference model, the retried operation succeeds and teardown leaves no acquisition. 2. A sweep with nothing to inject fails. 3. Planted defects are detected: partial publication, a recycled identity and stale state after reuse. 4. The reference model shares no index, run or resolution code with the implementation. 5. Versioned traces run on the model and the runtime at several guest bases, and property-based sequences record their seeds and shrink. 6. Accounting: charges return to zero at retirement, a failed transaction charges nothing, and a test ceiling that is too low rejects the transaction in validation with nothing changed. 7. A reused allocation or page inherits no realization, origin or protected-return state. 8. A sanitizer run reports the components both instrumented and exercised. 9. Validation precedence under resource failure: an unsupported `VirtualQuery` target description or `VirtualProtect` previous protection that depends on staged realization, and a `VirtualQuery` result-byte fault reported after an image target's description, keep their `9f19919` results when staging cannot allocate ([remaining gap](#implemented-page-state-boundary)). |

#### Implemented transactional boundary

**Current (MEM.2a.4).** It started from `main` at [`b2a44e5`](https://github.com/RecastIR/forge/commit/b2a44e51a89b0093dcbe1584e7ca401eb0993846). The address space keeps a commitment account checked against a named ceiling. `VirtualQuery` and `VirtualProtect` decide every result that discards realization before staging it. Each mutation of MEM.2a.1 to MEM.2a.3 is qualified with counted allocation-failure sweeps, an independent reference model, versioned traces and seeded property sequences. The task adds no public ABI, result kind, host VM call or production injection seam.

**Completion (MEM.2a.4a).** It started from [`b25805a`](https://github.com/RecastIR/forge/commit/b25805ada3a2a37be56b3ff0f17fee9c2792659d). The service sweeps now compare the complete observable state of the occurrence, and an independent check establishes each reference success. The trace oracle distinguishes every outcome the memory services report. Standard-handle capture is qualified at every position. The parameter charge is bounded by the enforced input limits, which justifies the ceiling. No production code changed. [Account and admission](../runtime/src/core/address_space.cpp) · [Ceiling](../runtime/src/core/process_image.h) · [Pending realization](../runtime/src/core/realization_replay.cpp) · [Commitment tests](../tests/unit/runtime_commitment.cpp) · [Qualification](../tests/unit/runtime_memory_qualification.cpp) · [Service state](../tests/unit/runtime_service_state.h) · [Reference model](../tests/support/memory_model.h) · [Trace corpus](../tests/unit/memory_traces/)

##### Transaction inventory

Each row is one transaction that changes authoritative memory state. Validation allocates nothing in every row. *Ordinals* counts the allocation attempts of one uninjected call in the qualification fixture, and *native* counts the attempts whose block holds a runtime-owned backing that the call published. The standard library's small-string capacity changes the counts: they were measured with libc++, and libstdc++ makes 46 attempts for registration with the same 10 native. Each sweep counts its N at run time. Accounting is described [below](#commitment-account).

| Transaction | Validation | Preparation and acquisition | Publication, `noexcept` | Failure result and rollback | Account | Ordinals (native) |
| --- | --- | --- | --- | --- | --- | --- |
| Managed registration, `forge_rt_process_register` and `forge_rt_process_register_with_startup` | Descriptor version and tables, layout, rows against sections, slots and imports. The image's charge, then the stack slot's, against the ceiling. | The occurrence block, which holds the primary stack and Windows state. Three standard-handle duplicates when an import uses the standard streams. Writable template copies, parameter strings, CRT stream storage, record capacity for each publication. | Image, parameters, CRT streams, imported-function range and data slots, each through the address space into an occurrence that nothing else observes | `FORGE_RT_RESOURCE_EXHAUSTED`. The unpublished occurrence retires whole, releasing every acquisition and descriptor, and the handle stays retryable. A retry starts a fresh address space whose identities restart at one. | Charges committed image, parameter and stream bytes. Checks the stack's charge. | 44 (10) |
| Managed entry | None after registration | None. The stack bytes are in the occurrence block, and registration reserved capacity. | Stack allocation, backing, view and run | Infallible after admission | Charges the 4 KiB stack | 0 |
| Host registration, `forge_rt_register_image` | Rows, layout and occupancy | Record capacity | Claims, then records and runs | `FORGE_RT_RESOURCE_EXHAUSTED`. Nothing is claimed or published, and the retry succeeds. | Charges lent bytes. The ceiling is unenforced. | 4 (0) |
| Host entry, `forge_rt_enter` | Thread, busy invocation, then an invocation token | Capacity for the image, if not attached, and the stack | Image, stack and invocation | `FORGE_RT_RESOURCE_EXHAUSTED`. Nothing is published, and the issued token is never reused. | Charges the stack and any newly published image bytes | 4 (0) |
| Host leave and detach, `forge_rt_leave` and `forge_rt_detach_image` | Ownership and busy state | None | Removal of the stack or image | Infallible after admission. A successful writable claim stays consumed. | Returns the removed charge | 0 |
| Heap allocation: `malloc`, `calloc` and `__getmainargs` argument vectors | CRT budget, VA placement, then the ceiling | Block storage, then record capacity | Allocation, backing, view and run, then the placement hint | NULL with `ENOMEM` for storage, bookkeeping, VA and ceiling refusals. The block is released and the hint kept. An identity space with no identity left reports `FORGE_RT_RESOURCE_EXHAUSTED`. | Charges the block's bytes | 3 (1) |
| Heap free | A live block start | None | Removal, then release of the storage | Infallible after admission. Another address is an invalid argument and changes nothing. | Returns the block's charge | 0 |
| Checked copy and multi-output services: `memcpy`, `GetStartupInfoA`, `GetStartupInfoW`, `InitializeCriticalSection`, `__getmainargs` | Preflight of every byte of every output | Each output's realization and its capacity, and service state such as the critical-section record or the argument vector | Realization, then the bytes | `FORGE_RT_RESOURCE_EXHAUSTED` with no byte, realization, last error or Windows state changed. `__getmainargs` maps a failed argument vector to -1 with `ENOMEM` and no output. | None | 3, 4, 4, 3 and 6 (1) |
| Checked read and `DeleteCriticalSection` | Access, or a live critical section | None | None, or removal of the critical section | Infallible after admission | None | 0 |
| Scalar write resolution, `forge_rt_resolve_process_scalar` | Resolution and access | Realization and its capacity | Realization, then the returned pointer | A null pointer with a terminal `FORGE_RT_RESOURCE_EXHAUSTED` diagnostic | None | 2 |
| `VirtualProtect` | Arguments, output admission, the zero-size and range checks, then `queryProtection` with the output's pending realization: every unsupported result | The output's realization and two run slots | Output realization, the old-protection store, `assignPages` | `FORGE_RT_RESOURCE_EXHAUSTED`, publishing nothing | None. Assignment keeps commitment, which it asserts. | 2, and 1 for run growth |
| `VirtualQuery` | The classifying probe, the target, its description with the pending probe, and the result bytes | Probe and result realization and their capacity | Realization, then the 48 result bytes | `FORGE_RT_RESOURCE_EXHAUSTED`, publishing nothing | None | 7 for a mixed omitted probe |
| CRT stream buffer, at the first write to a stream | Stream state and the guest bytes | Buffer storage and record capacity | CRT stream storage allocation | `FORGE_RT_RESOURCE_EXHAUSTED`, with last error unchanged | Charges the buffer | 1 (1) |
| Sparse reservation, core `reserve`, since MEM.2b.1 | Size, base alignment, envelope, occupancy or first fit, then the host page | Record capacity and identities, an owner slot, then one host mapping | Allocation, backing, view and run, then the owner | `FORGE_RT_RESOURCE_EXHAUSTED` for bookkeeping, identity and host-mapping exhaustion, `FORGE_RT_INTERNAL_ERROR` for another host refusal. Nothing is published and the mapping is returned. | None | 2 (1 host mapping) |
| Reservation release, core `releaseReservation`, since MEM.2b.1 | The exact base of a reservation | None | Removal, then the mapping's return | Infallible after admission, except that a refused `munmap` reports `FORGE_RT_INTERNAL_ERROR` with the records removed and the range abandoned | None | 0 |
| Retirement, `forge_rt_process_destroy` | None | None | Every record cleared, then every owned mapping returned | Infallible, except that a refused return is reported by close and destroy ([MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing)) | Returns to zero | 0 |

Failures fall into three classes.

- **Internal failure.** Preparation or acquisition reports `FORGE_RT_RESOURCE_EXHAUSTED`. The records, identities, claims, account, guest bytes, results, last error and CRT `errno` are unchanged, and every native acquisition of the attempt, block or descriptor, is released before the call returns. A managed service reports it as a run failure.
- **Windows failure with intended side effects.** The CRT heap returns NULL with `ENOMEM`, including for a request the ceiling refuses, and `__getmainargs` returns -1 with `ENOMEM`. A `VirtualQuery` whose output probe fails after a successful prefix, or whose target is invalid after a full probe, publishes the probed realization. A zero-size `VirtualProtect` realizes its output, and a range rejection after the output probe stores `PAGE_NOACCESS`. Each prepares that side effect first, so its own preparation fails as an internal failure.
- **Infallible after admission.** Managed entry, host leave and detach, heap free, `DeleteCriticalSection`, checked reads and retirement. Removal erases from vectors without growing them, retirement clears them, a read stages nothing, and managed entry publishes into capacity and within a charge that registration checked. Their sweeps require zero allocations.

**Observations.** None of these is a defect in the supported scope.

- Host entry issues its invocation token before publishing the image and stack. A publication failure consumes the token without activating an invocation. Tokens are opaque, are never reused and are not memory state, so the next entry succeeds with a later token.
- Managed registration writes CRT data-slot values into the occurrence's private backing before it checks the stack slot, which can still fail. The occurrence is unpublished until registration returns, so a failure discards those bytes with it, and a retry materializes fresh templates. Registration is one transaction at the process handle.
- `__getmainargs` prepares output realization capacity under one instance lock, reads `__initenv` through the checked interface, then allocates the argument vector and publishes under the next lock. Capacity is never released, and staged entries name identities only, which publication skips once retired. Under single managed execution only this service's thread can mutate the process between the two locks.

##### Commitment account

The address space keeps `committed()`, the committed guest bytes of every live allocation. It is derived state: it always equals the bytes of the committed page-state runs, and it exists so that validation checks a charge in constant time. [Address space](../runtime/src/core/address_space.h)

- Charges are byte-exact, like the runs. A heap or parameter block that shares a guest page with another allocation is charged for its own bytes. These blocks are not Windows reservations, and rounding them would charge one page several times.
- `Reserved` header padding and `Unknown` bytes, including the imported-function range, charge nothing. Committed pages without byte mappings are charged: commitment promises contents, not materialization.
- The account follows page state, never views or backings. Several views or backings on one committed page charge it once. An alias at another guest range is charged because that range is itself committed.
- Publication sums the charge in the counting pass that sizes the runs, and the image and stack charges with a checked addition. It refuses a charge above the ceiling's remaining bytes after that pass and before preparing capacity, consuming an identity or claiming storage. The refusal is `FORGE_RT_RESOURCE_EXHAUSTED` with nothing changed.
- Removal subtracts the charge of the runs it erases, and retirement returns the account to zero. Realization never charges. `assignPages` changes only the permissions of committed pages.
- Disjoint allocations reach 2^64 committed bytes only when every VA, zero included, is committed, which no real lent storage can back. The account refuses that charge even when unenforced.
- Retained backing ([D-P7](#initial-backing-strategy)) does not exist until MEM.2b adds decommit, and host residency is never observed. The CRT heap budget stays CRT policy. Its 256-byte charge per block is not guest commitment.

##### Commit ceiling

A managed occurrence applies `processCommitLimit`, 2^34 bytes (16 GiB), to its fresh address space before the first publication. It is an enforcement parameter, not a Windows commit limit. Function-level host instances keep the account without a ceiling: they are not guest processes, and host-lent rows have no contract bound. [Ceiling](../runtime/src/core/process_image.h)

| Committed by | Bound |
| --- | --- |
| A v6 image with sections, or any v7 or v8 image | Below 2^33 + 4 KiB. Rows lie in the headers or in sections, whose 32-bit RVA and size end below 2^33. |
| A compiler-emitted image | Below its PE `SizeOfImage`, which is below 2^32. The compiler also limits lent bytes to 288 MiB. |
| The CRT heap, argument vectors included | Below 64 MiB, the CRT budget |
| The primary stack | 4 KiB |
| CRT stream storage | 4,240 bytes at registration: three 48-byte stream records and the 4 KiB stdin buffer. At most two 4 KiB output buffers follow, for stdout and stderr, because writes to stdin are rejected. 12,432 bytes in all. |
| The imported-function range | Nothing |
| Process parameters | At most 2,326,641 bytes, derived below |

**Process parameters.** Registration lends one row for each Windows-state object and charges those rows. The reserved 64 KiB TEB hole and the alignment between rows lend nothing. Registration enforces a limit on every input that sizes a row. [Command line](../runtime/src/compat/win32/process_parameters.cpp) · [CRT block](../runtime/src/compat/crt/crt_parameters.cpp) · [Startup strings](../runtime/src/compat/win32/startup_info.cpp)

| Rows | Present when an import uses | Largest charge | Enforced limit |
| --- | --- | --- | --- |
| TIB stack bounds and self pointer, and the `errno` cell | Always | 16 + 8 + 4 = 28 | Fixed |
| Narrow and wide command lines | `GetCommandLineA` or `GetCommandLineW` | 32,767 + 65,534 = 98,301 | 32,766 characters |
| CRT block with four fixed cells, optional `__argv`, `_acmdln`, then the aligned `__initenv` table and its strings | `__getmainargs` or a CRT data import | 32 + 32,767, aligned to 32,800, + 131,073 × 8 + 1,048,576 = 2,129,960 | A 1 MiB environment of at most 131,072 entries |
| Shell, desktop and title, each in both encodings | `GetStartupInfoA` or `GetStartupInfoW` | 3 + 48 + 3 × 32,767 = 98,352 | A 32,766-character executable path |
| Total | | 2,326,641 | |

A 32,766-character executable path is also the whole command line, so one registration reaches every row's largest charge. The startup reserved buffer has no ABI input. The [commitment tests](../tests/unit/runtime_commitment.cpp) register that maximal input and require exactly this charge with `__argv` and 2,326,633 bytes without it. The [`__argv` cell](runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage) borrows a vector address from the existing heap allocation.

**Derivation.** An occurrence of a v6 image with sections, or of any v7 or v8 image, commits less than 2^33 + 4 KiB + 2,326,641 + 12,432 + 64 MiB + 4 KiB = 8,659,390,721 bytes, about 8.07 GiB. Every bound in it is a limit that registration, the CRT or the descriptor format enforces. The 16 GiB ceiling admits it, so the ceiling is unchanged. The margin is not reserved for any consumer. A new consumer of committed bytes extends this derivation.

**Limitation.** No finite ceiling preserves every input accepted before MEM.2a.4. A v6 descriptor may declare no sections, which leaves the image `Unknown`, so every lent row commits. A hand-made v1 to v5 descriptor has no section bound and may alias immutable bytes through any number of rows, each of which is charged. Such an input that commits more than the ceiling now fails registration with `FORGE_RT_RESOURCE_EXHAUSTED`. Every compiler-emitted artifact and every CRT workload stays admitted. This replaces the planned claim that no accepted input newly fails.

**Result mappings.** No result kind or status is new.

- A publication of the image, parameters or CRT streams that the ceiling refuses reports `FORGE_RT_RESOURCE_EXHAUSTED`, the existing registration and stream-buffer status.
- The heap checks the ceiling after VA placement and before acquiring block storage. A refusal is NULL with `ENOMEM`, like an exhausted range. Without that check, publication would report `FORGE_RT_RESOURCE_EXHAUSTED`, which the CRT passes through as a run failure.
- `reservePrimaryStackSlot` refuses, during registration, an occurrence whose 4 KiB stack the ceiling cannot admit. Nothing else publishes between registration and entry, so managed entry cannot newly fail.

**Tests.** The [commitment tests](../tests/unit/runtime_commitment.cpp) compare the account with the committed runs after each publication, removal and retirement. They cover:

- host rows that together reach 2^64 bytes, refused while the ceiling is unenforced;
- the stack-slot refusal, and the account returning to zero when the occurrence retires;
- an image that lends exactly the admitted bytes, which fills the account to the ceiling. The heap then refuses one byte as NULL with `ENOMEM`, leaving no block, placement or CRT charge. One lent byte more is refused at the stack slot during registration;
- two v1 rows aliasing one immutable template, each charged, and a sectionless v6 image lending past the ceiling, both refused with nothing published or claimed;
- a v8 image with two sections of the largest disjoint 32-bit extents, almost 8 GiB committed, beside a full CRT heap. Every NULL comes from the CRT budget, and a write and a protection change charge nothing;
- the Windows state of an artifact without a consuming import, which charges exactly the 28 bytes of the TIB cells and `errno`;
- the parameter charge of modest and of maximal inputs. The parameters allocation commits exactly the bytes derived from the inputs, less than its extent. One character or entry beyond a limit is refused.

The `commit-ceiling` trace replays charges, refusals and releases against the reference model.

##### Validation precedence

MEM.2a.3 left one [precedence gap](#implemented-page-state-boundary): `VirtualQuery` and `VirtualProtect` staged realization, which allocates, before deciding results that discard it. The gap was wider than recorded. Every unsupported `VirtualProtect` result and every unsupported `VirtualQuery` description was decided after staging. MEM.2a.4 closes it without a second page-state representation.

- **One traversal, read twice.** The classifying traversal admits each probe point, or each byte of a write, without allocating. The address space cannot change under the lock, so the realization that staging would produce is a function of the admitted interval. `PendingRealization` replays the interval with the traversal's cursor and step rule and reports each view's placed bytes and each unlent stretch of omitted pages. Staging consumes the replay to build a `StagedRealization`. The readers fold it into the first and last realized byte of a backing range and the first and last omitted page of an allocation range, and allocate nothing. [Cursor](../runtime/src/core/guest_cursor.h) · [Replay](../runtime/src/core/realization_replay.cpp)
- **Same answers.** The image query, `isPrivatePage` and `queryProtection` read a `PendingRealization` where they read a `StagedRealization`. Staging's skip of published ranges changes no fold, and an omitted stretch that staging no longer splits changes no published record or query result. The mixed omitted query still makes seven allocations.
- **Sparse, with a lookup cost.** A replay steps once per view or gap crossed. A probe replay also reads page-state runs through `deniedAccess`, and a stack probe steps once per page. Every pending lookup replays the whole admitted interval. `privateExtent` makes one lookup for the omitted pages and one for each writable view at every privacy step, so a long write across fragmented views costs about views × lookups replays. The [page-state tests](../tests/unit/runtime_page_state.cpp) establish only that replay invocations and privacy steps stay equal over a uniform range, at 32 pages and at 3.75 GiB. Fragmented layouts are not measured. MEM.2a.4a changes no code here: an index or cache needs a workload that shows the cost.
- **Adapters.** `VirtualQuery` decides an unsupported description, a result-byte fault and every other discarding result first, and stages only where the call publishes. `VirtualProtect` reads the output's pending realization in `queryProtection` and decides every unsupported result first: `PAGE_EXECUTE`, a target without page facts, an ineligible range and a loader-uncertain first page. It stages the output only on the success and error paths that store it.

**Evidence.** A program using only the public process and CRT ABI registered a v8 image with a probed loader page, a read-only page, an unreached loader page, a fixed-protection page and two writable pages. Its `VirtualQuery` output was a heap block ending 32 bytes before the image, with a 64-byte probe that reaches the first loader page. It ran each call normally and with every allocation rejected, against `9f19919`, `b2a44e5` and this change, built on macOS ARM64 with Apple Clang 21. Each cell is the status under rejection. The ordinary call gave the `9f19919` value at all three revisions.

| Call | `9f19919` | `b2a44e5` | MEM.2a.4 |
| --- | --- | --- | --- |
| Query of the fixed-protection page | Unsupported | Exhausted | Unsupported |
| Query of the unreached loader page | Unsupported | Exhausted | Unsupported |
| Query of the probed loader page, whose result bytes cross the heap block's end | Guest fault at the block end | Exhausted | Guest fault at the block end |
| `VirtualProtect` with `PAGE_EXECUTE` | Unsupported | Exhausted | Unsupported |
| `VirtualProtect` of a heap target, without page facts | Unsupported | Exhausted | Unsupported |
| `VirtualProtect` of the read-only page | Unsupported | Exhausted | Unsupported |
| `VirtualProtect` of the unreached loader page | Unsupported | Exhausted | Unsupported |
| `VirtualProtect` of a writable page to `PAGE_READONLY`, which publishes | Exhausted | Exhausted | Exhausted |

MEM.2a.4 matched `9f19919` in every reported field: status, result, fault, last error and output bytes. In the [admission tests](../tests/unit/runtime_process_admission.cpp), `nonImageOutputPrecedence` now requires the guest fault alone, without the `FORGE_RT_RESOURCE_EXHAUSTED` alternative. `loaderTargetPrecedence` adds the remaining query and protection cases. Ported to `b2a44e5`, the tightened assertion and each new case fail with `FORGE_RT_RESOURCE_EXHAUSTED`. The `precedence` trace replays the same results through the reference model at four bases.

##### Failure injection and native acquisitions

The test-only [allocation injection](../tests/support/allocation_injection.h) replaces every form of the global allocation functions in the executables that link it: plain, array, nothrow and aligned. Thread-local controls fail exactly one ordinal, count attempts, record each block with its release, and track live blocks. The production archive has no seam. A runtime allocation fails as it would when the host refuses it. The admission tests use the same replacement through a rejection hook.

**Native acquisitions.** No host backend exists yet ([G12](#current-implementation-gaps)), so owners acquire storage with ordinary allocation before admission. After the uninjected reference call, an ordinal is a native acquisition when its block is still live and contains the canonical bytes of a runtime-owned backing that the call published. Artifact templates and host-lent rows are excluded. Every other ordinal is bookkeeping. Consequences:

- One occurrence block holds the primary stack and the Windows-state objects, so it classifies as native, as does the block holding the CRT stream records and buffer.
- A string is its own acquisition only beyond its inline small-string capacity. The fixture's parameters exceed it.
- A block that grows and is freed within the call is bookkeeping.
- Registration makes 10 native acquisitions: the occurrence block, two writable template copies, five parameter strings, the CRT parameter block and the CRT stream block. The heap makes one per block, the first stream write one, and `__getmainargs` one for its argument vector.

The host-backend seam for native acquisition belongs to MEM.2b, when the first `mmap` arrives. **Current (MEM.2b.1):** the [native seam](#native-acquisition-seam) counts host mappings separately from allocations, and the reservation sweeps fail each in turn.

**Acquisition inventory.** Every acquisition a qualified transaction can make, by class. The qualification adds no production injection hook.

| Class | Acquisitions | Evidence |
| --- | --- | --- |
| Memory owners | The occurrence block, writable template copies, parameter strings and the CRT parameter block, stream records and buffers, heap blocks and argument vectors | Counted sweeps |
| Native descriptors | Three standard-handle duplicates, made at registration with `F_DUPFD_CLOEXEC` from 3 when an import uses the standard streams, and retired by the run | The [descriptor sweep](#service-observation), the registration sweep, and the [console tests](../tests/unit/runtime_console_process.cpp) `checkNoDescriptorBudget`, `checkCaptureExhaustion`, `checkRegistrationRetry` and `checkCaptureCleanup` |
| Fallible inspection | `fstat` of each duplicate, which fails on Darwin for a semaphore descriptor | `checkNativeCaptureFailure`, at the capture and at registration, on Darwin only |
| Fallible inspection, not inducible | `F_GETFL` of each duplicate, owned by the same local descriptor as `fstat` | Not exercised. No supported descriptor passes `fstat` and fails it. |
| Infallible in the admitted domain | Process-token issuance, below 2^63 | None needed |
| Bookkeeping | Every other ordinal: record capacity, staging, vectors and maps | Counted sweeps |
| Borrowed | Host descriptors 0 to 2, artifact templates and host-lent rows | The runtime never releases them |
| At run time | The Darwin `kqueue` that inspects pipe space | `checkPipeInspectionBudget` in the [write tests](../tests/unit/runtime_write.cpp) |
| Host mappings, since MEM.2b.1 | One anonymous private `mmap` per sparse reservation, returned by `munmap` | The reservation sweeps over host-mapping ordinals, the reservation rollback sweep, the direct-destroy check, the `reservation-failure` trace and `runtime_reservation` |

**Sweeps.** Each sweep runs one discarded warm-up, which initializes function-local statics, then an uninjected reference call that counts N ordinals and classifies them. The reference must itself succeed by the transaction's independent check, so a failing reference cannot qualify a retry that fails the same way. For each k from 1 to N, a fresh equivalent occurrence runs the transaction with ordinal k failing. The sweep requires:

- that the failure was reached;
- the documented failure result. Where the reference call publishes nothing, the failure leaves the reference result itself, which is the [precedence rule](#validation-precedence);
- the state after the failure equal to the state before the call plus exactly the effects its documented result intends. Model-domain transactions compare every record and tracked byte with the reference model. Registration and service transactions compare the [complete observable state](#service-observation);
- no native acquisition of the attempt, block or descriptor, still live when the call returns;
- a retry that reaches the reference call's result and state;
- no live allocation after the occurrence closes.

Ordinal N + 1 must succeed without being reached, and its state must equal the reference's. A sweep with N = 0 fails unless the transaction is declared infallible after admission, and an infallible one must have N = 0. Total live blocks are not compared immediately after a failure, because a failed preparation can keep spare capacity. The inventory gives N for each transaction.

##### Service observation

A service or registration sweep captures the whole state that a managed occurrence exposes to the transaction. Capture reads the runtime's records and predicts nothing. [State capture](../tests/unit/runtime_service_state.h)

- every address-space record: allocations, backings and their claims, views, page-state runs, realized and omitted ranges, and the account;
- the bytes of every backing. They hold guest outputs and sources, CRT `FILE` records and buffers, the `errno` cell, process parameters and the stack;
- the stack marks, the CRT heap's usage, placement hint and blocks, the critical-section records, CRT `errno` and the thread's last error;
- the state no swept service changes: the invocation chain, the exception filter, the math error handler, dynamic TLS, termination handlers, the application type and the stream abort mode;
- the bytes that the captured standard handles wrote to their sink.

Before each call, outside the counted window, the last error, `errno`, the fault record and each host output hold distinct sentinels. The fixture's data section holds a position-dependent pattern, so an output written early, or a copy from the wrong source, differs from the pristine bytes.

**Independent success.** Each service has a check that builds the expected state from the state before the call and the call's declared effects, then requires the state after the call to equal it. A guest write realizes each page it touches in an image view. A new allocation must have the declared kind, the base that first fit gives from the documented hint, a newer identity, one backing and one view covering it, one committed run, and a charge of its size.

| Service | Declared success effects | Ordinary failure | Internal failure |
| --- | --- | --- | --- |
| CRT stream buffer: the first 16-byte `fwrite` to stdout | A 4 KiB unclaimed CRT stream allocation with a read-only view, first fit from 64 KiB. Its first 16 bytes hold the source. The stdout `FILE` record's `_ptr`, `_cnt`, `_base`, `_bufsiz` and the `_IOMYBUF` flag. Nothing reaches the descriptor. | None | The element count keeps its sentinel |
| `__getmainargs` | A claimed read-write heap block, first fit from the heap hint, holding argv[0], argv[1], a null and both strings. argc 2, argv and the `__initenv` table at the outputs. Heap usage grows by the size and 256, and the hint moves to the block's aligned end. Result 0. | Result -1, with `errno` 12 in the CRT state and its guest cell | The result keeps its sentinel |
| `GetStartupInfoA` and `GetStartupInfoW` | `cb` 104. Shell, desktop and title pointers that reach "", `winsta0\default` and the executable path in the view's encoding. A zero window and reserved field. Three `INVALID_HANDLE_VALUE` handles for the ANSI view. The holes at offsets 4 and 68, and the wide view's handles, keep their bytes. | None | Nothing changes |
| `InitializeCriticalSection` | 40 zero bytes and a record with no owner and depth 0 | None | Nothing changes |
| `DeleteCriticalSection` | The record is removed and no byte changes | None | Infallible |
| Checked `memcpy` into a pristine page | The destination holds the source pattern, and the result is the destination | None | The result keeps its sentinel |
| Checked read | The value is the template pattern, and nothing changes | None | Infallible |

**Comparison across occurrences.** A failure is compared with the state before it in the same occurrence, without normalization. Its intended effects then return to their sentinels, the state must equal the state before the call, and the retry runs in the same occurrence. The retry and each unreached ordinal are compared with the reference occurrence after two normalizations. The CRT stream-record lane, which the process token selects, is made relative to its base, together with the `FILE` pointers into it. The thread's invocation tokens are cleared. Nothing else differs between equivalent occurrences.

**Registration.** The reference registration is checked independently: its image allocation's records equal the model's publication of the same descriptor, one parameters, one stream and one import allocation exist, and the account equals the committed run bytes. Each retried or repeated registration reaches the reference state. A reached registration failure publishes nothing at the handle. The handle stays `CREATED`, refuses to run and leaves the result untouched. Every block the attempt recorded is released, and the open descriptors equal those before the attempt, again after the run and after destruction.

**Descriptor sweep.** Registration duplicates stdin, stdout and stderr in that order. The sweep opens `/dev/null` for any closed standard handle, then lowers the descriptor soft limit so that exactly zero, one or two duplicates succeed, and probes that they do. Registration then fails at that position with the earlier duplicates held. It must report `FORGE_RT_RESOURCE_EXHAUSTED` and leave the open descriptors and live blocks as `forge_rt_process_create` left them. The handle stays `CREATED` and refuses to run. The retry captures all three, runs and retires them, and destruction returns the live blocks to the baseline. With three descriptors, registration succeeds. The console tests reach position 1, or position 2 with stdin closed, through the lowest free descriptor. `checkCaptureCleanup` rejects its row while binding regions, before any capture.

**Services without their own sweep.** `calloc` shares `malloc`'s allocation path. `puts` and `vfprintf` share the stream buffer's preparation. `EnterCriticalSection` and `LeaveCriticalSection` share deletion's record update and allocate nothing. Existing tests cover their semantics. `VirtualQuery`, `VirtualProtect`, checked writes, scalar resolution and heap free are swept in the model's domain. The runtime has no `realloc`.

##### Reference model and traces

The [reference model](../tests/support/memory_model.h) is deliberately simple. It keeps lists of allocations, backings and views, per-byte commitment and permissions, per-backing realized bitmaps and per-allocation omitted pages, and it scans them linearly. It derives initial page state from the documented table, places heap blocks first-fit and computes its account by summing. It shares only public constants, ABI descriptor types and the trace operations with the runtime. It shares no index, run, view-resolution, realization, transaction or accounting code.

- Runtime records are read through `AddressSpace` accessors and normalized to semantics: per-allocation runs, per-backing realized ranges, omitted pages, tracked contents and the account. Identities compare exactly. Only native pointers and the token-dependent CRT stream lane are normalized.
- **Domain.** Each allocation is at most 1 MiB. Parameters, CRT streams and the imported-function range enter the model as observed records after registration, because Win32 and CRT policy place them. The model charges them itself. It models `VirtualQuery` and `VirtualProtect` results only where the Windows rule is unambiguous in its domain: it treats a region that ends at an `Unknown` page as unsupported, and it admits an unlent probe point only beyond the 48 result bytes. A v7 trace whose header padding is reserved declares the section alignment that registration checks.
- **Precedence rule.** When an injected failure is reached, the expected outcome is the documented failure only if the model's prediction publishes a record or changes tracked contents. Otherwise the prediction stands. A heap allocation is the exception under identity exhaustion: it acquires block storage before preparation checks identities, so a reached failure is the storage refusal, `ENOMEM`. MEM.2b.1 added that exception ([qualification](#qualification)).
- **Outcomes.** The replay reads each result in full. A scalar resolution is a pointer only with the execution result still pending, and the pointer must be the canonical byte. Otherwise it is a fault, unsupported or exhausted, by the complete diagnostic. A fault carries its address, the access the operation implies, and its reason. A described `VirtualQuery` returns exactly 48 and writes the model's 48 bytes. `VirtualProtect` is changed only for result 1 and failed only for result 0. Every other combination, and any change to the fault, host outputs, last error or `errno` that the result does not document, is a contract violation, reported with the operation. The [testing guide](testing.md#guest-memory-qualification) states the rules.

**Traces.** The `forge-memory-trace 1` format declares images and their rows, then operations with expected outcomes and symbolic addresses, so a trace means the same at every base. Every trace replays at four bases: the lowest Windows user address, `0x140000000`, a high base that is not 64 KiB aligned, and the window that ends at the highest user address. After every operation the replay compares the outcome and every record with the model. The [testing guide](testing.md#guest-memory-qualification) describes the format and reproduction.

| Trace | Covers |
| --- | --- |
| `realization` | Writes realize each touched page of every view they cross. Reads realize nothing. |
| `reserved-and-committed` | Reserved header padding, committed sections and holes |
| `aliases` | Several backings in one allocation, and partial and noncongruent aliases |
| `protection` | Assignment, splitting and merging, the lost output, and rejections |
| `omitted-pages` | Probes into pages without rows, and unsupported probe points |
| `heap-reuse` | First-fit reuse of freed addresses without reused identities, and invalid frees |
| `failed-publication` | An injected failure in each operation kind, then its retry |
| `identity-exhaustion` | Refusal when no allocation or backing identity remains |
| `commit-ceiling` | Charges, refusals at the ceiling and releases |
| `precedence` | Exit evidence 9 through the model |
| `scalar-diagnostics` | Each resolution outcome: unmapped and permission faults for each access, spanning resolutions, exhaustion and its retry, read and write faults on one byte, described queries, and changed, failed and unsupported protection |

**Properties.** A recorded list of 96 seeds drives a splitmix64 generator. Each seed yields an image and a sequence of 20 to 49 operations, which replays at the four bases, so each run makes 384 replays. The generator biases addresses toward page, section and row boundaries, rows and heap blocks, and it mixes valid and invalid operations, injected failures, ceiling changes and identity limits. On a mismatch it shrinks by delta debugging over operations, then over rows, then by halving sizes, and prints the seed and the minimized trace. `FORGE_MEMORY_PROPERTY_SEED` replays one seed. Minimized failures are kept under [`regressions`](../tests/unit/memory_traces/regressions/) and replayed with the corpus. Development found two model-domain errors this way, the probe-point and `Unknown` region rules above, and no runtime defect. Named corpus traces preserve both. Each run prints how many times each operation reached each outcome class, so a generator change that stops reaching a class is visible.

##### Clean reuse and retirement

- Three occurrences of one artifact run in turn. Each starts with the reference records and identities from one, no realization or protection change carried over, and a fresh stack whose marks are uninitialized except for the return slot, which holds the return marker. Before it ends, each writes an image page, allocates a heap block, protects a page, and dirties stack bytes and marks.
- Every registration failure is followed by a retry, or by retirement of the failed occurrence alone. Both leave no live allocation.
- Heap traces free and reuse the same VAs. The reused allocation receives a new identity, the initial run state and no realization.
- Retirement and managed process destruction make no allocation, and the account returns to zero.

##### Negative controls

Each defect was planted in the runtime, detected, then removed. None is in the published history.

| Planted defect | Detected by |
| --- | --- |
| Partial publication: `admit` claims the writable backing before preparing capacity | The host registration sweep, at the check that records, claim and invocation are unchanged after a failure, and the [admission test's](../tests/unit/runtime_process_admission.cpp) claim check |
| A recycled identity: removal returns the last allocation identity | The `commit-ceiling` trace at base `0x10000`, where the model expects allocation 5 and the runtime publishes allocation 4, and the [address-space identity test](../tests/unit/runtime_address_space.cpp) |
| Stale state after reuse: removal keeps the removed allocation's runs | The heap-free sweep, where the runtime keeps a run of a freed block, and the [heap reuse test](../tests/unit/runtime_memory.cpp) |
| An accounting error: removal skips the account decrement | The heap-free sweep, where the account differs by the freed block's 16 bytes, and the [commitment test](../tests/unit/runtime_commitment.cpp) |
| A precedence error: `VirtualQuery` stages the probe before deciding the description | The `precedence` trace, where the model reports unsupported and the runtime exhausted, and the admission precedence test |

MEM.2a.4a planted seven more against the strengthened checks, and against the checks at `b25805a`. The earlier checks missed every one, except that the console test `checkCaptureExhaustion` also detects the leaked duplicate.

| Planted defect | Detected by |
| --- | --- |
| A premature write: `InitializeCriticalSection` publishes its 40 bytes before preparing them | The `InitializeCriticalSection` sweep at ordinal 1, after the failure: the pattern byte at the section's address reads zero |
| An incomplete retry: after a failure, `GetStartupInfoA` reports success without publishing its third output range | The `GetStartupInfoA` sweep at ordinal 1, after the retry: offset 72 of the output keeps the data pattern where the reference wrote zero |
| Scalar exhaustion reported as unsupported | The `failed-publication` and `scalar-diagnostics` traces at their injected resolution: the model expects exhausted and the runtime reports unsupported. Also the scalar write-resolution sweep. |
| `VirtualQuery` returns length 40 | The `VirtualQuery` sweep's reference call, and each trace with a described query: the contract check reports length 40 |
| A write fault reports read access | The first write fault of six traces, the first in `aliases`: a fault with access r where the model expects w |
| An unsupported `VirtualProtect` stores result 0 | The `precedence`, `protection` and `scalar-diagnostics` traces at their first unsupported protection: a host output changed under a non-OK status |
| A leaked duplicate: capture keeps the stdin duplicate when a later duplicate is exhausted | The descriptor sweep, where the open descriptors differ after the failure, and `checkCaptureExhaustion` |

##### Exit evidence

1. **Counted sweeps.** Every transaction in the inventory is swept over every ordinal, native acquisitions included, as [above](#failure-injection-and-native-acquisitions). Model-domain transactions compare with the reference model. Registration and service transactions compare the [complete observable state](#service-observation) with the state before the call plus the failure's intended effects, and each retry with a reference that an independent check establishes, because their Windows-policy placement is outside the model's domain. Each retry succeeds, and each occurrence closes with no live allocation. Standard-handle capture fails at every position and releases every descriptor. Native memory acquisitions are owner allocations until MEM.2b introduces the host backend.
2. **Vacuous sweeps fail.** N = 0 fails unless the transaction is declared infallible, and N + 1 must succeed unreached.
3. **Planted defects** are detected: see [negative controls](#negative-controls).
4. **Independence.** The model shares no index, run, resolution, realization, transaction or accounting code.
5. **Traces and properties.** Eleven versioned traces and 96 seeded sequences replay at four bases, and a failing sequence shrinks to a trace that can be kept. Every outcome is read in full, with the fault's access and the documented last error and `errno`.
6. **Accounting.** The account returns to zero at retirement. A failed transaction charges nothing, which every sweep checks through the account. A test ceiling below the charge refuses in validation with nothing changed. The enforced input limits bound every charge of a v6 image with sections, or of any v7 or v8 image, below the ceiling.
7. **Clean reuse.** A reused allocation or page inherits no realization, origin or protected-return state.
8. **Sanitizers.** The completion report lists the components both instrumented and exercised.
9. **Validation precedence.** The `9f19919` results hold under allocation failure: see [validation precedence](#validation-precedence).

**Limits.** Native-acquisition injection fails owner allocations, not host VM calls. The model covers the memory core's domain. It does not classify `VirtualQuery` and `VirtualProtect` results beyond its stated rules, which the existing tests and Windows evidence classify. No reserve, commit, decommit or release operation exists, so the account changes only at publication, removal and retirement. **Since MEM.2b.1:** the host-mapping seam fails host VM calls, and reserve and release exist without charging the account ([MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing)).

### What MEM.2b starts from

After MEM.2a.4, MEM.2b has authoritative identities, backing objects and views, page-state runs, a commitment account with a named ceiling, qualified transactions, shared allocation injection, a reference model and versioned traces. It adds, in its own staged tasks:

- the first sparse reservation, and with it the host backend's `mmap` and `munmap` (D-P6), and a test seam at that backend for native-acquisition injection. **Implemented by [MEM.2b.1](#mem2b1--sparse-reservations-and-native-backing)**;
- reserve, commit, decommit and release in core, with retained backing, explicit zeroing and the needs-clear record (D-P7). Commit and decommit charge and release the [commitment account](#commitment-account), and retained backing gets its own account;
- those operations in the reference model and the trace format, so that the counted sweeps and traces cover them;
- the [bounded refusal](#commit-during-outstanding-ownership) for a commit during outstanding ownership;
- the general checked access path, crossing scalar loads and [fault attribution](#fault-attribution-in-mem2b);
- scoped borrows and service summaries;
- Win32 VM adapters only where a concrete consumer needs one.

### MEM.2b.1 — Sparse reservations and native backing

**Status: implemented.** It started from `main` at [`7cfd438`](https://github.com/RecastIR/forge/commit/7cfd438fa77baa7feff14261b03a206b8738ffe5). Core gains one new allocation class, the sparse private reservation, and its first native backing: one anonymous private `mmap` per reservation, which core owns and returns with `munmap` exactly once. Reserve and release are internal core operations. No guest service, Win32 adapter, public ABI symbol, status or result kind is added, and commit, decommit, host protection and partial release remain [MEM.2b's later tasks](#what-mem2b2-starts-from). [Address space](../runtime/src/core/address_space.h) · [Host memory contract](../runtime/src/platform/host/memory.h) · [Darwin implementation](../runtime/src/platform/darwin/host_memory.cpp) · [Structural tests](../tests/unit/runtime_reservation.cpp) · [Native seam](../tests/support/native_injection.h)

#### Host memory backend

Core reaches native memory only through the private [host memory declarations](../runtime/src/platform/host/memory.h), following the [HOST.1 mechanism boundary](host-architecture.md#runtime-mechanisms-and-ownership). The Darwin backend's [`host_memory.cpp`](../runtime/src/platform/darwin/host_memory.cpp) implements them. Both know host pages and mappings only. They know nothing about guest addresses, commitment, protection, identities or Windows errors.

- `hostPageSize()` returns `sysconf(_SC_PAGESIZE)` when it is positive and a power of two, and 0 otherwise. Core asks for it during each reservation's validation, so no geometry is cached or assumed.
- `AnonymousMapping::acquire` makes one `mmap(nullptr, extent, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0)`: no fixed address, no `MAP_NORESERVE`, no `mprotect`, `madvise` or Mach VM call. `ENOMEM` and `EAGAIN` are exhaustion and carry the `host::Error` category `ResourceExhausted`. Any other error is a native failure with the category `Other`. Both keep the raw `errno` as the native code. Core branches only on the acquisition status: exhaustion becomes `FORGE_RT_RESOURCE_EXHAUSTED` and a native failure `FORGE_RT_INTERNAL_ERROR`.
- `AnonymousMapping` is a move-only owner of exactly the range that `mmap` returned. `retire()` makes one `munmap` of that range and gives up ownership whatever the result. A refusal returns a `host::Error` of category `Other` with the raw `errno`. On a refusal the range is abandoned: it is neither unmapped again nor lent again. The destructor retires a mapping that is still owned, as a fallback. The address space always retires explicitly, while a failure can still be reported.
- The mapping is readable and writable from the start, because no host protection call is made. Page state in core governs guest access ([D-P6](#initial-backing-strategy)). No guest access to a reserved page is ever admitted, so nothing touches the mapping's bytes.

#### Geometry

| Quantity | Owner | Value |
| --- | --- | --- |
| Guest page | Core, `guestPageSize` | 4 KiB |
| Guest allocation granularity | Core, `guestAllocationGranularity` | 64 KiB. Win32 policy, enforced by core for reservations ([D-P1](#guest-platform-memory-core-and-host-backend)) |
| Guest user envelope | Core, `guestUserFirst` and `guestUserLast` | `0x10000` to `0x7ffffffeffff`. Win32's `lowestUser` and `highestUser` are now the core values. |
| Host page | Darwin backend, discovered per reservation | 16 KiB on the qualification host, an Apple M2 Max with macOS 26.7.3 |
| Native extent | Core | The guest size rounded up to the host page, with checked arithmetic, at most `SIZE_MAX` |

The guest base is chosen by guest policy alone. The native address never influences placement, so a trace places reservations at the same guest bases on every host page size. A backing's guaranteed alignment is the host page, which the `mmap` contract establishes, and its view starts at offset 0, so [congruence](#congruence-compatibility-boundary) holds by contract. The host-page tail of the mapping beyond the guest size is owner padding: no view lends it and no account charges it.

#### Admission and placement

`AddressSpace::reserve({base?, size}, outBase)` follows the [mutation transaction contract](#mutation-transaction-contract):

1. **Validation, which allocates nothing.** A zero size, or one that is not whole guest pages, is `FORGE_RT_INVALID_ARGUMENT`. So is an explicit base that is not 64 KiB aligned, or a range that leaves the user envelope, checked without overflow. An explicit range that overlaps a live allocation is `FORGE_RT_MAPPING_CONFLICT`. Without a base, the lowest vacant 64 KiB-aligned base at or above `0x10000` is chosen. When that first fit lies outside the envelope, no fit exists, and the result is `FORGE_RT_RESOURCE_EXHAUSTED`. An unusable host page size is `FORGE_RT_HOST_CONFIGURATION`. A native extent beyond `SIZE_MAX` is `FORGE_RT_RESOURCE_EXHAUSTED`. A reservation charges nothing, so the commit ceiling is not consulted.
2. **Preparation.** Identities and capacity for one allocation, backing, view and run, then one owner slot. Identity exhaustion is `FORGE_RT_RESOURCE_EXHAUSTED`. Record growth may throw, and a service maps that to `FORGE_RT_RESOURCE_EXHAUSTED`, as for every publication.
3. **Acquisition.** One mapping. Exhaustion is `FORGE_RT_RESOURCE_EXHAUSTED`. Any other refusal is `FORGE_RT_INTERNAL_ERROR`. A start that is not aligned to the declared host page disproves the record's alignment: the unpublished mapping is returned and the result is `FORGE_RT_INTERNAL_ERROR`.
4. **Publication, `noexcept`, within prepared capacity.** Allocation, backing, view and run, then the owner moves into the address space.

Every refusal leaves the records, identities, account and owned mappings unchanged, and every mapping acquired by the attempt has been returned before the call returns.

#### Representation and ownership

A published reservation is exactly four records, whatever its extent:

| Record | Content |
| --- | --- |
| Allocation | `PrivateReservation`, owner `AddressSpace`, release rule `Release`, no image, stack owner or page facts |
| Backing | `AnonymousPrivate`, storage owner `AddressSpace`, canonical bytes at the mapping's start, size equal to the guest size, alignment equal to the host page, no claim word |
| View | The whole reservation at offset 0, with a ceiling that restricts nothing. Page state alone governs access. |
| Page-state run | One `Reserved` run with no permissions |

`StorageOwner::AddressSpace` is the first storage that core itself owns: the ownership inventory's [borrowed backings](#implemented-backing-and-view-boundary) are unchanged. The owner registry is one vector of `{backing identity, AnonymousMapping}` in ascending identity order, so it is keyed by the existing backing identity and holds no second index of guest ranges. `mappedExtent()` derives the total native extent from it. `committed()` is unchanged by a reservation.

**Release.** `releaseReservation(base)` accepts only the exact base of a `PrivateReservation` allocation whose rule is `Release`. Any other address, including an interior address, a heap block, an image or a released reservation, is `FORGE_RT_INVALID_ARGUMENT` with nothing changed. The mapping leaves its slot first, then the records are removed and the slot erased, then the mapping is returned. No borrow of a reserved page can exist, because no access to one is ever admitted. MEM.2b.2 must add the borrow check when commit makes a reservation's pages accessible. A refused `munmap` leaves the records removed and the range abandoned, and reports `FORGE_RT_INTERNAL_ERROR`, never success. Release consumes no identity and returns none, so the next reservation at the same guest base has new identities.

**Retirement.** `AddressSpace::retire()` clears the records, then returns every owned mapping exactly once, continuing after a refusal. It reports `FORGE_RT_INTERNAL_ERROR` when any return was refused, and a second call finds nothing to return. An explicit release followed by retirement cannot return a mapping twice, because release erased its slot.

| Retirement path | Report of a refused return |
| --- | --- |
| `forge_rt_process_close`, including the close inside `forge_rt_process_destroy` | `FORGE_RT_INTERNAL_ERROR`. The occurrence is retired and its payload released, and the state becomes `CLOSED`. A repeated close succeeds. Destroy keeps its handle on failure, so a repeated destroy frees it. |
| `forge_rt_destroy` of a function-level instance | `FORGE_RT_INTERNAL_ERROR` without deleting the instance. A repeated destroy succeeds and deletes it. |
| `~LoadedProcess` and `~AddressSpace` | Reached only after explicit retirement or during registration rollback, where no reservation exists. They assert success in debug and sanitizer builds. |

#### Access to reserved pages

The existing readers need no change. Each checked read, write, guest validation and scalar resolution reaches the reservation's view and is refused at the first reserved byte with `FORGE_RT_FAULT_PERMISSION`, the classification that reserved header padding already has. Nothing is realized and no byte is written. `VirtualQuery` of a reservation reports `FORGE_RT_UNSUPPORTED_MEMORY_QUERY`, and `VirtualProtect` reports unsupported page protection, because neither describes an allocation without page facts. A query or protection output inside a reservation fails with `ERROR_NOACCESS`. `free` of a reservation's base is an invalid free.

#### Accounting

| Account | Change at reserve | Change at release and retirement |
| --- | --- | --- |
| Commitment, `committed()` | None: every page is `Reserved` | None |
| Native extent, `mappedExtent()` | Plus the host-page-rounded extent | Minus that extent, including for a refused return |
| Retained backing | Does not exist until decommit ([D-P7](#initial-backing-strategy)) | — |
| Host residency | Not observed by production. The tests print a resident-size delta for information only. | — |

#### Native-acquisition seam

[`native_injection`](../tests/support/native_injection.h) is test-only. A test executable compiles its own copy of the backend source with `mmap`, `munmap` and `sysconf` renamed to the seam's functions, as the sleep adapter test already does for `nanosleep`. The archive member holds only the backend's symbols, so the archive's copy is then never linked. The production archive has no seam, hook or mutable control.

- The substitutes pass through to the host. A control fails exactly one acquisition ordinal with a chosen `errno`, refuses exactly one release without unmapping, or reports a different host page size: a smaller power of two, 0, -1 or a value that is not a power of two.
- The seam records every mapping in fixed storage, so it never allocates and never shifts an allocation-injection ordinal. Unmapping a range it did not issue, or unmapping one twice, aborts the test. A refused range is abandoned and the test returns it afterwards, so balances stay exact.

#### Qualification

**Structural tests.** `runtime_reservation` publishes reservations of one, two and five guest pages, 64 MiB, 1 GiB and 8 GiB, each at the lowest user base. Each yields exactly one more record of each kind, a zero account, one `mmap` of the rounded extent and no other native call, a host-page-aligned start, congruence, denial of read, write and execute at the first, middle and last byte, no realization, canonical bytes that stay stable while unrelated allocations come and go, and release to a zero native balance. A 64 GiB reservation is attempted, and either outcome is checked for rollback. Geometry, every validation refusal, release refusal and retirement at instance destruction are tested separately. `runtime_reservation` is a mandatory native oracle (`tools/native_oracles.py`). The dev and sanitize evidence and the `regression-gate` reject a build whose record of it is missing, skipped, failed, errored or duplicated, and `differential_coverage` and the native qualification-round test check each case.

| Extent | Native extent | Resident delta (informational) |
| --- | --- | --- |
| 4 KiB | 16 KiB | +144 KiB. It is the process's first sample, and nothing touches the mapping, so the reservation's pages cannot account for it. It is not otherwise attributed. |
| 8 KiB | 16 KiB | 0 |
| 20 KiB | 32 KiB | 0 |
| 64 MiB, 1 GiB and 8 GiB | Equal | 0 |
| 64 GiB | Equal | Admitted on the qualification host. Not a supported limit. |

**Counted sweeps.** `reserve` is swept over every allocation ordinal and, separately, every host-mapping ordinal: 2 allocation points and 1 host-mapping point in the sweep fixture, for automatic and explicit placement alike. Each reached failure publishes nothing and leaves no live mapping, its retry succeeds with the next identities, and ordinal N + 1 succeeds unreached. A host-mapping sweep of an operation that acquires no mapping fails. `releaseReservation` is declared infallible: it makes no allocation and no acquisition.

**Model and traces.** The [reference model](#reference-model-and-traces) gains `reserve` and `release` with their own validation, first fit at 64 KiB from `0x10000`, conflict and identity rules. A reservation is per-byte `Reserved` without permissions, has an untracked, unclaimed backing and an unrestricted view, and charges nothing. The trace format stays `forge-memory-trace 1` with additive syntax: `reserve`, `release`, the control `inject-native` and the outcome `conflict` ([testing guide](testing.md#guest-memory-qualification)). After every operation the replay requires that the occurrence's live host mappings equal the reservations the model holds, and after destruction that none survives. The replay calls core under the instance lock, mapping allocation failure as a service does, because no guest service exists yet.

| Trace | Covers |
| --- | --- |
| `reservation` | Automatic and explicit placement, several reservations, refusal of every access, query, protection and free, release, reuse with new identities, and retirement of a live reservation |
| `reservation-admission` | Zero and partial-page sizes, unaligned bases, envelope edges, wrap-around, no vacancy, conflicts and adjacency with images and reservations, and placement independent of the native address |
| `reservation-failure` | Failure at the first allocation and at the host mapping, an unreached injection, success under an exhausted commit ceiling, and allocation and backing identity exhaustion |

The property generator now also reserves 1 to 64 pages, mostly at a chosen base and sometimes at explicit bases, releases valid and invalid addresses, and injects host-mapping failures. The recorded seed list is unchanged, so the qualified sequences change. Development of this generator found one error in the replay, and no runtime defect. The [precedence rule](#reference-model-and-traces) kept a heap allocation's identity-exhaustion prediction when an injected failure reached the heap's block storage. The heap acquires block storage before preparation checks identities, as the [transaction inventory](#transaction-inventory) documents, so the reached failure is `ENOMEM`. The rule now states that order, and [`regressions/heap-identity-precedence`](../tests/unit/memory_traces/regressions/heap-identity-precedence.trace) keeps the minimized case.

**Rollback and retry.** `runtime_memory_qualification` sweeps every bookkeeping allocation of one configuration. A standalone address space already holds one automatic one-page reservation, and the operation is an automatic two-page reservation. The configuration reached 5 allocation ordinals on the qualification host, against 2 in the model sweep's fixture. The count is observed, never assumed, because container growth decides which insertions allocate.

- An uninjected reference in an independent space records the placement, the allocation and backing identities, the records, the native extent and the live mapping extents. It also requires one acquisition and no release.
- Each ordinal fails in a fresh equivalent space. The snapshot compares the semantic records (`observeRecords`) together with the native extent, each backing's canonical bytes and the live host mappings, exactly. The output keeps its sentinel, and nothing is acquired.
- A retry in the same space then matches the reference, with native addresses removed: the same placement, records and extents, and the identities the failure did not consume. This is the evidence that a failed preparation consumes no identity, so no private counter is read.
- Ordinal 6 succeeds without consuming the injection.
- Native `ENOMEM` and `EAGAIN` (`FORGE_RT_RESOURCE_EXHAUSTED`) and `EINVAL` (`FORGE_RT_INTERNAL_ERROR`) roll back the same way and are retried.
- Zero and partial-page sizes, an unaligned base, a conflicting base and allocation or backing identity exhaustion change nothing and acquire nothing. They are not retried while their condition holds.
- Retirement returns both mappings, and the live mapping count returns to its baseline after every case.

| Outcome | Cases | Retried |
| --- | --- | --- |
| Bookkeeping allocation reached (`FORGE_RT_RESOURCE_EXHAUSTED`) | Ordinals 1 to 5 | Yes, matching the reference |
| Injection not reached | Ordinal 6 | Not needed: the operation itself matches the reference |
| Native refusal | `ENOMEM`, `EAGAIN`, `EINVAL` | Yes, matching the reference |
| Invalid, conflicting or identity-exhausted request | 6 | No |

**Managed retirement.** Two managed occurrences each reserve the same guest range and release a second, automatic reservation before returning. Their mappings are distinct and disjoint. Closing the first with its return refused reports `FORGE_RT_INTERNAL_ERROR`, reaches `CLOSED` and leaves the second's mapping live. A repeated close succeeds, and destroying the second returns its mapping.

**Direct destruction failure.** Each case uses a fresh managed occurrence that still owns three reservations when its entry returns. It is destroyed directly, with no earlier close, and the return of its first, middle or last mapping is refused. Retirement returns mappings in identity order, so the refused release ordinal selects the position.

- `forge_rt_process_destroy` reports `FORGE_RT_INTERNAL_ERROR` and consumes the refusal.
- The handle stays valid. `forge_rt_process_get_state` reports `CLOSED`, and `forge_rt_process_run` reports `FORGE_RT_INVALID_STATE`, because the payload is retired.
- Retirement continues after the refusal: three releases are attempted, the other two mappings are returned and the refused one is abandoned.
- A repeated destroy succeeds and releases the handle. It attempts no further release, and the abandoned range is not retried.
- The live mapping and heap allocation counts then match their values before the occurrence, so only the abandoned range outlives it. The test returns that range.
- A bystander occurrence keeps its mapping throughout, and its own destroy returns all three mappings.

Across the qualification run every mapping is returned or abandoned exactly once. The seam aborts on any second return.

#### Reservation negative controls

Each defect was planted in the runtime, detected by both `runtime_memory_qualification` and `runtime_reservation`, then removed. None is in the published history. The rollback test named below was then still in `runtime_reservation`.

| Planted defect | Detected by |
| --- | --- |
| Partial publication: an exhausted host mapping still publishes the allocation record | The reservation host-mapping sweep at ordinal 1, where the runtime keeps an allocation the model does not have, and the rollback test's snapshot comparison |
| A leaked mapping: acquisition moves before preparation, and a preparation failure drops the owner without returning it | The reservation allocation sweep at ordinal 1, which finds one live host mapping for no reservation, and the rollback test's acquisition count |
| A forgotten return: release drops the mapping without `munmap` | The managed retirement check's release count, and the release test's native extent |
| A duplicate return: `retire` keeps the range it unmapped, so the owner unmaps it again | The seam, which aborts on a release of a range it did not issue, in both executables |
| A charged reservation: publication adds the size to the account | The reservation sweep's reference, whose account differs from the model's, and the structural test's zero account |
| A committed initial run: the reservation starts committed and writable | The reservation sweep's reference, whose run differs from the model's, and the structural test's run state |
| A recycled identity: release returns its allocation and backing identities | The `reservation-admission` trace at its first reuse, where the model expects allocation 10 and the runtime publishes 9, and the structural reuse test |

MEM.2b.1a planted further defects against the moved rollback sweep, the direct-destroy check and the oracle inventory. Each run rebuilt every planted source, and the restored sources were checked against their recorded digests.

| Planted defect | Detected by |
| --- | --- |
| `runtime_reservation` removed from the mandatory oracles | `differential_coverage`, where the gate accepts evidence without the test in the dev and sanitize builds, and the qualification-round test's oracle check |
| A failed preparation consumes a backing identity | The rollback sweep's retry, whose backing identity differs from the reference's |
| The output is written before preparation | The rollback sweep's sentinel check |
| An existing view's permissions change without a change in record count | The rollback sweep's record comparison |
| Retirement stops at the first refusal and drops the remaining owners | The direct-destroy check's release count, at the first mapping |
| A refused return is reported as success | The direct-destroy check's status |
| A refused range stays owned, and the closed occurrence keeps its payload, so a repeated destroy returns it again | The seam, which aborts on the second return, during the direct-destroy check |

A plain `break` after the first refusal is not observable. `mappings.clear()` destroys the remaining owners, and each destructor returns its mapping, so every mapping is still returned exactly once and the refusal is still reported. The owner's destructor provides this guarantee, so the planted defect also drops the remaining owners.

#### Supported limits

- Reservations are supported in the user envelope at 64 KiB-aligned bases, with whole-page sizes. A larger reservation is limited by the host's willingness to map it, and exhaustion is reported cleanly. The structural tests qualify up to 8 GiB. The reference model qualifies reservations of up to 1 MiB.
- Only whole-reservation release exists. Every page stays `Reserved` until MEM.2b.2 adds commit.
- No guest code can reserve yet: the operations have no service, and `VirtualAlloc` and `VirtualFree` stay unbound ([G2](#current-implementation-gaps)).
- Linux is not a qualified target. The backend uses only POSIX calls, so the runtime-only build still compiles there. As a portability check at MEM.2b.1a, the runtime-only Debug build and its six CTests passed in an Ubuntu 24.04 aarch64 container (GCC 13.3, 4 KiB host page, no network), including `runtime_reservation` and the rollback and direct-destroy checks. The resident-size probe is Darwin-only and prints 0 there.

### What MEM.2b.2 starts from

After MEM.2b.1, the address space owns native storage for one allocation class, returns it exactly once on every path, and has a test seam at the host backend. MEM.2b.2 adds commit and decommit to reservations, retained backing with its own account, explicit zeroing and the needs-clear record ([D-P7](#initial-backing-strategy)), the borrow check that release and decommit then need, and the [bounded refusal](#commit-during-outstanding-ownership) for a commit during outstanding ownership. The other items of [What MEM.2b starts from](#what-mem2b-starts-from) are unchanged.

## Current implementation gaps

These gaps were found at the reviewed revision, `cf96dde`. The runtime sources, and the compiler sources this list cites, are identical at `d291a0a`, so the list described `main` when MEM.2a began. A row names the task that has since closed it. None is a defect in the current supported scope unless stated. Each is a migration input.

| # | Gap | Evidence |
| --- | --- | --- |
| G1 | **Closed by MEM.2a.1.** No allocation identity or type. Registration kinds were implicit in which pointers a `Reservation` set. | `instance.h:29-35` at the reviewed revision. Now [`Allocation`](../runtime/src/core/address_space.h). |
| G2 | No reservation, commitment or decommit state. `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` have no bindings. | Service catalogue. `test_executable.py:3305-3307` asserts their absence. |
| G3 | Guest policy is scattered. The page size and stack geometry are public header constants mirrored by the compiler and Win32 process state. MEM.2a.3 gave core one guest page definition, which the `VirtualProtect` adapter shares. The compiler's mirror and the stack geometry remain. The literal `0x10000` (65536) means a placement hint, a TEB layout offset and PE allocation granularity in different places. MEM.2b.1 gave core the allocation granularity and the user envelope, which Win32's user-range constants share. The other uses remain. | `process.h:22,25-28`, `memory.h:18-22`, `process_state.cpp:49,60-62`, `instance.h:53,77`, `pe.cpp:405-409`, `virtual_memory.h` |
| G4 | **Closed by MEM.2a.3.** Permission state lived in three places: row ceilings, image-only `PageProtections` overlays owned by `ProcessImage`, and stack marks. Realization state was keyed by guest VA, so aliases of the same bytes could report different private state. The address space now owns page-state runs and backing-relative realization, row ceilings stay per view, and stack marks stay execution-safety metadata. | `page_protection.h:20-37` at the reviewed revision. Now the [implemented page-state boundary](#implemented-page-state-boundary) and the [alias contract change](#alias-realization-contract-change). |
| G5 | No complete instruction-level general path. The runtime resolver handles at most eight bytes in one row, excludes the stack and records writes. Fully accessible cross-row scalars report unsupported. | `guest_memory.cpp:382-475` |
| G6 | Fixed 4 KiB stack at a compile-time VA, one stack per process, PE stack fields unused, compiler stack recognition by constant compare. | `memory.cpp:108-125`, `process.h:25-28` |
| G7 | The strict stack profile conflates machine-defined and application-initialized bytes, and a read-modify-write needs every byte concrete, so a stack probe of fresh stack faults. | `memory.cpp:79-81` |
| G8 | Each heap block is its own registration, so object bounds define accessibility, and freed guest VAs are reused. | `heap.cpp` |
| G9 | Backing congruence is not guaranteed. Heap blocks align only their guest addresses, and the atomic lowering reports unsupported on native misalignment. Admitted descriptors can also hold aliases of one backing that no canonical start makes congruent. MEM.2a.2 records each backing's guaranteed alignment and derives congruence per view. No existing storage contract guarantees 16 bytes, heap blocks included, so no existing view is congruent by contract and the gap stays open for all of them. A sparse reservation's view, added by MEM.2b.1, is congruent by contract: its backing is host-page aligned and viewed from offset 0 at a 64 KiB-aligned base. Closing it needs a separately reviewed and qualified change to placement or admission. [Compatibility boundary](#congruence-compatibility-boundary) | `heap.cpp:8`, `memory.cpp:190-192`, `tests/unit/runtime_process.cpp:26-31`. The outcomes that the native check preserves: `test_atomic_backing_alignment` in `tests/integration/test_process.py` |
| G10 | **Implementation correction in MEM.G10a; production qualification outstanding.** Region-specific recovery rejects writable executable content; shared runtime admission requires immutable executable backing and excludes overlapping writable native views. Borrowed backing remains a trusted-host guarantee. [Executable-content stability contract](#executable-content-stability-contract) | `recovery.cpp` `validateFunction`, `leaf_recovery.cpp` `window`, `address_space.cpp` `admit` and `validLayout`, `process.cpp` `bindRegions`. [Scope and evidence](research/mem-g10-executable-coherence.md) |
| G11 | Fault descriptors carry no general guest instruction address or progress state. | `forge_rt_memory_fault` in `runtime.h` |
| G12 | No host backend. Writable image backing is materialized eagerly as zero-filled vectors, and there is no lazy commit. **Partly closed by MEM.2b.1:** a private host memory contract with a Darwin implementation exists, and sparse reservations use it. Image backing is unchanged, and no commit exists. | `process.cpp:236-301`. Now [`platform/host/memory.h`](../runtime/src/platform/host/memory.h). |
| G13 | Service bindings declare buffer direction and extent but not mapping mutation, callbacks, blocking or retained borrows. | [Service catalogue](../runtime/include/forge/service_signature.h) |

## Reconciliation with the research

The research audited the same revision as the current `main`, so no later commit changes its findings. The runtime claims in its audit table were checked against the source and hold, with the qualifiers below. [Research §2](research/guest-memory-investigation.md#2-audit-of-the-current-forge-implementation)

Corrections, qualifications and omissions:

1. **Execution modes.** The research describes managed processes only. Function-level entries own module backing and per-activation stacks, and their stack bytes are uninitialized native storage. "Process storage is zero-initialized" holds only for managed processes. See [execution modes](#execution-modes-in-scope).
2. **Stack read-modify-write.** The research's probe analysis does not name the current rule that a stack read-modify-write needs every byte concrete. Under the current strict profile, `ORQ $0,(RCX)` on fresh stack faults. See [stack probes](#stack-probes).
3. **Alias realization.** Private-page state is keyed by guest VA, not backing, and the artifact ABI admits same-byte aliases, so two aliases can report different realization. The research's rule that contents and dirty state belong to the backing is adopted, and the divergence was recorded as G4. MEM.2a.3 resolved it by keying realization by backing ([contract change](#alias-realization-contract-change)).
4. **Query purity.** The research's interface table says a query never commits. The measured VirtualQuery output probe does realize image pages. This document separates the pure target query from the ordinary effectful write of the output buffer.
5. **Stack growth placement.** The research's stack diagram places Windows growth policy inside the resolver flow, which would make core call Win32. This conflicts with the runtime boundary rule, and D-P1 proposes delivering policy as data instead.
6. **Guest policy location.** Policy is currently split across the public core header, Win32 and the compiler's PE checks, which the research's "Windows x64 profile" does not distinguish. See G3.
7. **Heap registrations.** Heap blocks are 16-byte-granular registrations that share guest pages, so a current registration is not a Windows reservation. Freed guest VAs are already reused, which is ABA-safe only under single execution.
8. **Immutable templates.** Immutable artifact bytes are LLVM constant globals and therefore host read-only. The research's observation that a 16 KiB host page can stay writable for Forge does not apply to them.
9. **Scalar resolver.** Besides the one-row rule, the runtime resolver also rejects stack accesses and accesses spanning two registrations, and it records private writes, so it is effectful.
10. **Atomics.** The 64-bit atomic alignment check is emitted in generated code and tests the native pointer as well as the guest address. Misalignment produces an unsupported result rather than a guest fault, so a host allocation detail can change the guest outcome (G9).
11. **Claim words.** Claims persist for the life of the backing they mark. They outlive a runtime instance only where the backing does, as with function-module globals. Managed and heap claims end with their owner.
12. **Writable code.** The research does not mention that writable executable sections were rejected only for PE-entry executables. MEM.G10a corrects the G10 admission paths; closure remains conditional on the required qualification above.
13. **Tooling preference.** The research cites a project preference for Go. The repository has no Go code and documents no such preference. The task sets Go as the MEM.1b default, which is D-P4.
14. **Bounded Win32 adapters in MEM.2b.** The research schedules them, but no current input needs them. See Q6.

## Reconciliation with CONC.1

The concurrent-execution investigation (CONC.1) is [PR 40](https://github.com/RecastIR/forge/pull/40), reviewed at `9af9fed`. It audited the same Forge revision, `cf96dde`, and took the guest memory research report as its input, not this specification. The report was not on the MEM.1a branch, so links to it are pinned to that commit rather than relative. It has since merged to `main`. [Reconciliation at MEM.1b.3](#reconciliation-at-mem1b3) Its content and evidence labels are not modified here. [CONC.1](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md)

CONC.1's labels map onto this document's labels: *Source-observed* facts are **Current**, *Requires validation* is **Needs evidence**, and *Proposed* mechanisms stay **Deferred** unless a MEM milestone already plans them. Its *mapping generation* is a [mapping revision](#terminology), and a backing *incarnation* is a backing ID that is never recycled while observable. Stack incarnation keeps its name.

Adopted as contract clarifications:

1. **Memory-event interface (§3.2).** The [access contract](#guest-memory-access-contract), with instruction scope, event atomicity and permitted optimization.
2. **Privacy (§3.5).** The observers row and [proof scope](#proof-scope-and-observers) for direct access, with matching rules for address provenance and loop hoisting.
3. **Fast and slow interoperability (§3.7).** [Interoperability across access routes](#interoperability-across-access-routes) and the shared-access row of the [future requirements](#requirements-for-future-concurrent-execution).
4. **LLVM boundary (§3.4).** The `volatile` row and the pinned-LLVM evidence boundary in the [LLVM assumptions](#llvm-pointer-aliasing-and-memory-model-assumptions).
5. **Independent obligations and completion (§5.1).** The identity paragraph and the statement that revocation completion is a Forge contract.
6. **Execution metadata (§5.6).** [Stack bytes and metadata under concurrency](#stack-bytes-and-metadata-under-concurrency).
7. **Conformance (§3.1 and §9).** Concurrent conformance in the [equivalence requirement](#equivalence-requirement) and the verification rows.
8. **MEM-C1 to MEM-C8.** The [coverage table](#coverage-of-conc1-memory-requirements).

Not selected here: the per-process event mutex as reference implementation, bounded leases with rendezvous, snapshot or epoch machinery, the one-to-one host carrier, the initial native scalar population, the shared-stack policy and wait coordination. They remain CONC.1 proposals, to be decided by its qualification plan.

CONC.1 ran no qualification experiments, and this revision runs none. Documentation checks and ordinary repository CI on this change are not evidence that concurrent guest execution is correct.

## Reconciliation at MEM.1b.3

MEM.1b.3 reconciled this specification with MEM.1b.1, MEM.1b.2, CONC.1, EXEC.1 and EXEC.2a at `main` [`d291a0a20f0a46abf77f4e060b669fd4cf5c6b67`](https://github.com/RecastIR/forge/commit/d291a0a20f0a46abf77f4e060b669fd4cf5c6b67), December 6, 2026. It is a documentation change. It implements no memory structure, changes no runtime, compiler, artifact or ABI behavior, adds no benchmark and rewrites no research record.

**Source audit.** The specification's **Current** labels and its [gap list](#current-implementation-gaps) were written against `cf96dde`. Between `cf96dde` and `d291a0a`:

- `runtime/` is identical, so every runtime source anchor in this document still holds.
- `compiler/` changed in `lift/cfg.cpp` and `lift/operands.h` only, for multibyte NOP admission (#48, #49). Memory lowering, image planning and address facts did not change.
- `tests/` gained the EXEC.2a fixtures and observation hooks, the multibyte NOP cases, the two research harnesses as targets excluded from the default build, and the `research_evidence` test. The runtime unit tests are unchanged.

No merged change since the original memory audit touches memory ownership.

**Runtime-provider work.** [RTP.3](runtime-provider-architecture.md#memory-allocation-and-storage-contracts) merged after the MEM.1b reports. It keeps one authoritative guest address space, gives a provider no mapping registry of its own and leaves backing and mappings with core. It introduces no conflicting ownership assumption. Its three requirements on the MEM milestones are carried in the [preserved contracts](#contracts-preserved-through-mem2-and-mem3) and in [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities) and [MEM.2a.2](#mem2a2--explicit-backing-ownership-and-canonical-views). RTP.3's own status rows describe its audited revision, `b9feb77`, and are left as written.

**Consistency review.** One focused review compared the reconciled decisions with the memory, execution and concurrency contracts.

| Area | Finding |
| --- | --- |
| D-P7 and revocation | Consistent. Retained storage changes when storage is reclaimed. Decommit, protection narrowing and release still revoke authority and advance the mapping revision. [Preserved contract 2](#contracts-preserved-through-mem2-and-mem3) |
| D-P7 and clean reuse | Consistent. Explicit zeroing and reset of realization state satisfy [invariant 11](#invariants). |
| D-P6 and the ordinary-allocation baseline | Consistent once stated: anonymous `mmap` and `munmap` are part of the baseline for sparse reservations and are not an optional capability under P8. |
| Bounded refusal and forward progress | Consistent. A commit never waits on a scope that the same execution holds. [Forward-progress rules](#deadlock-and-forward-progress-rules) |
| Guard growth and restartability | Consistent, with an owner. Guard growth is an internal retry of an uncommitted event. MEM.3 qualifies its effect boundary, as [EXEC.1](research/guest-execution-state-research.md#decisions-left-open) requires. |
| Fault attribution and the result ABI | Consistent. Attribution is additive through a versioned mechanism, and `forge_rt_process_result` does not change. |
| Mapping revision scope | Bounded. The research harness advanced a revision per allocation. This specification defines the revision over the address space, and the [initial access strategy](#initial-access-strategy) starts with that simplest scope. |
| Realization by backing and preserved query behavior | A real tension, bounded inside [MEM.2a.3](#mem2a3--authoritative-sparse-page-state) as an explicit contract change for aliased writable backings. |
| Allocation identity and backing cardinality | Consistent once separated. Current registrations include an address-only reservation (the imported-function address range) and a managed image whose rows use several backings, so an allocation cannot carry exactly one backing identity. [MEM.2a.1](#mem2a1--authoritative-address-space-ownership-and-identities) introduces allocation identity only, and [MEM.2a.2](#mem2a2--explicit-backing-ownership-and-canonical-views) introduces backing identities and views with no cardinality constraint. |
| Congruence and admitted aliases | A real tension, bounded. Universal congruence and preservation of admitted aliases cannot both hold, because the managed-process fixture has two views of one backing that no canonical start makes congruent. MEM.2a.2 preserves current placement and guarantees congruence only where that placement establishes it, within a [compatibility boundary](#congruence-compatibility-boundary). G9 stays open beyond it. |
| Retained storage and residency | Consistent once stated. Retaining storage after decommit guarantees neither a smaller host footprint nor continued residency, which the host OS controls. [Known tradeoffs](#initial-backing-strategy) |
| Access admission and execution safety | Consistent once stated. Page state establishes commitment and permission, and execution-safety metadata can still refuse an access. [Preserved contract 1](#contracts-preserved-through-mem2-and-mem3) |

**CONC.1 location.** The CONC.1 report has merged to `main` as [`docs/research/concurrent-guest-execution-research.md`](research/concurrent-guest-execution-research.md) (#40). Links written for MEM.1a stay pinned to the reviewed commit `9af9fed`, because they identify the text that was reviewed. Links added by MEM.1b.3 are relative.

**Not established by MEM.1b.3.**

- It ran no measurement and no research harness. It did not discharge the [outstanding research verification](#outstanding-research-verification); MEM.1b.2-V later supplies separate native evidence.
- It did not qualify any production transaction, access path or cache. Those belong to MEM.2a.4 and MEM.2b.
- It ran no Windows reference probe. The [probe questions](#questions-for-windows-reference-probes) are unchanged.
- Documentation checks and ordinary repository CI on this change are not evidence for any decision above.

## Sources

- [Guest virtual memory investigation](research/guest-memory-investigation.md): the research input, its pinned revisions and its [primary source ledger](research/guest-memory-investigation.md#163-primary-sources).
- [Concurrent guest execution and shared-memory semantics](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md): the CONC.1 research input, pinned to its reviewed commit, with its [evidence ledger](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#8-evidence-ledger).
- MEM.1b measurements: [resolver and region caches (MEM.1b.1)](research/region-cache-measurements.md) and [backing storage and sparse commitment (MEM.1b.2)](research/backing-storage-measurements.md), with their revisions in the [research evidence ledger](#research-evidence-ledger).
- Execution research: [guest execution state and control transitions (EXEC.1)](research/guest-execution-state-research.md) and [managed fault and effect boundary qualification (EXEC.2a)](research/managed-fault-effect-qualification.md).
- [Runtime provider architecture (RTP.3)](runtime-provider-architecture.md), for the provider requirements on the MEM milestones.
- Forge source at the reviewed revision: [core instance](../runtime/src/core/instance.h), [registration](../runtime/src/core/registration.cpp), [guest memory](../runtime/src/core/guest_memory.cpp), [process image](../runtime/src/core/process_image.h), [page protection](../runtime/src/core/page_protection.h), [image query](../runtime/src/core/image_query.cpp), [heap](../runtime/src/core/heap.cpp), [process ABI](../runtime/include/forge/process.h), [runtime ABI](../runtime/include/forge/runtime.h), [memory lowering](../compiler/src/lift/memory.cpp), [execution checks](../compiler/src/lift/execution_checks.cpp), [image planning](../compiler/src/lift/image_memory.cpp), [address facts](../compiler/src/lift/address_fact.h).
- Windows behavior: [VirtualAlloc](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc), [VirtualFree](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree), [guard pages](https://learn.microsoft.com/en-us/windows/win32/memory/creating-guard-pages), [thread stack size](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size), [allocation granularity](https://learn.microsoft.com/en-us/windows/win32/memory/comparing-memory-allocation-methods).
- Instruction behavior: [Intel SDM volume 3A](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf).

## Bounded workspace observation consumer

The [selected-root observation route](runtime-architecture.md#selected-root-workspace-observation)
is a consumer of the existing image rows, invocation associations and checked-copy
preflight. Its observer buffers are separate native allocations; metadata borrows do
not authorize direct backing access. Complete initialization and readback cover the
same admitted occurrence used by translated scalar loads and stores. Validation is
repeated by each copy; it is never retained as an access grant. The
[A1.EXEC.1 candidate record](research/application-workloads/a1-exec1/README.md) records
coverage and limitations without creating a new memory resolver or mapping class.
