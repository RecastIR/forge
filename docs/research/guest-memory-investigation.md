# Forge guest virtual memory architecture

> **Repository note.** This report is reproduced unchanged as the research input to MEM.1a. It audited Forge revision `cf96dde35f241b44c5a81ebffb93be7256016994`, which was still the head of `main` when the specification was written. Its recommendations are proposals. The reviewed architecture, the decisions adopted from it, its corrections against the source and the questions still open are in the [guest virtual memory architecture](../guest-memory-architecture.md), particularly [Reconciliation with the research](../guest-memory-architecture.md#reconciliation-with-the-research). Where the two differ, the architecture document governs.

## Architectural investigation and decision proposal

**Project RecastIR | 5 December 2026 | Research, not an implementation specification**

**Forge revision audited:** `cf96dde35f241b44c5a81ebffb93be7256016994` (`main`, “Optimize hosted native Debug and preset builds”, merged 5 December 2026).

This report combines a source audit, primary-source research and a proposed architecture. **Observed** means established by inspected source or public documentation. **Proposed** means a design recommendation for Forge. **Experimental** means a question that requires measurements or platform qualification. No Forge production files were changed. No memory microbenchmarks, Windows probes or macOS experiments were run for this investigation. Existing repository measurements are historical evidence, not new results.

## 1. Recommendation

Refine Forge's existing region-based design into **one process-owned address space, with independent guest page state, explicit backing objects and compiler-scoped access guarantees**. Keep a general checked execution path as the semantic reference. Evaluate a small region cache before implementing a page TLB. Make stable host reservations useful local backing strategies, rather than requiring one arena covering the guest's entire address space.

The proposed three access paths are sound as a division of responsibilities, provided that a fast-path translation includes more than a host pointer:

1. **Proven access:** direct native access within a range whose address, permissions, lifetime, execution metadata and concurrency properties are valid for the entire optimization scope.
2. **Cached access:** an inline check of an effective access run, followed by a canonical backing pointer plus offset. Its validity comes from the runtime's mapping and execution protocol.
3. **General access:** authoritative resolution at the original guest instruction, including faults, guard transitions, COW, discontinuous backing, and instruction-specific effects.

These are code-generation choices over one memory model, not three memory subsystems. Some instructions should go directly to the general path. Stack accesses can retain a specialized path without using a generic translation cache, while still consuming the common address-space state.

The strongest immediate conclusions are:

- Forge already has useful reservation, ownership, range-validation and test infrastructure. A rewrite is unnecessary.
- A 4 KiB guest page must remain meaningful on a 16 KiB host. Host `mprotect` alone cannot express independently protected subpages.
- Cache invalidation, backing lifetime and the completion semantics of a protection change are separate obligations.
- Memory optimization must preserve guest fault order and instruction effects, not merely successful results.
- Immutable image assumptions currently support recovery and control-flow elimination. Generalizing memory permissions must explicitly account for those assumptions.
- Windows commitment, host mappings and host physical residency must remain different concepts.
- The first stack milestone should use shared VM mechanisms, but need not implement arbitrary Windows exception dispatch, concurrent execution or graphics.

Native-like memory code is plausible for sufficiently proven loops and isolated ranges. There is no source evidence or measurement establishing a universal near-native cost for arbitrary dynamic x64 pointers, mutable mappings and shared-memory ordering. The benchmark plan deliberately tests where each optimization stops paying for itself.

## 2. Audit of the current Forge implementation

### 2.1 What is already established

The inspected source confirms the user's description, with several useful refinements. The latest runtime does more than a naïve guest-address-to-pointer lookup. [F01] [F02]

| Component | Observed behavior | Architectural consequence |
| --- | --- | --- |
| `instance.h`, `registration.cpp` | An ordered vector of nonoverlapping reservations covers images, active stacks and heap objects. Registration validates extents and overlap, stages capacity, and claims writable backing before publication. | Retain the ownership and transaction discipline. A vector is a credible initial index for disjoint regions. |
| `guest_memory.cpp` | A cursor uses two binary searches to locate a reservation and image row, then walks adjoining segments. Checked copies preflight their full span and hold the instance mutex through transfer and mark updates. | The general path already handles transfers across separate native allocations. Reuse its segment walking and fault reporting. |
| Scalar resolver | Managed scalar resolution accepts at most eight bytes in one native row. It returns a pointer after releasing the mutex. A fully accessible scalar spanning rows is reported unsupported. | Add an instruction-oriented slow path; do not mistake the existing service-copy contract for an arbitrary instruction contract. |
| `process.cpp`, `process_image.h` | A stable process occurrence owns writable image storage, execution state, stack and mappings. Immutable artifact bytes can be borrowed. Writable backing is materialized with vectors and copied fragments. | Preserve stable occurrence ownership; replace backing mechanisms incrementally. Current materialization eagerly initializes writable logical storage. |
| `page_protection.*`, `image_query.cpp` | Sparse intervals describe read-only overrides and image pages realized privately. Queries can describe source pages omitted from materialized byte rows. | There is already a distinction between image semantics and physical byte availability. Generalize it, instead of adding a competing page table. |
| Win32 adapters | `VirtualProtect` and `VirtualQuery` cover a measured image subset. Generic `VirtualAlloc` and `VirtualFree` are present in reference fixtures, not implemented as general runtime services. | Reserve/commit/decommit/release semantics are new work, rather than a small adapter toggle. |
| CRT heap | One core `HeapBlock` owns a vector and registration. Allocations use 16-byte alignment. The compatibility layer imposes a 64 MiB budget and a per-allocation accounting charge. `malloc` currently delegates to the zero-filled allocation path. | Separate VM allocation from future heap suballocation and allocator diagnostics. Per-object VM records will not necessarily scale well. |
| Managed stack | A fixed 4 KiB range at `0x70000000`, with entry RSP at `0x70000fd8`, has byte-level origin/initialization marks. Process storage is zero-initialized, but ordinary bytes start semantically uninitialized. | Dynamic stack bounds and commitment must replace compiler constants; initialized host bytes and guest initialization already differ. |
| Atomics | Supported 64-bit exchange/compare-exchange uses LLVM sequentially consistent operations after checking both guest and native alignment. | This is useful bounded support, not general unaligned x86 atomic or multithreaded memory-model coverage. |

Source anchors: core reservation and access code [F03] [F04], process backing [F05] [F06], protection [F07] [F08], heap [F09] [F10], memory lowering [F11], runtime ABI [F12].

### 2.2 Compiler planning and proof scope

`ImageMemory` selects PE bytes and sections, excludes loader-written or unsupported fields, accounts for budgets, applies supported relocations and emits resolver rows. Writable aliases already share backing. The image's entire guest extent is reserved even when only some intervals are materialized. The current documented limits are 32 MiB of initialized image data, 256 MiB of writable virtual extent, a 32 MiB immutable-mapping extent limit, and a separate 8 MiB ceiling for a whole executable section selected as data. These are current product limits, not inherent limits of region translation. [F01] [F13]

`AddressFact` carries up to eight concrete alternatives, stack/frame origins, symbolic continuation addresses and limited process-allocation offsets. Spill tracking invalidates overlapping saves and distinguishes numeric knowledge from stack-only routing. Unknown inputs and widening cause conservative selection. This is a useful foundation for richer range facts; it does not prove arbitrary future pointer values, object lifetimes or runtime permissions. [F14]

Generated image resolution uses binary search and checks the full scalar width. Protection-enabled artifacts deliberately bypass the generated image resolver for nonstack scalars and use the runtime resolver. Fixed immutable data can become compiler constants; immutable values also participate in branch and target proofs during recovery. [F13] [F15]

**Important migration dependency:** a constant guest address does not imply that it remains readable. Nor does “initially read-only PE section” prove that its contents can never change once a general `VirtualProtect`, writable alias or file-sharing mechanism exists. A folded value can still require an access check. A recovered CFG based on that value may require a stronger, separately enforced immutability contract. Adding a general memory API without revisiting those contracts would be unsound.

### 2.3 Current lifetime safety is constrained, not absent

The scalar resolver's post-unlock pointer is supported by current admission restrictions: one managed execution, stable process-owned storage, synchronous mutation through the active invocation, and no general concurrent guest execution. Heap removal and image retirement occur within that model. Runtime copies additionally hold the mapping mutex through the actual transfer. The repository explicitly documents that its copy lock does not serialize direct translated memory instructions. [F02] [F04] [F05]

This audit does **not** identify a demonstrated current use-after-free in that path. It identifies a contract that cannot simply be carried into multithreaded execution. A cached pointer followed by a generation check is not a replacement for that lifetime contract.

### 2.4 Existing verification to preserve

The runtime tests cover adjoining segments, overflow, stack marks, image/stack combinations, writable claims, immutable sharing, reservation overlap, rollback and forced detach-versus-transfer races. The transfer-race test pauses a special test build immediately before copying and proves that removal cannot pass the held mutex. Page tests exercise aliases with different permissions and changes inside one native row. Integration tests assert current cross-row scalar rejection, first-failing-byte diagnostics, unaligned atomic rejection, partial repeated stores and return-slot integrity. [F16] [F17] [F18]

Forge already has Windows reference capture, pinned Wine, original producer hashes, multiple guest bases, baseline and optimized ARM64 variants, and a separate instruction-level differential test. The reference container pins MinGW GCC 12.2, mingw-w64 10 and Debian Wine `8.0~repack-4`. Reuse those facilities. The latest startup notes still report **0/16 completed whole-startup comparisons**: fifteen inputs reach the `___chkstk_ms` recovery boundary; Release `argv_edges` has a separate MOVQ/prefix boundary. This report does not claim to have rerun them. [F19] [F20]

## 3. The memory model must separate eight concerns

| Concern | Proposed authoritative representation | What it must not imply |
| --- | --- | --- |
| Guest address identity | Guest-address integer plus guest address-space identity; an explicit guest platform address policy | A host pointer, physical address or globally unique object identity |
| Reservation/allocation ownership | Stable allocation ID, base, size, type, allocation protection, ownership and release rules | That every byte is committed, mapped or belongs to one heap object |
| Commitment/accessibility | Sparse guest-page runs: reserved, committed, guard/COW state, supported access policy | Host residency or successful host-prefaulting |
| Guest permissions | Guest CPU read/write/execute and modifiers at guest granularity | Native Mach-O execution permission or host `mprotect` equality |
| Backing and aliases | Backing ID, offset, length, sharing/COW relationship and canonical byte view | A unique guest VA or identical permissions for every alias |
| Host mappings | Backend-owned VM views, page size, alignment, protections and release mechanism | Guest-visible allocation or commitment state |
| Host residency | OS-managed residency, faulting, compression/pageout and advisory statistics | Guest decommit, inaccessible guest memory or a portable commit guarantee |
| Execution safety | Stack identity, protected return slots, origin tags, machine-defined bytes and optional application-initialization metadata | An OS page-protection bit or a general source-language object model |

The generic core should accept 64-bit addresses and overflow-safe ranges without allocating a flat table for the whole space. The Windows x64 profile should represent its 4 KiB pages and 64 KiB allocation granularity separately, alongside admissible user VAs and API error behavior. Guest system-information APIs must report the same policy. Future guests can supply different policies without changing backing ownership. [S01] [S08]

The existing `GuestRange` deliberately supports a final byte at `UINT64_MAX` by using a start and length, rather than requiring a representable exclusive end. Retain that property internally. Guest platform validation remains a separate boundary. [F21]

### 3.1 Proposed object relationships

```mermaid
flowchart TD
    A["Guest address space"] --> R["Reservations and allocation IDs"]
    R --> P["Guest page state and permissions"]
    P --> V["Backing views and offsets"]
    V --> B["Backing objects"]
    B --> H["Host mappings and residency"]
    A --> E["Execution leases and safety metadata"]
    P --> C["Derived access-run caches"]
    E --> C
    C --> N["Native access to canonical bytes"]
    B --> N
```

The authoritative state consists of allocations, page runs and backing-view relationships. An effective access run is derived: a contiguous guest range with the relevant permission, contiguous canonical native bytes, a compatible access class and a valid lifetime. Cache entries must never invent committed pages or override authoritative permissions.

### 3.2 Allocation versus heap object

A `VirtualAlloc` reservation, a heap arena and a `malloc` object are different things. For small allocations, a future CRT allocator can suballocate inside page-backed arenas while retaining object ownership records. Do not implement every 16-byte allocation as a host VM mapping. Do not make heap requested-size bounds the machine-level definition of page accessibility: Windows memory instructions do not consult `malloc` metadata. Forge's stricter object diagnostics can remain an explicit verification policy.

Likewise, reservation boundaries constrain some Windows APIs but do not inherently prohibit a CPU access spanning two adjacent accessible reservations. A scalar's semantics depend on the complete byte range and instruction class. Cache coalescing can remain conservative without changing that behavior.

## 4. What the reference projects establish

The detailed source ledger identifies revisions. This section summarizes transferable mechanisms and their limits; it does not recommend adopting another project's execution model.

### 4.1 VMMs and hardware virtualization

**Apple Hypervisor.framework** exposes guest-physical mappings backed by host virtual memory through APIs such as `hv_vm_map`, `hv_vm_unmap` and `hv_vm_protect`. Guest CPU page-table translation and stage-2 translation are distinct. The framework's IPA-granule configuration applies to a VM, not to ordinary instructions in Forge's native process. Hardware page walks, second-stage faults and hardware-enforced guest mappings cannot be transplanted into a normal Mach-O executable. Borrow registration transactions and the separation of logical memory from backend mappings. [A01] [A02]

**Apple Virtualization.framework** provides a higher-level VM configuration, including a memory-size setting, with the virtualization entitlement. Its public memory-size documentation distinguishes reserved host virtual space from physical allocation. Public APIs are insufficient to claim how its internal sparse memory representation, dirty tracking or backing retirement work. It is not a documented general-purpose process memory manager for Forge. [A03]

**QEMU's memory core and HVF** are useful for their separation of a logical memory graph, flattened address-space views and backend listeners. Regions can represent RAM, aliases or devices; backing ownership and effective mappings are related but distinct. At the inspected upstream QEMU revision, HVF still uses the real host page size in the relevant mapping paths. UTM's maintained QEMU fork has additional IPA-granule support; do not conflate that fork or an upstream patch series with the upstream implementation. [Q01] [A04] [A05]

**UTM** supplies both QEMU and Virtualization.framework backends. Its Vulkan-related QEMU configuration requests a 4 KiB IPA granule. Its fork separates mapping granularity from host allocation granularity and gates the public API on macOS availability. Private-symbol fallback paths in that fork are not an appropriate portability baseline for Forge. UTM is an integration example, not a third independent MMU algorithm. [A05]

**rust-vmm `vm-memory`** demonstrates that an ordered collection of reference-counted regions can be an entirely reasonable memory representation. Its mmap implementation maintains sorted regions and performs binary search. Atomic guest-memory snapshots use reference-counted/ArcSwap lifetime management. A snapshot can keep old regions alive; it does not force a reader to observe a newly revoked permission. These abstractions primarily describe guest physical memory used by VMMs/devices, not a Windows application's virtual-memory state machine. [V01] [V02]

**Firecracker** registers RAM with KVM, uses dirty logging for snapshots, and has a Linux userfaultfd path for lazy snapshot restoration. Device writes and guest CPU writes must both be represented in snapshot accounting. KVM dirty logging and userfaultfd are backend capabilities, not portable macOS primitives. The transferable lesson is explicit backing ownership and a common dirty-accounting interface that accepts every writer. [V03] [V04]

**libkrun** similarly composes mmap-backed guest memory with a hypervisor backend. Its memory setup and backend registration are separate responsibilities. The inspected macOS reclamation path replaces whole host backing blocks at stable host addresses, coordinating HVF unmap/remap. This is evidence that stable virtual identity and physical reclamation are separate; its project-specific tests are not a universal Darwin guarantee or a reason to copy its block size. [V05]

**OpenVMM** supplies another ownership example: its backing layer distinguishes anonymous storage, shared file views and private COW views from mapping backends. Its documentation also explicitly identifies hazards around logically locked mappings and asynchronous I/O during unmap. Mature source is useful evidence of the problem boundaries, not proof that a borrowed interface already solves Forge's lifetime protocol. [V06] [V07]

### 4.2 Binary translators and compatibility systems

**QEMU TCG system mode** uses a software TLB whose fast entries include address tags, access flags and an addend. Misses and special accesses go through helpers. System emulation must deal with guest page tables, privilege/MMU indices, MMIO and code invalidation. Forge has no guest kernel page walk and need not inherit that entire taxonomy. A TLB is proven machinery; its complexity is not proof that it is Forge's best first cache. [Q02]

**QEMU user mode** is closer to Forge's application context. Guest-to-host translation can use a base offset and host mappings; syscalls update logical page metadata and native VM state. Its source exposes the cost of smaller guest pages: host protections may be the union of subpage permissions, and shared writable partial-host-page mappings have restrictions. Direct mapping helps address calculation but does not, by itself, solve exact 4 KiB semantics on a 16 KiB host. [Q03]

**Wine** maintains tracked virtual-memory views and per-page state while implementing Windows mapping APIs on host mechanisms. Its primary contribution here is the semantic decomposition of reservations, committed pages, protections, views and shared/section state. On platforms permitting matching address layouts, guest pointers can be native pointers; that is an execution/layout assumption, not an obligation for Forge. Wine 11.23's macOS ARM64 work contains a 4 KiB process-spawn facility; its platform and entitlement conditions are discussed separately below. The Wine 8 reference used by Forge remains a different, deliberately pinned oracle. [W01] [W02]

**FEX-Emu** uses host mappings and translated memory instructions, and explicitly treats x86 memory ordering as a compiler/backend problem. Its documentation and code distinguish scalar, vector, string and other accesses, hardware features and stronger software lowering. Its VMA/resource tracking connects mapping changes, shared aliases and translated-code invalidation; mapped code-cache deletion has explicit delayed lifetime handling. FEX's host-page constraints are evidence to investigate, not a reason to assume Forge can require a Linux-style page configuration on macOS. [T01] [T02] [T04] [T05]

**Box64** uses direct guest-addressed host memory where its platform supports it, with protection tracking, signal machinery and translated-code invalidation. Its memory-ordering and dirty-code policies include configurable compromises. The relevant lesson is to expose and test those contracts; configuration flags from a compatibility-oriented DBT cannot substitute for Forge's correctness proof. [T03]

### 4.3 Native game-porting case studies

**NativePS5:** the inspected VM source models 16 KiB guest pages matching its host. The four-way 4 KiB subdivision occurs in graphics write/access tracking. Its tracker must deal with collateral faults when a 16 KiB host page covers subranges with different tracking needs, and uses alias/emulation machinery. This is a useful warning for graphics tracking, not evidence that a 4 KiB Windows VM has been solved. Its scalar-focused TSO policy and function overrides also should not be mistaken for a complete arbitrary-binary memory-ordering proof. [G01] [G02]

**macMirror:** a bounded 32-bit arena makes base-plus-guest-address access attractive. The inspected implementation also leaves `VirtualProtect` ineffective and treats decommit as a successful no-op. It demonstrates the utility of a title-specific arena, while illustrating exactly why that shortcut cannot define Forge's general semantics. [G03]

**Xenora:** its sorted regions have dense, sparse and shared backing variants. Lookup uses a short front scan followed by binary search; randomized tests compare it with an independent linear oracle. That is a particularly relevant simple design and test pattern. Its demo contract is still constrained and is not a demonstrated Windows protection/concurrent-reclamation solution. Treat these projects as source-level case studies with limited coverage, not mature VMM equivalents. [G04]

### 4.4 Compiler runtimes

**Wasmtime/Cranelift** combine stable reservations, guard regions, explicit checks and compiler optimization. Their source makes the preconditions concrete: guard-based VM enforcement depends on guest memory granularity being compatible with the host, and eliminating checks for the 32-bit memory case depends on sufficient reservation plus guard space. Shared memory must retain a stable base. A no-move configuration enables base hoisting but can reject growth beyond its reserved capacity. [C01] [C02] [C03]

Wasm linear memory offers bounded index arithmetic and a constrained growth model. Forge accepts integer-valued x64 pointers in a sparse, mutable address space. A guard arrangement that is sufficient for a 32-bit Wasm memory cannot automatically contain every wrapped or arbitrary 64-bit guest pointer. Borrow stable backing and scoped proof; do not copy an arena size and assume equivalent safety.

**LLVM** provides ScalarEvolution, range reasoning, alias analysis, MemorySSA, loop-invariant code motion, inlining and vectorization. These become useful after Forge supplies truthful memory effects and ownership facts. They do not infer guest commitment, a runtime protection change or physical aliases behind different host virtual addresses. In particular, `inbounds`, `dereferenceable`, `noalias`, `invariant.load`, `nuw` and `nsw` are promises, not requests to optimize speculatively. Forge currently requires stable LLVM 23.x; experiments should use that configured toolchain. [C04] [C05] [F22]

## 5. macOS capabilities and a portable baseline

### 5.1 Native process mechanisms

| Facility | What it provides | Correct use in Forge |
| --- | --- | --- |
| Anonymous `mmap` | Host address-space allocation with demand-zero backing; `PROT_NONE` can reserve inaccessible host space | Stable backing reservations or chunks. Discover the effective host page size at runtime. |
| File `MAP_PRIVATE` | A host-private COW view of file bytes | Lazy image/asset loading where host COW granularity preserves guest alias semantics. |
| File `MAP_SHARED`, shared memory | Views of common storage | Explicit backing identity and offset, with separate permissions per guest view. |
| `munmap` | Retires a host mapping | Execute only after all CPU and external backing users permit retirement. |
| `mprotect` | Changes host mapping permissions | Coarse protection/optimization; never silently substitutes for mixed guest subpage permissions. |
| `madvise` | Advises reuse, reclamation or residency behavior | A backend hint. It does not publish guest decommit or guarantee immediate zeroing. |
| `mach_vm_allocate` | Allocates zero-filled virtual space in a task | Alternative anonymous backing mechanism; no need to bind its address to a guest VA. |
| `mach_vm_map` | Maps an object/offset with current and maximum protection, shared or private | Backend for explicit shared objects and views. |
| `mach_vm_remap` | Creates another mapping of an existing range, with copy/share options | Potential alias backend after ownership, optimizer and granularity qualification. |
| `mach_vm_protect` | Changes current or maximum protection | Preserve the distinction between a host ceiling and a guest access permission. |
| `sysconf(_SC_PAGESIZE)`, `vm_page_size` | Reports process/host VM granularity | Record at launch; do not hardcode either 4 KiB or 16 KiB as universal host truth. |

These are established Darwin mechanisms; their core use does not require a hypervisor entitlement. Apple documents lazy physical backing separately from virtual allocation. The public XNU snapshot inspected for Mach interfaces is `xnu-12377.1.9`, commit `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`; it is older than the new native 4 KiB facility discussed below. [A06] [A07] [A08] [A09] [A10]

Avoid destructive fixed host mappings as an address-collision workaround. Guest VAs can remain stable while host bytes live at any safe address. Replacing an already owned host reservation in a synchronized backend operation is a different, tightly scoped use of fixed mapping.

The baseline should use these ordinary facilities and software-enforced guest state. This research does not set a new macOS deployment minimum; the supported floor must be qualified against Forge's complete build/runtime dependencies. New facilities should be capability-selected optimizations.

### 5.2 The two newer 4 KiB capabilities are different

| Capability | Verified evidence | Decision |
| --- | --- | --- |
| HVF IPA granularity | Apple's `hv_vm_config_set_ipa_granule` documentation lists macOS 26.0. `HV_IPA_GRANULE_4KB` configures a VM's intermediate-physical mapping granule. HVF requires its hypervisor entitlement. | Useful VMM research; not native-process memory protection for Forge. |
| Native ARM64 4 KiB process mode | Wine's maintainer identifies `posix_spawnattr_set_4k_page_size_np()` and macOS 26.5; Wine 11.23 source calls it. The maintainer identifies restricted cross-architecture entitlements and provisioning. | Optional experiment only until SDK declaration, availability, signing, distribution and effective behavior are independently qualified. |
| Native x86-compatible ordering mode | The same primary report identifies `thread_set_x86_64_compat()` as a separate per-thread feature. | Do not couple memory correctness to it or assume new threads inherit it. Software ordering remains necessary for the baseline. |

The native-page API evidence is stronger than a press report but incomplete as a public Apple SDK/distribution contract. This investigation did not establish that Forge or arbitrary distributed generated executables are eligible for the entitlements. A public older XNU header's private development-only 4 KiB flag does not establish availability on older shipping systems. Exact symbol use in Wine and full-product Wine deployment requirements are also different questions. [A02] [A11] [W02]

The Wine discussion names `com.apple.developer.cross-architecture-support` and `com.apple.developer.cross-architecture-support-unmanaged`, with provisioning restrictions. These are reported requirements for that capability path, not entitlements this investigation establishes Forge can obtain. [A11]

A qualification experiment should inspect the installed SDK declaration, use a properly signed disposable child, query the resulting page size, test protection/remapping and verify failure/fallback without the capability. It should include standalone Mach-O and app-bundle distribution. Linking to a framework or checking an OS version is not sufficient evidence of eligibility or successful activation.

### 5.3 Logical 4 KiB pages inside 16 KiB host storage

The preferred baseline is coalesced host backing with independent 4 KiB guest metadata. A 16 KiB host page may remain RW for Forge while its four guest subpages are respectively RW, R, reserved and guard. Every translated or service access must then enforce the logical state through a valid proof, a cache check or the resolver.

This is feasible because Forge controls the translated accesses. It does not make unchecked native third-party dereferences safe. Service wrappers need validated borrows or staging buffers; a native library must not receive unrestricted backing pointers and then bypass logical permissions.

There are four distinct subpage problems:

1. **Protection:** one host permission cannot encode four independent guest permissions. Taking their union is acceptable only behind software/proof enforcement. Taking their intersection causes false host faults and still needs a correct slow path.
2. **Decommit:** removing one guest page must leave live neighbors unchanged. Guest access can be revoked while the backend retains the larger host allocation. Recommit must restore that guest page's required zero contents; `MADV_FREE` alone is insufficient.
3. **COW:** a 16 KiB private copy can incorrectly detach three untouched guest pages from future changes through shared aliases. Copy or redirect at the guest semantic unit unless a larger copy is observationally equivalent.
4. **Contiguity:** redirecting one subpage after COW may split a previously contiguous canonical range. Translation caches and optimized spans must be invalidated or shortened accordingly.

For fragmented COW, a sparse per-page overlay can reference another backing chunk; an access crossing its edge takes the general path unless a contiguous view is available. One guest page per host-sized slot is another possible backend, but wastes address space, can increase resident footprint and makes contiguous buffers harder. Benchmark it only for a concrete use case.

Track guest page size, Windows allocation granularity, host page/remap size, backing chunk size, cache-line size and GPU alignment separately. Equal values on one machine do not make them the same concept.

### 5.4 Commitment and host resource failure

Windows distinguishes reserving VA space from committing charge and guarantees zero-filled newly committed memory; physical pages need not be resident immediately. [S01] Forge should model its guest commit budget explicitly and allocate only the necessary metadata/backing recipes on commit.

Darwin's memory-pressure and overcommit behavior does not reproduce Windows' global commit accounting exactly. A successful host mapping is not an unlimited guarantee of future physical resources. The first supported contract needs explicit resource limits and failure behavior, and tests for allocation failures before publication. Do not report guest `MEM_RESERVE` merely because a committed page is nonresident, or claim precise Windows out-of-memory behavior without evidence. General host process termination under extreme memory pressure is outside what a thin userspace resolver can guarantee away.

### 5.5 Fault-assisted execution

POSIX signals and Mach exceptions can support carefully controlled fault-assisted paths. Neither automatically supplies the original guest RIP, recoverable register state or the effects of an AOT-transformed instruction. Signal handlers have async-signal-safety and reentrancy constraints; a Mach exception server introduces its own thread, port and debugger interactions. [A12]

Use explicit checks for the portable baseline. A later fault backend must classify only registered native fault sites, distinguish implementation bugs from intentional guest faults, provide alternate-stack/reentrancy handling, and preserve guest state before retry or delivery. It cannot safely call arbitrary allocation and mutex code from a generic signal handler. AOT also means that eliminating, combining or moving accesses can destroy one-to-one fault attribution unless the compiler preserves it deliberately.

Explicit guest checks do not guarantee that an arbitrary file-backed host load will complete: truncation and backing I/O failure are separate hazards. A lazy file provider needs qualified host-fault attribution/recovery or a documented immutable-snapshot/staging restriction. The initial anonymous-backed path does not implicitly qualify unrestricted mutable external files. [A06]

## 6. Architectural options and tradeoffs

The following performance assessments are hypotheses about mechanisms, not measurements.

| Option | Correctness coverage | Expected access/mutation cost | Complexity | Portability/extensibility | Recommendation |
| --- | --- | --- | --- | --- | --- |
| Existing sorted reservations and rows | Strong checked baseline; current page/scalar limits remain | Binary search; vector insertion can move metadata | Low, already present | High | Keep and refine |
| Ordered interval tree | Same semantics if carefully implemented | Logarithmic mutation; pointer chasing on lookup | Moderate | High | Consider when measured mutation scale justifies it |
| Sparse radix or multilevel software page table | Natural page-level state and sparse x64 indexing | Bounded dependent lookups; page metadata cost | Moderate/high | High | Candidate for highly fragmented mappings |
| Last effective-region cache | Exact when run boundaries and lease are checked | Few inline comparisons; poor alternating-region behavior | Low | High | First experiment |
| Small associative region cache | Same as above; handles a small working set | More comparisons/register pressure; fewer slow misses | Low/moderate | High | Compare 4, 8 and 16 entries |
| Direct-mapped page TLB | Precise per-page fast permissions | One indexed lookup; conflict misses; boundary slow paths | Moderate | High | Compare against regions, do not assume winner |
| Set-associative page TLB | Better conflict behavior | More loads/comparisons; larger metadata footprint | Higher | High | Only if traces demonstrate benefit |
| One giant host arena with offset | Cheap arithmetic within covered envelope | Excellent calculation cost; huge VA reservation, collision/fallback issues | Moderate, high semantic burden | Constrains address envelope; 4/16 mismatch persists | Optional bounded profile, not universal baseline |
| Stable arena per large allocation | Good lifetime/hoisting anchor without global layout | One translation per proven span; reserve/reclaim overhead | Moderate | Good | Useful backing strategy for stack/image/large allocation |
| Separate backing per small allocation | Straightforward ownership | Allocation overhead, fragmentation, cache churn | Low initially | Poor small-object scalability | Preserve initially, pool only with evidence |
| Fault-driven access | Can remove checks under strict mapping/fault conditions | Low steady-state cost; expensive/complex faults | High | Host/granularity dependent | Later backend |
| Compiler-hoisted range validation | Exact if proof is side-effect-free and scope is valid | Amortizes checks; larger code and proof complexity | Moderate | High | High-value early optimization experiment |

A region cache must describe an **effective access run**, not an entire allocation by default. Commit holes, guard pages, differing permissions, COW, backing discontinuity and execution-safety metadata can all split the run. A single large array can be served by one run; heavily alternating 4 KiB permissions can produce many. This is why both workload classes belong in the benchmark.

A sorted vector and sparse page runs are compatible. The vector answers which allocation owns a VA; run metadata answers that allocation's current semantics. A derived cache answers a repeated access quickly. There is no need to choose a universal page-table structure before measuring the number and shape of live allocations.

## 7. Ownership and lifetime

### 7.1 Proposed ownership rules

The process address space owns allocation records and mapping state. A backing object owns its native allocation or retains an explicitly borrowed owner. Views retain the backing object plus an offset. The backend alone knows how to destroy or remap native storage. Guest-visible release retires a view/allocation; physical destruction waits until every relevant user is finished.

Use stable IDs with nonrecycled generations where reuse can otherwise cause ABA confusion. Do not retain pointers into a mutable reservation vector. Cache entries can copy extent data or refer to immutable, retained records. Published borrowed artifact tables keep their current explicit lifetime requirements.

Writable shared backing should become an explicit capability, not an accidental relaxation of today's permanent exclusive claim word. Current private-image claims prevent unwanted cross-occurrence sharing; preserve that behavior while adding a distinct shared-backing type when needed.

Prefer one **canonical host byte view** per backing identity. Guest aliases then produce the same native pointer for the same byte, making the alias visible to LLVM. If a backend needs distinct native aliases, it must also supply an optimizer-aware alias/coherence contract. Distinct guest ranges alone never justify `noalias`.

### 7.2 The validation-to-dereference race

The unsafe pattern is: read generation G; validate a cache entry; a writer revokes/unmaps/frees or reuses the backing; dereference the old pointer. A second generation check after the instruction cannot undo a store to reused storage. Reference counting or an epoch can prevent freeing the bytes but still leave a stale write permitted after another thread's successful protection change.

Therefore track four things separately: current mapping authority, backing liveness, reuse eligibility and the point at which a guest mutation has completed. A stable host address also does not solve this if the bytes at that address can be replaced or zeroed beneath the reader.

### 7.3 Initial execution policy and future concurrency

For the first milestone, keep Forge's existing single managed execution and synchronous mutation rules. That gives a straightforward scope: a resolved pointer is valid through the supported instruction, and cached state is invalidated at mapping-changing service transitions. Record the future concurrency contract in the design without building concurrent execution merely to land stacks.

For later multithreading, prototype **bounded execution leases**:

1. A translated segment enters with a mapping view and retains the backing authority needed for its direct/cached accesses.
2. A revoking mutation prevents new affected leases, requests quiescence, and waits for preexisting accesses to finish.
3. Threads quiesce at compiler-inserted safe points, including bounded loop polls and native/service/callback boundaries.
4. The writer stages and publishes the new mapping state, advances versions and makes old caches unusable before allowing access to resume.
5. The guest operation returns success only after no old authority can execute. Physical retirement additionally waits for any separately allowed I/O/GPU users.

```mermaid
sequenceDiagram
    participant T as Translated thread
    participant A as Address space
    participant M as Mutating thread
    T->>A: Enter bounded execution lease
    A-->>T: Stable view and backing authority
    M->>A: Request protect or unmap
    A->>A: Block new affected leases
    A-->>T: Quiescence requested
    T->>T: Finish current instruction
    T->>A: Safe point and release lease
    A->>A: Publish state and invalidate old authority
    A-->>M: Mutation completed
    T->>A: Acquire current view
    A-->>T: New permissions or guest fault
```

The initial concurrent prototype may use a process-wide rendezvous. Per-region leases or immutable snapshots can follow if pauses and unrelated invalidation dominate. This is a proposed protocol, not a performance conclusion.

**Deadlock and progress rules matter:** release leases before blocking, waiting on guest synchronization, or entering uncontrolled native code. A mutation initiated by the executing guest must not wait for its own unreleased lease. Never hold a mapping mutex while waiting for another thread that needs it to report quiescence. Spin loops need polls even when they make no calls. Native callbacks re-enter through normal admission and reacquire the current view; they cannot silently inherit stale host pointers.

External shared writers cannot be paused by an internal process rendezvous. Memory shared across guest processes, unrelated host code or a GPU therefore needs a separate access/coherence contract. Retaining old storage is appropriate only where the service's semantics allow it. A guest VA reused for new storage must not redirect an outstanding device operation accidentally.

## 8. Compiler/runtime interfaces and lowering

### 8.1 Separate proof queries from effectful access

The existing versioned native C ABI should evolve with a small explicit contract. The following names describe responsibilities, not proposed permanent exported symbols:

| Operation | Result/contract |
| --- | --- |
| `reserve` / `release` | Stable allocation identity and guest extent; platform policy controls rounding and legal combinations |
| `commit` / `decommit` / `protect` | Transaction on guest-page state with defined error and publication order |
| `query` | Semantic state only; never grants a native borrow or commits a page |
| `try_prove_span` | Side-effect-free success/failure for an optimization guard; failure executes the checked path |
| `resolve_access` | Effectful resolution at the original instruction; can process guard/COW and return a structured fault |
| `borrow_contiguous` | Canonical pointer, valid extent, permitted access and explicit execution/service lease |
| `load` / `store` / `atomic` slow paths | Perform instruction-specific accesses across backing discontinuities without leaking temporary pointers |
| `copy_in` / `copy_out` | Existing service-buffer semantics, with their own partial/full-transfer contract |
| `device_pin` / `device_complete` | Future backing-relative external use and retirement, independent of CPU view lifetime |

A fault descriptor should carry guest RIP, effective VA, width, read/write/execute intent, architectural reason, and progress information where the instruction permits partial effects. Current fault status types can be extended through versioned interfaces. “Guest fault”, “unsupported instruction/semantic case”, “host resource failure” and “invalid runtime use” must remain distinguishable.

Validation and lifetime admission must form one coherent operation: validate under an already acquired execution view, or revalidate after acquiring it. A successful proof followed by a separate, unsynchronized pin leaves the same validation-to-dereference race. Here, “side-effect-free” means no guest-visible access, fault, commitment, COW or tracking effect; internal lifetime bookkeeping is allowed.

### 8.2 Cached dynamic access

A candidate cache entry contains address-space identity, a guest start and length, canonical native start, permission/access-class bits, and the mapping/view revision valid within the current lease. Guard, COW-on-write, dirty-first-write and unusual safety states force the appropriate slow path or a specialized checked entry.

Conceptually, a hit checks:

```text
same address space and valid execution view
guest_address >= cached_start
access_width <= cached_length
guest_address - cached_start <= cached_length - access_width
requested access is allowed and no special handling is pending
```

Only then may it derive `host_start + (guest_address - cached_start)` and access bytes. A backend may emit the equivalent addend form, `host = guest + mapping_addend`, when integer arithmetic and pointer derivation are well-defined. The formula itself proves neither coverage nor permission nor lifetime. Prefer pointer-plus-checked-offset in the compiler's semantic representation; leave an add instruction to final lowering.

Cache generations should be invalidated before reuse, and special-state transitions such as COW or first-write tracking participate. A process-wide generation is adequate for an initial cache experiment; per-mapping generations or journals can reduce unrelated misses later. Measure invalidation before adding those structures.

Execution-safety state can change inside a mapping lease: a call installs a protected return slot, a return removes it, and ordinary stores change byte origins. A mapping revision therefore cannot certify these facts by itself. A cache may describe only address/permission state and perform current safety checks separately, or carry an independently maintained safety revision/proof scope. A cached claim that a stack span contains no protected bytes must expire when relevant frames or metadata change.

### 8.3 Proven direct access and loop specialization

A direct path needs proof of the **range, current permission, backing stability, lifetime, alignment/ordering, and applicable safety metadata**. Known address provenance is only one input. For an isolated stack slot or immutable artifact under a permanent contract, much can disappear. For a loop over a mutable allocation, a runtime guard may establish the same facts for one bounded execution chunk.

Use loop versioning: a pure range proof selects the optimized loop on success, otherwise the original checked loop runs. Failure must not raise a fault early. If iteration 80 touches a guard page after 79 iterations with writes or calls, a preheader cannot grow the stack or deliver iteration 80's fault before those effects. The pure proof also must not trigger COW or mark pages dirty merely because an access is possible.

Revalidate after a mutation-capable call, callback, lease boundary or other relevant invalidation. A loop with unbounded duration needs safe-point chunks. ScalarEvolution can help bound induction variables, but guest arithmetic still wraps at its defined width unless separately proven not to. Vectorization must not introduce accesses on untaken paths, across denied pages or beyond a valid tail.

Service summaries should state guest read/write ranges, whether mappings may change, whether callbacks/blocking occur, and whether a borrow escapes. Unknown services are conservative. These summaries belong with the existing shared service catalogue, not a second hand-maintained list hidden in memory lowering.

### 8.4 Immutable contents and executable bytes

Separate `content-stable`, `mapping-stable` and `currently-readable`. A value may be constant while a later access faults. A mapping may be stable while another alias changes its bytes. Guest execute permission covers instruction fetch, including sequential fallthrough, an instruction spanning pages, and resumption after revocation; checking only branch targets is insufficient. Guest x64 bytes need not themselves reside in host-executable memory because the actual ARM64 code lives elsewhere. Compiled blocks need an execute-validity scope, or the initial profile must explicitly exclude mutable execute permissions and enforce that limit.

For the initial migration, preserve existing sealed image/code assumptions as explicit supported-artifact constraints. Before allowing an operation that invalidates them, choose among an AOT variant with fewer assumptions, an existing valid fallback, or an explicit unsupported result. Do not report successful mutation while running code whose recovery proof is no longer true. General writable-code/JIT support and arbitrary dynamic code discovery are separate compiler milestones, not obligations to conceal inside MEM.2.

### 8.5 Shared access and x86 ordering

Virtual address translation and the x86 memory model are independent. Aligned ARM64 loads/stores do not automatically preserve all guest ordering. Potentially shared accesses need an explicit compiler/backend contract covering scalar, vector, FP, string, locked and non-temporal cases. The choice of atomics, acquire/release operations and barriers requires instruction-level validation; neither “everything volatile” nor “only LOCK instructions are atomic” is a sufficient design. [C06] [T01]

Ordinary LLVM non-atomic loads can yield `undef` in races. Forge translates machine code and cannot import blanket C/C++ data-race-freedom assumptions from an unknown source program. Use ordinary optimized loads only where isolation or an adequate synchronization contract is proved; use deliberately specified shared-access lowering elsewhere. A stack-derived address is not proof of privacy if a pointer escaped to another thread.

Do not implement a crossing atomic by putting a mutex around just its slow helper while other threads use uncoordinated native instructions to the same bytes. Those threads would not participate. QEMU's serialized fallback for difficult atomics illustrates the breadth of the problem. Possible choices are a compatible common access protocol, a global rendezvous over all relevant participants, a suitable hardware primitive, or an explicit unsupported boundary. Cross-process/device sharing makes a local rendezvous insufficient. [Q04] [S05]

## 9. Difficult cases and required invariants

### 9.1 Mapping state transitions

Keep the ordinary state machine small: free ranges may become reservations; reserved pages may become committed; committed pages may change permissions or become reserved again; release removes allocation ownership. Guard and COW are modifiers with their own transitions. A committed page can be `PAGE_NOACCESS`, so commitment is never synonymous with accessibility. Committing an already committed page must not erase its contents. Recommitting a decommitted anonymous page must produce the required zero contents. Release and decommit obey different allocation-identity rules. [S01] [S02] [S03]

Win32 owns rounding, flags, allocation granularity, `VirtualQuery` coalescing and error/output ordering. Core owns validated transitions and backing lifetimes. Backend operations stage resources before authoritative publication where possible, with explicit rollback. A partial host operation must not leave guest metadata claiming a completed transaction when the backend disagrees.

Do not erase allocation type after a private COW event: guest APIs may continue to report image or mapped-file type. Track original mapping type separately from private realization. Similarly, `VirtualQuery` should not expose backing chunk size, heap allocator bins, host VMA splits or physical residency as guest allocation structure.

### 9.2 Cross-page, cross-region and unaligned operations

The general resolver should produce a bounded segment plan for an access, including the first denied byte and the instruction's required access class. A cross-page operation within one contiguous canonical host range may remain a fast access if all relevant states are valid. Crossing a cache run boundary does not inherently mean crossing native storage; crossing native storage requires gathering/scattering or another instruction-specific slow path.

For ordinary reads, gather bytes into a fixed-size local value in the guest's little-endian order, then publish the register result at the correct point. For writes and RMW, preserve the instruction's fault/effect contract. Never assume that every x86 vector or scalar operation is universally all-or-nothing across pages. Intel's architectural documentation permits visible partial effects for some split accesses. REP/string instructions explicitly need progress in registers and memory; masks and inactive vector lanes can suppress accesses. [S05]

The existing service bridge's all-or-nothing preflight is a valuable service contract. It is not automatically an ISA rule. Before enabling a formerly unsupported crossing store or vector instruction, establish the supported model with Windows and instruction references. Initial cross-row load support can be separated from broader store/atomic fault semantics. Avoid over-reading into a following guest page just because a wider host instruction is convenient.

### 9.3 COW, aliases and metadata ownership

Canonical views are scoped to a **sharing/COW domain**. Two independent private file mappings may initially reference common read-only source bytes; after a private write they cannot continue using one shared writable canonical view. A COW transition changes the mapping for both reads and writes, so invalidate both caches and any borrowed span that depended on the old view.

Permission belongs to each guest mapping. Byte contents, write versions and backing-relative dirty state belong to the backing/sharing domain. Private COW can fork that state. Stack safety belongs to the relevant backing bytes plus stack incarnation, so a nonstack VA alias cannot bypass a protected return slot. The initial milestone can simply reject stack-backing aliases while retaining a representation capable of enforcing them later.

Reset obsolete origin/safety metadata on decommit/recommit and allocation reuse. Do not let an old protected-return marker leak into a new allocation at the same VA, or allow clearing one alias's metadata to unlock the same bytes through another alias.

### 9.4 Mutation admission and special faults

The writer protocol must atomically close admission relative to new readers; otherwise a reader can enter between the final quiescence scan and publication. Scope its locks so readers can leave. Long-running runtime loops need the same progress discipline as generated loops.

An effectful cache miss may itself need a mapping mutation: COW or guard growth. It cannot wait for quiescence while holding its own execution lease. Save the necessary instruction state, release or explicitly upgrade the lease, perform the transition, reacquire and revalidate before completing/retrying the access. A generic guard access can clear guard state even while delivering a fault. A pure optimization proof must do neither.

### 9.5 Guest pointers and native services

Keep guest pointers in guest memory, integer registers and callback identities as guest values. Pointer-to-integer conversions do not lose their numeric identity or require swizzling. A service wrapper resolves a guest address only for its declared operation and lifetime. A pointer stored by a host library needs an explicit retained handle or a stable service-owned copy, rather than an invisible borrow.

Native function pointers and guest callback VAs are not interchangeable. A native callback re-enters with the originating process/thread and a validated target. The mapping epoch and borrowed buffers must be reacquired after possible guest mutation. A future pointer specialization inside generated code must be converted back to its guest identity when observable guest arithmetic, storage, comparison or ABI exchange requires that value.

### 9.6 Limits of the initial safety contract

Protected return slots, opaque incoming-register origins and some stack visibility restrictions are Forge execution guarantees, not complete Windows hardware behavior. Preserve them deliberately and document where they bound supported programs. Legitimate stack switching, exception unwinding, longjmp-style control transfer and self-modifying code require explicit execution support; the VM foundation should not silently disable safety checks to accommodate them.

## 10. Managed stack design

### 10.1 A stack is a VM allocation with a thread execution contract

Introduce a stable stack context referencing an ordinary guest allocation and its backing. It records stack identity/incarnation, reserved bounds, current committed/usable extent, guard state, owning thread association, entry/callback frames and safety metadata. The address-space owner performs commitment/protection; the Windows stack policy decides when a guard access grows a stack.

Carry PE `SizeOfStackReserve` and `SizeOfStackCommit` from parsing into the versioned artifact, validate and round them according to the supported Windows policy, and retain explicit resource ceilings. Do not silently replace them with one large fixed allocation. A main-thread startup adapter constructs the initial frame, alignment, shadow space and synthetic outer continuation inside the usable committed area. Its native host call stack remains separate. [S04] [S06]

An ordinary stable host reservation for a stack is a useful backend because its maximum extent is known. Reserve VA sparsely and initialize/enable only required guest pages. On a 16 KiB host, several guest page states can share one host mapping and use software checks. It is unnecessary to obtain hardware 4 KiB guard faults for the baseline.

```mermaid
flowchart TD
    S["Thread stack context"] --> R["Ordinary guest reservation"]
    R --> U["Committed usable pages"]
    R --> G["Committed guard page"]
    R --> V["Reserved growth range"]
    A["Translated memory instruction"] --> Q["Common access resolver"]
    Q --> U
    Q --> G
    G --> P["Windows stack growth policy"]
    P -->|commit and move guard| V
    P -->|publish current bounds| S
    S --> M["Return and origin metadata"]
    Q --> M
```

This diagram describes relationships rather than exact Windows guard-placement formulas. Initial guard placement, `StackLimit`, overflow reserve and failure ordering require recorded Windows probes for the admitted stack configuration.

### 10.2 Growth and overflow

For a managed stack guard access, validate that the event belongs to the supported stack policy, commit the required next page/run, update the guard and TIB/TEB bounds consistently, and resume according to the instruction's effects. A generic `PAGE_GUARD` on a heap/file view is a one-shot access alarm, not an automatic stack-growth request. An access that skips the guard into reserved space must not silently commit an arbitrary hole. [S03] [S04] [W01]

Initial support can handle the normal managed stack-growth case and return a structured stack-exhaustion or unsupported-exception result when growth cannot proceed. Full SEH delivery, stack guarantees and recovery from stack overflow can remain a later milestone. Do not claim those behaviors are present merely because the common growth path works.

The runtime stack context remains authoritative for memory safety. Guest-visible TIB/TEB fields expose the appropriate Windows layout and current bounds; writable guest fields cannot become unvalidated authority to derive host pointers. Controlled fiber or stack-switch support must synchronize both representations rather than trusting arbitrary TEB bytes.

### 10.3 Accessible bytes, machine-defined bytes and application initialization

There are three different questions: can an instruction access the page; do the underlying bytes have a defined machine value; has application code explicitly initialized them? Newly committed anonymous stack storage can be zero-filled and machine-defined even when application instructions have not written it. Conversely, an opaque incoming register can carry initialized host bits while Forge intentionally withholds a concrete guest value.

**Recommendation:** represent these dimensions separately. New committed stack bytes have an `OS-zero` or equivalent defined-value state. Application-initialization information remains a distinct diagnostic dimension. Incoming register byte origins, concrete values, protected guest return slots and opaque native callback continuations retain their separate rules. A probe cannot manufacture concrete provenance from opaque saved-register bytes.

The current strict function-test profile should remain available while this semantic distinction is introduced. Any change from “ordinary read before guest store traps” to Windows-compatible reads of OS-initialized storage must be an explicit contract/profile change with separate tests, not a mass update of failing expectations. For maximum compatibility, data reads should follow machine-defined storage; optional strict diagnostics can still identify likely application uninitialized use. If preserving strict traps is chosen for the initial stack milestone, only a semantically proved access-only operation may bypass the application-initialization diagnostic, while retaining access, origin and return protections.

Never read uninitialized native C++ storage or emit LLVM poison to simulate unspecified guest bytes. Provide concrete backing bytes where actual loads are allowed, and track diagnostic/origin state independently. Reused accessible stack memory contains previous bytes unless a defined decommit/recommit transition resets it; function entry does not automatically imply Windows zeroing of all old stack bytes.

### 10.4 The GCC probe is an ordinary instruction sequence

The GCC 12.2 source corresponding to Forge's producer toolchain uses `___chkstk_ms` with RAX as the size, saves RCX/RAX, descends in 4 KiB increments, probes with `ORQ $0,(RCX)`, restores its registers and returns. It probes without performing the caller's eventual stack allocation. The instruction sequence, not the symbol spelling, is the relevant input. [S07]

That probe is a read-modify-write. Preserve write-permission validation, guard/COW effects, data identity, flags when live, and any concurrency/tracking consequences. LLVM must not erase the guest access simply because storing the same value looks redundant. A proof may remove unobservable data computation, but it must retain the guest memory event and required effects. An identity RMW must not manufacture application-initialization provenance or erase an opaque origin merely because its bits were unchanged. It still performs a guest write and participates in the required dirty/access accounting.

An access-only diagnostic exemption requires proof that values derived from the bytes do not escape. If flags or a loaded value remain observable, normal defined-value/origin rules apply. No exemption may turn opaque saved-register bits into a concrete guest value.

Supporting this helper also requires general bounded recovery of stack-balanced functions without unwind metadata. That belongs after the VM/stack contract. Recover and translate its push/pop and probe instructions; do not replace it with a named runtime shortcut. Include equivalent unnamed helpers, inline probes, read probes and RMW probes, plus negative unbalanced and conflicting-origin cases.

### 10.5 Calls, callbacks, multiple threads and future stacks

Nested guest calls share a stack context; callback entry creates its proper frame/opaque continuation in that context and respects current commitment. Native calls that can re-enter invalidate applicable borrowed spans before the callback. Per-thread stacks receive different guest allocations and backing; allocation ownership alone should not prohibit a future legitimate cross-thread pointer to an accessible stack buffer. Such access still needs lifetime and execution-safety enforcement.

Fibers and language-managed stacks can later instantiate/switch stack contexts using the same memory mechanisms. Go stack growth, coroutine stacks and Rust/C++ runtime allocation should compose over VM primitives rather than introduce unrelated memory managers. The details of unwinding, pointer relocation and scheduler integration remain language/runtime-specific layers.

**Separate host-stack risk:** larger guest stacks do not enlarge the native call stack. Forge currently lowers recovered calls to native calls. Deep recursion can therefore exhaust native activation storage before guest reservation exhaustion. The stack milestone must bound/admit native recursion or detect this limitation; a dispatcher/trampoline or different call-lowering strategy can be evaluated later. Do not present arbitrary guest stack reserve as a guarantee of arbitrary recursive depth.

## 11. Graphics and large assets

Graphics should influence backing interfaces now without being an initial deliverable. A backing object should be able to expose a device-compatible contiguous region or request staging. Device use retains a backing ID/range and completion ownership. Guest CPU permissions stay with the guest view, independent of GPU access rights and backing lifetime.

Apple's Metal no-copy buffer API requires aligned contiguous storage within a single host VM region. An arbitrary set of guest pages or aliases is not automatically eligible. Shared storage still needs synchronization between CPU and GPU work. Query device limits and retain buffers through command completion. [A13] [A14]

Track dirty ranges by backing identity and offset, so writes through guest aliases, runtime services and the GPU converge on the same accounting. First-write traps, explicit generated store instrumentation, coarser conservative dirty regions and service-declared writes are alternative mechanisms. Dirty collection and clearing need a concurrent publication protocol so a writer cannot be lost during reset. A software cache that grants a write must also honor the currently selected tracking policy.

Do not use CPU `mprotect` as the sole GPU coherence mechanism. NativePS5's 4 KiB watches within 16 KiB pages illustrate how tracking can conflict with neighboring CPU accesses; its before-unmap hooks and backing-use leases are valuable interface examples. Forge can start with software CPU permissions and conservative dirty ranges, then choose a more efficient mechanism by workload. [G02]

A queued GPU/I/O operation may outlive a guest mapping where the service contract allows it. Detach the view and retain the old backing, or use cancellation/staging. Waiting for all device pins while blocking guest execution can deadlock if completion needs a guest callback. New guest allocations must never reuse bytes still exposed to an old asynchronous operation unintentionally.

Large immutable assets are good candidates for lazy file-backed mappings and read-only access spans. Writable shared assets need alias/COW semantics and dirty tracking. Blueprints can identify buffers, usage phases, resource aliases, expected upload/readback and shader preparation. They can authorize specific contracts or runtime guards, but a blueprint hint is not proof that the program never writes or aliases memory contrary to the declaration.

## 12. Reproducible performance investigation

### 12.1 Candidates and experimental discipline

Use a standalone research harness before changing the production default. Compare: ordinary native loads/stores; native access with equivalent ordering where applicable; Forge's current generated resolver; its protection-enabled runtime path; sorted-region lookup; a last-run cache; small associative region caches; direct-mapped/set-associative page TLBs; stable per-allocation backing; bounded offset arenas; and compiler-hoisted spans.

The ordinary native path is a lower bound, not a fair substitute for semantics it omits. Separate translation overhead, permission checks, safety/origin checks, shared-memory ordering and dirty tracking. For example, a fast read-only array test does not measure cross-thread TSO cost or stack-origin checks.

Use the same access traces, data, widths and valid/invalid outcomes for each candidate. Pin Forge/compiler revision, LLVM version, optimization/LTO settings, machine/CPU, OS/SDK, effective page size, power mode and run configuration. Record thermal/load conditions and P/E-core scheduling limitations rather than claiming perfect CPU pinning on macOS. Run correctness checks before timing; inspect IR and disassembly to ensure the intended work survived optimization.

Measure cold allocation, first touch and warmed access separately. Use checksums and controlled dependencies to prevent dead-code elimination. Do not make all data volatile merely to preserve the benchmark, because that prevents the optimizations being evaluated. Alternate candidate order, warm up, repeat multiple independent processes and report distributions and confidence/variation, not one favorable sample. Keep instrumentation builds for cache statistics separate from clean timing builds.

### 12.2 Workload matrix

| Workload | Required variations | What it distinguishes |
| --- | --- | --- |
| Sequential arrays | Read, write and RMW; L1/L2/RAM-sized sets; 1/2/4/8/16/32-byte widths; scalar and vectorized loops | Per-access checks versus amortized validation and memory-bandwidth limits |
| Pointer chasing | Dependent random chain; independent chains; one allocation versus many; adversarial cache-index collisions | Latency, cache working set, region versus page caching |
| Heap allocation | Small size classes, medium/large blocks, mixed lifetimes, free/reuse and fragmentation | Per-object registration overhead, pooling benefit and retirement cost |
| Sparse reservation | Very large logical ranges with fixed touched fraction; holes at high VAs | VA/metadata scaling, lazy backing and host reservation failures |
| Stack use | Deep calls, large frames, dynamic allocations, probe loops, callbacks and guard growth | Stack fast path, metadata cost, native-stack limits and first-touch latency |
| Mapping mutation | Protect/decommit/remap/release while repeatedly accessing hot ranges | Publication, invalidation, pause and cache-recovery costs |
| Boundary access | Every offset around guest/host page and run boundaries; contiguous and separate backing | Slow-path frequency and precise-access overhead |
| Mixed 4/16 KiB state | Uniform host page versus alternating R/RW/no-access/reserved/guard subpages | Region splitting, false host faults and logical protection cost |
| Images | Large immutable and writable sections, sparse zero tails, relocated pointers | Startup materialization, footprint, constant folding and service interaction |
| Hoisted loops | Fixed and runtime bounds; early exit; calls; late faults; short and long trip counts | Guard overhead, break-even trip count, code growth and fault preservation |
| Multithreading | Read-only sharing, independent writers, false sharing, contended atomics, mutator thread | Reader scaling, x86 ordering, rendezvous progress and tail latency |
| Shared/COW views | Same backing under several guest VAs, private forks and external shared updates | Alias coherence, read-cache invalidation and subpage COW cost |
| Future GPU path | No-copy versus staging, upload/readback, dirty subranges and in-flight unmap | Device leases and total transfer cost; separate from the initial gate |

### 12.3 Measurements and reporting

Record access latency and throughput, cache hit/miss distributions, general-resolver calls per operation, emitted instruction count, branches, generated code size and available hardware counters. Report allocation and mapping costs, mutation completion latency, quiescence duration, retired-but-live backing, peak metadata, startup time, virtual size, resident/physical footprint and first-touch faults. Track scaling over thread counts and separately account for guest committed bytes.

A hit-rate average alone is insufficient: correlated misses, code-cache pressure and dependency chains matter. A giant arena with low RSS may still consume substantial VA and mapping metadata. A cheap decommit may merely defer reclamation, so measure eventual retained footprint too.

Use a machine-readable result with case, seed, source/configuration hashes, sample list and summary. Retain disassembly and artifact identities. A Go orchestration tool can drive the C++/generated-code harness and existing differential receipts, in line with the project's tooling preference. Do not rewrite existing working Python infrastructure as part of this research milestone.

Do not impose a numerical performance gate before establishing noise and a stable baseline. The initial decision is comparative: choose the simplest design on the measured correctness/performance frontier, and retain slower backends as semantic controls. “Near-native” should refer to a named workload and semantic profile with measured distributions, not the architecture as a whole.

## 13. Shared conformance and testing plan

### 13.1 One semantic corpus, several implementations

Define trace-level tests over allocation, mapping, protection, access, alias, decommit/recommit and release operations. Each test specifies required results, guest bytes, fault/progress state and permitted platform variation. Run the trace against an independent simple reference model, the checked runtime, each host backend, and generated baseline/optimized code. Forced path selection must ensure tests actually exercise a cache hit, a miss, a specialized loop and a crossing slow path, rather than merely obtaining equal outputs by the same fallback.

Genuine Windows x64 is the primary OS-behavior oracle. Preserve exact OS build, producer compiler/options/hash, captured observations and outcomes. Pinned Wine remains a supplementary comparison with explicitly recorded differences. Intel/AMD architectural references and the existing instruction differential harness help distinguish ISA behavior from OS API behavior; one emulator alone is not the oracle for disputed exception or atomic details.

Rebase artifacts to multiple guest bases, including values unrelated to host layout and values near policy boundaries. Keep original fixture producer identities and independent stage receipts. A failed translation, skipped native run and semantic mismatch remain different outcomes. Extend Forge's existing infrastructure instead of creating a parallel test runner. [F19] [F20]

### 13.2 Required deterministic tests

| Area | Key assertions |
| --- | --- |
| Address arithmetic | Overflow, zero-length rules, final representable byte, noncanonical/policy-rejected addresses, sparse gaps and collisions |
| VM transitions | Reserve/commit/protect/decommit/recommit/release; idempotent commits preserve data; partial failure preserves required state; rounded API extents |
| Query | Correct allocation base/type and coalesced guest runs, independent of host layout/residency; COW does not invent a new mapping type |
| Aliases/COW | Same-byte aliases agree; per-view permissions differ; write forks only required guest pages; later reads see the fork; untouched neighbors retain sharing |
| Instruction effects | Width/alignment/boundary sweep, flags, destination registers, masked lanes, REP progress and first fault; no new early faults from hoisting |
| Stack | PE sizes, initial frame, guard sequence, skipped-guard access, exhaustion, callbacks, reuse, origin preservation and return integrity through every allowed alias |
| Lifetime | Pause after validation, then protect/unmap/free/reuse; no stale access after completed revocation; no UAF; cancellation and failed publication |
| Concurrency | Reader admission versus publication, writer progress under spin loops, nested mutation from slow path, shared ordering litmus tests, atomic fast/slow overlap |
| External users | Outstanding buffer/I/O/device lease through unmap, delayed completion and callback; no accidental access to newly reused allocation |
| Backend equivalence | 4 KiB and 16 KiB host models, fragmented backing, constrained resource budget and injected allocation failures |

Property-based tests should generate valid and invalid operation sequences from a small independent model, record seeds and shrink failures. Generate addresses near every boundary instead of mostly uniform random VAs that merely fault. Metamorphic tests should rebase equivalent traces, split/merge homogeneous runs and introduce read-only aliases without changing supported observations. The oracle model should use simple byte/state structures and a linear scan, not the same index algorithm being tested.

### 13.3 Tools and limits

Run ASan/UBSan on the compiler/runtime and relevant generated-code paths where supported; record what was instrumented and exercised. Sanitizers cannot prove guest permissions, x86 ordering, alias coherence or correct fault attribution. Add controlled schedule barriers for validation/dereference and publication races, with a concurrency sanitizer where practical, and architectural litmus tests separately.

Windows process-isolated exception probes should capture RIP, exception address/code, register progress and byte canaries. Guard tests must distinguish general one-shot guards from stack policy. Cross-page atomic cases must record alignment, CPU features and OS policy; some split-lock behavior is machine-policy dependent. Avoid declaring a single observed timing-dependent value the universal architecture contract.

Performance regressions belong in a dedicated reproducible suite, separate from semantic correctness gates and ordinary noisy CI timing. This investigation supplies the plan, not passing results for unimplemented features.

## 14. Staged migration without a rewrite

The provisional sequence is sound if MEM.1 includes a small experimental decision stage. Full multithreading, COW/file views and graphics should not delay the first managed stack.

| Stage | Scope and existing components to refine | Exit evidence |
| --- | --- | --- |
| **MEM.1a: contract and audit** | Agree on semantic state, ownership, immutable proof boundaries, stack definedness and initial supported cases. Use this report as input, not a silently accepted specification. | Reviewed decisions, explicit unsupported cases and trace/test schema |
| **MEM.1b: experiments** | Isolated microbenchmarks for current resolver, sorted regions, small range caches, page TLB and hoisted spans; ordinary 16 KiB host first | Reproducible measurements and simplest justified initial access strategy; native 4 KiB mode may remain unqualified |
| **MEM.2a: shared foundation** | Extend current reservations into allocation identity plus sparse page state and explicit backings. Keep legacy descriptor adaptation and single-run lifetime model. | Existing tests preserved; model/transaction tests; aliases and failure rollback validated |
| **MEM.2b: access and minimal VM semantics** | Unify service/scalar resolution over one state; retain specialized checks; add supported crossing operations and reserve/commit/decommit/release mechanisms with bounded Win32 adapters | Checked/optimized equivalence, Windows reference cases and mixed-subpage tests |
| **MEM.3: managed stacks** | Carry PE stack metadata, runtime-selected bounds, sparse commitment, guard-growth policy and separated execution metadata | Controlled, already recoverable probe-instruction fixtures; exhaustion/callback tests at multiple guest bases; return/origin guarantees preserved |
| **MEM.4: recovery and startup** | General stack-balanced recovery without unwind metadata; ordinary probe instruction lowering; rerun original startup inputs | Exact new boundary for each input, independent native receipts where reached; no claim that stack support alone finishes startup |
| **Later: qualified concurrency** | Shared-access LLVM/x86 contract, bounded leases/rendezvous, explicit atomics and external borrow rules | Forced races, ordering litmus tests, progress tests and measured scaling |
| **Later: shared/file/COW and graphics backends** | Additional backing providers, subpage COW, device leases/dirty ranges and optional native 4 KiB/fault backend | Common conformance, host/SDK capability evidence and workload-specific performance benefit |

MEM.2 does not need every Win32 flag, remote-process VM API or general exception path. It does need enough generic mechanisms that the stack is not another disconnected allocator. MEM.1b should be bounded: investigate choices with real traces, choose a workable simple baseline and continue, rather than waiting for all future workloads to be solved.

MEM.3 tests the memory effects with fixtures whose recovery is already supported. MEM.4 then qualifies the unmodified GCC helper and original startup binaries. This avoids requiring metadata-less recovery as a prerequisite to validating the stack mechanisms that recovery will consume.

Keep changes local to present ownership boundaries: `instance`/registration own the address space; core access code owns common validation; `page_protection` evolves beyond image-only state; process backing gains backend ownership; Win32/CRT retain observable semantics; Darwin supplies mechanisms; `GuestMemory`, `ImagePlan`, execution context and address facts consume the contract. Preserve versioned C interfaces and the runtime-only build.

## 15. Decisions to make now, and decisions to defer

### Decide before implementation

1. Adopt the eight-way separation and one authoritative address-space owner.
2. Retain a checked reference path and common conformance corpus across every optimization/backend.
3. Keep logical 4 KiB semantics on ordinary native macOS as the baseline; make newer capabilities optional.
4. Preserve today's single managed execution while building VM/stack primitives; specify the future revocation contract before enabling concurrency.
5. Define machine-defined stack bytes separately from application initialization and opaque origins. Choose how strict diagnostics are exposed without confusing them with Windows accessibility.
6. Preserve or explicitly revise sealed image/content assumptions before adding permission changes that could invalidate recovery.
7. Treat backing aliases, external users and fault order as correctness obligations from the first model, even where initial support rejects a specific complex case.

### Decide from experiments or a concrete consumer

| Open question | Evidence required |
| --- | --- |
| Sorted vector versus tree/radix | Real live-region counts, mutation distribution, lookup cost and metadata footprint |
| Region cache size versus page TLB | Sequential, scattered and fragmented trace results; code/register pressure and miss costs |
| Per-allocation arena and chunk size | Reservation failure, first touch, decommit/reclaim and RSS/VA measurements |
| Global versus per-region invalidation | Mutation pauses, unrelated misses and multithreaded throughput |
| Maximum lease/chunk duration | Safe-point cost, mutation tail latency and forward progress under loops |
| Initial crossing-store/atomic coverage | Windows/ISA effect records and a viable shared-access protocol |
| Strict stack diagnostics profile | Compatibility cases, probe liveness/origin behavior and user-facing failure contract |
| Native 4 KiB process backend | Installed SDK contract, entitlement/distribution access and runtime behavior |
| Fault-assisted checks | Precise state recovery, handler safety and measured benefit under realistic fault rates |
| GPU no-copy and aliases | Metal eligibility, device completion lifetime and total transfer/sync cost |

The proposed foundation gives Forge room to move from console programs to large games because it separates guest semantics from the mechanism used to serve an access. It does not require every instruction to call the runtime, and it does not pretend that a translation addend alone supplies permissions, lifetime or x86 ordering.

## 16. Evidence, versions and source ledger

### 16.1 Scope and confidence

The Forge audit used a read-only checkout of the stated main revision. Open-source comparisons used the pinned files below, with public primary documentation for API contracts. Apple framework internals were not available for source inspection; conclusions about them are limited to documented behavior. Development snapshots are identified as such. A project implementation proves that a mechanism exists there, not that Forge will inherit its performance or its complete semantics.

All web documentation was consulted on 5 December 2026. Apple archived manuals describe established facilities but are not evidence for new SDK availability. The native 4 KiB process capability remains qualified evidence from Wine source and its maintainer, with the SDK/entitlement gaps listed in section 5.2. Reported macOS version numbers are preserved from those sources rather than inferred from product naming.

No new benchmark, Windows behavioral capture, Darwin API probe or full Forge test run was performed. The artifact preparation checks covered document consistency and rendering. Proposed algorithms, performance expectations and milestone gates must be validated before becoming implementation requirements.

### 16.2 Inspected revisions

Revision links contain the full commit IDs; abbreviated IDs below are for readability.

| Project | Pinned revision | Qualification |
| --- | --- | --- |
| Forge | [cf96dde35f24](https://github.com/RecastIR/forge/commit/cf96dde35f241b44c5a81ebffb93be7256016994) | main; 5 Dec 2026 |
| QEMU | [1774f2209b91](https://github.com/qemu/qemu/commit/1774f2209b91274da1b83294a08ae1ab08995cd6) | upstream development snapshot; 11.1.93 |
| UTM | [3d4b8d8cb1ce](https://github.com/utmapp/UTM/commit/3d4b8d8cb1ce93a8b1a9610695c12487685f0c15) | main; build 5.0.9 |
| UTM QEMU fork | [6601422e1fff](https://github.com/utmapp/qemu/commit/6601422e1fff2da1376faafb1e4c2c5cdb2d8003) | v10.0.12-utm; distinct from upstream |
| XNU | [f6217f891ac0](https://github.com/apple-oss-distributions/xnu/commit/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea) | xnu-12377.1.9; public 2025 snapshot |
| Wine | [6a4bd25bb98d](https://github.com/wine-mirror/wine/commit/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987) | wine-11.23; distinct from Forge oracle Wine 8.0 |
| FEX | [18f5d5233950](https://github.com/FEX-Emu/FEX/commit/18f5d523395020de468d61bccfbf7e790b8c416f) | development source retrieved 5 Dec 2026 |
| Box64 | [76a690cf67cc](https://github.com/ptitSeb/box64/commit/76a690cf67ccdfd45900751873d972954001b12c) | development source retrieved 5 Dec 2026 |
| NativePS5 umbrella | [a63edb96b02d](https://github.com/computerguy526/nativeps5/commit/a63edb96b02d2a32af7b57ff6977b92b8463a5da) | component pins consulted |
| NativePS5 recompiler | [e526927e38fe](https://github.com/computerguy526/nativeps5-recomp/commit/e526927e38fe0c6116dbd9e874fbf831da7e166f) | runtime/lifter source |
| macMirror | [63ba355d6143](https://github.com/captain-courageous/macMirror/commit/63ba355d61434e6e81cc525dec8155fc2709fda1) | bounded native-port case study |
| Xenora | [c1d07137bc26](https://github.com/ranveersoni98/Xenora/commit/c1d07137bc26303ecf665f5b0f96cc915581f21d) | demo memory implementation |
| vm-memory | [4837300812be](https://github.com/rust-vmm/vm-memory/commit/4837300812be77e9071b3cf0abeaa6c8390a6431) | 0.18-era development API |
| Firecracker | [8af3fcf38e2b](https://github.com/firecracker-microvm/firecracker/commit/8af3fcf38e2b6b0935a53f97403a69fb4ec8eefb) | main; 4 Dec 2026 |
| libkrun | [7244f044dc87](https://github.com/libkrun/libkrun/commit/7244f044dc879a7e8adceeefc0344fb14d59c4eb) | main; 4 Dec 2026 |
| OpenVMM | [c2cb3051ab90](https://github.com/microsoft/openvmm/commit/c2cb3051ab90f4292a13ccfda6ac95d061e02916) | main; 4 Dec 2026 |
| Wasmtime/Cranelift | [26f6ca575e95](https://github.com/bytecodealliance/wasmtime/commit/26f6ca575e955db17e8fe574fad5ac5be5fcb326) | 53.0.0 development snapshot; not a release claim |
| LLVM | [ea7d852a70e8](https://github.com/llvm/llvm-project/commit/ea7d852a70e8bdfaf601d6626a760f9771b2c4b4) | llvmorg-23.1.0; matches Forge 23.x family |
| GCC | [2ee5e4300186](https://github.com/gcc-mirror/gcc/commit/2ee5e4300186a92ad73f1a1a64cb918dc76c8d67) | releases/gcc-12.2.0; stack-probe source |

### 16.3 Primary sources

Source labels in the report link directly to the following documents or pinned files. Related entries in this ledger provide the surrounding implementation context.

**Forge audit**

- [F01] — Program architecture and image-planning limits.
- [F02] — Runtime architecture, ownership and admission contract.
- [F03] — Registration, reservation transactions and backing claims.
- [F04] — Checked guest access, segment walking and scalar resolver.
- [F05] — Process construction, execution and teardown.
- [F06] — Process image and execution backing.
- [F07] — Image page-protection transitions.
- [F08] — Image query semantics.
- [F09] — Core heap ownership and registration.
- [F10] — CRT allocation policy and accounting.
- [F11] — Compiler memory lowering, marks and atomic checks.
- [F12] — Versioned process C interface.
- [F13] — Image planning, immutable reads and generated resolution.
- [F14] — Address fact representation.
- [F15] — Recovery branch proofs.
- [F16] — Runtime memory, transaction and lifetime tests.
- [F17] — Page protection and alias tests.
- [F18] — Process integration and boundary-access tests.
- [F19] — Differential infrastructure and oracle workflow.
- [F20] — Conventional startup fixture status and boundaries.
- [F21] — Overflow-safe guest range representation.
- [F22] — Required LLVM toolchain.
- [F23] — Runtime instance, reservations and thread records.
- [F24] — Address fact propagation.
- [F25] — Win32 memory adapter constants and contracts.
- [F26] — Process state and TIB backing.
- [F27] — Stack, origin and protected-return integration tests.
- [F28] — Pinned MinGW and Wine producer/reference container.
- [F29] — Runtime memory-query tests.
- [F30] — Runtime process lifetime tests.
- [F31] — Page-protection data structures.
- [F32] — VirtualProtect adapter.
- [F33] — VirtualQuery adapter.

**Darwin and Apple frameworks**

- [A01] — Apple: hv_vm_map contract and availability.
- [A02] — Apple: hv_vm_config_set_ipa_granule, macOS 26.0.
- [A03] — Apple: VZVirtualMachineConfiguration.memorySize and lazy backing.
- [A04] — Upstream QEMU HVF region mappings.
- [A05] — UTM QEMU fork: ARM HVF IPA granule configuration.
- [A06] — Apple archived Darwin mmap manual.
- [A07] — Apple archived Darwin mprotect manual.
- [A08] — Apple archived Darwin madvise manual.
- [A09] — XNU Mach virtual-memory API definitions.
- [A10] — Apple Silicon architectural differences and page-size discovery.
- [A11] — Brendan Shanks, Wine-devel, 7 August 2026: native 4 KiB mode, TSO and entitlements.
- [A12] — Apple archived sigaction manual and handler restrictions.
- [A13] — Apple Metal no-copy buffer contract.
- [A14] — Apple Metal shared storage and synchronization.
- [A15] — Apple Hypervisor framework and entitlement.
- [A16] — Apple Virtualization framework and entitlement.
- [A17] — Apple virtual memory and lazy physical allocation.
- [A18] — Apple archived Darwin munmap manual.
- [A19] — Apple DTS: signal and Mach exception implementation cautions.
- [A20] — Apple Metal CPU/GPU work synchronization.
- [A21] — XNU older private/development-only spawn flags.
- [A22] — UTM QEMU fork: separate accelerator mapping granularity.
- [A23] — UTM Vulkan-related IPA arguments.
- [A24] — UTM fork/version pins.

**VMMs and QEMU**

- [Q01] — QEMU logical regions, aliases and backing lifetime.
- [Q02] — QEMU TCG software TLB, crossings and atomic fallback.
- [Q03] — QEMU Linux-user mmap and subpage protection.
- [Q04] — QEMU multithreaded TCG synchronization and EXCP_ATOMIC.
- [Q05] — QEMU AArch64 TCG inline access lowering.
- [Q06] — QEMU memory graph flattening and listeners.
- [Q07] — Upstream QEMU ARM HVF setup.
- [V01] — vm-memory sorted region collection.
- [V02] — vm-memory ArcSwap snapshot guards.
- [V03] — Firecracker host backing, KVM slots and merged dirty logs.
- [V04] — Firecracker userfaultfd lazy snapshot restoration.
- [V05] — libkrun macOS backing registration and reclamation.
- [V06] — OpenVMM memory backing design and documented lifetime hazards.
- [V07] — OpenVMM mapping manager and backing variants.
- [V08] — vm-memory guest/backing access contracts.
- [V09] — vm-memory Unix mapping ownership.
- [V10] — vm-memory backing aliases and region wrappers.
- [V11] — Firecracker snapshots, private file backing and quiescence.

**Translators and native ports**

- [G01] — NativePS5 16 KiB VM extents and mapping hooks.
- [G02] — NativePS5 4 KiB graphics watch slots and host-page collateral faults.
- [G03] — macMirror bounded Win32 virtual-memory adapters.
- [G04] — Xenora region lookup, backing variants and independent randomized oracle.
- [G05] — NativePS5 scalar TSO lowering and scope limits.
- [G06] — NativePS5 arena and address translation.
- [G07] — NativePS5 lazy direct backing and Mach aliases.
- [G08] — NativePS5 stack privacy/ordering-elision assumptions.
- [T01] — FEX memory-model implementation notes.
- [T02] — FEX scalar/vector ordered memory lowering.
- [T03] — Box64 guest protection and native mapping bookkeeping.
- [T04] — FEX VMA resources, aliases and delayed code-cache retirement.
- [T05] — FEX mapping syscalls and SMC invalidation.
- [T06] — Box64 mmap/mprotect wrappers.
- [T07] — Box64 configurable ordering policies.
- [W01] — Wine 11.23 views, page flags, COW, guards and protection.
- [W02] — Wine 11.23 native macOS spawn path.

**Compiler runtimes and LLVM**

- [C01] — Wasmtime memory/guard eligibility and bounds-check preconditions.
- [C02] — Wasmtime reservation, mobility and guard configuration.
- [C03] — Cranelift bounds checks and whole-object proofs.
- [C04] — LLVM 23.1 alias-analysis contracts.
- [C05] — LLVM 23.1 language reference.
- [C06] — LLVM 23.1 atomics, non-atomic races and volatile.
- [C07] — Wasmtime stable runtime memory and growth.
- [C08] — Wasmtime shared-memory base and growth synchronization.
- [C09] — LLVM 23.1 MemorySSA.
- [C10] — LLVM 23.1 GEP and pointer assumptions.

**Guest OS and instruction references**

- [S01] — Microsoft VirtualAlloc: reserve, commit, rounding and demand-zero memory.
- [S02] — Microsoft VirtualFree: decommit and allocation release.
- [S03] — Microsoft guard-page behavior.
- [S04] — Microsoft thread stack reserve, commit and growth.
- [S05] — Intel SDM volume 3A, 253668-093US, September 2026.
- [S06] — Microsoft PE format: stack reserve and commit fields.
- [S07] — GCC 12.2 Windows x64 stack-probe assembly.
- [S08] — Microsoft allocation page size versus allocation granularity.

### 16.4 Proposed decision record

When this investigation is reviewed, record each accepted invariant, each supported/unsupported case, the experiment that chooses a backend or cache, and the source revision used as evidence. Keep a short rationale for rejected alternatives. This makes later changes to page granularity, guest platforms or concurrency an explicit contract revision rather than an accidental change to the meaning of a host pointer.

[A01]: https://developer.apple.com/documentation/hypervisor/hv_vm_map(_:_:_:_:).md
[A02]: https://developer.apple.com/documentation/hypervisor/hv_vm_config_set_ipa_granule(_:_:).md
[A03]: https://developer.apple.com/documentation/virtualization/vzvirtualmachineconfiguration/memorysize.md
[A04]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/accel/hvf/hvf-all.c
[A05]: https://github.com/utmapp/qemu/blob/6601422e1fff2da1376faafb1e4c2c5cdb2d8003/target/arm/hvf/hvf.c
[A06]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/mmap.2.html
[A07]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/mprotect.2.html
[A08]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/madvise.2.html
[A09]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/mach/mach_vm.defs
[A10]: https://developer.apple.com/documentation/apple-silicon/addressing-architectural-differences-in-your-macos-code
[A11]: https://list.winehq.org/hyperkitty/list/wine-devel%40list.winehq.org/message/CKG5CEN2BE5VRXZ7O7NX4YUSBH3247WH/
[A12]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/sigaction.2.html
[A13]: https://developer.apple.com/documentation/metal/mtldevice/makebuffer(bytesnocopy:length:options:deallocator:).md
[A14]: https://developer.apple.com/documentation/metal/mtlstoragemode/shared.md
[A15]: https://developer.apple.com/documentation/hypervisor.md
[A16]: https://developer.apple.com/documentation/virtualization.md
[A17]: https://developer.apple.com/library/archive/documentation/Performance/Conceptual/ManagingMemory/Articles/VMPages.html
[A18]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/munmap.2.html
[A19]: https://developer.apple.com/forums/thread/113742
[A20]: https://developer.apple.com/documentation/metal/synchronizing-cpu-and-gpu-work.md
[A21]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/spawn.h
[A22]: https://github.com/utmapp/qemu/blob/6601422e1fff2da1376faafb1e4c2c5cdb2d8003/accel/hvf/hvf-accel-ops.c
[A23]: https://github.com/utmapp/UTM/blob/3d4b8d8cb1ce93a8b1a9610695c12487685f0c15/Configuration/UTMQemuConfiguration%2BArguments.swift
[A24]: https://github.com/utmapp/UTM/blob/3d4b8d8cb1ce93a8b1a9610695c12487685f0c15/patches/sources
[C01]: https://github.com/bytecodealliance/wasmtime/blob/26f6ca575e955db17e8fe574fad5ac5be5fcb326/crates/environ/src/types.rs
[C02]: https://github.com/bytecodealliance/wasmtime/blob/26f6ca575e955db17e8fe574fad5ac5be5fcb326/crates/wasmtime/src/config.rs
[C03]: https://github.com/bytecodealliance/wasmtime/blob/26f6ca575e955db17e8fe574fad5ac5be5fcb326/crates/cranelift/src/bounds_checks.rs
[C04]: https://github.com/llvm/llvm-project/blob/ea7d852a70e8bdfaf601d6626a760f9771b2c4b4/llvm/docs/AliasAnalysis.md
[C05]: https://releases.llvm.org/23.1.0/docs/LangRef.html
[C06]: https://releases.llvm.org/23.1.0/docs/Atomics.html
[C07]: https://github.com/bytecodealliance/wasmtime/blob/26f6ca575e955db17e8fe574fad5ac5be5fcb326/crates/wasmtime/src/runtime/vm/memory.rs
[C08]: https://github.com/bytecodealliance/wasmtime/blob/26f6ca575e955db17e8fe574fad5ac5be5fcb326/crates/wasmtime/src/runtime/vm/memory/shared_memory.rs
[C09]: https://github.com/llvm/llvm-project/blob/ea7d852a70e8bdfaf601d6626a760f9771b2c4b4/llvm/docs/MemorySSA.md
[C10]: https://github.com/llvm/llvm-project/blob/ea7d852a70e8bdfaf601d6626a760f9771b2c4b4/llvm/docs/GetElementPtr.rst
[F01]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/program-architecture.md
[F02]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/runtime-architecture.md
[F03]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/registration.cpp
[F04]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/guest_memory.cpp
[F05]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/process.cpp
[F06]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/process_image.h
[F07]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/page_protection.cpp
[F08]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/image_query.cpp
[F09]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/heap.cpp
[F10]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/crt/process_heap.cpp
[F11]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/memory.cpp
[F12]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/include/forge/process.h
[F13]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/image_memory.cpp
[F14]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/address_fact.h
[F15]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/branch_proof.cpp
[F16]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_memory.cpp
[F17]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_page_protection.cpp
[F18]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/integration/test_process.py
[F19]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/differential/README.md
[F20]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/differential/fixtures/startup/README.md
[F21]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/include/forge/guest_range.h
[F22]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/cmake/llvm.cmake
[F23]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/instance.h
[F24]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/address_fact.cpp
[F25]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/win32/virtual_memory.h
[F26]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/process_state.cpp
[F27]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/integration/test_stack.py
[F28]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/differential/toolchain/Dockerfile
[F29]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_memory_query.cpp
[F30]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_process.cpp
[F31]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/page_protection.h
[F32]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/win32/virtual_protect.cpp
[F33]: https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/win32/virtual_query.cpp
[G01]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/pkg/runtime/core/nps5_vm.c
[G02]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/pkg/runtime/modules/libSceAnyPS5/nps5_kyty_watch.c
[G03]: https://github.com/captain-courageous/macMirror/blob/63ba355d61434e6e81cc525dec8155fc2709fda1/src/host_macos/runtime/rt_kernel32.c
[G04]: https://github.com/ranveersoni98/Xenora/blob/c1d07137bc26303ecf665f5b0f96cc915581f21d/crates/loader/src/memory.rs
[G05]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/pkg/lifter/arm64_lifter_tso.go
[G06]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/pkg/runtime/core/nps5_mem.c
[G07]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/pkg/runtime/kernel/memory/ps4_direct_mem.c
[G08]: https://github.com/computerguy526/nativeps5-recomp/blob/e526927e38fe0c6116dbd9e874fbf831da7e166f/docs/m3/tsoelide.md
[Q01]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/memory.rst
[Q02]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/accel/tcg/cputlb.c
[Q03]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/linux-user/mmap.c
[Q04]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/multi-thread-tcg.rst
[Q05]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/tcg/aarch64/tcg-target.c.inc
[Q06]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/system/memory.c
[Q07]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/target/arm/hvf/hvf.c
[S01]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc
[S02]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree
[S03]: https://learn.microsoft.com/en-us/windows/win32/memory/creating-guard-pages
[S04]: https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size
[S05]: https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf
[S06]: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
[S07]: https://github.com/gcc-mirror/gcc/blob/2ee5e4300186a92ad73f1a1a64cb918dc76c8d67/libgcc/config/i386/cygwin.S
[S08]: https://learn.microsoft.com/en-us/windows/win32/memory/comparing-memory-allocation-methods
[T01]: https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/FEXCore/docs/MemoryModelEmulation.md
[T02]: https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/FEXCore/Source/Interface/Core/JIT/MemoryOps.cpp
[T03]: https://github.com/ptitSeb/box64/blob/76a690cf67ccdfd45900751873d972954001b12c/src/custommem.c
[T04]: https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/Source/Tools/LinuxEmulation/LinuxSyscalls/SyscallsVMATracking.cpp
[T05]: https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/Source/Tools/LinuxEmulation/LinuxSyscalls/SyscallsSMCTracking.cpp
[T06]: https://github.com/ptitSeb/box64/blob/76a690cf67ccdfd45900751873d972954001b12c/src/wrapped/wrappedlibc.c
[T07]: https://github.com/ptitSeb/box64/blob/76a690cf67ccdfd45900751873d972954001b12c/docs/USAGE.md
[V01]: https://github.com/rust-vmm/vm-memory/blob/4837300812be77e9071b3cf0abeaa6c8390a6431/src/region.rs
[V02]: https://github.com/rust-vmm/vm-memory/blob/4837300812be77e9071b3cf0abeaa6c8390a6431/src/atomic.rs
[V03]: https://github.com/firecracker-microvm/firecracker/blob/8af3fcf38e2b6b0935a53f97403a69fb4ec8eefb/src/vmm/src/vstate/memory.rs
[V04]: https://github.com/firecracker-microvm/firecracker/blob/8af3fcf38e2b6b0935a53f97403a69fb4ec8eefb/docs/snapshotting/handling-page-faults-on-snapshot-resume.md
[V05]: https://github.com/libkrun/libkrun/blob/7244f044dc879a7e8adceeefc0344fb14d59c4eb/src/libkrun/src/vmm/macos/vstate.rs
[V06]: https://github.com/microsoft/openvmm/blob/c2cb3051ab90f4292a13ccfda6ac95d061e02916/openvmm/membacking/src/lib.rs
[V07]: https://github.com/microsoft/openvmm/blob/c2cb3051ab90f4292a13ccfda6ac95d061e02916/openvmm/membacking/src/mapping_manager/manager.rs
[V08]: https://github.com/rust-vmm/vm-memory/blob/4837300812be77e9071b3cf0abeaa6c8390a6431/src/guest_memory.rs
[V09]: https://github.com/rust-vmm/vm-memory/blob/4837300812be77e9071b3cf0abeaa6c8390a6431/src/mmap/unix.rs
[V10]: https://github.com/rust-vmm/vm-memory/blob/4837300812be77e9071b3cf0abeaa6c8390a6431/src/mmap/mod.rs
[V11]: https://github.com/firecracker-microvm/firecracker/blob/8af3fcf38e2b6b0935a53f97403a69fb4ec8eefb/docs/snapshotting/snapshot-support.md
[W01]: https://github.com/wine-mirror/wine/blob/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987/dlls/ntdll/unix/virtual.c
[W02]: https://github.com/wine-mirror/wine/blob/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987/dlls/ntdll/unix/loader.c
