# Guest virtual memory architecture

This document specifies how Forge represents and accesses the memory of a translated Windows guest. It defines one authoritative guest address space, the state it holds, who owns that state, how generated code and runtime services may access it, and how the compiler and runtime agree on what an optimization may assume. It is the contract for the MEM milestones: experiments (MEM.1b), the common foundation (MEM.2a and MEM.2b), managed stacks (MEM.3) and stack-balanced startup recovery (MEM.4). [Research input](research/guest-memory-investigation.md) · [Concurrency research (CONC.1)](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md) · [Program architecture](program-architecture.md#guest-invocation-and-memory) · [Runtime architecture](runtime-architecture.md#guest-process-and-address-space)

## Status and scope

**Status.** MEM.1a, architecture and semantic contracts. This revision of the document changes no compiler or runtime behavior. It was written against Forge `cf96dde`, the revision audited by the research report and still the head of `main` when this specification was written, and it re-audits the runtime and compiler sources at that revision. [Reconciliation with the research](#reconciliation-with-the-research)

This revision also incorporates the bounded memory requirements of the concurrent-execution investigation (CONC.1). It separates access resolution and authority from memory-event semantics, scopes direct-access proofs to their observers, and states the interoperability, conformance and stack-metadata obligations that future concurrency must meet. It does not enable concurrent execution or select a shared-memory implementation. [Reconciliation with CONC.1](#reconciliation-with-conc1)

Every contract below carries one of four labels.

| Label | Meaning |
| --- | --- |
| **Current** | Implemented and exercised at the reviewed revision. A source or test anchor identifies the evidence. |
| **Planned (MEM.x)** | An accepted target for the named milestone. It is not implemented. |
| **Deferred** | Outside the initial VM milestones. It needs its own task and consumer. |
| **Needs evidence** | Waits on MEM.1b measurements, Windows reference probes or a concrete consumer. |

Decisions are recorded in the [decision log](#decision-log) as established, proposed for maintainer approval, or open. A proposed decision is a recommendation, not an adopted contract.

### What this document owns

This document owns the guest memory model, the distinctions between ownership, permission, commitment and residency, the access-strategy contracts, the compiler/runtime memory contracts, the managed stack architecture, the difficult-case support boundaries and the conformance strategy. The [program architecture](program-architecture.md#guest-invocation-and-memory) continues to describe how the compiler currently lowers stack and image accesses. The [runtime architecture](runtime-architecture.md#guest-process-and-address-space) continues to describe the current C ABI, registration, checked guest buffers and the Win32 memory adapters. Where those documents describe current behavior that this document plans to change, they are labelled as the current contract and link here.

### Execution modes in scope

Forge has more than one execution mode, and they own guest memory differently today. The address-space model applies to managed processes first.

| Mode | Current memory ownership | Relationship to this model |
| --- | --- | --- |
| Managed process artifact (`forge_rt_process_*`, standalone executables) | One process occurrence owns private writable image backing, borrows immutable artifact bytes, owns its stack and execution context, and its core instance owns the reservations and heap blocks. [Resource ownership](runtime-architecture.md#resource-ownership-and-borrowing) | **Governed.** The address space, page state, stacks and access strategies in this document target this mode. |
| Checked function entry (`--checked-memory`) | The generated module owns its image backing globals. Each outer activation owns a 4 KiB stack at the same fixed guest VA. A host can lend its own backing through a `forge_rt_image` descriptor. [Function-level entry ownership](runtime-architecture.md#function-level-entry-ownership) | **Legacy mode.** Its current contracts remain. Host-lent storage is the *borrowed external backing* kind below. Whether this mode migrates to the model is [open question Q1](#questions-for-maintainers). |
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

**Derived invariant: backing congruence.** Native backing is congruent to its guest addresses modulo at least 16 bytes, so every alignment-dependent outcome depends only on the guest address. This follows from P3 and P7. **Current:** the 64-bit atomic lowering checks `(native | guest) & 7` and reports an unsupported result if either address is misaligned, and heap blocks align their guest address to 16 bytes without checking native alignment. [Atomic lowering](../compiler/src/lift/memory.cpp) · [Heap placement](../runtime/src/core/heap.cpp) **Planned (MEM.2a):** each backing guarantees congruence, so alignment checks consult only the guest address.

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
| Registration (current) | A core `Reservation` entry and its rows. It covers an image, an active stack, a heap block, the process-parameter mapping, CRT stream storage or the imported-function address range. [Instance records](../runtime/src/core/instance.h) | A Windows reservation |
| Row (current) | A contiguous guest range with one native start and an R/W/X ceiling, in an image descriptor or region template. Generated code and runtime documents also call it a mapping row or interval. | A backing object |
| Allocation | **Planned (MEM.2a).** A guest-visible reservation with a stable allocation ID, base, size, type, allocation protection, owner and release rules. | A heap object or a host mapping |
| Guest page | The 4 KiB unit of commitment and protection under the Windows x64 policy. | A host page |
| Commitment | Guest page state promising that contents exist and are charged against the guest commit budget. A newly committed anonymous page reads as zero. | Host residency or accessibility |
| Accessibility | Whether an access of a given kind is permitted now. It combines commitment, permission, modifiers and execution-safety state. | Commitment |
| Guest permission | Read, write and execute rights plus modifiers such as guard and copy-on-write, for one guest page in one view. | Host mapping protection |
| Backing object | The owner of guest byte contents, identified by a stable backing ID. Kinds: anonymous private, image template, borrowed external and, later, shared or file backed. | A guest VA range |
| Backing view | A `(backing, offset, length)` placed at a guest range. A second view of the same bytes is an alias. | A host mapping |
| Canonical host byte view | The one native address range through which all CPU accesses to a backing's bytes are made. | A guest VA |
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
| Guest platform policy | Selected by managed process composition. Win32 owns API semantics. | Enforcement parameters held by core | Host page size | **Current:** constants scattered across the public header, core, Win32 and the compiler. See [gaps](#current-implementation-gaps). |
| Allocation identity and ownership | Core address space | Query results, placement hints | Commitment or backing ownership | **Current:** one `Reservation` per registration with no allocation ID or type. **Planned (MEM.2a).** |
| Commitment | Core page-state runs inside an allocation | Query coalescing, caches | Host residency | **Current:** every registered byte is treated as committed. VirtualQuery reports measured image-header padding as reserved. |
| Guest permissions and modifiers | Core page-state runs, per view | Effective access runs, row ceilings in generated tables | Host protection | **Current:** row ceilings, image-only read-only overlays and stack marks. |
| Backing objects and contents | Core address space for identity and lifetime. The host backend provides native storage. | Canonical host byte view | That a guest VA is unique | **Current:** writable vectors per occurrence, heap block vectors, linked artifact constants and Windows-state storage. |
| Backing views and aliases | Core address space | Rows | Identical permissions for every alias | **Current:** writable section aliases share one backing and claim word. |
| Host mappings | Host backend | None | Guest allocation or commitment | **Current:** none. All backing is ordinary C++ storage or linked constants. |
| Host residency | Host OS | Statistics only | Any guest state | **Current:** never observed. |
| Execution-safety metadata | Core stack context | Inline checks in generated code | Page protection | **Current:** per-byte stack marks in the execution context. |

Byte contents, write versions and dirty state belong to the backing. Permissions belong to each view. Execution-safety metadata belongs to the stack backing and its incarnation, so a non-stack alias of stack bytes cannot bypass a protected return slot. [Research §9.3](research/guest-memory-investigation.md#93-cow-aliases-and-metadata-ownership)

### Required distinctions

| Distinction | Rule | Current state |
| --- | --- | --- |
| Reserved versus committed | A reserved page belongs to an allocation but has no contents. Every access to it faults. Committing it produces zero contents. | **Current:** no reservation API. Only measured image-header padding is reported as `MEM_RESERVE`. [VirtualQuery](runtime-architecture.md#managed-windows-x64-virtualquery) |
| Committed versus accessible | A committed page can be `PAGE_NOACCESS` or guarded. Accessibility also depends on permission, modifiers and execution-safety state. | **Current:** read-only overlays on admitted image data. |
| Guest commitment versus host residency | Commitment is a guest content and accounting promise. Residency is OS-managed and never guest-visible. Host advice such as `madvise` never publishes a decommit. | **Current:** no host VM facility is used. |
| Guest permission versus host mapping permission | Guest permission is enforced by proof, cache check or resolver. Host protection is a ceiling or an optimization. | **Current:** software enforcement only. |
| Allocation ownership versus backing ownership | An allocation names guest VAs. A backing owns bytes. Release retires a view. Destruction of bytes waits for every borrower. | **Current:** the occurrence owns writable backing, immutable bytes are borrowed from the linked artifact, and claim words bind writable backing to one occurrence. |
| Heap objects versus VM allocations | `malloc` objects are CRT records inside VM allocations. Instructions see page accessibility, not requested object size. Stricter object diagnostics are a verification policy. | **Current:** every heap block is its own registration, so object bounds define accessibility. See [Q7](#questions-for-maintainers). |
| Guest execute permission versus native executable mapping | Guest execute permission governs guest instruction fetch. Translated ARM64 code lives in the Mach-O text, never in guest backing, and no guest backing is host-executable. | **Current:** code rows carry R and X ceilings. No guest backing is executable on the host. |
| Machine-defined versus application-initialized bytes | A byte can have a defined machine value without having been written by the application. | **Current:** stack marks conflate the two under the strict profile. See [byte state](#byte-state-dimensions). |

### Invariants

1. **Single owner.** Each category above has exactly one authoritative owner. Derived state records its source and is invalidated or recomputed before it can disagree.
2. **Range arithmetic.** Guest ranges are a start and a length with overflow-safe checks, so a byte at `UINT64_MAX` is representable. Guest-policy validity, such as the Windows user VA range, is a separate check. **Current.** [Guest range checks](../runtime/include/forge/guest_range.h)
3. **Disjoint allocations.** Allocations in one address space are disjoint, and page state exists only inside an allocation. **Current** for registrations. [Registration](../runtime/src/core/registration.cpp)
4. **Access rule.** An access is permitted only if every byte lies in a committed page whose current permission, modifiers and execution-safety state allow that access kind.
5. **Backing outlives users.** Backing bytes stay valid while any borrow, lease or external user can reach them. Releasing a view never frees bytes a borrower can still use.
6. **Revocation before success.** A mutation that removes or narrows access reports success only after no previously admitted authority can still perform an access the new state denies.
7. **Derived state never grants.** Caches, runs and proofs never invent commitment or permission. They describe a subset of the authoritative state for their validity scope.
8. **Proofs are pure.** A proof has no guest-visible access, fault, commitment, copy-on-write, guard transition or dirty-tracking effect. Internal lifetime bookkeeping is allowed.
9. **Backing congruence.** See the [derived invariant](#architectural-principles).
10. **Outcome separation.** A host failure is never reported as a guest fault, and a guest fault is never reported as a host failure. See [outcome classification](#outcome-classification).
11. **Clean reuse.** A reused allocation, page or stack never inherits obsolete origin marks, protected return marks, realization state or dirty state.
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

**Current:** each CRT allocation is a 16-byte-aligned heap block with its own vector, registration and claim, and freeing it removes the registration before releasing the bytes. Several blocks can share one guest page, so a heap registration is not a Windows reservation. Free lowers the placement hint, so a later allocation can reuse a freed guest VA. [Core heap](../runtime/src/core/heap.cpp) · [CRT heap policy](runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage) Whether suballocation replaces per-object registrations is [Q7](#questions-for-maintainers).

### Evolving the current registrations

The model refines existing structures rather than replacing them. No new index structure is mandated before MEM.1b measures live-region counts and mutation patterns.

| Current structure | Role in the model | Migration note |
| --- | --- | --- |
| Sorted, disjoint `std::vector<Reservation>` searched with `upper_bound` (`instance.h:29-35,78`, `guest_memory.cpp:30-102`) | Allocation index | Keep the sorted vector until evidence favors a tree or radix index. A registration gains an allocation ID and type. |
| Image rows and region templates (`forge_rt_image_region`, `forge_rt_region_template`) | Backing views with permission ceilings | A row becomes `(guest range, backing ID, offset, ceiling)`. |
| `PageProtections`: source section table plus `readOnly` and `privatePages` interval overlays keyed by guest VA (`page_protection.h:20-37`) | First page-state runs | Generalize beyond image data. Ownership currently sits with `ProcessImage`. Moving it to the address space is [Q10](#questions-for-maintainers). |
| `WritableBacking` vectors, `HeapBlock` vectors, linked immutable artifact bytes, Windows-state storage | Backing objects: anonymous private, image template, borrowed | Claim words become the backing's exclusive-ownership mark. Shared writable backing would be a new, explicit backing type. |
| Stack registration inserted at entry and erased at leave (`registration.cpp:298-338`) | Stack allocation within a stack context | **Planned (MEM.3).** |
| Image query over source sections and overlays (`image_query.cpp`) | Query over page-state runs | Queries keep reporting guest structure only, never backing chunks, heap bins or host mapping splits. |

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

**Current:** none of these transitions exists as a general operation. The image-only subset changes RW to RO and back and records first writes as private realization. [Managed guest page protection](runtime-architecture.md#managed-guest-page-protection) **Planned:** the core transitions in MEM.2a and MEM.2b. Guard handling for managed stacks in MEM.3. Generic guard delivery and copy-on-write are [deferred](#difficult-cases).

### Commitment accounting and resource failure

Windows separates reserving address space from committing charge and guarantees zero-filled newly committed memory, while physical pages need not be resident. [Research §5.4](research/guest-memory-investigation.md#54-commitment-and-host-resource-failure)

- **Planned (MEM.2a):** each process has an explicit guest commit budget charged on commit and released on decommit or release, independent of host residency.
- **Current** budgets are different limits and remain so. The compiler limits emitted artifacts to 32 MiB of embedded initialized bytes, 32 MiB of immutable extent, 256 MiB of writable virtual extent and 8 MiB per executable section mapped as data (`image_memory.cpp:18-20`). The CRT limits its heap to 64 MiB including a 256-byte charge per allocation (`process_heap.cpp:11-13`). Neither is a guest commit budget. Planned: the CRT budget stays CRT policy and is also charged against the commit budget, and the image budgets stay compiler limits.
- A host allocation failure during commit or publication is a runtime status (`FORGE_RT_RESOURCE_EXHAUSTED`), or a Windows API error where the guest policy defines one and Win32 maps it. Resources are staged before publication, so failure leaves no partial state.
- **Planned (MEM.2a):** every fallible step of a transaction happens before publication. That includes bookkeeping allocation and capacity reservation as well as native acquisition and host protection changes. Publication and rollback neither allocate nor fail. A step that can fail after publication begins cannot be rolled back without loss, because earlier steps may already have cleared contents or published state. [MEM.1b.2 follow-up](research/backing-storage-measurements.md#follow-up-corrections)
- Darwin's overcommit and memory-pressure behavior does not reproduce Windows commit accounting. Forge does not claim precise Windows out-of-memory behavior, and host termination under extreme memory pressure is outside what the runtime can guarantee.

### Mixed page granularity

These quantities are distinct even when they happen to be equal on one machine.

| Quantity | Owner | Value |
| --- | --- | --- |
| Guest page | Guest platform policy | 4 KiB for Windows x64. **Current:** `FORGE_RT_GUEST_PAGE_SIZE` (`process.h:22`). |
| Guest allocation granularity | Guest platform policy | 64 KiB for Windows x64. **Current:** literals only. |
| Host page and remap granularity | Host backend, discovered at launch | Typically 16 KiB on Apple Silicon. Never assumed. |
| Backing chunk size | Host backend choice | **Measured by [MEM.1b.2](research/backing-storage-measurements.md).** Chunks of 4 KiB, one host page and 64 KiB all satisfy the contract. The recommendation is no chunking: an ordinary private anonymous allocation's backing spans its reservation. It awaits acceptance ([D-P5](#proposed-decisions)). |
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
| Common memory core | Address-space ownership, allocation identity, validated page-state transitions, backing lifetime and aliases, access validation, common fault representation, transactional publication and rollback, stack contexts and execution-safety metadata, borrow scopes | `runtime/src/core/`: registration, guest memory, page protection, image query, heap and process | Depend on Win32 or CRT implementations, or interpret Windows API flags |
| Host memory backend | Native reservations, anonymous and other backing allocations, native mappings and their destruction, host alignment and page size, native protection and reclamation, capability discovery | None yet. Backing is allocated as C++ storage inside core. Future Mach and POSIX VM adapters belong in `runtime/src/platform/darwin/`. [Runtime boundaries](runtime-architecture.md#runtime-component-boundaries) | Expose or decide guest semantics |

The runtime boundary already requires core to stay independent of Win32 and CRT. The guest policy therefore cannot be a core call into Win32. **Proposed, pending maintainer approval ([D-P1](#proposed-decisions)):** managed process composition selects the guest platform policy and gives core an immutable typed value of enforcement parameters: page size, allocation granularity, valid VA range and stack reserve, commit and guard geometry. Core applies transitions and stack growth mechanically from those parameters. Win32 keeps API flag translation, rounding, errors and query coalescing. If maintainers prefer no policy type before a second guest exists ([Q5](#questions-for-maintainers)), the minimum is to consolidate the Windows constants in one core header.

The baseline backend uses ordinary native allocation. Whether MEM.2 needs host VM facilities such as `mmap` or `mach_vm_allocate` for lazy commit, large sparse reservations or stable addresses was a MEM.1b question.

**Measured by [MEM.1b.2](research/backing-storage-measurements.md):**

- Host VM facilities are not needed for correctness. Ordinary chunks and bounded arenas pass the same conformance checks as a mapped range.
- Ordinary chunks and arenas hold a multi-gigabyte reservation without allocating anything. They do it by splitting an allocation's bytes into separately allocated pieces.
- Keeping one contiguous canonical range for a sparse reservation needs storage that the host materializes on first use. An anonymous `mmap` provides that directly.

**Proposed, pending maintainer approval ([D-P5 to D-P7](#proposed-decisions)):** an ordinary private anonymous allocation initially uses one contiguous range covering its reservation, taken with anonymous private `mmap` when the reservation is sparse and returned with `munmap`. This is an initial storage policy for that allocation class, not a rule for every allocation. `mprotect`, `madvise` and Mach VM calls are not adopted. MEM.2a itself needs no VM call, because it introduces no sparse reservation.

Avoid destructive fixed host mappings as an address-collision workaround: guest VAs stay stable while host bytes live at any safe address. [Research §5.1](research/guest-memory-investigation.md#51-native-process-mechanisms)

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
| Alignment | The access satisfies any instruction alignment rule, evaluated on the guest address. | Backing congruence plus guest address facts |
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

**Current:** no cache exists. **Needs evidence (MEM.1b):** whether to add one, and its form. This document selects no size, associativity or page-TLB design. [MEM.1b.1](research/region-cache-measurements.md) measured region caches under single managed execution. On its synthetic workloads it recommends pursuing a one-entry last-run cache, not 8 or 16 entries, and leaves the choice between one and four entries to real access traces. It adopts nothing.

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

**Current:** no guest memory validation is hoisted. Every access is checked per instruction or covered by the sealed-image contract. **Needs evidence (MEM.1b):** the break-even point for hoisted spans.

### Mapping-changing operations

Protect, decommit, release, remap and copy-on-write establishment are mapping mutations. Before reporting success, a mutation invalidates caches and borrows over the affected range and ends the proof scopes that depend on it. A mutation that would invalidate a proof compiled code still depends on must fail with a tagged unsupported result unless Forge has a valid execution strategy for the new state. See the [sealed-image contract](#sealed-image-contract).

### Guest fault ordering

A guest fault belongs to its original instruction in program order. Effects of earlier instructions remain, and later instructions do not run. A fault descriptor carries the guest instruction address, the effective VA of the first failing byte, the width, the read, write or execute intent, the architectural reason and, for instructions that permit partial effects, the progress made. Guest fault, unsupported instruction or semantic case, host resource failure and invalid runtime use stay distinguishable. **Current:** `forge_rt_memory_fault` carries address, access and reason, and bounded table calls add the instruction RVA and table origin. A general guest RIP and progress state are not carried. [Failure domains](runtime-architecture.md#checked-guest-buffers) **Planned:** extend the descriptor through a versioned interface when a consumer needs it.

[EXEC.1](research/guest-execution-state-research.md#9-requirements-by-consumer) investigates the state, instruction-effect and cleanup boundaries that MEM.2b and MEM.3 must preserve. Its proposed transition contracts distinguish terminal diagnostics, memory quiescence and resumable guest context without changing this milestone sequence or enabling exception dispatch. [EXEC.2a](research/managed-fault-effect-qualification.md#diagnostic-assessment) measures today's terminal behavior: earlier effects survive and later effects do not run, but the production result lacks the instruction address, width and refusal kind, and REP progress is visible only to private test observation.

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
| 5 | Bounded, forward and cursor table calls | `lift/bounded_table.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Initial target set. The cursor cell is writable by design. | Guarded: slot range and alignment, target membership, count bound | Targets in immutable executable code with stable unwind data | Fail-stop. No change. |
| 6 | `_initterm` initializer and `_onexit` termination targets | `lift/initializer_table.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Initial target set and endpoint cells | Guarded: range equality and target dispatch | Endpoint cells read as immutable pointers | Fail-stop. Endpoint cells stay sealed. |
| 7 | `jmp [rip+IAT]` thunks and `call [rip+IAT]` bind a service from import metadata without reading the slot | `lift/recovery.cpp`, `pe/pe.cpp` | The slot never changes. Descriptor, name and lookup bytes are stable. | Trusted | IAT bytes are excluded from writable data rows. Published slot rows are read-only. | Keep IAT rows read-only. Supporting guest IAT patching would require reading the slot at the call, as the register-call form already does. |
| 8 | Register-held import calls | `lift/guarded_call.cpp`, `lift/lift.cpp` | — | Guarded: equality with the live slot value | Read-only slot rows | Fail-stop. No change. |
| 9 | Tail, table and callback targets have stable unwind metadata | `analysis/analysis.cpp`, `lift/recovery.cpp` | Content-stable `.pdata` and `.xdata` | Trusted, admission only | Not relocated and not loader-written | Seal the metadata. |
| 10 | Decoded instruction bytes, direct targets and non-returning classification | `lift/cfg.cpp`, `lift/recovery.cpp`, `lift/lift.cpp` | Content-stable, execute-valid code | Trusted | Executable sections are read from the snapshot. Writable executable sections are rejected only for PE-entry executables (`pe/pe.cpp:438-441`). | Seal code pages, including against execute-permission removal. See [gap G10](#current-implementation-gaps) for function lifts. |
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

## Ownership, mutation and concurrency

### Current guarantees

The initial VM milestones keep Forge's single managed execution model. These **current** properties make a native backing pointer valid from resolution until the end of the guest instruction that uses it.

- A managed process admits exactly one run from `Ready`, with one guest thread. Running pins the occurrence, and its core instance rejects host registration, detach and thread management. [Process lifecycle](runtime-architecture.md#12f--process-lifecycle-integration) · [Managed process](../runtime/src/managed_process.cpp)
- Mapping mutation is synchronous through the active invocation. Services run on the guest's host thread and take the instance mutex. No other host thread mutates the address space during a run.
- Published backing is owned by the occurrence and does not move. Writable vectors are not resized after registration, heap blocks live in `std::map` nodes, and resolved pointers address backing rather than the registration vector.
- Freeing a heap block removes its registration before releasing its bytes, so the next guest access re-resolves and faults.
- The runtime scalar resolver therefore returns its pointer after releasing the mutex, relying on registration and admission to pin backing through the instruction (`guest_memory.cpp:428-430`).
- Checked copies hold the instance mutex through preflight and transfer. A concurrent detach waits for an in-progress copy, which a test build proves by pausing a copy after preflight. [Transfer race test](../tests/unit/runtime_memory.cpp)
- The copy lock does not serialize direct translated accesses. That is safe only because a managed process has one guest thread. [Concurrency boundary](runtime-architecture.md#guest-memory-concurrency-boundary)
- Function-level hosts keep their stop-and-drain precondition before destroying an instance or releasing lent storage. [Process mappings and lifecycle](runtime-architecture.md#process-mappings-and-lifecycle)

**Planned (MEM.2 and MEM.3):** any cache or borrow introduced by these milestones is invalidated at mapping-changing service transitions and at the end of its scope. No cached pointer survives a service call that may mutate mappings.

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

Stable contiguous backing, as proposed in [D-P5 to D-P7](#proposed-decisions), simplifies physical retirement and reclamation because ordinary decommit does not release native storage. It does not eliminate the need to revoke old access authority, invalidate derived access state such as caches, proofs and resolved views, and coordinate mapping mutations. Every revoking operation remains subject to the mapping revocation and mutation completion rows above and to the [CONC.1](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#51-four-independent-obligations) and [EXEC.1](research/guest-execution-state-research.md#accepted-constraints-this-investigation-preserves) contracts. Reuse eligibility is separate again: retained storage serves only its own backing identity, and only after it is cleared.

Three identities stay distinct. A backing ID that is never recycled while anything can observe it is the backing's incarnation, so non-stack backing needs no separate incarnation field. A [mapping revision](#terminology) versions view and permission state and changes without changing backing identity. A stack incarnation identifies one use of a stack context and its safety metadata. Reusing a guest VA is likewise distinct from reusing the bytes behind it. A VA can be reused with new backing while an external user still retains the old backing, but the old bytes and their execution-safety identity are reused only after every reference to them ends.

The mapping revocation and mutation completion rows are an explicit Forge contract. Windows documents the guest-visible effects of `VirtualProtect` and `VirtualFree`, but no protocol for accesses already in flight on other threads. Forge adopts the stronger completion rule deliberately and does not attribute it to Windows.

These rows cover memory. CONC.1 lists the other gates for enabling concurrency, including guest-thread state, waits and diagnostics for unsupported forms, which are outside this document. [CONC.1 enablement gates](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#before-enabling-concurrent-execution)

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

No requirement is left without an owning contract. The remaining gaps are implementation gaps: the **Planned** items in the last column do not exist yet, and the column names the milestone that adds each one.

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
| Dynamic bounds | Generated code takes stack bounds from the execution context instead of compile-time constants. The delivery mechanism and the ABI change are [Q3](#questions-for-maintainers). |
| Guard and growth | An access to the managed stack guard commits the next page or run, moves the guard, updates the bounds and the guest-visible TIB fields consistently, and then completes the instruction. An access that skips the guard into reserved space faults, never silently committing a hole. A generic `PAGE_GUARD` on other memory is a one-shot alarm, not a growth request. The growth mechanism's delivery to core is [Q4](#questions-for-maintainers). |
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

**Policy.** The long-term normal execution contract allows Windows-compatible reads of machine-defined storage. The current strict behavior, where a read before any guest store traps, remains available as an explicit verification profile. Changing the default is a contract change with its own tests, not a mass update of failing expectations, and it is [Q2](#questions-for-maintainers). Adding a machine-defined mark state also changes the current mark contract. Forge never reads uninitialized native storage or emits LLVM poison to model unspecified guest bytes. A machine-defined profile for function-level stacks would therefore need to initialize their native bytes.

### Stack probes

The GCC 12.2 `___chkstk_ms` helper used by the pinned MinGW startup takes the size in RAX, saves RCX and RAX, descends in 4 KiB steps and probes each page with `ORQ $0,(RCX)`. [GCC source](https://github.com/gcc-mirror/gcc/blob/2ee5e4300186a92ad73f1a1a64cb918dc76c8d67/libgcc/config/i386/cygwin.S)

- Probes are supported through ordinary instruction recovery and guest memory semantics, never a symbol-specific runtime shortcut. Recovering the helper needs bounded recovery of stack-balanced functions without unwind metadata, which is **Planned (MEM.4)**. **Current:** recovery rejects it as an inferred leaf that modifies RSP. [Startup boundary](../tests/differential/fixtures/startup/README.md#persistent-destructor-cursor)
- The probe is a read-modify-write. It needs write permission, performs guard and growth effects and sets flags. LLVM must not delete it because the stored value equals the loaded one.
- Under the current strict profile a read-modify-write needs every byte concrete, so a probe of fresh stack faults. MEM.3 needs either the machine-defined profile or an access-only exemption proved for values that do not escape. The exemption must keep access, origin and return-slot protection, and must never manufacture initialization or concrete provenance. This choice is part of [Q2](#questions-for-maintainers).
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
| Cross-page access within one row | Allowed only if every byte's page allows it. Report the first failing byte. | Row checks cover the full width, and protection overlays deny writes by page. | Supported | Page runs keep first-failing-byte reporting. |
| Cross-row or cross-allocation load | Gather bytes from each segment in little-endian order, or fault at the first failing byte. | A fully accessible crossing scalar reports unsupported. A partly inaccessible one faults at the first failing byte. [Scalar boundaries](runtime-architecture.md#12f--process-lifecycle-integration) | Initial VM foundation (MEM.2b) | General-path segment plans. Turning unsupported into success is an observable contract change, [Q11](#questions-for-maintainers). |
| Cross-row store, read-modify-write or atomic | Follow the instruction's partial-effect and fault rules. | Same as loads. | Needs evidence | Windows and instruction-set records of split effects. |
| Unaligned scalar | Little-endian byte order at any address. | Supported through byte-aligned accesses. | Supported | Backing congruence. |
| Unaligned or split atomic | Split-lock behavior depends on CPU and OS policy. | Reports unsupported (`memory.cpp:190-192`). | Needs evidence, and deferred with concurrency | Machine-policy records and a shared-access protocol. |
| Partial instruction effects | Preserve the instruction's progress and partial effects, including string progress and masked lanes. | Scalars fail before any data transfer. `REP STOSQ` checks each iteration and keeps the progress of completed iterations. [Supported x86-64 forms](lifting.md#supported-x86-64-forms) | Needs evidence | Per-instruction effect model before enabling crossing or vector forms. |
| Read-modify-write | Requires write permission, performs guard effects and sets flags. An identity write is still a write. | Supported for concrete bytes. On the stack, every byte must be concrete. | Supported. Fresh-stack read-modify-write is initial VM foundation (MEM.3). | Resolution of Q2. |
| Guard-page access | A managed stack guard grows the stack. A generic `PAGE_GUARD` is a one-shot violation. | Not supported. | Stack guard: MEM.3. Generic guard: Deferred, pending exception delivery. | Exception delivery for generic guards. |
| Commit, decommit and recommit | Commit reads as zero. Recommitting a committed page keeps it. Decommit discards contents. Works per 4 KiB guest page on a 16 KiB host. | Not supported. `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` have no bindings. | Core transitions: MEM.2a and MEM.2b, with the stack as first consumer. Win32 adapters: Deferred until an input needs them ([Q6](#questions-for-maintainers)). | Windows probes for rounding and errors. |
| Allocation release and reuse | Release whole allocations. Reuse resets metadata and avoids ABA confusion. | Heap free and reuse are supported under single execution. | Heap: Supported. General allocations: MEM.2a. | Non-recycled IDs before concurrency. |
| Shared backing and aliases | The same bytes through every alias, with per-view permissions and one canonical host view. | Writable aliases inside one process share backing and a claim. Private-page reporting is keyed by VA, so two aliases of the same bytes can report different realization. | Same-process aliases: Supported. Cross-occurrence and file-backed sharing: Deferred. | Backing-keyed realization state. Canonical-view requirement is [Q8](#questions-for-maintainers). |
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
| Independent reference model | A deliberately simple model using byte arrays, per-page state and a linear scan, sharing no index or resolution code with the implementation it checks. **Planned (MEM.2a).** |
| Operation traces | A versioned trace format covering reserve, commit, protect, decommit, release, alias, scalar and string access with width and kind, and service transfers. Each trace states the required values, bytes, fault address, access and reason, progress, status and any permitted platform variation. The same trace runs on the reference model, the checked runtime, each host backend, and generated baseline and O2 code. |
| Checked and optimized equivalence | Proven, cached and general paths produce identical outcomes on every shared trace. Shared traces are deterministic: single execution or a controlled schedule. See the [equivalence requirement](#equivalence-requirement). |
| Forced access-path selection | Test builds force each strategy, including cache hits, misses, specialized loops and crossing slow paths. Counters show that the intended path ran, so a test cannot pass because every candidate fell back to the same path. |
| Deterministic boundary and failure tests | Address arithmetic at zero length, the final representable byte, policy-rejected addresses and sparse gaps. Every VM transition. Queries independent of host layout and residency. Alias and copy-on-write behavior. Width, alignment and boundary sweeps with flags and first fault. Stack geometry, guard sequence, skipped guard, exhaustion, callbacks, reuse and return integrity. Lifetime under validation, protection, release and reuse. [Research §13.2](research/guest-memory-investigation.md#132-required-deterministic-tests) |
| Property-based state transitions | Generated valid and invalid operation sequences checked against the reference model, with recorded seeds, shrinking and addresses biased toward boundaries rather than uniformly random faults. |
| Metamorphic tests | Rebasing equivalent traces to several guest bases, including values unrelated to host layout and values near policy limits. Splitting and merging homogeneous runs. Adding read-only aliases. None of these changes supported observations. |
| Mixed page granularity | The same traces with 4 KiB and 16 KiB host page models, fragmented backing and alternating subpage states. |
| Failure injection | Allocation and publication failures at each step of a transaction leave the previous state intact. Allocation failures include bookkeeping growth, not only native acquisition. This extends the existing admission rollback tests. [Admission tests](../tests/unit/runtime_process_admission.cpp) |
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

[MEM.1b.2](research/backing-storage-measurements.md) ran ordinary chunks of three sizes, bounded arenas, one mapped range per allocation and two whole-allocation controls under one logical layer, all qualified against an independent reference model. It answers the backing questions below for single managed execution on synthetic workloads. Its recommendations are [D-P5 to D-P7](#proposed-decisions) and await acceptance.

The index, invalidation-scope, hoisting, stack-bounds and mark-state questions remain open, and MEM.1b is not complete.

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

New orchestration tooling for MEM.1b uses Go by default unless a concrete technical requirement justifies another language. The repository's other tools are Python and shell, so MEM.1b must justify the new toolchain, pin its version, keep it out of default builds and CI until justified, and reuse the existing Python infrastructure rather than rewriting it. MEM.1b.1 adds [`tools/region-cache`](../tools/region-cache/README.md). It pins `go1.27.4`, uses only the standard library and is outside every build and CI job. It drives the existing CMake build and C++ harness and replaces no Python tooling. MEM.1b.2 adds [`tools/backing-storage`](../tools/backing-storage/README.md) under the same constraints. Both tools share one module, [`tools/go.mod`](../tools/go.mod), and the [`internal/research`](../tools/internal/research/) package. Approval is [Q9](#questions-for-maintainers).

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
| Native backing is congruent to guest addresses modulo at least 16 bytes. | Otherwise a host allocation detail could turn an aligned guest atomic into an unsupported result. |
| Keep the sorted registration vector until MEM.1b measurements justify another index. | Choosing a tree or radix index now has no measured live-region or mutation profile behind it. |
| A guest memory access has separately justified resolution, authority, lifetime, event-semantics and execution-safety parts. The [access contract](#guest-memory-access-contract) states them as semantic responsibilities without an ABI. | Treating a resolved pointer as the whole contract loses indivisibility, ordering, fault progress and safety obligations. A concrete event structure or mandatory helper call now would add per-access cost and constrain shared-access qualification without a consumer. |
| A direct-access proof preserves every relevant observation for its scope, or the access uses a qualified shared representation. | A no-concurrent-writer rule admits store transformations that another reader can observe. Forbidding direct access whenever another observer exists would also forbid immutable and qualified shared accesses. |
| Accesses to overlapping canonical bytes use compatible semantics across every admitted route. Qualification selects the arrangement. | A mutex private to an exceptional helper does not exclude generated accesses to the same bytes. Selecting a global mutex, rendezvous or per-region mechanism now has no qualification behind it. |
| Deterministic traces keep exact comparison. Future concurrent conformance compares against the guest model's permitted histories and invariants. | Exact comparison of uncontrolled concurrent runs would reject permitted outcomes, and agreement with one reference run would not establish correctness. |

### Proposed decisions

These are recommendations pending maintainer approval. They are not adopted contracts.

| Proposed decision | Alternatives considered and rationale |
| --- | --- |
| **D-P1.** Composition passes core an immutable typed guest-policy value of enforcement parameters, and Win32 keeps API semantics ([Q4](#questions-for-maintainers), [Q5](#questions-for-maintainers)). | A core call into a Win32 policy interface would break core's independence from compatibility code. Leaving Windows constants scattered blocks dynamic stacks. Consolidated named constants are the minimal alternative if no policy type is wanted yet. |
| **D-P2.** One canonical host byte view per backing identity is required ([Q8](#questions-for-maintainers)). | Distinct native aliases of one backing would need an optimizer-aware coherence contract. |
| **D-P3.** PE stack reserve and commit sizes travel in a new artifact version, and generated code reads stack bounds from the execution context ([Q3](#questions-for-maintainers)). | Keeping compile-time stack constants cannot express PE-sized or per-thread stacks. Selecting bounds only in the runtime without compiler cooperation leaves the compiler's stack recognition wrong. |
| **D-P4.** Go for MEM.1b orchestration ([Q9](#questions-for-maintainers)). | The task sets Go as the default. The repository has no Go toolchain, so the cost of adding one needs approval. |
| **D-P5.** An ordinary private anonymous allocation initially uses one contiguous canonical native backing range covering its reservation. Sparse commitment and permissions remain authoritative logical state in the common memory core. This is the initial backing policy for that allocation class, not a universal cardinality constraint between allocations and backing objects. Allocations own guest address-space extents, backing objects own native storage, and [backing views](#terminology) associate guest ranges with backing-relative byte ranges. Each backing identity has one [canonical host byte view](#terminology) (D-P2). Future allocation classes and mapping mechanisms, such as image sections with several views of one backing, shared and file-backed mappings and copy-on-write, may use different allocation-to-backing relationships under explicitly qualified ownership and coherence contracts. Existing image backing is not reorganized to satisfy this decision ([Q12](#questions-for-maintainers)). | Chunks of 4 KiB, one host page or 64 KiB and bounded arenas pass the same conformance checks. They end every effective access run at a storage boundary, add a table per allocation, and free or re-lend storage at decommit, which adds a physical reclamation point to every decommit. A contiguous range is reclaimed only at release. It does not reduce revocation: protection narrowing, decommit and release revoke access authority under every candidate, as [lifetime and revocation](#requirements-for-future-concurrent-execution) requires. [MEM.1b.2 recommendation](research/backing-storage-measurements.md#recommendation) |
| **D-P6.** The host backend takes the range of a sparse reservation with anonymous private `mmap` and returns it with `munmap`. Allocations that are committed in full when created keep ordinary allocation. `mprotect`, `madvise`, fixed-address mappings and Mach VM calls are not adopted ([Q13](#questions-for-maintainers)). | Ordinary allocation of a whole reservation either zero-fills it eagerly or depends on allocator behavior that Forge does not control. Host protection adds system calls without a semantic gain while 4 KiB state is enforced in software. Production makes no host VM call today, so accepting this decides that anonymous `mmap` belongs inside the established ordinary-allocation baseline for sparse reservations. 64 KiB chunks are the measured fallback if it does not. [MEM.1b.2 recommendation](research/backing-storage-measurements.md#recommendation) |
| **D-P7.** Decommit removes guest access at once and keeps the storage. Retained storage grants no access. A page that held contents is zeroed explicitly when it is committed again. Storage returns to the host at release, after the last owner or borrower that still references it finishes. Host reclamation of decommitted pages waits for a measured footprint need. | Host advice cannot zero a guest page that shares a host page with a committed neighbor, and no advice mode guarantees zero contents on this host. [MEM.1b.2 reclamation](research/backing-storage-measurements.md#host-reclamation) |

### Open decisions

These depend on MEM.1b evidence or on Windows reference probes. They are listed under [open questions](#questions-for-mem1b).

## Open questions

### Questions for maintainers

| # | Question | Recommendation |
| --- | --- | --- |
| Q1 | Does the address-space model govern checked function entries and their host-lent backing, or do function-level modes stay separate legacy modes? | Keep them separate through MEM.3 and revisit when a function-level consumer needs VM operations. |
| Q2 | What is the MEM.3 default stack profile, strict or machine-defined reads, and how does a fresh-stack probe pass under it? | Keep strict as the default profile for existing tests, add the machine-defined profile with its own tests, and select it for startup executables only after Windows comparison. |
| Q3 | How do runtime-selected stack bounds reach generated code, given that the public stack constants are used by the compiler and Win32 process state? | A new artifact version plus bounds in the execution context, as in D-P3. |
| Q4 | Who owns stack growth policy and the guest-visible TIB bounds once growth updates `StackLimit`, which today lives in a Win32-owned guest-writable row? | Core owns authoritative bounds and the growth mechanism. Win32 owns the TIB layout and refreshes it from core's bounds. |
| Q5 | Should a guest policy type exist before a second guest needs it? | Introduce it in MEM.3, where PE stack geometry is its first consumer. Until then consolidate the constants. |
| Q6 | Should MEM.2b add `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` adapters without an input that uses them? Their absence is currently asserted by a test. | No. Add each adapter with the first fixture or input that needs it. |
| Q7 | Should the CRT heap move to suballocation inside VM allocations? That would change the [design guide's](design-guide.md#adding-a-runtime-service) rule that freed memory becomes inaccessible through every guest access path. | Keep per-block registrations until heap workloads show a cost, and keep object-level inaccessibility as a verification profile if suballocation arrives. |
| Q8 | Is one canonical host view per backing required, or only preferred? | Required (D-P2). |
| Q9 | May MEM.1b add a pinned Go toolchain? | Yes, scoped to research tooling and outside default builds. |
| Q10 | Should `PageProtections` ownership move from `ProcessImage` to the address space, and realization state from guest VA to backing? | Yes, in MEM.2a. |
| Q11 | Should a fully accessible cross-row scalar load change from unsupported to success in MEM.2b? | Yes for loads after the general path exists, with existing boundary tests updated as an explicit contract change. Stores wait for evidence. |
| Q12 | Is one contiguous native range covering the reservation, neither chunked nor pooled, the initial backing for an ordinary private anonymous allocation, without constraining how other allocation classes relate to backing objects? | Yes (D-P5). |
| Q13 | May the Darwin host backend use anonymous `mmap` and `munmap` when MEM.2b admits the first sparse reservation, with decommitted storage retained until release? | Yes, limited to those two calls (D-P6, D-P7). |

### Questions for MEM.1b

- Sorted vector, interval tree or radix index for allocations and runs.
- Last-run cache, small associative cache or page TLB, including code size and register pressure.
- Per-allocation backing, bounded arenas and backing chunk size. Measured by [MEM.1b.2](research/backing-storage-measurements.md). D-P5 awaits acceptance.
- Whether MEM.2 needs host VM facilities. Measured by [MEM.1b.2](research/backing-storage-measurements.md). D-P6 and D-P7 await acceptance.
- Process-wide versus per-region invalidation.
- Break-even for hoisted span validation.
- Cost of runtime stack bounds and of a machine-defined mark state.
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
| **MEM.1b** | Performance experiments and access-strategy selection | Standalone research harness for the candidates above on an ordinary 16 KiB host, under single managed execution | Reproducible measurements and the simplest justified initial strategy for that profile. The native 4 KiB mode may remain unqualified. |
| **MEM.2a** | Common address space, page state and backing foundation | Allocation identity and type, sparse page-state runs, explicit backing objects with congruence, commit budget, transactional publication, reference model and traces. The single-run lifetime model and existing descriptors stay. | Existing tests preserved. Model, transaction, alias and rollback tests. |
| **MEM.2b** | Unified access resolution and minimal VM operations | One general path for service and scalar access, supported crossing loads, scoped borrows, core reserve, commit, decommit and release with only the adapters a consumer needs | Checked and optimized equivalence, Windows reference cases and mixed-subpage tests |
| **MEM.3** | Managed guest stacks and guard growth | PE stack geometry, runtime-selected bounds, sparse commitment, guard growth, separated byte-state dimensions, native recursion limit | Fixtures with already recoverable probe instructions, exhaustion and callback tests at several guest bases, return and origin guarantees preserved |
| **MEM.4** | General stack-balanced recovery and startup verification | Recovery of stack-balanced functions without unwind metadata, ordinary probe lowering, rerun of the original startup inputs | The exact new boundary for each startup input, with independent native receipts where reached. Stack support alone is not claimed to finish startup. |

Later milestones, each with its own consumer and evidence: qualified concurrency, following the [CONC.1 staged plan](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#11-staged-follow-up-plan) with a shared-access contract, an authority protocol such as bounded leases or rendezvous, and a bounded two-thread profile no earlier than MEM.4; shared, file-backed and copy-on-write backing with subpage copy-on-write; device leases and dirty tracking for graphics; and optional native 4 KiB or fault-assisted backends. Shared-access qualification, starting with CONC.2a, may run in parallel when capacity permits. It is not a prerequisite for any MEM milestone, and concurrency implementation follows the memory and stack work.

MEM.2 needs enough generic mechanism that the stack is not another disconnected allocator. It does not need every Win32 flag, remote-process VM APIs or general exception delivery. MEM.3 validates stack memory effects with fixtures whose recovery is already supported, and MEM.4 then qualifies the unmodified GCC helper and the original startup binaries. After MEM.4, conventional startup work resumes. Speculative future requirements do not expand the first implementation. [Startup comparison results](../tests/differential/fixtures/startup/README.md#startup-comparison-results)

## Current implementation gaps

These gaps were found at the reviewed revision. None is a defect in the current supported scope unless stated. Each is a migration input.

| # | Gap | Evidence |
| --- | --- | --- |
| G1 | No allocation identity or type. Registration kinds are implicit in which pointers a `Reservation` sets. | `instance.h:29-35` |
| G2 | No reservation, commitment or decommit state. `VirtualAlloc`, `VirtualFree` and `GetSystemInfo` have no bindings. | Service catalogue. `test_executable.py:3305-3307` asserts their absence. |
| G3 | Guest policy is scattered. The page size and stack geometry are public header constants mirrored by the compiler and Win32 process state. The literal `0x10000` (65536) means a placement hint, a TEB layout offset and PE allocation granularity in different places. | `process.h:22,25-28`, `memory.h:18-22`, `process_state.cpp:49,60-62`, `instance.h:53,77`, `pe.cpp:405-409`, `virtual_memory.h` |
| G4 | Permission state lives in three places: row ceilings, image-only `PageProtections` overlays owned by `ProcessImage`, and stack marks. Realization state is keyed by guest VA, so aliases of the same bytes can report different private state. | `page_protection.h:20-37`, `tests/unit/runtime_page_protection.cpp` |
| G5 | No complete instruction-level general path. The runtime resolver handles at most eight bytes in one row, excludes the stack and records writes. Fully accessible cross-row scalars report unsupported. | `guest_memory.cpp:382-475` |
| G6 | Fixed 4 KiB stack at a compile-time VA, one stack per process, PE stack fields unused, compiler stack recognition by constant compare. | `memory.cpp:108-125`, `process.h:25-28` |
| G7 | The strict stack profile conflates machine-defined and application-initialized bytes, and a read-modify-write needs every byte concrete, so a stack probe of fresh stack faults. | `memory.cpp:79-81` |
| G8 | Each heap block is its own registration, so object bounds define accessibility, and freed guest VAs are reused. | `heap.cpp` |
| G9 | Backing congruence is not guaranteed. Heap blocks align only their guest addresses, and the atomic lowering reports unsupported on native misalignment. | `heap.cpp:8`, `memory.cpp:190-192` |
| G10 | Writable executable sections are rejected only when lifting a PE-entry executable. Function lifts and embedded process artifacts accept a recorded entry or direct callee in a writable executable section, checking only execute permission, and translate its file snapshot, so guest writes to that code are not reflected. The [lifting guide](lifting.md#supported-x86-64-forms) lists writable executable sections as unsupported, but this path does not enforce it. **This is a soundness gap outside the PE-entry path.** | `pe.cpp:438-441` via `lift/executable.cpp:325`, `recovery.cpp:162` |
| G11 | Fault descriptors carry no general guest instruction address or progress state. | `forge_rt_memory_fault` in `runtime.h` |
| G12 | No host backend. Writable image backing is materialized eagerly as zero-filled vectors, and there is no lazy commit. | `process.cpp:236-301` |
| G13 | Service bindings declare buffer direction and extent but not mapping mutation, callbacks, blocking or retained borrows. | [Service catalogue](../runtime/include/forge/service_signature.h) |

## Reconciliation with the research

The research audited the same revision as the current `main`, so no later commit changes its findings. The runtime claims in its audit table were checked against the source and hold, with the qualifiers below. [Research §2](research/guest-memory-investigation.md#2-audit-of-the-current-forge-implementation)

Corrections, qualifications and omissions:

1. **Execution modes.** The research describes managed processes only. Function-level entries own module backing and per-activation stacks, and their stack bytes are uninitialized native storage. "Process storage is zero-initialized" holds only for managed processes. See [execution modes](#execution-modes-in-scope).
2. **Stack read-modify-write.** The research's probe analysis does not name the current rule that a stack read-modify-write needs every byte concrete. Under the current strict profile, `ORQ $0,(RCX)` on fresh stack faults. See [stack probes](#stack-probes).
3. **Alias realization.** Private-page state is keyed by guest VA, not backing, and the artifact ABI admits same-byte aliases, so two aliases can report different realization. The research's rule that contents and dirty state belong to the backing is adopted, and the current divergence is recorded as G4.
4. **Query purity.** The research's interface table says a query never commits. The measured VirtualQuery output probe does realize image pages. This document separates the pure target query from the ordinary effectful write of the output buffer.
5. **Stack growth placement.** The research's stack diagram places Windows growth policy inside the resolver flow, which would make core call Win32. This conflicts with the runtime boundary rule, and D-P1 proposes delivering policy as data instead.
6. **Guest policy location.** Policy is currently split across the public core header, Win32 and the compiler's PE checks, which the research's "Windows x64 profile" does not distinguish. See G3.
7. **Heap registrations.** Heap blocks are 16-byte-granular registrations that share guest pages, so a current registration is not a Windows reservation. Freed guest VAs are already reused, which is ABA-safe only under single execution.
8. **Immutable templates.** Immutable artifact bytes are LLVM constant globals and therefore host read-only. The research's observation that a 16 KiB host page can stay writable for Forge does not apply to them.
9. **Scalar resolver.** Besides the one-row rule, the runtime resolver also rejects stack accesses and accesses spanning two registrations, and it records private writes, so it is effectful.
10. **Atomics.** The 64-bit atomic alignment check is emitted in generated code and tests the native pointer as well as the guest address. Misalignment produces an unsupported result rather than a guest fault, so a host allocation detail can change the guest outcome (G9).
11. **Claim words.** Claims persist for the life of the backing they mark. They outlive a runtime instance only where the backing does, as with function-module globals. Managed and heap claims end with their owner.
12. **Writable code.** The research does not mention that writable executable sections are rejected only for PE-entry executables (G10).
13. **Tooling preference.** The research cites a project preference for Go. The repository has no Go code and documents no such preference. The task sets Go as the MEM.1b default, which is D-P4.
14. **Bounded Win32 adapters in MEM.2b.** The research schedules them, but no current input needs them. See Q6.

## Reconciliation with CONC.1

The concurrent-execution investigation (CONC.1) is [PR 40](https://github.com/RecastIR/forge/pull/40), reviewed at `9af9fed`. It audited the same Forge revision, `cf96dde`, and took the guest memory research report as its input, not this specification. The report is not on this branch, so links to it are pinned to that commit rather than relative. Its content and evidence labels are not modified here. [CONC.1](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md)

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

## Sources

- [Guest virtual memory investigation](research/guest-memory-investigation.md): the research input, its pinned revisions and its [primary source ledger](research/guest-memory-investigation.md#163-primary-sources).
- [Concurrent guest execution and shared-memory semantics](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md): the CONC.1 research input, pinned to its reviewed commit, with its [evidence ledger](https://github.com/RecastIR/forge/blob/9af9fed0499709fa9c0cfc0228707b2d76f2389a/docs/research/concurrent-guest-execution-research.md#8-evidence-ledger).
- Forge source at the reviewed revision: [core instance](../runtime/src/core/instance.h), [registration](../runtime/src/core/registration.cpp), [guest memory](../runtime/src/core/guest_memory.cpp), [process image](../runtime/src/core/process_image.h), [page protection](../runtime/src/core/page_protection.h), [image query](../runtime/src/core/image_query.cpp), [heap](../runtime/src/core/heap.cpp), [process ABI](../runtime/include/forge/process.h), [runtime ABI](../runtime/include/forge/runtime.h), [memory lowering](../compiler/src/lift/memory.cpp), [execution checks](../compiler/src/lift/execution_checks.cpp), [image planning](../compiler/src/lift/image_memory.cpp), [address facts](../compiler/src/lift/address_fact.h).
- Windows behavior: [VirtualAlloc](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc), [VirtualFree](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree), [guard pages](https://learn.microsoft.com/en-us/windows/win32/memory/creating-guard-pages), [thread stack size](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size), [allocation granularity](https://learn.microsoft.com/en-us/windows/win32/memory/comparing-memory-allocation-methods).
- Instruction behavior: [Intel SDM volume 3A](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf).
