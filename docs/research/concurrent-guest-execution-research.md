# Concurrent guest execution and shared-memory semantics

## Status and decision summary

**CONC.1 — architectural research and proposed contracts.** This report does not enable concurrent execution or change Forge's compiler, runtime, tests, dependencies, or workflows.

- **Source revision:** `RecastIR/forge` `main` at **`cf96dde35f241b44c5a81ebffb93be7256016994`**, “Optimize hosted native Debug and preset builds (#38),” committed December 5, 2026, 13:30:52 UTC. The branch was resolved again before publication and had not moved. [F01]
- **Research date:** December 5, 2026.
- **Input:** the complete 906-line `forge_guest_memory_architecture.md`, dated December 5, examining the same Forge revision. It is a research report, not an implemented specification. [M01]
- **Execution record:** the investigation used source inspection, documentation, and paper schedules. All qualification experiments in section 9 are **not run in this task**. The user subsequently lifted the original no-execution restriction to permit documentation publication and normal repository CI. Repository CI associated with publication is separate from qualification evidence; see section 12.
- **Decision status:** the architecture below is **Proposed** unless explicitly identified as current behavior. No detailed concurrency protocol is represented as an accepted design.

### Recommended direction

**Proposed.** Retain one process-owned guest address space. Introduce a guest-memory event contract that survives LLVM optimization, with a checked, fully coordinated shared-memory path as the semantic reference. Qualify native access classes individually. Start future guest threading with one guest OS thread carried by one host thread, explicit thread state, and nested invocation frames. Use scoped memory authority initially; evaluate bounded execution leases plus rendezvous for amortizing permission checks and mutation coordination.

The important enabling change is not replacing a global lock with several locks. Forge needs agreement on **which guest memory event occurs, what LLVM may do to it, who currently has authority to execute it, and how long the referenced bytes and safety metadata remain valid**.

A minimal credible baseline is deliberately conservative:

1. All potentially shared accesses, including runtime helpers, participate in one defined memory-event protocol. A per-process mutex around each required indivisible event is a useful reference implementation.
2. An unlocked guest read/modify/write remains separate read and write events. An architecturally locked operation is one indivisible event with the required ordering.
3. A native fast path is admitted only for an explicitly qualified access population. A difficult atomic cannot safely fall back to an unrelated helper mutex while other threads access the same bytes directly.
4. A process mutation closes admission to old authority, drains relevant in-flight CPU accesses, changes mapping state, invalidates dependent proofs/caches, and then completes. Keeping storage alive is a separate duty.
5. Thread identity, invocation identity, stack incarnation, mapping generation, and backing identity remain distinct.

**Derived.** This preserves the AOT model: specialize code where privacy, mapping stability, and access semantics can be proved; retain dynamic checks where they cannot. It does not imply that all memory must permanently go through helpers. Performance differences between the candidates remain hypotheses.

### Requirements current MEM work should preserve

These are interface and ownership requirements, not a request to implement threading during MEM:

| ID | Minimum requirement now | What can remain deferred |
| --- | --- | --- |
| MEM-C1 | A process/address-space owner distinct from an invocation or native thread; guest VA distinct from native pointer. | Multiple executing guest threads. |
| MEM-C2 | Explicit backing owner and incarnation, alias identity, guest page permissions, and separate mapping generation. | Epoch reclamation, concurrent page tables, per-region coordination. |
| MEM-C3 | A checked access boundary that describes range, access intent, width, fault context, and any required indivisibility; a raw resolved pointer has an explicit scope. | Shared-memory lowering and real execution-lease admission. |
| MEM-C4 | Separate mapping authority, storage lifetime, reuse eligibility, and mutation completion. A single “valid” flag must not conflate them. | Concurrent rendezvous and asynchronous retirement machinery. |
| MEM-C5 | Mutation and cache/proof invalidation go through identifiable boundaries. A caller can relinquish a borrow before requesting mutation. | Safe-point placement, bounded leases, optimized cache policy. |
| MEM-C6 | Callback/blocking/retained-operation boundaries distinguish a short access borrow from a longer owner reference. | Foreign-thread callbacks, asynchronous I/O, cancellation. |
| MEM-C7 | Stack allocation and incarnation are explicit; protected return slots and origin metadata are separate from page permissions. A stack address fact does not establish permanent privacy. | Shared-stack metadata synchronization, fibers, suspension. |
| MEM-C8 | Keep the existing managed admission restriction and document the caller obligations of lower-level embedding APIs. Do not advertise general concurrency from internal mutex use. | Lifting the managed restriction and concurrent compatibility adapters. |

A stub lease type, a global epoch, a scheduler, and a wait subsystem are **not** prerequisites for the current memory implementation. The implementation only needs boundaries that can later carry these obligations without changing the meaning of a guest address or silently extending pointer lifetime.

### Before enabling concurrent execution

**Proposed.** Require all of the following gates, rather than treating any one as sufficient:

- A reviewed guest/LLVM/ARM64 contract for every admitted shared access class, including helper interoperability.
- Explicit guest-thread state and lifecycle; TLS, last error, floating-point state, callback identity, and completion must not accidentally belong to the process or native caller.
- A qualified mutation/retirement protocol, including self-initiated mutation, long loops, blocking services, and nested callbacks.
- A coherent contract for bytes and execution-safety metadata; either support shared stacks safely or enforce an initial restriction on every route.
- Wait-object semantics and lock discipline that make progress possible.
- Structured diagnostics for access classes, instruction forms, callback modes, and lifecycle operations that remain unsupported.

The memory sequence stays **MEM.1a contract/audit → MEM.1b experiments → MEM.2a foundation → MEM.2b access/VM semantics → MEM.3 stacks → MEM.4 recovery/startup**. CONC qualification may supply evidence in parallel; concurrency implementation follows the established memory and stack work.

## 1. Evidence rules and relationship to the memory investigation

The subsequent [CONC.2a investigation](shared-scalar-memory/README.md) evaluates
the shared-scalar representation using exact LLVM 23.1.5 documentation, isolated
optimization fixtures, ARM64 lowering and bounded native concurrency fixtures.
Its evidence record separates native macOS qualification from cross-target and
supplemental host results. It does not enable concurrent production execution
or retroactively qualify this report's proposed protocols.

| Classification | Meaning in this report |
| --- | --- |
| **Source-observed** | A fact established by inspected source at the recorded revision; a test assertion is evidence of intended coverage, not a passing run. |
| **Documented** | A platform, ISA, compiler, or upstream documented contract, with a version or retrieval date. |
| **Derived** | A conclusion whose assumptions are stated. |
| **Proposed** | A Forge contract or architectural choice awaiting acceptance. |
| **Requires validation** | A documentary gap, implementation question, or experiment that this investigation does not settle. |

The earlier memory report proposed one address space, independent guest page state, explicit backing ownership, checked/proven/cached access paths, and separate invalidation and retirement obligations. It also proposed execution leases and safe points for later evaluation. [M01]

**Source-observed.** The inspected repository tree and subsequent merged PRs contain no later accepted memory design record superseding that report. The architecture documents still describe the current row/reservation implementation and current execution restrictions. [F01–F04]

**Derived.** The prior discussion's acceptance of beginning MEM.1a establishes the work sequence and broad direction. It does not establish that execution leases, their duration, an RCU implementation, or a completion guarantee have been accepted or implemented. This report therefore builds on the memory report's four obligations without repeating its general VM survey.

The following limits apply throughout:

- The admitted initial memory type is ordinary coherent, cached write-back CPU memory.
- MMIO, device/DMA visibility, persistence instructions, non-temporal operations, unusual memory types, and self-modifying guest code need separate contracts.
- Forge need not reproduce host scheduling or every allowed x86 outcome. It must not introduce behavior outside the admitted guest contract, and it must preserve required events, faults, safety checks, and supported progress behavior.
- An x86 binary is the semantic input. A hypothetical C or C++ source program's data-race rules do not justify discarding its machine behavior.
- No existing benchmark or CI result has been repurposed as evidence that this concurrency design works.

## 2. Current-source audit

### 2.1 The restriction is scoped, not universal

**Source-observed.** `forge_rt_process_run` changes a managed process occurrence from READY to RUNNING while holding its lifecycle mutex. It then executes without holding that mutex; a second run or close observes RUNNING and is rejected. The loaded process and its backing remain owned by that occurrence until execution completes. Core managed services also validate the primary execution and the native thread-local executing invocation. [F05, F06]

The lower-level runtime is different. Invocation registration excludes an already-active invocation for the same guest token; it does not impose a universal “one token executes per runtime instance” rule. Fixed guest stack ranges and innermost-invocation stack checks restrict simultaneous stack use. Embedding callers still have documented lifetime and concurrency obligations. [F04, F07, F08]

Independent managed process occurrences can execute concurrently with distinct writable backing. Read-only artifact data may be shared. Existing tests exercise that isolation. They do not establish multiple translated threads in one guest address space. [F09]

**Derived.** Removing the managed RUNNING gate is neither necessary nor sufficient to implement guest threads: a process normally remains RUNNING while many guest threads execute inside it. The future admission decision belongs below that process lifecycle state, in guest-thread/execution admission.

### 2.2 Compact audit table

All source statements in this table are **Source-observed** at the pinned Forge revision. Changes listed are future dependencies unless explicitly stated otherwise.

| Component | Current invariant | Supporting evidence | What concurrency would change | Needed during current MEM work or later? |
| --- | --- | --- | --- | --- |
| Managed occurrence | One run owns an occurrence; run/close reject RUNNING; completion follows cleanup. | `forge_rt_process_run`, lifecycle state in [F05]. | RUNNING must own a set of live threads and operations; thread admission is separate. | Preserve owner now; thread admission later. |
| Core invocation registration | Active invocation is checked per guest token; managed/host admission modes differ. | `enterInvocation`, [F07]. | Need explicit attachment and invocation nesting per guest thread, not inference from native TLS. | Keep identity distinction now; implementation later. |
| Runtime instance | Mutex protects registries, reservations, heap bookkeeping, and checked copies. | `instance.h`, [F08]. | That mutex is not a lock around generated guest execution. | Document now. |
| Checked guest copy | Preflight, copy, and related mark updates occur under the instance mutex. Host buffers must satisfy non-aliasing API preconditions. | `accessGuest`, [F10], [F11]. | Must coordinate with generated accesses to the same backing; current lock alone is insufficient. | Access boundary now; shared protocol later. |
| Scalar resolver | Validates a scalar range and returns a pointer after unlocking; API limits the borrow to the current guest instruction. | `forge_rt_resolve_process_scalar`, [F10], [F12]. | Validation needs retained access authority through the actual load/store, not merely backing ownership. | Explicit borrow scope now. |
| Heap and reservations | Free erases a reservation and owning heap storage under the instance mutex; allocation hints can permit address reuse. | `freeHeapBlock`, [F13]. | Separate unmap, retire, and reuse when readers or external pins survive. | Ownership/incarnation now; concurrent retirement later. |
| Protection changes | Current VirtualProtect support is bounded to supported writable PE image data; changes are staged through core protection logic. | [F14], [F04]. | Revocation must account for already-resolved pointers and cached/proved accesses. | Mutation/invalidation boundary now. |
| Generated ordinary memory | Ordinary integer loads/stores, often Align(1); modify is a load followed by a store. | `GuestMemory`, [F15]. | Potential guest races cannot remain ordinary LLVM races without a reviewed representation. | Preserve access classification now; lowering later. |
| Generated atomics | Aligned 64-bit memory XCHG and LOCK CMPXCHG are recognized; LLVM SC operations are used. | [F15–F17]. | Shared ordinary accesses and helpers must interoperate with those atomics; unaligned and other forms need explicit support or rejection. | No broadened capability claim now; qualification later. |
| Stack and marks | Generated byte/mark operations bypass the instance mutex; runtime stack access is restricted to the innermost owning invocation. | `checkStack`, [F10], [F18]. | Cross-thread stack access needs coherent byte/metadata operations or an enforced restriction. | Separate stack identity/metadata now. |
| Address facts | Facts identify stack/frame origins and bounded address alternatives; immutable image facts support specialization. | [F19], [F20]. | Origin is not privacy; immutable and alias assumptions need duration and invalidation rules. | Proof dependencies now. |
| Dynamic TLS and error state | TLS index allocation is process state; values are currently the primary thread's state within `WindowsProcessState`; core Thread holds last error. | [F08], [F21]. | Move values and CRT per-thread state behind real guest-thread identity. | Avoid process/host-thread API coupling now; split later. |
| Calls and callbacks | Register/mark/flag context and native call frames support synchronous nesting; callbacks preserve guest-thread identity, restore routing/frame state on normal return, and execute after low-level locks are released. | [F18], [F22], [F23]. | Nested frames retain one thread identity, but require fresh memory authority after host work. | Explicit boundary now. |
| Critical sections | Recursion by the same owner is modeled; contention by another owner is unsupported. | [F24]. | Need real wait, owner lifetime, wakeup, and abandonment/unsupported rules. | Later. |
| Blocking services | Sleep does not hold the instance lock during host sleep; file writes stage chunks before native writes. | [F04], [F25]. | Also release execution authority and retain needed lifetime references; wakeup does not restore stale pointers. | Retained-operation shape now; implementation later. |
| Termination callbacks | Process registry is used under the single synchronous execution model; a callback is removed before dispatch. | [F23]. | Concurrent registration, thread exit, process exit, and callback admission need a lifecycle protocol. | Preserve ownership now; lifecycle later. |
| Runtime destruction | Core destruction relies on caller admission/lifetime obligations; managed close refuses an active run. | [F05], [F26]. | Close admission, drain operation references, retire mappings, and free state in a defined order. | Owner/borrow contract now; drain protocol later. |

### 2.3 Which operations already occur concurrently?

**Source-observed.** Unit-test source contains concurrent checked host entries, checked memory copying versus detach, independent managed process runs, and thread-token retirement versus last-error operations. Sleep is explicitly arranged not to hold the instance mutex while sleeping. [F09, F25, F27]

These have narrower meanings than their names may suggest:

- `runtime_memory.cpp::testConcurrentEntries` uses stackless host entries and checked copies.
- Its detach race keeps the checked copy inside the relevant lock. It does not test a translated scalar holding an unlocked resolved pointer.
- `runtime_process.cpp::checkIsolation` runs independent processes, not two guest threads sharing a process.
- `runtime.cpp::raceDestruction` concerns thread-token state, not arbitrary concurrent destruction of an instance still referenced by callers.
- Dynamic TLS coverage exercises nested callbacks and independent processes; it is not proof of same-process guest-thread isolation.

**No tests cited here were rerun as part of the source audit.** Normal CI for the eventual documentation PR is reported separately.

### 2.4 Why today's unlocked scalar pointer is not itself a demonstrated defect

**Source-observed.** The scalar resolver checks the active managed execution and its primary invocation, the requested size and permissions, and a contiguous backing range. Registration and process admission are expected to pin that range through the instruction. The public header describes the short borrow. [F10, F12]

**Derived.** Under the supported managed model, a competing guest thread cannot free or reprotect the mapping during that instruction, and managed close cannot destroy the process occurrence. Synchronous callback or service entry is an explicit boundary, not arbitrary concurrent execution. This investigation has not established a use-after-free under those preconditions.

The future problem is specific: if another thread can mutate mapping state after validation but before the native access, the instance mutex no longer protects the dereference. A storage reference prevents a host use-after-free, but may still permit a guest access after revocation. A post-access generation check cannot undo a store or a safety violation. That is a **future concurrency dependency**.

**Source-observed.** The current generated execution context carries integer register values and origins, flags/direction, and stack-related state. This audit did not find a complete guest FP/SIMD control/status context there. Dedicated host threads alone would not supply that missing guest contract. [F12, F18]

### 2.5 Compiler and toolchain baseline

**Source-observed.** Forge accepts stable LLVM 23.x in `cmake/llvm.cmake`; the repository provisioning action pins **23.1.5**. Optimized executable emission invokes the default O2 IR pipeline and optimized code generation; baseline uses unoptimized code generation. These are inspected source paths, not commands run here. [F28, F29]

Ordinary guest access lowering uses ordinary LLVM loads and stores. The supported atomic recognizers cover memory `XCHG64rm` and `LOCK CMPXCHG64rm`, require eight-byte alignment of guest and resolved addresses, and emit strong sequentially consistent compare/exchange or exchange. No general vector-memory or explicit LFENCE/SFENCE/MFENCE lowering was established in this audit. [F15–F17]

**Requires validation.** The versioned LLVM documentation successfully inspected was **23.1.0**. Exact 23.1.5 source/documentation and its changes must be reviewed before accepting a concurrency lowering. Current development documentation is not a substitute for that review.

## 3. Guest → LLVM → ARM64 contract

### 3.1 The admitted guest machine profile

**Documented.** Intel's September 2026 SDM specifies different atomicity guarantees by width, alignment, instruction, and memory type. Naturally aligned ordinary scalar accesses through eight bytes have strong guarantees; some cached unaligned scalar accesses confined to a cache line also qualify. Crossing a cache line or page is not a general atomicity guarantee. Selected aligned 16-byte move forms have additional feature-dependent guarantees; that is not a blanket guarantee for all vector moves. Locked operations impose ordering beyond ordinary accesses. Ordinary write-back memory permits the familiar different-address store-to-load relaxation. [I01]

**Proposed.** Forge should publish an admitted CPU/memory profile, not claim an unspecified union of every Intel and AMD behavior. The first concurrency profile should admit supported scalar instructions on ordinary cached memory, and explicitly classify unsupported alignment, overlap, vector, fence, and special-memory cases. CPUID exposure, when implemented, must agree with that profile.

**Requires validation.** A current AMD memory-model chapter was not reliably retrieved in full. An official revision 3.42 extraction was identified, but its relevant chapter was not sufficiently readable to establish a vendor comparison. Do not claim that current AMD revisions were audited or that every Intel feature-dependent guarantee transfers to AMD. [I02]

**Derived.** A stronger implementation may exclude some permitted weak-memory outcomes, provided its executions remain within the selected guest model and it preserves required faults, architectural events, and supported progress. This permits a conservative serialized reference. It does not license deleting polling loads, changing access width, making a faulting instruction succeed, or using a source-language race assumption. The x86-TSO formalization is useful for a bounded ordinary-memory subset, not a complete account of modern vector, fault, and mixed-width behavior. [I03]

### 3.2 Memory-event interface

**Proposed.** The compiler/runtime boundary should be able to express this information, without requiring this exact structure or ABI during MEM:

```text
GuestMemoryEvent:
    address_space
    instruction_identity / guest_RIP
    guest_range, access_intent
    width, alignment_facts, memory_class
    indivisibility_requirement, ordering_requirement
    fault_and_partial_progress_rule
    canonical_backing_identity + incarnation, if resolved
    mapping_authority_scope
    execution_metadata_obligations
```

The descriptor is a semantic contract, not necessarily a runtime allocation. AOT proofs can eliminate fields and checks. Every specialization must identify which facts justify it and what invalidates them.

An instruction may contain multiple data events. For example, unlocked ADD to memory has an interleavable read and write but retains one instruction-level mapping/incarnation authority. REP processing may commit multiple iterations. A locked operation has one indivisible read/modify/write event. Do not confuse instruction identity, event atomicity, and permission-borrow duration.

### 3.3 Proposed access contract matrix

“Native candidate” below means **Requires validation**, not present support. All representation and mechanism choices are **Proposed**. Guest requirements are **Documented** where cited, or explicitly profile decisions.

| Access class | Guest requirement | LLVM representation candidate | ARM64/runtime candidate | Restrictions | Unresolved evidence |
| --- | --- | --- | --- | --- | --- |
| Proved private scalar | Preserve instruction value/fault semantics; no concurrent observer under the proof. | Ordinary load/store with truthful alignment and alias facts; optimize only within proof scope. | Native LDR/STR or compiler-selected equivalent plus required checks. | No escaped alias, callback/external observer, mapping change, or safety-metadata conflict within the proof. | Proof system and invalidation completeness. |
| Potentially shared aligned 1/2/4/8-byte scalar | Required scalar indivisibility and admitted x86 ordering. [I01] | Checked opaque event helper as reference. Candidate: volatile SC atomic load/store until event elimination is separately justified. | Serialized event helper; qualified ordered native accesses/barriers selected by LLVM or controlled lowering. | Homogeneous access population across canonical bytes and all aliases/actors. Valid IR alignment; no unsupported width. | Exact LLVM 23.1.5 rules, backend sequence, optimized event preservation, ordering litmus. |
| Unlocked memory RMW | Read and write may interleave with another thread; arithmetic/flags and instruction fault rules remain correct. | Separate reference events under one instruction authority; native atomics for component read/write only if qualified. | Short event serialization, or separate qualified native accesses. | Do not silently use an indivisible atomicrmw as the definition. Do not retarget the write to a new allocation after VA reuse. | Precise fault/restart behavior for each admitted opcode. |
| LOCK RMW / memory XCHG | Required indivisibility, locked ordering, and write intent; memory XCHG is implicitly locked. [I01] | Appropriate atomicrmw or indivisible helper; volatile where required for event identity. | LSE operation when available/qualified, exclusive loop, or a process-wide exclusive episode. | Current Forge supports only the recorded aligned 64-bit forms. All actors and slow paths must interoperate. | Broader opcode/width support, global ordering composition, retry progress. |
| CMPXCHG, including failure | Preserve comparison result, flags/register effects, atomicity, and guest write-access checks even when comparison fails. [F15–F17, I04] | Strong cmpxchg or an indivisible helper with explicit guest permission validation. | Qualified CAS/LL-SC; difficult cases use exclusive mediation. | LLVM failure ordering does not define x86 write permission. Spurious failure cannot escape as architectural failure. | Exact fault behavior and success/failure ordering under the selected profile. |
| Explicit LFENCE/SFENCE/MFENCE | Opcode-specific ordering and other admitted architectural effects. [I01] | Typed fence/event; LLVM fence only after its composition with all memory representations is established. | Appropriate DMB/other sequences or reference event protocol. | No current support inferred. Non-temporal and speculation-related uses need separate review. | Exact opcode/profile contract and ARM barrier mapping. |
| Unaligned scalar within one backing | Preserve the guest form's required atomicity, if any; no host alignment fault may become an accidental guest behavior. | Helper reference; a specially qualified byte/word representation or late lowering may be possible. | Ordinary native access only if host guarantees suffice; otherwise mediation. | Guest alignment and native alignment differ; no universal Align(1) atomic shortcut. | Host capability/alignment guarantees, cache-line confinement, LLVM validity. |
| Mixed-width or partially overlapping accesses | Coherent byte observations and required indivisibility of each guest event; no invented source-level race UB. | Uniform mediation for the affected byte population; later specialized representation requires a complete overlap argument. | Common event protocol, or a separately qualified native population. | A per-instruction fast/slow choice is insufficient. Classification is by canonical backing bytes, not VA. | Exact LLVM overlap guarantees and machine mixed-size outcomes. |
| Scalar crossing cache lines, guest pages, or backing segments | Instruction-specific atomicity and fault/partial-effect rules; permission checks cover the actual range. | Segmented helper according to admitted event granularity; retain instruction authority. | Checked runtime path; native only after proof of equivalent behavior. | A single native pointer cannot be fabricated across noncontiguous backing. Whole-range preflight is not a universal fault model. | Per-opcode effects on a late fault; locked split accesses. |
| Vector / wide moves | ISA- and feature-specific atomicity; permitted tearing does not imply arbitrary byte values. | Explicit lanes/events or a qualified wide operation; prevent accidental optimizer widening/splitting. | Qualified native vector access, ordered pieces, or helper. | No universal 16-byte atomicity; instructions/features currently unsupported remain so. | Selected CPU profile, ARM features, exact fault and overlap granularity. |
| REP/string and other multi-event instructions | Preserve completed progress, direction, register updates, and defined interruption/fault state. | Explicit effectful loop with restart state and safe points at qualified boundaries. | Native pieces or helper loop participating in authority and poll protocol. | No blanket all-or-nothing emulation; no replay of already committed writes. | Per-instruction progress and safe-point placement. |
| Runtime/CRT/Win32 access to guest bytes | Same byte semantics, permissions, lifetime, and ordering as relevant guest events. | Conservative helper effects; internal access through the same protocol. | Checked copies/event operations; staging at host boundaries. | Raw host memcpy or C++ atomic casts are not automatically compatible with translated atomic accesses. | Helper inventory, C++ object/lifetime legality, retained host access. |
| Non-temporal, UC/WC, MMIO, DMA, persistence | Separate memory-type/device/instruction contracts. | No initial representation promised. | Diagnose unsupported profile; later dedicated mechanisms. | Explicit initial exclusion. | Separate investigation; ordinary WB conclusions do not transfer. |

### 3.4 LLVM is a separate correctness boundary

**Documented.** The LLVM 23.1.0 language reference permits bytes read by an ordinary racing load to become `undef`; that statement should not be expanded into an unsupported assertion that every such program has blanket whole-program undefined behavior. Atomic and volatile properties are separate. Volatile does not by itself establish inter-thread synchronization. Atomic operations have width, alignment, and ordering requirements; SC orders the SC operations, and does not automatically give a complete arbitrary-overlap machine model. The atomic guide also permits transformations such as eliminating an overwritten nonvolatile atomic store in specified circumstances. [L01, L02]

**Derived.** The current ordinary guest loads/stores cannot simply be retained when same-process shared execution is enabled. The desired host instruction sequence is irrelevant if IR optimization has already removed a polling read, merged stores, changed access granularity, or treated a racing byte as indeterminate.

Candidate representations have different obligations:

| Candidate | What it can supply | What it does not establish |
| --- | --- | --- |
| Ordinary LLVM accesses | Efficient implementation of memory proven private for the complete scope. | Defined arbitrary guest races or preserved observable shared events. |
| Ordinary volatile accesses | Constraints on volatile event elimination and reordering. [L01] | General data-race semantics, atomicity, x86 ordering, or metadata coordination. |
| LLVM atomic accesses | An explicit IR concurrency model for supported widths/orderings. [L01, L02] | A proof for all mixed-width/partial-overlap cases, arbitrary unaligned operations, guest faults, or native-helper interoperability. |
| Volatile atomic accesses | Both sets of relevant restrictions; a conservative candidate when event identity matters. | Automatic x86 compatibility or a complete mapping/lifetime protocol. |
| Opaque checked event helpers | A place to implement explicit guest semantics and prevent inappropriate IR transformations. | Correctness if inlined or attributed inaccurately, or if bypassing accesses remain. |
| Dedicated guest-memory IR / controlled late lowering | Potentially retains machine events until a stage with suitable semantics. | Availability in current Forge/LLVM or correctness without a reviewed pass pipeline. This is a later option, not a requirement now. |

**Proposed.** Begin the shared reference with effectful helpers whose memory and synchronization effects are conservative. Do not advertise `readnone`, inappropriate `readonly`/`memory(...)`, `nosync`, `noalias`, `dereferenceable`, or progress attributes merely because a guest VA is passed as an integer or a helper's direct arguments do not contain the eventual native pointer. Callback, mutation, fault, synchronization, and hidden backing access must remain visible to optimization.

If helper internals are exposed to LTO, the proof must survive that exposure. “Opaque” is an implementation condition, not a permanent property of a function name. A helper implemented with host C++ accesses must itself obey the host language's memory and object-lifetime rules. Reinterpreting arbitrary guest bytes as `std::atomic_ref<T>` is not a complete answer.

**Proposed.** Treat native aliases as aliases of canonical backing. Two different guest VAs can address the same bytes; guest VA inequality does not justify LLVM `noalias`. Arbitrary recovered integer addresses do not acquire C++ type-based provenance from the binary's presumed source language. Avoid attributes or alias scopes that rule out runtime writes through another guest mapping.

**Requires validation.** The inspected 23.1.0 documentation does not establish a complete model for all heterogeneous overlapping atomic accesses. This report does not declare every such access universally undefined; it excludes them from the first native population until the precise representation is established. Adding `freeze` to an indeterminate read would choose a value, not restore the missing guest machine contract.

### 3.5 What establishes privacy?

**Proposed.** A private-memory proof must identify:

- The backing incarnation and byte range, not only an address expression.
- Every possible observer for its duration: other guest threads, virtual aliases, runtime helpers, native callbacks, retained operations, and future devices.
- Whether the pointer can escape, including integerized pointers stored in guest memory or passed to a service.
- The mapping and permission assumptions, and how an intervening callback or mutation invalidates them.
- Any execution-metadata obligations that still prevent elimination, widening, splitting, or reordering.

A local stack slot can be private for a region of code and shared later. A published stack pointer invalidates an exclusivity claim; being on a stack does not permanently establish thread locality. Immutable image bytes may use current specialization only while the contract actually prevents their mutation. Broadening VirtualProtect cannot silently make sealed code/data proofs stale.

**Derived.** This is a good AOT optimization target, but a proof must be conservative about unknown calls and aliases. The runtime should not need to guess privacy from the current owner of a stack object.

### 3.6 ARM64 implementation choices

**Documented.** Arm's architecture distinguishes ordinary accesses, acquire/release operations, exclusive accesses, barriers, and optional atomic capabilities. Alignment restrictions and stronger guarantees depend on instruction and features; unaligned ordinary loads are not a license to issue an unaligned LDAR, STLR, or exclusive operation. Feature-dependent larger-access guarantees cannot be assumed on every host. [A01, A02]

**Proposed.** A modest macOS baseline should use supported native thread/condition primitives and software-controlled ordering, with ARMv8-compatible mechanisms where applicable. LSE, LSE2, RCpc variants, and any host TSO facility are optional optimizations requiring documented detection and fallback. A native scalar fast path may ultimately use ordered loads/stores and barriers; a native atomic may use LSE or an exclusive loop. Exact code generation is a qualification result, not a property inferred from the IR spelling.

**Derived.** Uniform acquire/release is not automatically x86 ordering: LLVM's acquire/release model and Arm's particular RCsc/RCpc sequences have different composition rules. Conversely, conservative SC lowering may impose more ordering than x86 requires. The discriminating question is whether the complete generated sequence, including ordinary accesses and runtime boundaries, preserves the admitted guest behavior.

Apple's Rosetta TSO documentation inspected here concerns Linux virtualization and a per-thread Linux kernel interface. It does not establish a public native macOS TSO control for Forge. [A03] Even a usable host facility would not repair transformations already permitted by LLVM. Any future optional facility needs availability, capability detection, per-carrier state, failure handling, callback behavior, and a fully functional fallback.

### 3.7 Fast/slow interoperability is an enablement gate

**Proposed.** Select one of these coherent arrangements:

1. **Fully mediated population:** all accesses to the relevant bytes use the reference event protocol.
2. **Qualified native population:** every actor touching those bytes uses compatible accesses; uncommon instructions are rejected unless a compatible path exists.
3. **Exclusive episode:** close CPU execution admission process-wide, drain old authority, execute the exceptional memory event with the required barriers/order, publish any state change, and resume.

A private mutex inside an unaligned-CAS helper does not coordinate an aligned native CAS or ordinary generated load on overlapping bytes. A widened CAS also requires permission and lifetime for the widened range, must not touch neighboring storage or protected metadata incorrectly, and must establish mixed-width behavior. It is not a generic fallback.

A transition between native and mediated populations must drain old accesses before publishing the new mode. Population identity follows canonical backing bytes, including aliases, helpers, callbacks, and external actors.

Local exclusion alone is insufficient for locked ordering at different addresses. The reference exclusive episode is therefore process-wide. Narrower episodes are a possible later optimization only with an explicit cross-address ordering proof. External operations that can still touch those bytes must either join the protocol, use staging, or exclude that backing from the native population.

**Proposed.** Start with the reference plus a deliberately small native candidate: homogeneous naturally aligned 1/2/4/8-byte scalar accesses. Initially preserve every relevant shared event with volatile atomic IR or opaque helpers. Relax event preservation only when fault, safety, observation, and progress semantics justify it. Do not present this candidate as accepted until exact LLVM and host qualification completes.

## 4. Thread and execution ownership

### 4.1 Initial relationship

**Proposed.** One guest OS thread has at most one active host carrier. Use a dedicated host thread with stable affinity in the first implementation. The guest identity remains explicit rather than equaling `pthread_self()` or the address of native TLS.

```mermaid
flowchart TD
    P["Guest process"] --> A["Guest address space"]
    P --> O["Handles and module lifecycle"]
    P --> T["Guest thread objects"]
    T --> G["Registers, TEB, TLS, FP state"]
    T --> S["Current stack context"]
    T --> H["Host carrier"]
    H --> I["Invocation frames"]
    I --> C["Nested callback frames"]
    A --> B["Backing objects and incarnations"]
    S --> B
    X["Retained external operations"] --> B
    X --> T
```

The arrows describe ownership or retained references, not permission to execute. In particular, a retained external operation can keep storage alive without retaining guest mapping authority or permission to call guest code.

| Object | Owns / identifies | Lifetime and concurrency rule |
| --- | --- | --- |
| Guest process | Address space, handle namespace, module catalog, TLS-index namespace, thread registry, process-exit policy. | Outlives its active threads and retained operations; shutdown closes appropriate admission before final reclamation. |
| Guest OS thread | Stable guest ID; TEB-related identity; TLS values; last error; per-thread CRT state; architectural register/FP state; completion object. | Identity persists through synchronous callbacks and blocking. Termination and final object destruction are distinct. |
| Host carrier | Native thread/stack, attachment token, native TLS used to find the attachment. | At most one active carrier for a guest thread. Native mechanisms do not define guest identity. |
| Register context | Guest architectural values, flags, control/status state, execution continuation. | Owned by the guest thread; nested invocations save/restore according to guest ABI and explicit operation semantics. |
| Stack context | Guest stack mapping, reserve/commit state, incarnation, frame/safety metadata. | Distinct from native stack and guest thread identity, so future fibers can switch stacks without inventing new OS threads. |
| Active invocation | Entry reason, native activation, guest continuation, fault/return boundary, short-lived access state. | Nested per guest thread; does not own a new TLS identity. |
| Callback frame | Retained process/thread/module identity and a nested invocation with fresh authority. | Must satisfy the API's callback-thread contract and lifecycle admission. |
| Retained external operation | Object and backing references, range/incarnation, completion destination, cancellation state. | May outlive a mapping or thread execution; cannot silently regain permission via a reused VA. |

**Derived.** A 1:1 carrier is the smallest model that fits blocking native services and per-thread OS state. It avoids introducing a guest scheduler merely to establish correct memory and TLS behavior. Its costs include native stacks and host scheduling; no performance advantage is claimed.

Multiplexing becomes justified if a later measured workload needs many guest threads or an API requires migration. It would add register/FP save/restore, blocked-operation management, thread-affinity emulation, and safe suspension. Fibers and language schedulers are separate consumers and do not by themselves require multiplexing guest OS threads.

### 4.2 Thread-specific state

**Documented.** Windows TLS gives each thread its own values while allocation of indices is process-wide. A TlsFree operation does not free pointed-to user storage. Last error is thread-specific. Dynamic TLS is not the whole static PE TLS initialization contract. Windows x64 also distinguishes volatile and nonvolatile floating-point control/status state at call boundaries. [W01–W05]

**Proposed.**

- Move the current primary-thread TLS values and CRT per-thread state behind GuestThread; retain process-wide index allocation.
- Coordinate index allocation/reuse with threads being constructed. Newly required values must have the documented initialization state.
- Keep TEB identity and its guest-visible fields stable for the thread's admitted lifetime; do not expose host TLS layout.
- Preserve guest last error across a blocking transition as thread state. A callback uses that same state; do not automatically restore an earlier LastError unless the API requires it.
- Represent guest FP control/status explicitly as instruction support expands. A dedicated pthread does not make native ARM FP state equivalent to x87/MXCSR.
- Define host FP save/restore on entering/leaving services and guest callbacks. Guest callback effects that are permitted by the guest ABI or an FP-control API must not be erased by blanket restoration.
- Keep safety state associated with the relevant thread, invocation, and stack incarnation. Do not put all of it into a native TLS singleton.

Fiber-local storage is separate. Future fiber switching needs an explicit current-stack/current-fiber binding and FLS cleanup policy; it must not reuse the dynamic TLS namespace as a shortcut.

### 4.3 State transitions and required scenarios

```mermaid
stateDiagram-v2
    [*] --> Constructing
    Constructing --> Ready: initialization committed
    Constructing --> Failed: rollback
    Ready --> Running: admitted first entry
    Running --> Blocked: leave access authority
    Blocked --> Running: fresh authority on resume
    Running --> Exiting: normal exit
    Running --> Faulted: fault or unsupported operation
    Exiting --> Completed: cleanup and execution cutoff
    Faulted --> Completed: declared fault policy
    Completed --> Reclaimed: handles and retained references drained
    Failed --> [*]
    Reclaimed --> [*]
```

This is an object lifecycle sketch. Nested invocation frames and callback admission exist within it; they are not new thread identities.

| Scenario | Proposed transition and obligations |
| --- | --- |
| Construction | Allocate stable thread identity and internal reference; stage stack/TEB/TLS/register state and required module notifications; create or reserve the host carrier; publish Ready only after the required initialization commits. A suspended-start profile, if supported, has a separate runnable gate. |
| Initialization failure | Roll back unpublished mappings/handles and host resources in reverse ownership order. If a public handle has already been exposed, publish a coherent failed/completed state rather than leaving a half-constructed thread. Prefer completing fallible preparation before exposure. |
| First entry | Attach the carrier, establish guest FP/TEB/TLS context, acquire access authority, enter the start routine with the Windows ABI. A runnable thread may begin before CreateThread returns; do not impose the opposite guarantee. [W06] |
| Normal exit | Stop ordinary guest execution, perform supported normal thread-exit notifications/cleanup, retire active access authority and stack/TEB mapping authority, publish exit status and waitable completion, then arrange host reaping. Delayed backing reclamation may follow. |
| Fault or unsupported operation | Publish a structured abnormal result under a declared process policy. Initially a process-wide fail-stop profile is simpler than pretending to deliver Windows SEH or treating unsupported instructions as successful thread exit. A future exception subsystem can replace that policy explicitly. |
| Blocking runtime/host service | Copy or retain required inputs, relinquish execution authority, register the wait/operation, and block without map or wait-coordinator locks. Keep lifetime references, not stale resolved pointers. Resume only after reacquiring authority and revalidating caches. |
| Synchronous guest → host → guest | Keep one GuestThread and stack identity as appropriate; suspend the outer frame's memory authority; establish a nested frame and fresh authority; restore ABI-required state and revalidate the outer frame before resuming. |
| Foreign host-thread callback | Apply a per-adapter rule: attach a new admitted guest-thread identity, dispatch to the required existing guest thread at a supported entry point, or reject registration. Never borrow an already-running thread's register context. Reject unsupported modes before the host can deliver them. |
| Process shutdown | Close new external entries and ordinary thread creation; coordinate controlled cleanup entries; request cooperative stops/cancellation; wait for supported operations or report pending/busy. Retain state for uncancelable operations. No forced pthread destruction while it holds a lease or host pointer. |
| Published stack pointer | Treat another guest thread as a possible observer of the referenced bytes. Either support shared byte/metadata access or reject it through every access route in the initial profile. Keep the stack incarnation alive for an in-flight access; thread exit still revokes its guest mapping. |

**Documented.** A thread object remains usable after execution terminates until its handles are closed; completion, notifications, and process shutdown have distinct Windows rules. ExitProcess is not equivalent to calling normal ExitThread cleanup on every thread. [W07, W08]

**Proposed.** A signaled thread completion object means no further ordinary guest instructions can execute on that thread and all admitted normal-exit guest notifications are complete. A successful join can then observe their published writes. An internal reference keeps a running thread alive even if every guest handle closes. Native joining/reaping, guest mapping retirement, retained-operation storage lifetime, and final object destruction are separate steps; the exiting host thread must not join itself.

Cooperative embedding shutdown is not a claim of full ExitProcess compatibility. The first supported guest process-exit profile must either implement its declared Windows lifecycle subset or diagnose unsupported active-thread/notification cases. A delayed completion must not enter guest code after the process's guest-execution cutoff. No finite shutdown latency is promised for an uncancelable host operation.

### 4.4 Lifecycle serialization and callback legality

**Documented.** Windows serializes relevant DLL initialization/detach activity and constrains thread startup relative to that activity. Loader callbacks can make thread creation and waiting particularly delicate. [W06, W09]

**Proposed.** Preserve an owner-aware module/lifecycle gate with explicit same-thread re-entry rules. Do not interpret “release locks before callbacks” as releasing semantic DLL initialization serialization. Instead:

- Keep lifecycle state and the logical owner across the callback sequence where required.
- Release low-level mapping, handle-table, event, and wait-coordinator mutexes before guest callback execution.
- A thread waiting to acquire the lifecycle gate must first relinquish execution authority; otherwise a callback that requests mapping mutation can wait for a blocked gate contender.
- Do not wait for a newly created thread to complete initialization while retaining the lifecycle state that prevents that initialization.
- Pin module code and relevant TLS state across permitted callback entry and return.
- Make callback admission consult process/module shutdown state; an old callback registration is not permanent execution authority.

Static PE TLS setup, thread attach/detach order, and the limited module catalog needed for thread entry belong to the threading qualification. General loader unload/reload, arbitrary suspension, APC delivery, full exception dispatch, and language-specific runtime scheduling remain follow-up investigations.

## 5. Mapping authority, lifetime, reuse, and completion

### 5.1 Four independent obligations

| Obligation | Question | Sufficient evidence is not… |
| --- | --- | --- |
| Mapping authority | May this instruction access this guest range with this intent now? | A native pointer that was valid earlier. |
| Backing lifetime | Will the referenced native storage remain allocated through the operation? | A current guest page-table entry without an owner reference. |
| Reuse eligibility | May this VA, backing, or metadata identity represent a different allocation? | Removal from a lookup table alone. |
| Mutation completion | What is guaranteed when protect/decommit/release reports success? | Merely publishing a new generation number. |

**Documented.** VirtualProtect and VirtualFree define guest-visible protection/decommit/release effects and restrictions. Their documented API semantics do not provide a complete arbitrary in-flight CPU access protocol, asynchronous I/O cancellation guarantee, or bounded whole-process quiescence time for an emulator. [W10, W11]

**Proposed.** Adopt a conservative Forge completion policy: after a successful revocation mutation, no old CPU authority may issue another access through the revoked mapping. Relevant in-flight CPU events have finished or reached a defined restart boundary before completion. This is an explicit Forge policy where it is stronger than the platform's stated concurrent-race contract.

An external operation may retain old backing after guest-visible release, if its API semantics permit it. Completion of release therefore need not mean physical storage has been freed. A reused guest VA must resolve to a new incarnation; an old completion retains its old identity and cannot rediscover its destination by looking up that VA.

**Derived.** It can be safe to reuse a VA with new backing while an external operation still pins the old backing. Reusing the actual old bytes, or their execution-metadata identity, is a separate decision and must wait for relevant references. This distinction avoids an unnecessary process-wide ban on VA reuse without enabling late writes into a new allocation.

### 5.2 Candidate comparison

These mechanisms solve different obligations. The table compares viable combinations; it does not claim that a lock, an epoch, and a snapshot are interchangeable.

| Dimension | A: scoped authority plus coordinated events | B: bounded execution leases plus rendezvous and pins | C: retained snapshots/epochs plus an authority gate |
| --- | --- | --- | --- |
| Reader admission | Acquire an instruction/access borrow under the map authority protocol. Event mutex serializes reference data events. | Register active lease atomically with checking an open generation/gate. | Retain a snapshot/enter read section, and separately obtain current authority. |
| Publication | Writer blocks new borrows and waits for conflicting scopes; publishes under writer serialization. | Close gate, drain relevant leases, stage/commit, advance generation, reopen. | Publish immutable snapshot with ordered pointer update; authority rules still control when old mappings cease to be usable. |
| In-flight accesses | Finish within short borrow; multi-event instruction retains target identity across its events. | Finish a bounded segment or park at a safe/restart point. | Old snapshot remains alive; permission revocation additionally requires drain or another authority check. |
| Revocation | Exclusion through end of the access scope. | Rendezvous establishes no remaining old authority. | Epoch/snapshot alone is insufficient; combine with A or B. |
| Retirement/reuse | Release owners after borrows and explicit external pins drain. | Retire after CPU quiescence plus external pins; distinguish VA/backing reuse. | Grace period/refcounts delay reclamation; pinned objects can outlive a grace period. |
| Caches/proofs | Checked path can avoid persistent pointer caches; scoped proofs remain tied to borrow. | Generation and dependency checks on reacquisition; all stale authority expires. | Snapshot identity versions structural facts, but does not automatically validate permission or stack metadata. |
| Callbacks/blocking | End authority first; retain identity/storage as needed; reacquire afterward. | Park/drop lease before transition; nested and outer frames reacquire. | End read-side authority before blocking; long retained lifetime references must be explicit. |
| Expected hot path | Lock/borrow and event coordination per access/instruction; likely expensive, unmeasured. | Amortized admission, polling and cache checks; likely lower per-access work, unmeasured. | Reader bookkeeping may be cheap; adds snapshot construction/retirement costs, unmeasured. |
| Progress assumptions | Access scope ends; writer policy avoids unbounded starvation; no guest/service waits or callbacks while borrowing; internal event-lock contention follows the separate rule below. | Every lease holder reaches a safe point; emitted retry/helper work is bounded or escapable; scheduler eventually runs it. | Readers eventually quiesce for reclamation; revocation inherits A/B progress requirements. |
| Role | Correctness reference and small initial implementation. | Preferred candidate for efficient native execution after qualification. | Optional scaling/lifetime technique; not necessary in the first baseline. |

A reader/writer mapping lock protects authority and lifetime but does not itself define racing guest byte semantics among readers. Candidate A's **event mutex** adds the conservative shared-memory ordering reference. For an unlocked RMW, its read and write are separate event-mutex acquisitions while an instruction-level mapping borrow keeps the target incarnation stable. Other guest data events can interleave. This permits protocol-internal event-lock contention while retaining that instruction borrow, under a reviewed lock order and explicit scheduling/fairness assumptions. An event-lock holder must finish without waiting for mapping-authority drain, callbacks, or another dependency that requires a waiting borrow to end. The writer must not hold the event lock while draining readers. This is not a wall-clock bound.

Conversely, a mutex around an entire host operation is too broad: a blocked call or callback-dependent completion could retain authority indefinitely. The scope is the memory event or a deliberately bounded instruction/segment, not the logical lifetime of an I/O request.

**Proposed.** Use A as the semantic reference. Preserve interfaces for B now, but implement and qualify it later. Add C only if measurements or ownership complexity justify it. Per-region gates, lock-free mapping lookup, and epoch reclamation are optimizations, not prerequisites for correctness.

### 5.3 Proposed bounded-lease protocol

The following is illustrative pseudocode, not an implementation or accepted ABI:

```text
enter_segment(thread):
    register as an active reader in the admission protocol
    confirm gate is open and generation is the registered generation
    otherwise unregister and retry/park
    acquire required ordering; validate cached dependencies
    execute only work admitted by this segment

leave_segment(thread):
    finish or record exact restart state for current guest event
    publish prior memory effects and stopped-authority state
    unregister; notify a waiting mutator if needed

mutate(request):
    save continuation/restart state if called by guest execution
    relinquish the caller's own authority before waiting for writer turn
    serialize with other mutators
    close admission to old authority
    wait for old readers without holding a lock needed by their exit
    stage and commit mapping/backing/metadata changes
    invalidate dependencies and publish a new generation
    reopen admission
    return the declared completion result
```

**Proposed invariants:**

1. **Admission is linearizable with closure.** “Read open, then increment a reader count” without a recheck is insufficient. A reader must either become visible before closure or observe that it cannot enter.
2. **Writer serialization is separate from reader drain.** Never hold a map, event, wait-object, callback-admission, or queue lock that a reader needs to leave while waiting for that reader.
3. **Self-mutation drops its own lease before queuing.** Nested invocations cannot hide a parked outer lease. The continuation retains identity and restart state, not old access authority.
4. **Quiescence acknowledgments publish memory effects.** Counts alone do not supply the compiler/host ordering needed to establish completion.
5. **The simplest publication order is drain, then expose new authority.** More concurrent snapshot publication is possible, but must define its own linearization point and coexistence proof.
6. **Failure is transactional.** A failed mutation either leaves the old state consistently usable and reopens admission, or returns a defined terminal state. No half-published permissions or abandoned closed gate.
7. **An event commits once.** Guard growth, retry, and callback resumption may revalidate; they must not replay already committed stores or successful atomic updates.
8. **Backings and thread objects use retained references independently.** An operation waiting for a callback must not hold the authority whose drain is required to admit that callback.

### 5.4 Safe-point and progress obligations

**Follow-up research:** [EXEC.1](guest-execution-state-research.md#3-four-different-execution-point-categories) distinguishes memory quiescence, cooperative guest safe points, synchronous faults and arbitrary native interruption. It proposes the state-publication and cleanup contracts for CONC.3/CONC.4 while preserving this report's qualification gates and current managed-execution restriction.

**Proposed.** Polling must cover every reachable execution cycle, including code without runtime calls, expanded string operations, runtime helper loops, and generated atomic retry loops. AOT analysis may prove some regions finite and omit polls there; the proof must include the emitted work and remain valid after optimization.

A poll is an effectful contract. LLVM must not delete or hoist it out of a loop based on misleading progress or memory attributes. The saved state at a poll must identify completed guest events, pending results, and the precise continuation.

**Requires validation.** A guest instruction budget does not bound native work if LLVM emits an unbounded exclusive-access retry loop for one atomic instruction. An implementation may need a bounded attempt helper or a controlled lowering that can abandon an unsuccessful reservation, park, and retry. After a successful store-exclusive/CAS, it must commit result/flags exactly once before any retry or resumption.

**Derived.** A quiescence bound can be stated only as: assuming each carrier is scheduled, host memory operations complete, and every admitted segment/retry sequence reaches an exit within its qualified work budget, each holder eventually acknowledges closure. This is not a wall-clock bound. Descheduling, page faults, kernel stalls, or unbounded host calls can delay completion. Host calls must not retain authority merely to make that assumption look true.

Cancellation of a mutation must leave admission and existing authority consistent. Writer fairness, timeout policy, and whether embedding close returns BUSY rather than waits are architectural choices; none can justify reclaiming storage while an old holder can still use it.

### 5.5 Adversarial schedules on paper

The schedules below are **Derived** analyses of the proposed mechanisms. They are not executed tests. “C alone” means snapshots/epochs without A/B's authority gate and is intentionally insufficient.

| Schedule | Failure without a complete protocol | Candidate A | Candidate B | Candidate C |
| --- | --- | --- | --- | --- |
| **S1: validate → protect/decommit/release/reuse → native access.** T1 resolves P; T2 changes its mapping; T1 dereferences P. | Stale permission, host UAF, or write into a new allocation. A post-store generation check is too late. | T1's scoped authority excludes mutation until the event finishes; backing is retained. | T2 closes admission and drains T1 before mutation success; new access uses a new generation. | Keeps P allocated, but alone still allows revoked access. Requires authority gate; incarnation prevents retargeting. |
| **S2: T1 spins without runtime calls; T2 revokes.** | Waiting only for service entry never reaches quiescence. | Each admitted memory event ends its scope; an access-free infinite loop holds no mapping borrow. | Poll every relevant cycle, including loops optimized by LLVM; no permanent function-long lease. | A read section spanning the loop can prevent reclamation forever; use bounded sections plus A/B. |
| **S3: T1 blocks in host I/O while retaining authority; T2 needs mutation to complete/wake it.** | Deadlock or unbounded mutation latency. | End access scope before blocking; stage or pin backing separately. | Drop lease before host wait; operation object retains lifetime only. | A long pin is allowed, but a read-side authority section must end; grace-period wait cannot be required for the callback that ends it. |
| **S4: T1 enters host service; mapping changes; callback re-enters; outer call resumes.** | Callback or outer frame uses a stale native pointer/proof. | Both callback and resumption obtain fresh scope. | Park outer authority; nested entry and outer return independently revalidate generation/dependencies. | Old snapshot may be retained for bookkeeping, but cannot confer fresh access permission. |
| **S5: guest operation requests mutation while holding its own lease.** | Writer waits for itself; nested frames may hide another lease. | Release instruction scope at the defined transition, retaining continuation. | Drop own lease before writer queue; all suspended outer frames are already parked. | Retained snapshot lifetime may survive, but old authority cannot be part of the drain set. |
| **S6: guard growth/effectful access needs mapping mutation.** | Mutation under a read borrow deadlocks; restarting after a partial store duplicates effects. | Save instruction progress, end borrow, run mutation, reacquire and continue at the defined event. | Same transition via a slow exit; no implicit mutation while holding an unaccounted lease. | Publish new snapshot through gate; old snapshot retention does not decide guard/fault semantics. |
| **S7: two guest mutators arrive together.** | Each waits for a lease retained by the other, or exposes conflicting partial changes. | Both release reader authority before a serialized writer queue. | One coordinator owns closure/publication; queued writers hold no execution authority. | Writer serialization still required; RCU does not serialize writers. |
| **S8: external operation retains old backing; guest releases and reuses VA.** | Completion resolves VA again and corrupts the new allocation. | External reference pins old backing/incarnation; new VA gets fresh backing or waits for safe reuse. | CPU drain completes mapping release; external pin controls physical reclamation separately. | Suitable lifetime use: refcount/pin may outlast epoch. Authority and VA identity remain separate. |
| **S9: T1 exits while a wait/callback/operation references its state.** | Thread state freed before completion consumes it; callback resurrects a terminated thread. | Internal references retain required state, while exit closes execution admission. | Exit drains authority and publishes completion; retained state cannot acquire a new lease after cutoff. | Thread-object retirement can use references/epochs, but callback legality still needs lifecycle admission. |
| **S10: T1's atomic repeatedly loses exclusive reservation; T2 closes gate.** | Guest safe-point distance is finite but native retry never exits. | Bounded mediated attempts or an event protocol with qualified progress. | Failed attempts may leave/park; a successful attempt is recorded once. Unbounded backend loops invalidate a claimed work bound. | Reclamation also stalls unless the retry loop reaches a read-section exit. |
| **S11: T1 checks that a stack slot is writable; T2 installs it as a protected return slot; T1 writes.** | Mapping generation remains valid while safety metadata changes; return integrity can be violated. | Byte/metadata transaction or enforced cross-thread stack exclusion. | A shared mapping lease does not solve this race; separate metadata protocol required. | Snapshot/page lifetime alone does not serialize frame metadata changes. |

The same distinction applies to a CAS helper that retries across a protection change: it must retain target incarnation for the admitted instruction, or abandon at a defined restart boundary without carrying a value derived from an old allocation into a new one.

### 5.6 Execution metadata needs its own contract

**Source-observed.** Current generated stack operations and mark handling are not all serialized by the runtime instance mutex. The runtime restricts stack copies to the innermost owning invocation. [F10, F18]

**Derived.** A mapping lease protects permission/lifetime against mapping mutation. It does not serialize two admitted threads changing bytes and protected-return metadata within a still-valid mapping. Page generation therefore cannot stand in for frame generation or stack incarnation.

**Proposed.** Before shared stacks are admitted:

- CALL must install the return value and protection/origin state as one coherent safety operation relative to other writers.
- A store must not pass a protection check and later overwrite a newly protected slot. A generation recheck after the store cannot repair the damage.
- RET must validate and capture the continuation coherently, then retire the corresponding protection state. Later writes cannot redirect the already captured continuation.
- Origin marks and data bytes must be observed and updated consistently. Independently making each mark atomic is not a full protocol.
- Alias accesses must resolve metadata by canonical backing/range and incarnation, so another guest VA cannot bypass protection.
- Stack retirement and reuse invalidate every relevant pointer cache, frame identity, and metadata reference.

Two initial policies are credible. A restricted first concurrency profile can prohibit cross-thread access to guest stacks, provided generated code, helpers, aliases, and retained host operations all enforce it. Alternatively, mediate potentially shared stack access and frame metadata through a common transaction. The former is simpler but excludes valid Windows programs that publish stack addresses; it must be advertised as an explicit compatibility restriction.

MEM.3 need only preserve separate stack ownership/incarnation and metadata boundaries. It should not implement a concurrent stack protocol to satisfy this report.

## 6. Minimal blocking and wait model

### 6.1 Object identity and state

**Proposed.** Use an explicit process-local handle table with generation/identity and access rights. A handle refers to an object; its numeric value is not the object's lifetime. A wait retains the object identity it resolved, so handle reuse cannot retarget an existing wait.

A minimal initial coordinator can use one process-local mutex for object state, wait registration, and terminal decisions. This is a simplicity choice, not a claim that Windows uses that architecture or that this mutex defines all guest-memory ordering.

| Object | Minimal state | Successful wait effect |
| --- | --- | --- |
| Manual-reset event | Signaled flag. | Observes signaled without clearing it. |
| Auto-reset event | Signaled flag plus registered contenders. | Consumes one signal; do not invent FIFO selection. |
| Semaphore | Count and maximum. | Decrements count by one for the successful acquisition. |
| Mutex | Owner guest-thread identity, recursion depth, abandonment state. | Acquires or recursively acquires ownership; reports abandonment as required. |
| Thread completion | Terminal state and exit status. | Observes permanent signaled completion; does not consume termination. |

These state distinctions follow the Windows object contracts. [W12–W15] Critical sections are a related but distinct user-visible primitive; current Forge recursion-only support does not establish contended critical-section semantics. [F24]

**Proposed.** A WaitRecord retains resolved objects, input order, wait-any/all mode, deadline, guest-thread identity, and one terminal result. Object deletion and wait completion release references in a defined order. Closing the last handle does not destroy an object still referenced by a running thread, wait, or external operation.

### 6.2 Registration, consumption, and wakeup

**Proposed.** Use one indivisible wait decision, rather than trying to make host sleep itself atomic:

1. Read and validate the guest handle array under appropriate memory authority. Resolve handles and retain object identities.
2. Relinquish execution authority before blocking; keep the retained wait record.
3. Under the coordinator, evaluate the predicate. If it succeeds, perform the required state consumption and commit the result.
4. Otherwise register the pending wait before releasing the coordinator. A signal either precedes this check and remains represented in object state, or follows registration and sees the waiter.
5. Signal/release/termination updates object state and commits eligible waiter decisions under the same coordinator.
6. Notify the host condition variable after the state is published. A wakeup is a reason to recheck the record, not proof that the guest wait succeeded.
7. On timeout/cancellation, compete for the same terminal transition. Exactly one result wins; a timeout consumes no object state.
8. On resumption, establish the synchronization ordering and fresh guest execution authority before returning to translated code.

Apple's documented pthread condition-wait mechanism provides the required atomic mutex-release/wait relationship for the native sleeping mechanism. It does not implement the guest predicate, consumption rules, handle identity, or guest-memory publication by itself. [A04, A05]

**Documented.** Wait-any chooses the lowest eligible input index at the successful decision. Wait-all waits for the aggregate condition and modifies relevant object state only as that condition is satisfied; repeated copies of the same handle are prohibited. Closing a handle while its wait is pending is documented as undefined. Timeout accounting differs by Windows generation with respect to low-power time. [W16]

**Proposed.** For wait-all, compute and commit the entire consumption plan under the coordinator, including recursive mutex ownership and abandonment. Do not sequentially acquire some objects and then sleep for the rest.

Distinct handles can alias one underlying object. Their behavior, especially consuming objects in wait-all, needs targeted qualification. Initially reject unsupported alias combinations explicitly rather than accidentally treating one semaphore or auto-reset event as two independent resources. Retaining an object across close prevents host UAF even where the guest's close-during-wait behavior is outside Windows' defined contract.

Timeout choice requires a supported Windows profile and a Darwin clock with matching suspend-time semantics. “Use a monotonic clock” is not a complete answer. No fairness, FIFO, or identical wakeup order should be promised unless the specific API requires it.

### 6.3 Memory publication and lock discipline

**Documented.** Windows synchronization contracts include memory-ordering effects relevant to multiprocessor execution. [W17]

**Derived.** A coordinator that correctly protects counters can still be wrong if translated memory accesses are reordered across signal/wait or race through ordinary LLVM accesses. The synchronization boundary must compose with the guest-memory event contract. Fences only at Win32 synchronization calls cannot fix unsynchronized guest machine accesses elsewhere.

**Proposed.** Establish a documented lock order and transition discipline:

- No execution lease, mapping borrow, or event mutex is retained across guest waits, blocking external host services, callbacks, or dependency waits that require mutation/re-entry. Protocol-internal event-lock contention has the separate qualified rule in section 5.2.
- No map, handle-table, or wait-coordinator mutex is held while calling guest code.
- The wait coordinator is not held while entering a memory rendezvous.
- An operation that needs guest memory stages the required data or transitions back through fresh memory authority.
- Lifecycle serialization uses the separate owner-aware protocol in section 4.4; it is not a low-level mutex exception that permits arbitrary re-entry under locks.
- Native callbacks and completion publication use retained references; they cannot resurrect execution after shutdown.

This is the minimum progress model needed for threads. Alertable waits, APCs, asynchronous I/O, completion ports, and completion callbacks may add entry reasons, queues, cancellation outcomes, and retained-operation state. Their delivery ordering and API semantics remain deferred. The initial wait record should not encode “woken means signaled,” because future alertable outcomes need distinct terminal reasons.

## 7. Selective comparison with proven implementations

The following are **Source-observed** upstream mechanisms or **Documented** contracts. Transfer recommendations are **Derived/Proposed**, not claims that Forge already implements them.

| Source and pin | Problem solved and assumptions | What transfers to Forge | What does not transfer automatically |
| --- | --- | --- | --- |
| FEX `18f5d523395020de468d61bccfbf7e790b8c416f`, memory-model notes and Arm helpers. [U01, U02] | Distinguishes scalar/vector ordering, host features, and difficult atomic paths in an x86-on-Arm translator with its own IR/JIT machinery. | Classify accesses; make host features optional; scrutinize unaligned and split atomics separately. | Its IR semantics are not LLVM's. Signal patching/JIT paths and Linux host facilities are not Forge's AOT/macOS baseline. |
| QEMU `1774f2209b91274da1b83294a08ae1ab08995cd6`, MTTCG. [U03] | Concurrent translated execution, per-executor state, synchronized global changes, and fallback when a guest atomic cannot be implemented directly. | Explicit execution participants, completion-aware invalidation, and an exclusive episode for difficult atomics. | System-mode one-thread-per-vCPU is not Windows thread identity. Forge lacks QEMU's dispatcher/TB exits; AOT safe points must be created and preserved. |
| QEMU at the same pin, RCU. [U04] | Separates removing a published object from reclaiming it after readers quiesce; writers still coordinate. | Retirement separate from mapping removal, explicit read scopes, extra references for retention beyond a scope. | A live old mapping snapshot does not authorize access after revocation. RCU is not a data-ordering or writer-serialization solution. |
| Wine `6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`, server and ntdll. [U05–U07] | Thread objects, object references, ordered wait decisions/consumption, thread cleanup and TLS lifecycle implemented across server/client mechanisms. | Stable thread/object identity, wait registration and consumption, staged construction, termination separate from object destruction. | Forge need not adopt wineserver or Wine's whole loader architecture. Wine's native guest accesses do not resolve Forge's LLVM race representation. |
| Intel SDM 093 and x86-TSO paper. [I01, I03] | Architectural guarantees and a formal ordinary-memory model. | Separate atomicity/order, define admitted profile, use forbidden outcomes and refinement reasoning. | The paper is not the full contemporary ISA, Windows lifecycle, or fault model. |
| LLVM 23.1.0 documentation; Forge pins 23.1.5. [L01, L02, F28] | Defines IR concurrency and optimizer permissions. | Audit representation before judging backend instructions. | Exact 23.1.5 parity and arbitrary mixed-size guest memory remain to be established. |
| Arm DDI0487 M.d and acquire/release guide. [A01, A02] | Defines host access, alignment, ordering, and feature-dependent guarantees. | Capability-qualified paths and an ordinary-host fallback. | Optional LSE/LSE2/RCpc behavior is not universal, and host order does not repair IR transformations. |
| Microsoft and Apple API documentation. [W01–W17, A03–A05] | Guest lifecycle/wait semantics versus native mechanisms and capability limits. | Keep Windows contracts separate from pthread/CV/clock implementation choices. | Native TLS, wait return values, or Rosetta facilities are not automatically the guest contract. |

### 7.1 FEX lessons with limits

**Source-observed.** The pinned memory-model notes distinguish ordered scalar accesses, vector handling, and host features. The pinned Arm helper source contains separate CAS handling by width, widened operations, and split cases; its comments acknowledge tearing concerns in particular split implementations and optional strict split-lock coordination. [U01, U02]

**Derived.** The useful lesson is to expose difficult access classes, not to copy a fallback and call it proven. A widened operation can affect additional bytes, and two successful operations on two pieces are not one atomic operation. Forge's global ordering, permissions, metadata, LLVM semantics, and all competing access paths require their own proof.

### 7.2 QEMU lessons with limits

**Source-observed.** MTTCG describes synchronized changes across executing CPUs and an `EXCP_ATOMIC` fallback that serializes execution when required. The RCU documentation separates publication/removal from reclamation and requires extra care for references retained outside a read-side section. [U03, U04]

**Derived.** These support the proposed exclusive episode and explicit retirement obligations. They do not establish that a helper-private lock works, or that a Forge function boundary is a sufficient quiescent point. User-mode guest-thread/host-thread relationships are the closer ownership analogy; system-mode vCPU relationships should not be relabeled as Windows OS threads.

### 7.3 Wine lessons with limits

**Source-observed.** At the pinned Wine revision, `wait_on`, `check_wait`, and `end_wait` retain objects and separate decision/consumption; thread teardown handles outstanding waits and ownership. ntdll thread construction and loader TLS functions stage thread-specific setup. [U05–U07]

**Derived.** Borrow the state/lifetime model and adversarial cases. Do not import Wine behavior as Windows authority when documentation differs, or assume the current Wine development revision is Forge's existing differential oracle. The pin here is a source comparison; Forge's recorded Wine 8 reference environment remains a different environment.

## 8. Evidence ledger

### 8.1 Forge sources

All F references use commit **cf96dde35f241b44c5a81ebffb93be7256016994**. A source assertion establishes the implementation or intended test assertion at that revision, not a passing execution.

| ID | Evidence inspected | Classification and scope |
| --- | --- | --- |
| F01 | [Commit](https://github.com/RecastIR/forge/commit/cf96dde35f241b44c5a81ebffb93be7256016994), branch/tree and recent PR metadata. | Source-observed revision and absence of a subsequent memory record in the inspected tree/history. |
| F02 | [AGENTS.md](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/AGENTS.md), [documentation index](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/README.md). | Source-observed documentation conventions. |
| F03 | [Program architecture](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/program-architecture.md). | Source-observed compiler architecture and proof boundaries. |
| F04 | [Runtime architecture](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/runtime-architecture.md). | Source-observed documented current concurrency/ownership contract. |
| F05 | [managed_process.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/managed_process.cpp). | Source-observed READY/RUNNING gate, close and cleanup. |
| F06 | [core/process.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/process.cpp). | Source-observed managed invocation identity and primary execution checks. |
| F07 | [core/registration.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/registration.cpp). | Source-observed image/thread/invocation admission and stack restrictions. |
| F08 | [core/instance.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/instance.h). | Source-observed owners, registries, mutex, callback boundary. |
| F09 | [runtime_process.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_process.cpp), [runtime_dynamic_tls.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_dynamic_tls.cpp). | Source-observed test assertions for isolation, busy state and nested TLS. |
| F10 | [core/guest_memory.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/guest_memory.cpp). | Source-observed checked copies, stack checks, scalar pointer resolution. |
| F11 | [runtime.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/include/forge/runtime.h), [service_memory.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/include/forge/service_memory.h). | Source-observed public copy/alias contract. |
| F12 | [process.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/include/forge/process.h). | Source-observed instruction-scoped scalar pointer contract. |
| F13 | [core/heap.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/heap.cpp). | Source-observed allocation ownership, reservation removal and reuse hints. |
| F14 | [core/page_protection.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/page_protection.cpp), [Win32 virtual_protect.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/win32/virtual_protect.cpp) | Source-observed supported protection mutation. |
| F15 | [lift/memory.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/memory.cpp). | Source-observed ordinary/atomic IR construction and alignment checks. |
| F16 | [lift/cfg.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/cfg.h), [cfg.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/cfg.cpp). | Source-observed supported atomic instruction recognition. |
| F17 | [lift/lift.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/lift.cpp). | Source-observed atomic register/flag lowering and instruction dispatch. |
| F18 | [lift/call_flow.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/call_flow.cpp), [execution_context.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/execution_context.cpp). | Source-observed calls, returns, execution contexts and marks. |
| F19 | [lift/execution_checks.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/execution_checks.cpp), [address_fact.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/address_fact.h), [program architecture](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/program-architecture.md). | Source-observed access checks and address-fact use; no privacy inference. |
| F20 | [lift/image_memory.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/image_memory.cpp). | Source-observed immutable/live backing access and alias relationships. |
| F21 | [compat/process_state.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/process_state.h). | Source-observed primary TLS and process compatibility state. |
| F22 | [core/instance.h](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/instance.h), [execution_context.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/lift/execution_context.cpp). | Source-observed callback routing and context handling. |
| F23 | [CRT termination](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/crt/termination.cpp), [initializers](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/crt/initterm.cpp). | Source-observed callback registry and dispatch boundaries. |
| F24 | [Win32 critical_section.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/compat/win32/critical_section.cpp). | Source-observed unsupported contention. |
| F25 | [runtime_sleep_adapter.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_sleep_adapter.cpp), [runtime architecture](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/docs/runtime-architecture.md). | Source-observed blocking discipline and its intended coverage. |
| F26 | [core/runtime.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/runtime/src/core/runtime.cpp). | Source-observed destruction/admission preconditions. |
| F27 | [runtime_memory.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime_memory.cpp), [runtime.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/tests/unit/runtime.cpp). | Source-observed scope of concurrency test assertions, not passing results. |
| F28 | [cmake/llvm.cmake](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/cmake/llvm.cmake), [LLVM action](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/.github/actions/llvm/action.yml). | Source-observed LLVM 23.x acceptance / 23.1.5 provision pin. |
| F29 | [output/executable.cpp](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/compiler/src/output/executable.cpp). | Source-observed optimized and baseline pipeline configuration. |
| F30 | [ci.yml](https://github.com/RecastIR/forge/blob/cf96dde35f241b44c5a81ebffb93be7256016994/.github/workflows/ci.yml), [workflow API](https://api.github.com/repos/RecastIR/forge/actions/workflows/ci.yml). | Source-observed active, unfiltered PR-to-main build/test trigger; publication authorized after the user lifted the no-execution restriction. |

### 8.2 Input report and primary-source versions

The documentation URLs below were inspected December 5, 2026. Microsoft and Apple web pages are living documentation; their retrieval date is recorded rather than inventing immutable revisions.

| ID | Source / version | What it establishes and limitations |
| --- | --- | --- |
| M01 | `forge_guest_memory_architecture.md`, supplied in Project RecastIR, December 5, 2026; 906 lines; same Forge SHA. | Project research input, read in full. Private project artifact, not a public repository ADR; broad direction and proposed sequence do not imply detailed protocol acceptance. |
| I01 | [Intel SDM Vol. 3A, 253668-093US](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf), September 2026, §§11.1.1, 11.2. | Documented atomicity, memory ordering and access-class qualifications. |
| I02 | [AMD64 Architecture Programmer's Manual, Vol. 2, document 24593](https://docs.amd.com/v/u/en-US/24593_3.44_APM_Vol2). | Documentary gap: official revision 3.42 identified, relevant full chapter not reliably inspected; current AMD comparison remains open. |
| I03 | [Owens, Sarkar, Sewell, x86-TSO: A Rigorous and Usable Programmer's Model](https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-745.pdf), Cambridge TR-745, March 2009, revision 1746. | Primary formal model for a bounded ordinary-memory subset; not a modern complete ISA/fault model. |
| I04 | [Intel CMPXCHG instruction reference preview](https://intel.github.io/SDM/instruction/CMPXCHG.html). | Documented instruction write behavior; preview defers to the official SDM. Full per-form fault qualification remains required. |
| L01 | [LLVM 23.1.0 Language Reference](https://releases.llvm.org/23.1.0/docs/LangRef.html), memory model, volatile, atomics, attributes. | Documented IR contract inspected. Exact Forge-pinned 23.1.5 review remains an enablement requirement. |
| L02 | [LLVM 23.1.0 Atomic Instructions and Concurrency Guide](https://releases.llvm.org/23.1.0/docs/Atomics.html). | Documented optimizer and concurrency guidance; not a proof of arbitrary guest overlapping accesses. |
| A01 | [Arm DDI0487 M.d, B2.8.2 alignment](https://support.arm.com/documentation/ddi0487/md/-Part-B-The-AArch64-Application-Level-Architecture/-Chapter-B2-The-AArch64-Application-Level-Memory-Model/-B2-8-Alignment-support/-B2-8-2-Alignment-of-data-accesses). | Official indexed chapter text inspected for alignment and feature qualifications; dynamic site did not provide a complete browsable manual. |
| A02 | [Arm 102336/0101, Load-Acquire and Store-Release instructions](https://support.arm.com/documentation/102336/0101/Load-Acquire-and-Store-Release-instructions). | Official guidance on ordering distinctions; full selected-host mapping still requires qualification. |
| A03 | [Apple, Accelerating the performance of Rosetta](https://developer.apple.com/documentation/virtualization/accelerating-the-performance-of-rosetta). | Linux VM/per-thread TSO interface, not evidence of a public native macOS facility. |
| A04 | [Apple pthread_create manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pthread_create.3.html). | Documented native thread mechanism; archived manual is not a current macOS feature-availability matrix. |
| A05 | [Apple pthread_cond_wait manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/pthread_cond_wait.3.html). | Documented mutex/condition wait relationship; guest waits require additional semantics. |
| A06 | [Apple, Addressing architectural differences in your macOS code](https://developer.apple.com/documentation/apple-silicon/addressing-architectural-differences-in-your-macos-code). | General architectural portability guidance; no optional memory-ordering facility assumed. |
| W01 | [Windows thread-local storage](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-local-storage). | Process index namespace and per-thread storage. |
| W02 | [TlsAlloc](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsalloc), [TlsGetValue](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsgetvalue). | Index initialization and value/error behavior. |
| W03 | [TlsFree](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-tlsfree). | Index release versus pointed-to storage ownership. |
| W04 | [GetLastError](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror), [TEB](https://learn.microsoft.com/en-us/windows/win32/api/winternl/ns-winternl-teb). | Guest-thread error/TEB identity; TEB layout use remains profile-specific. |
| W05 | [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170), FPCSR/MXCSR sections. | Guest FP/control-state ABI distinctions. |
| W06 | [CreateThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread). | Startup timing and lifecycle serialization constraints. |
| W07 | [ExitThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitthread). | Normal thread termination and object lifetime. |
| W08 | [ExitProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitprocess). | Process shutdown differs from normal per-thread exit. |
| W09 | [DllMain](https://learn.microsoft.com/en-us/windows/win32/dlls/dllmain). | Module/thread notification and loader constraints. |
| W10 | [VirtualProtect](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect). | Protection transition contract, not a complete emulator revocation protocol. |
| W11 | [VirtualFree](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree). | Decommit/release and mapping state semantics. |
| W12 | [Event objects](https://learn.microsoft.com/en-us/windows/win32/sync/event-objects). | Manual/auto-reset state. |
| W13 | [Semaphore objects](https://learn.microsoft.com/en-us/windows/win32/sync/semaphore-objects). | Count and acquisition. |
| W14 | [Mutex objects](https://learn.microsoft.com/en-us/windows/win32/sync/mutex-objects). | Ownership, recursion and abandonment. |
| W15 | [Wait functions](https://learn.microsoft.com/en-us/windows/win32/sync/wait-functions). | Waitable object categories and common contract. |
| W16 | [WaitForMultipleObjects](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitformultipleobjects). | Any/all, input restrictions, pending close and timeout rules. |
| W17 | [Synchronization and multiprocessor issues](https://learn.microsoft.com/en-us/windows/win32/sync/synchronization-and-multiprocessor-issues). | Guest synchronization memory publication. |
| W18 | [ReadFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile). | Buffer and asynchronous completion lifetime constraints; full async I/O deferred. |
| U01 | [FEX memory-model notes](https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/FEXCore/docs/MemoryModelEmulation.md). | Source-observed access-class/host-feature strategy at the pinned revision. |
| U02 | [FEX Arm64 helpers](https://github.com/FEX-Emu/FEX/blob/18f5d523395020de468d61bccfbf7e790b8c416f/FEXCore/Source/Utils/ArchHelpers/Arm64.cpp). | Source-observed CAS and split/widened fallback concerns; not a complete Forge compatibility proof. |
| U03 | [QEMU MTTCG](https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/multi-thread-tcg.rst). | Source-observed concurrent execution and exclusive fallback design. |
| U04 | [QEMU RCU](https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/rcu.rst). | Source-observed read-side lifetime and reclamation contract. |
| U05 | [Wine server/thread.c](https://github.com/wine-mirror/wine/blob/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987/server/thread.c). | Source-observed wait and termination machinery. |
| U06 | [Wine ntdll/unix/thread.c](https://github.com/wine-mirror/wine/blob/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987/dlls/ntdll/unix/thread.c). | Source-observed pthread-backed construction/lifecycle. |
| U07 | [Wine ntdll/loader.c](https://github.com/wine-mirror/wine/blob/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987/dlls/ntdll/loader.c). | Source-observed TLS setup and shutdown; broader loader design deferred. |

This ledger deliberately records incomplete evidence. The exact LLVM patch-level contract, current AMD comparison, complete Arm chapter review, and macOS capability matrix are follow-up work, not implied completed research.

## 9. Proposed qualification plan

**Every experiment below is not run in this task.** These are bounded future tasks, not a claim that lifting the admission restriction is safe. Run only the smallest next gate needed; do not start by building a general threading prototype.

Every future execution record must include Forge commit, guest producer/compiler and flags, input bytes, exact LLVM version and pipeline, host CPU/features, macOS/Windows version, iteration counts, instrumentation, timeout classification, and raw observations. Keep native Windows, Wine, checked reference, and translated results distinct. Use Go for new orchestration unless a concrete constraint warrants something else; reuse existing tooling where appropriate.

Native Windows observations can reveal a counterexample or an incorrect assumption. Failure to observe an allowed outcome does not make it forbidden. Stress tests and sanitizers cannot prove an architectural memory model. Model-checking results, if later used, must identify the model and its exclusions.

### P0 — Representation and architectural contract

#### Q1. Exact LLVM representation and optimized lowering

**Status: not run in this task.**

- **Question:** Does the chosen representation preserve admitted scalar events through Forge's exact LLVM 23.1.5 pipeline?
- **Environment/inputs:** Pin the actual provisioned LLVM build and source; tiny hand-authored guest/IR cases for 1/2/4/8-byte loads/stores, exchange, compare/exchange, polling, overwritten stores, aliases, helper calls, faults and checks. Use both Forge baseline and optimized paths; no concurrent process admission required.
- **Discriminator:** Compare IR before/after optimization and final ARM64 code; identify event removal, widening/splitting, stale-check motion, unsupported alignment, unexpected helper effects, and retry loops.
- **Acceptance/rejection:** Accept only cases with valid IR and a documented semantic argument for every transformation and host sequence. Reject a native class if it relies on racing ordinary IR, inaccurate attributes, missing checks, or unproved overlap behavior.
- **Cannot prove:** Inspection alone cannot establish all dynamic outcomes, hardware progress, or complete fault semantics.

#### Q2. Ordinary-memory ordering litmus

**Status: not run in this task.**

- **Question:** Does the reference/native candidate exclude outcomes forbidden by the admitted x86 model while preserving required polling and synchronization events?
- **Environment/inputs:** Exact Q1 lowering, representative supported Apple Silicon hosts, and pinned native Windows x64 producers. Include SB, MP, LB, IRIW, same-location coherence, read-own-write, locked-operation and fence variants. Initialize and record outcomes without adding unintended ordering to the tested region.
- **Discriminator:** Classify observed outcomes against the documented/modelled guest contract. For example, ordinary different-address store buffering may be allowed; forbidden message-passing/coherence outcomes would reject a mapping.
- **Acceptance/rejection:** Any forbidden outcome rejects the candidate. Absence of forbidden outcomes supports qualification only together with Q1 and an ordering argument; it is not a proof. A conservative reference need not exhibit every allowed weak outcome.
- **Cannot prove:** Exhaustive absence, arbitrary mixed-size/fault behavior, or schedule equivalence between hosts.

#### Q3. Width, alignment, overlap and aliases

**Status: not run in this task.**

- **Question:** Which byte populations can use native accesses while preserving required indivisibility and coherent overlap?
- **Environment/inputs:** 1/2/4/8-byte scalars, separately selected 16-byte forms, all relevant offsets, same-backing guest aliases, overlapping widths and runtime-helper accesses. Record actual host capabilities and line/page placement.
- **Discriminator:** Use contrasting byte patterns to distinguish legal old/new/partial observations from impossible combinations; compare canonical-backing alias behavior and reference event granularity.
- **Acceptance/rejection:** Admit only combinations with documented guarantees, valid LLVM representation, and no observed contradiction. Unsupported or inconclusive combinations remain uniformly mediated or rejected.
- **Cannot prove:** All possible overlaps or host implementations. A finite run with no tearing is not an atomicity guarantee.

#### Q4. Crossing accesses and fault/partial effects

**Status: not run in this task.**

- **Question:** Does an access crossing a cache line, guest page, or backing segment have the correct failure and committed-progress behavior?
- **Environment/inputs:** Pinned Windows profiles and future checked/native Forge harnesses; read/write/protected/uncommitted second segments; scalar, selected vector, REP, and locked forms separately. Include noncontiguous host backing.
- **Discriminator:** Inspect exact bytes/registers/flags/progress after failure and compare with the documented per-instruction contract; distinguish whole-operation rejection from partial completion.
- **Acceptance/rejection:** A supported form must preserve required effects and never access unauthorized host storage. Ambiguous forms stay excluded pending better documentary evidence.
- **Cannot prove:** Platform-wide fault ordering from one CPU, or full Windows exception delivery. The harness must not confuse a trapped host fault with an implemented guest exception.

### P1 — Interoperability, revocation and ownership

#### Q5. Atomic fast/slow interaction

**Status: not run in this task.**

- **Question:** Does a difficult atomic remain indivisible and globally ordered when competing with native accesses?
- **Environment/inputs:** Native aligned atomics versus mediated unaligned/overlapping operations, ordinary shared accesses, aliases, two different locked addresses, and success/failure compare/exchange. Include a transition from native to mediated population.
- **Discriminator:** Force entry around closure/drain/publication; record histories exposing lost updates, torn locked operations, false compare/exchange results, or cross-address ordering violations.
- **Acceptance/rejection:** Every admitted history must fit the selected event contract. Helper-private locking with uncoordinated native competitors is rejected by construction, even if stress does not expose it.
- **Cannot prove:** A general heterogeneous atomic model or hardware fairness. Failed CMPXCHG permission checks need separate asserted observations.

#### Q6. Mutation during an in-flight access

**Status: not run in this task.**

- **Question:** Does mutation completion imply that old authority cannot access the revoked mapping?
- **Environment/inputs:** Deterministic pause points after lookup, authority registration, permission validation, before dereference, and after dereference; protect/decommit/release; aliases and cached paths; both successful and failed mutations.
- **Discriminator:** Force S1 and record the mutation's linearization/completion point against the actual access. Distinguish retained storage from retained permission.
- **Acceptance/rejection:** Mutation waits or the access fails/restarts under the declared rule; no access through old authority after successful cutoff. Failure leaves coherent old state and an open gate.
- **Cannot prove:** All compiler motion unless combined with Q1, or every uninstrumented interleaving.

#### Q7. Backing retirement and VA reuse

**Status: not run in this task.**

- **Question:** Can mappings retire and VAs be reused without late operations reaching new allocations?
- **Environment/inputs:** Old backing pinned by CPU or retained external operation, release, same-VA/new-backing allocation, late completion, metadata incarnation reuse, allocation-failure injection.
- **Discriminator:** Trace identities and contents of old/new storage; assert physical reclamation only after the final relevant reference.
- **Acceptance/rejection:** Late activity remains bound to its original incarnation and obeys its API's completion policy; it cannot retarget through VA lookup. No host UAF, double release, or stale safety metadata.
- **Cannot prove:** Correct API cancellation or arbitrary device/DMA semantics; those remain outside the initial profile.

#### Q8. Long loops, self-mutation and atomic retry progress

**Status: not run in this task.**

- **Question:** Can every admitted execution holder leave authority when a mutation requests rendezvous?
- **Environment/inputs:** Tight guest loops without calls, nested callbacks requesting mutation, two simultaneous mutators, effectful guard growth, expanded REP/helper loops, and contended exclusive retries. Record guest and emitted work separately.
- **Discriminator:** Trace poll reachability, outstanding leases, writer queue ownership and exact-once commit state under forced schedules.
- **Acceptance/rejection:** No self-wait or lock cycle; every admitted segment satisfies the stated work bound under the explicit scheduling assumptions. Unbounded opaque backend retry invalidates that bound and requires a different lowering.
- **Cannot prove:** A real-time wall-clock bound or host scheduler fairness.

#### Q9. TLS, callback identity and FP boundaries

**Status: not run in this task.**

- **Question:** Is thread-specific state isolated while nested callbacks retain the correct identity?
- **Environment/inputs:** Two guest threads, concurrent TLS index allocate/free and thread construction, distinct last errors/CRT state, nested synchronous callbacks, a foreign callback, and supported guest FP control/status operations.
- **Discriminator:** Observe guest thread/TEB identity, values before/during/after callbacks, correct index initialization, and host/guest FP state across services.
- **Acceptance/rejection:** Isolation and API-prescribed effects hold; no accidental LastError or FP restoration; unsupported foreign entry is rejected before delivery.
- **Cannot prove:** Full static TLS/loader compatibility, fibers, APCs, or unsupported FP instructions.

#### Q10. Wait registration, wakeup and timeout races

**Status: not run in this task.**

- **Question:** Does the coordinator prevent lost wakeups and double consumption?
- **Environment/inputs:** Events, semaphores, mutexes and thread completion; signal immediately before/after registration; timeout at the decision boundary; spurious host wakes; wait-any/all; alias handles and close/reuse.
- **Discriminator:** Record object state and one terminal wait result at controlled transition points, including which resource was consumed.
- **Acceptance/rejection:** Exactly one decision; wait-any uses the correct eligible input; wait-all consumes atomically; timeout consumes nothing; no stale handle retargeting or host UAF.
- **Cannot prove:** FIFO fairness, undefined close-during-wait guest behavior, or clock suspend semantics. Measure the latter in a separate narrowly scoped platform case.

#### Q11. Exit, teardown and retained operations

**Status: not run in this task.**

- **Question:** Can thread/process execution stop without premature state reclamation or late callback entry?
- **Environment/inputs:** Normal thread exit, fault, closing all handles while running, blocked operation with and without cancellation, pending callback, module notifications, process shutdown and initialization rollback.
- **Discriminator:** Observe last possible guest instruction, completion publication, mapping retirement, native reaping, and final reference release as separate events.
- **Acceptance/rejection:** Completion follows admitted cleanup and execution cutoff; late callbacks are rejected; retained operations keep only necessary state alive; uncancelable work yields an explicit pending/busy condition rather than forced free.
- **Cannot prove:** Full ExitProcess/TerminateThread/SEH compatibility or bounded shutdown under arbitrary host services.

#### Q12. Shared-stack and safety metadata

**Status: not run in this task.**

- **Question:** Is execution safety preserved when another thread or alias accesses a stack?
- **Environment/inputs:** Published stack pointers, CALL installation versus store, RET capture versus overwrite, origin byte/mark races, nested callbacks, thread exit and stack-incarnation reuse; every generated/helper access route.
- **Discriminator:** Force S11 between check and update; observe whether continuation integrity and coherent provenance survive.
- **Acceptance/rejection:** Either the shared protocol is correct, or the initial restriction reliably rejects every cross-thread route. A single bypass blocks enablement.
- **Cannot prove:** Correct language-level stack lifetime, arbitrary suspension, or future fiber semantics.

### P2 — Costs and scaling after correctness gates

#### Q13. Uncontended cost decomposition

**Status: not run in this task.**

- **Question:** Where does the candidate's overhead come from?
- **Environment/inputs:** Fixed loop bodies on pinned hardware/toolchains with private-native, checked reference, and qualified-native variants. Use approved diagnostic variants to isolate one mechanism at a time; never publish a safety-disabled variant as supported.
- **Discriminator:** Measure translation/build time, code size, native instruction/event counts and runtime cost separately. Isolate ordering, permission lookup, lease/poll, execution metadata, and synchronization overhead.
- **Acceptance/rejection:** Report distributions and uncertainty against a predeclared budget; reject an optimization that breaks a correctness gate. This report sets no invented throughput target.
- **Cannot prove:** Application-wide speed, power behavior, or contention scaling from a microbenchmark.

#### Q14. Contended and independent-thread performance

**Status: not run in this task.**

- **Question:** Does a more complex protocol earn its complexity under relevant sharing patterns?
- **Environment/inputs:** One shared counter, independent cache-line-separated regions, intentionally false-shared regions, independent guest threads in one process, and independent processes; sweep only the supported core/thread counts.
- **Discriminator:** Separate contention serialization, scheduler/wakeup cost, poll/rendezvous latency, and independent-thread throughput. Measure mutation pauses and retained-memory high-water marks.
- **Acceptance/rejection:** Choose B over A, or add C, only with reproducible improvement and unchanged semantic qualification. If independent workloads serialize unexpectedly, identify the responsible mechanism before broad redesign.
- **Cannot prove:** Future game/application performance or a universal best lease duration.

### Qualification order and stop conditions

**Proposed.** Q1 is first. Q2–Q4 establish the initially admitted memory classes. Q5–Q8 qualify interoperability and mutation. Q9–Q12 qualify guest-thread, wait, lifecycle, and safety behavior. Q13–Q14 select optimizations only after the relevant correctness gates.

A failing gate narrows the supported class or rejects the proposed mechanism; it does not justify weakening the expected guest behavior or silently switching to an unqualified fallback. An inconclusive result remains **Requires validation**.

## 10. Open questions and decisions

### 10.1 Questions to settle from documentation/source first

1. Obtain and review exact LLVM 23.1.5 semantics/source changes, including overlap, atomics, helper effects and progress attributes. Determine which assumptions can be contractual rather than accidental code generation.
2. Complete current AMD and full selected Arm architecture review. Define the admitted x86 CPU feature profile and macOS/ARM host capability matrix.
3. Catalogue guest instruction forms with partial effects, especially crossing/vector/REP/locked cases; distinguish architectural faults from Forge unsupported-operation diagnostics.
4. Complete the helper inventory: all native pointer borrows, hidden backing accesses, callbacks, blocking points, and retained registrations.
5. Specify Windows thread/TLS/module initialization and shutdown rules for the first supported module model, without expanding into a full loader project.
6. Select the Windows timeout/suspend-time profile and verify the native clock's documented behavior.
7. Identify any public optional host ordering facility with a real availability and fallback contract; absent that evidence, retain the software baseline.

### 10.2 Questions requiring experiments or implementation qualification

1. Does exact optimized lowering preserve the required events and checks, and what retry loops does it produce?
2. Which mixed-size/alignment populations can be admitted natively, if any beyond the first homogeneous scalar class?
3. Do the proposed fast/slow paths compose under cross-address ordering and aliases?
4. Can emitted safe points guarantee the stated work bound under the declared assumptions?
5. Are byte/metadata transactions sufficient, or is a restricted initial shared-stack policy preferable?
6. Do all callback, blocked-service, and teardown paths release authority while retaining the right owner references?
7. What are actual costs of conservative SC/event mediation, lease admission, checks, metadata, waits and retirement?

These are unanswered; no measured performance claim appears in this report.

### 10.3 Architectural decisions awaiting acceptance

| Decision | Proposed default | Principal tradeoff / discriminating evidence |
| --- | --- | --- |
| Guest profile | Ordinary coherent cached memory; explicit supported instruction/access classes. | Smaller compatibility surface; expands only after Q1–Q4. |
| Shared reference | Fully coordinated checked memory events. | Simple reasoning and controlled comparison; likely costly hot path, unmeasured. |
| Initial native population | Homogeneous aligned scalar widths with event-preserving atomic representation, pending qualification. | Stronger order and possible extra cost; exact LLVM/ARM evidence decides. |
| Mutation completion | No old CPU authority can issue further revoked accesses after success. | Easier API reasoning; rendezvous can delay completion without a wall-clock bound. |
| Efficient authority mechanism | Bounded leases/rendezvous plus explicit backing pins. | Amortization versus poll complexity and global mutation pauses; Q6–Q8/Q13–Q14. |
| Snapshot/epoch machinery | Defer until demonstrated need. | Simpler initial implementation; potentially more lookup/retirement contention. |
| Thread carrier | One guest OS thread per dedicated host thread initially. | Native resource costs versus simple blocking/identity semantics. |
| Cross-thread stack access | Explicitly restricted initial profile unless shared metadata qualification completes. | Excludes valid programs; restriction must be enforceable through all aliases/routes. |
| Guest faults and process exit | Structured fail-stop/bounded lifecycle profile initially. | No claim of full SEH or arbitrary termination compatibility. |
| Wait implementation | Process-local coordinator with retained object identities. | Simpler any/all/timeout correctness; contention optimization deferred. |

## 11. Staged follow-up plan

The task boundaries below are intentionally small. They do not replace or reorder the accepted MEM sequence.

| Task | Scope and independently reviewable output | Exit gate | Suggested model / reasoning |
| --- | --- | --- | --- |
| **MEM.1a addendum** | Record MEM-C1–C8 in the memory contract/audit, identifying existing types/boundaries that satisfy them. No scheduler, leases, or thread implementation. | Bounded interface checklist accepted; single managed execution preserved. | Sol / high; Astra / high only for unresolved ownership conflicts. |
| **CONC.2a — Qualify shared-scalar LLVM representation** | Exact 23.1.5 documentation/source review and Q1 artifacts for aligned 1/2/4/8 WB accesses, exchange/CAS, helper effects and polls. Record exclusions and generated sequences. | A reviewed representation or an explicit rejection with a smaller alternative. | Astra / high. |
| **CONC.2b — Qualify scalar ordering** | Q2 for the accepted Q1 candidate; classify outcomes against the selected model. | No counterexample and a documented ordering argument; finite tests are not proof. | Astra / high for model/argument; Sol / high for bounded harness work. |
| **CONC.2c — Bound difficult access classes** | Q3–Q5 for the smallest alignment/overlap classes needed by observed binaries; choose uniform mediation/exclusion/exclusive episode. | Interoperability contract accepted; no helper-private-lock gap. | Astra / high. |
| **CONC.3a — Specify authority and mutation completion** | Formal state/lock-order contract and deterministic schedules Q6–Q8, following MEM foundation work. | Self-mutation, long loops, callbacks and blocking have no unexplained retained authority. | Astra / high. |
| **CONC.3b — Implement and qualify the selected authority protocol** | After the relevant MEM work, implement the selected bounded mechanism without admitting a second guest thread. | Instrumented lifecycle/revocation gates pass; admission remains unchanged. | Sol / high, with focused architectural review. |
| **CONC.4a — Introduce guest-thread ownership** | Separate process/thread/invocation/stack/operation state; staged construction and completion; keep concurrent entry disabled. | Q9 and construction/exit portions of Q11; no identity regressions. | Sol / high. |
| **CONC.4b — Minimal waits and callback lifecycle** | Selected object types, wait-any/all and timeout protocol; only declared callback modes and module lifecycle. | Q10–Q11 and explicit lock order; deferred APIs remain rejected. | Sol / high. |
| **CONC.4c — Shared-stack safety policy** | Enforce the restricted profile or qualify common byte/metadata transactions. | Q12 covers every generated/helper/alias route. | Astra / high for contract; Sol / high for implementation. |
| **CONC.5 — Enable a bounded two-thread profile** | After MEM.4 and prior gates, allow two guest threads for the qualified scalar/API profile. Keep explicit unsupported diagnostics. | Integrated evidence for all admitted paths; no new implicit guarantees. | Astra / high for enablement review; Sol / high for implementation. |
| **CONC.6 — Measure and specialize** | Q13–Q14; select lease budgets, native classes or retirement scaling only where measurements justify them. | Reproducible costs and unchanged correctness gates. | Sol / high; Astra only for new memory-model arguments. |

**Next bounded task:** CONC.2a. Its objective is to choose or reject one shared-scalar representation, not enable threading, implement all overlap cases, or build a scheduler. MEM.1a continues in its existing position. CONC.2b follows only after the representation is credible.

Every future task specification should require a focused commit, push, and PR against the appropriate base; return the PR URL, exact commit, verification results, and blockers. Keep work unmerged until reviewed. Normal CI may run when authorized; do not disguise proposed experiments as completed work. If new execution or publication restrictions apply to a later task, report the conflict explicitly instead of bypassing checks.

## 12. Publication and completion record

**Source-observed.** The active Forge CI workflow has unfiltered pull-request triggers against main and contains builds/tests. A documentation-only PR therefore starts code execution. [F30] Under the original task constraint, publication was blocked. The user then explicitly removed the no-execution restriction, allowing this documentation PR and its ordinary CI.

The publication scope is this research report and its documentation-index entry only. No compiler/runtime code, tests, dependencies, build configuration, or workflows are changed.

An initial publication attempt was rejected by GitHub repository access control. The user subsequently requested a retry. The publication result, commit, PR URL, and actual CI state are recorded in the accompanying PR and completion message. The research source revision remains the pin above; hosted CI results do not change the evidence classification of the proposed concurrency design.

**Research execution statement:** No Forge or guest code, tests, probes, benchmarks, model-checking runs, or qualification experiments were executed for the source investigation. Read-only shell/file operations used to inspect and package the documentation are not Forge or guest executions. All new experiments in section 9 remain **not run in this task**. Ordinary CI triggered by documentation publication is reported separately and does not qualify concurrent guest execution.

### Memory and Resource Safety review

This report traces process-owned backing, short scalar borrows, invocation/thread references, callback lifetimes, heap removal/reuse, stack metadata, and teardown. The current managed admission/lifetime rules explain the observed short pointer borrow; no current supported-contract memory defect is claimed from removing an admission restriction hypothetically. Proposed concurrency requires explicit authority through the actual access, retained storage through completion, incarnation-safe reuse, and independent coordination of execution metadata. The supporting evidence is source inspection and paper schedules, not sanitizer or runtime results.

**Decision requested:** accept the bounded MEM interface requirements and the qualification direction; leave detailed lowering, lease implementation, shared-stack support, and broader Windows lifecycle support gated on the evidence above.

