# Guest execution state and control transitions

## Status and recommendation

**EXEC.1 — architectural investigation and proposed contracts.** This report changes no runtime, compiler, ABI, admission rule, or supported guest behavior. It specifies what memory and threading work must preserve when execution crosses a boundary. Exception dispatch, nonlocal transfers, stack switching, arbitrary suspension, and guest-context editing remain future consumers.

- **Audited `main`:** [`95d6f5c0fc717566e6a77042f34450d3e3f09b63`](https://github.com/RecastIR/forge/commit/95d6f5c0fc717566e6a77042f34450d3e3f09b63), resolved on December 5, 2026. This includes MEM.1a and CONC.1. The intervening changes since their implementation baseline, `cf96dde`, are documentation changes.
- **Inputs:** [guest memory specification](../guest-memory-architecture.md), [CONC.1](concurrent-guest-execution-research.md), [program architecture](../program-architecture.md), [runtime architecture](../runtime-architecture.md), and the code and test assertions in the [source ledger](#source-ledger).
- **Evidence:** source and documentation inspection. Existing tests are cited for their assertions, not represented as rerun observations. Every experiment in the [qualification plan](#10-qualification-plan) is **not run in EXEC.1**. Documentation checks and ordinary publication CI are reported separately in the PR.
- **Sequence preserved:** MEM.1b experiments → MEM.2a foundation → MEM.2b access/VM semantics → MEM.3 stacks → MEM.4 recovery/startup. CONC.2a retains responsibility for shared-memory LLVM qualification. No EXEC recommendation makes concurrency or a full context engine a prerequisite for these MEM milestones.

**Recommendation (Proposed): retain native calls and the existing mixed state representation, adding explicit materialization and ownership contracts at selected transitions.** Forge already has persistent managed GPR storage. It should not add an unused full CPU-context ABI or spill all guest state after every instruction. The immediate requirements are instruction/effect attribution, bounded native-pointer lifetimes, identifiable stack/frame ownership, typed terminal propagation, and a precise distinction between relinquishing memory authority and capturing a resumable guest context.

The answer to CONC's central question is:

> A memory-quiescence acknowledgment must establish that the execution chain cannot perform another access under its old authority, that admitted effects and metadata updates are published, and that no unfinished operation can later use an expired borrow. It need not expose every guest register. Stronger capture is needed when a consumer inspects or changes guest state, dispatches a guest handler, abandons native continuations, or resumes through a different continuation.

This distinction is conditional on preserving the still-live native continuation and forbidding external guest-context edits during a memory-only pause. It is not a Windows thread-suspension contract.

### Evidence and decision labels

| Label | Meaning |
| --- | --- |
| **Established input** | An accepted requirement in the merged MEM specification. Its owning document remains authoritative. |
| **Source-observed** | Inspected implementation or test assertion at the audit SHA; no new execution result implied. |
| **Documented** | An upstream contract at the version/revision in the external ledger. |
| **Derived** | A conclusion from stated source facts or assumptions. |
| **Proposed** | An EXEC recommendation, awaiting review. |
| **Needs evidence / Deferred** | A capability or choice requiring a later consumer and qualification. |

CONC.1's detailed mechanisms remain proposals. In particular, this report does not select its lease duration, rendezvous implementation, carrier model, event protocol, or shared-stack policy. MEM's accepted authority/lifetime distinction, revocation-completion rule, sealed-image contract, and stack-incarnation requirements are preserved. [M1], [M2]

## 1. Current-source audit

### 1.1 What exists, and where it is authoritative

All implementation statements in this section are **Source-observed**. Persistent storage means owned native storage with a defined lifetime; it does not mean that every field is a coherent architectural snapshot at every host instruction.

| State or identity | Current representation and owner | Coherence or support boundary | Evidence |
| --- | --- | --- | --- |
| Managed process occurrence | `forge_rt_process` owns one `LoadedProcess`; it owns Windows state and `ProcessImage` at stable addresses. Core borrows those views. | `READY → RUNNING` admits one run; concurrent run/close is rejected. Releasing the lifecycle mutex does not release this semantic pin. | [S01], [S02] |
| Guest thread | Nonrecycled thread token indexes `Thread` in the core instance; the record holds last error and its active invocation. | Primary-thread dynamic TLS values currently reside in `WindowsProcessState::tls.primary`. They are not a general multiple-thread state implementation. | [S03], [S04], [S05] |
| Invocation and host routing | An outer entry mints a nonrecycled invocation token. `executingInvocation` is native TLS; `Thread::parent` preserves its predecessor. | Managed/current-invocation and stack access checks require the correct instance, thread, invocation and native routing. Lower-level nonstack checked copies have their own token contract. Native TLS is not the guest thread identity itself. | [S03], [S06], [S13] |
| Callback identity | Generated dispatcher, live native activation, protected callback return slot, and callback ceiling. `callbackInvocation` temporarily identifies the same active invocation. | A synchronous callback does **not** mint a new runtime invocation token or guest thread. There is no standalone runtime callback-ID record yet. | [S03], [S09], [S17] |
| GPRs, including RSP | `forge_rt_execution::registers[16]`, owned by the managed execution record; generated operations use typed loads/stores to its slots. Legacy function entries use an activation-owned LLVM context instead. | The arrays are real, but some entry bits are unavailable or opaque under the entry contract. Optimization may retain values in native registers between required observations. A field's existence does not make arbitrary asynchronous reads legal. | [S07], [S08], [S10] |
| GPR origins and definedness | `registerMarks[16]` plus stack byte marks; compiler dataflow tracks which bits may be consumed. Incoming nonvolatile bytes can carry opaque origin identities. | Equal backing bits do not imply equal origins. `freeze` gives stable opaque backing bits, not permission to expose them as concrete guest values. Compiler definition masks are not a complete public context-validity mask. | [S08], [S10], [S11] |
| Arithmetic flags | Six slots for CF/PF/AF/ZF/SF/OF, but body computation uses LLVM values and PHIs; `storeFlags` and generated flag reloads transfer state at supported guest call/tail/return boundaries. | Failure returns do not universally flush these values. Slots can reflect an earlier boundary. There is no complete RFLAGS register or QEMU-style runtime deferred-flag recipe. | [S08], [S10], [S12] |
| Direction flag | Separate `directionFlag` storage, initialized clear on external entry and used by supported string lowering. | This is a supported flag, not evidence of a complete x86 control/status context. | [S08], [S10] |
| SIMD, x87, MXCSR and FP status/control | No complete representation in this execution record or audited lowering. | Host ARM FP registers/status cannot substitute for missing x86 architectural state. Extending instruction support must define its ownership and service-boundary rules. | [S07], [S10] |
| Guest IP and continuation | Decoded `Step::rva`, recovered call sites/continuations, generated control flow, and guest return VAs in protected slots. | No persistent general RIP and no general optimized-native-PC-to-guest-instruction recovery map. Bounded-call diagnostics encode call RVA and table origin; that is not every fault's actual instruction address. | [S10], [S12], [S14] |
| Guest stack | Managed `ExecutionContext` owns fixed 4 KiB byte/mark arrays; its descriptor is published for the active invocation. | No separate stack-incarnation field yet. Invocation retirement rejects stale tokens even when the fixed VA is reused. MEM.3 introduces explicit stack identity/incarnation. | [S06], [S07], [S15] |
| Guest-frame expectations | Guest return bytes and marks; expected RSP, return target, saved nonvolatile bits/origins and callback limits held by generated activations. | These values are not a runtime-enumerable logical-frame chain. Some survive only in LLVM values/native activation storage. | [S09], [S10], [S11] |
| Memory progress and outcomes | `forge_rt_process_result` carries kind/status/value, fault class, and `{address, access, reason}`. REP STOSQ updates RDI/RCX after each successful qword store. | No generic width, faulting IP, event phase, completed-event record, or continuation capability in the result. REP's register progress does not provide general resumability. | [S07], [S10], [S12], [S20] |

The owned register slots and compiler-held flags make today's implementation a **hybrid**, not an SSA-only machine and not a continuously complete CPU context. The correct question is which values a particular boundary promises to publish. [S07], [S08], [S09], [S10], [S11], [S12]

### 1.2 Entry, calls, returns, and terminal propagation

`ProcessImage::run` enters the managed invocation, invokes the artifact entry, leaves the invocation, and validates the result. The runtime constructs the managed outer stack boundary; the generated entry initializes guest inputs, register origins and flags before calling the selected body. Recovered guest bodies share that execution view. Ordinary guest CALL lowering installs a guest continuation and return protection, calls the translated body natively, and checks its returned success indicator before consuming the guest slot and checking preserved state. A guest RET finishes its body; the caller performs the corresponding slot validation/pop. Guest tail transfers can use LLVM `musttail`. [S02], [S08], [S09], [S10], [S11]

Managed memory/control/ABI failures write a tagged result and return `false`/`void` through generated bodies and adapters. Unsupported execution and native runtime failures have distinct result kinds. `ExitProcess` and related terminal services publish a terminal result; generated pending-result checks prevent the outer guest continuation from running. This is ordinary native return propagation, not host stack unwinding. Legacy function-mode guards can execute `llvm.trap`; recovering such a trap has no cleanup protocol. [S02], [S07], [S12]

`ProcessImage::run` also catches `std::bad_alloc` and other C++ exceptions that reach its trusted artifact-entry boundary, maps them to runtime failure, and then leaves the invocation. This outer fallback does not qualify exceptions through `noexcept` callback/adapter paths, native signals, or nonlocal jumps. No deliberately throwing artifact-entry test was established in the inspected suites. [S02], [S17], [S20]

The outer run retires the stack association and restores invocation routing before publishing completion. The managed wrapper finishes CRT streams for returned/process-exit results, skips that guest-normal cleanup for faults, and closes captured standard descriptors on every completion kind. The loaded occurrence, its result storage and backing can remain owned until close; retained bytes do not confer admission to resume a faulted process. [S01], [S02], [S06], [S23]

### 1.3 Enforced rules versus profile assumptions

| Explicitly enforced | Assumptions and caller obligations that remain necessary |
| --- | --- |
| One managed run; close/run reject `RUNNING`; terminal processes cannot rerun. | Trusted artifact code and descriptors match; supplied storage is stable and satisfies documented disjointness/lifetime requirements. |
| Thread/invocation association, native TLS routing, innermost stack access, protected return slots and callback ceilings. | Supported callbacks are synchronous on the executing host thread. No arbitrary host jump, signal recovery, or asynchronous guest-context editing is supported. |
| Pending-result checks in terminal services and relevant adapters; generated callers propagate terminal outcomes. | Every low-level API is not thereby a universal terminal-admission gate. Generated control propagation remains part of the contract. |
| Checked copies preflight and transfer under the instance mutex; managed scalar borrows are instruction-scoped. | The mutex does not enclose direct generated execution. The single managed chain and synchronous mutations pin resolved scalar backing through the access. |
| Nonrecycled thread/invocation tokens; registration overlap checks; busy detach/destroy rejection. | Low-level embedding hosts must stop new uses and drain calls/invocations before destroying an instance or borrowed descriptor storage. |

These distinctions explain why an unlocked scalar pointer and native-held frame expectations are not demonstrated defects under the current supported profile. They become obligations when concurrency or resumable exceptions are admitted. Existing callback-capable analysis invalidates relevant caller spill facts, and protection-capable managed artifacts use runtime resolution for mutable accesses. EXEC must preserve those boundaries when adding caches or longer scopes. [S01], [S02], [S03], [S04], [S05], [S06], [S13], [S16]

### 1.4 Existing evidence and its limits

| Inspected test/evidence | Assertion relevant to EXEC | What it does not establish |
| --- | --- | --- |
| `tests/integration/test_process.py` and `tests/support/process.cpp` | Baseline/O2 cases cover scalar boundaries and partial REP STOSQ failure; the hook checks earlier stored bytes, an unchanged protected slot, RDI at the failing VA and remaining RCX. | Full fault-context reconstruction or resumption. [S20] |
| `tests/unit/runtime_process.cpp` | Busy run/close, foreign-thread invocation rejection, nested callback stack bounds, terminal callback propagation, unsupported versus runtime-failure classification, no rerun. | Concurrent generated execution or guest exception dispatch. [S21] |
| `tests/integration/test_executable.py` | Lifted initializer nesting/mutation, callback exit/fault, stack/ABI guards, termination callback order and preserved output on nested failure. | Every runtime's unwinder or nonlocal-jump ABI. [S22] |
| `tests/unit/runtime_memory.cpp` | Stale invocation rejection after stack-VA reuse; checked-copy preflight; controlled copy-versus-detach lifetime. | A translated scalar paused with a resolved pointer, or a guest state capture point. [S24] |
| `tests/unit/runtime_dynamic_tls.cpp` | Nested callbacks share primary-thread TLS; foreign native-thread use is rejected. | General guest-thread ownership or foreign-thread callbacks. [S25] |
| `tests/unit/runtime_console_process.cpp` | Captured handles close for returned, exit, execution-fault, unsupported and runtime-failure results; pipe EOF is observable while the process handle remains live. | Abandoned native-frame cleanup. [S23] |

## 2. Execution-state ownership and publication

### 2.1 Ownership model

The diagram is a **Proposed logical decomposition**, preserving current owners where they already exist. It does not prescribe new classes, an exported structure, or a scheduler. The callback frame is currently represented by generated/native state; real guest-thread and stack-incarnation records arrive with their named consumers.

```mermaid
flowchart TD
    P["Process occurrence"] --> A["Address space and backing owners"]
    P --> C["Admitted artifact and code identity"]
    P --> T["Guest thread state"]
    T --> S["Stack context and incarnation"]
    T --> I["Execution and invocation scopes"]
    I --> F["Guest frames and callback boundaries"]
    F --> N["Live native continuation"]
    F --> R["Published guest state when required"]
    I --> Q["Short memory authority"]
    Q --> A
    F --> S
    F --> C
    O["Retained service operation"] --> A
    O --> P
```

An edge retaining an owner keeps storage or identity alive. It does not grant memory permission, callback admission, or a right to execute a continuation. The future thread owns architectural state; a carrier supplies native execution; an invocation scopes entry and cleanup; a callback nests within the same thread when its API says so. Current native TLS is a lookup mechanism for that association. Established inputs: [M1], [M2]. Implementation: [S03], [S06], [S09].

### 2.2 Minimum state by consumer

The categories below describe semantic availability, not a requirement to spill each row continuously. A constant, compiler proof, live LLVM value, or durable record may satisfy a requirement within its declared lifetime.

| State | Must always have an owner or unambiguous meaning while active | Recoverable/materialized at selected boundaries | Future-only or not reconstructable today |
| --- | --- | --- | --- |
| Process/thread/invocation identity | Correct owner and active-chain association. | Publish the scope whose authority is being relinquished; preserve nested parent association. | Migration/foreign-thread attachment and independent thread completion are deferred. |
| Code and instruction identity | Admitted artifact and generated path determine execution. | Fault attribution needs actual instruction RVA plus image/code identity; resumption needs an admitted continuation identity. | No general native-PC map or arbitrary RIP restoration today. |
| GPR values and availability | Values and origins required by supported instructions; no invented concrete input. | Handler-visible, inspected or edited registers must be captured with validity/origin information. | Full Windows context, including unsupported state, is unavailable. |
| Flags | Compiler preserves defined flags needed by supported execution. | Capture required flags or a qualified reconstruction recipe before leaving their live computation; distinguish undefined from known. | Failure paths currently do not publish a coherent full flag snapshot. |
| SIMD/FP state | No new claim beyond the supported instruction profile. | Add explicit register/control/status ownership when an instruction or ABI consumer needs it. | Complete x87/SIMD/MXCSR capture and restoration are absent. |
| Stack identity/RSP/frame | Live stack owner, bounds and protected continuation association. | MEM.3 names stack incarnation and frame retirement; callbacks and future saved continuations bind to it. | Arbitrary switching, fibers and resurrecting retired frames are unsupported. |
| Memory-operation progress | The executing instruction's effects have a defined order. | A transition inside an instruction must name the completed phase and pending effects; terminal diagnostics need only the promised effect description. | General restart records do not exist. REP RDI/RCX progress is one current special case. |
| Native pointer/authority | Every pointer has a bounded proof/borrow scope; ownership is distinct. | Quiescence/call-out ends expired scopes; reacquisition derives fresh pointers. | Leases, concurrent revocation and external operation completion are deferred. |
| Protected returns and origins | Stack safety metadata remains associated with its bytes and active frame. | Normal retirement or future abandonment removes only the abandoned protection; surviving origins remain valid. | Runtime-enumerable frame cleanup and shared metadata protocols are not present. |
| Native temporaries and continuation | Live generated/native activation owns local values and its return path. | A memory-only pause may retain them; a transfer that destroys the activation must first migrate everything its destination needs. | A host register dump cannot identify all guest values, origins, or pending effects. |
| Terminal/fault outcome | One coherent classified outcome prevents success continuation. | Retain sufficient immutable diagnostic data before retiring its source scope. | A terminal result is not an exception-dispatch or resumption token. |

**Proposed:** each materialization boundary declares its consumer, state subset, validity, effect phase, and allowed subsequent operations. “Context captured” must never be a boolean that silently means both diagnostic visibility and permission to edit/restart execution. No structure is added just to reserve fields for future Windows APIs.

## 3. Four different execution-point categories

| Category | Coherent and observable state | What may remain in progress | Inspection and resumption | Revalidation and current boundary |
| --- | --- | --- | --- | --- |
| **Memory quiescence** | Prior admitted effects and associated metadata are published; the named scope and all parked outer scopes have relinquished relevant authority. | Native activation, private computation and retained service/owner records may remain. No unfinished access may later consume an expired pointer; an explicitly saved instruction phase is possible only if qualified. | Can observe the quiescence record, not infer a full guest context. Same native continuation may resume with guest state unedited. | Reacquire authority; invalidate/revalidate dependent caches/proofs and resolve pointers again. No general cooperative protocol exists today. Current service boundaries supply places to add it. |
| **Cooperative guest safe point** | A compiler-selected guest boundary with a declared logical instruction/continuation, effect phase and recoverable guest-state subset. | Retained native frames and owned external operations may remain. Pending effects must be described, not hidden between publication and acknowledgment. | Inspection is limited to the published subset. Same-continuation resume is simplest. Writable context or alternate-continuation resume requires additional admission/reload rules. | Validate ownership, stack/code identity and all assumptions affected by permitted edits. No general safe-point/context API exists today. This is stronger than memory-only quiescence. |
| **Synchronous fault point** | Fault identity and instruction-specific committed effects; only state actually captured or reconstructable is usable. | Earlier instructions' effects, completed REP iterations, or other explicitly specified partial effects can remain. Native callers/services may still be live. | Current managed failures are terminal diagnostics and ordinary return propagation. Future handler entry/retry requires a qualified state/effect boundary. | A handler's mutations invalidate old pointer/proof authority. A fault does not automatically relinquish every outer scope. Unknown host failures cannot be promoted to guest faults. |
| **Arbitrary native interruption** | Host PC/registers and native memory at an arbitrary point; no general guest coherence guarantee. | Accesses, locks, byte/mark publication, call-frame setup, native library work, and deferred guest computation may be incomplete. | Current profile supports neither guest inspection/editing nor guest resumption from this snapshot. OS-transparent suspension/resumption of an unchanged native thread is not a Forge acknowledgment. | Cannot authorize mutation/reclamation while stopped. Future asynchronous support needs native-PC recovery, signal-safe handoff, ownership/lock discipline and instruction-phase proof. |

These categories are contracts, not necessarily four different instructions. One selected poll could satisfy both the first and second contracts if it explicitly publishes the stronger state. A terminal checked fault can satisfy neither quiescence nor a resumable safe point until its owners finish cleanup.

### Minimum publication for memory quiescence

**Proposed, refining CONC.1's boundary:** publish the execution/authority scope identity and admission epoch or equivalent protocol state; that no old authority remains in the active or parked chain; completion of admitted data and safety-metadata effects under the chosen ordering; and a resume/stop disposition. Keep any continuation/progress data with its owning activation. The coordinator does not need to read every GPR to wait for old authority to drain.

This requires an actual ordered handoff, not merely a reader count reaching zero. The acknowledgment must occur after relevant generated/helper effects, and new admission must observe the mutation publication. Exact synchronization and LLVM helper effects remain CONC.3 and CONC.2a work. No particular mutex, atomic order, epoch type or public ABI is selected here. [M1], [M2]

Initially use completed-instruction boundaries. To park inside REP or another expanded instruction, the compiler must first finish an admitted event, publish its progress and safety metadata, and identify the exact pending event. Do not park between a store and the metadata update required to make that store coherent. If a target incarnation must remain fixed for an unfinished instruction, the mutation must wait for it to finish, or the instruction must use an explicitly qualified abandonment/restart rule; reacquiring a reused VA alone is insufficient.

Stronger capture becomes necessary when execution will not return to the same live native continuation, when another consumer may edit guest-visible registers/flags, or when guest code must inspect an exception context. Publication then includes everything that consumer can observe and everything needed to continue. Debug information, host unwind information, and a host register snapshot are useful inputs but do not supply that contract. [U01], [U02], [U03], [U04]

## 4. Fault attribution and instruction effects

### 4.1 Fault information is not a resumption token

MEM already requires instruction attribution and instruction-specific progress when a consumer needs a versioned extension. **Proposed EXEC refinement:** a fault/effect boundary must be able to express the following information. Constants and static tables are acceptable; this is not a proposed per-access allocation or public structure. [M1]

| Information | Required meaning |
| --- | --- |
| Instruction identity | Admitted image/code identity, selected guest base and instruction RVA; distinguish the responsible instruction from a caller, proof site, table origin, or native helper address. |
| Access | Requested effective start VA, first failing VA where applicable, actual event width and read/write/execute intent. Non-memory faults have no invented data address. Retain the overflow convention of the current checked interface. |
| Classification | Architectural condition, execution-safety refusal, unsupported case, runtime misuse/resource failure, or genuine host failure. An API error remains subject to that service's return/error contract. |
| Effect boundary | Which earlier instructions and events have completed; phase within the current instruction where relevant; pending register/flag/metadata updates. A terminal case may state that continuation is unavailable rather than promise reconstructible pre-state. |
| Progress | Instruction-specific count/index/lane/phase or equivalent evidence sufficient to prevent accidental replay when internal retry is supported. A single generic “bytes completed” is not adequate for every instruction. |
| Ownership | Process/thread/invocation and stack/frame association; authoritative target/backing identity if an unfinished instruction must retain it. Native pointers do not become durable fault payload. |
| Continuation capability | Terminal-only, qualified retry of an uncommitted event, continuation after a completed event, or later admitted guest dispatch. Default is terminal-only. |

The current persistent fault lacks general IP and width even though scalar helpers receive width. Its bounded-call annotation identifies a call/proof origin. Preserve that useful evidence alongside a future actual instruction identity rather than silently changing what the old field means. `forge_rt_process_result` has no trailing-extension contract; adding fields in place would change the existing ABI. An actual diagnostic or restart consumer must select a compatible descriptor/entry-point extension. [S07], [S12]

### 4.2 Representative effect boundaries

These are **Source-observed** lowering sequences with **Proposed** obligations for extensions. They are deliberately not a complete ISA fault catalogue.

| Instruction or transition | Observed current sequence | Rule for retry, fault attribution, or later resumption |
| --- | --- | --- |
| Successful store, then faulting load | Each operation follows its checked path; later failure returns a tagged outcome. | The store remains. The fault belongs to the load, and later instructions do not execute. Capturing a context must not roll back earlier guest memory. |
| Scalar crossing rows/backings | Current scalar path requires one contiguous interval. A missing/denied byte faults at the first failing byte; an entirely accessible cross-row request is unsupported before data transfer. | MEM.2b's proposed crossing-load support preserves width, little-endian value and fault order. A segment plan does not authorize an over-wide host load or a pointer fabricated across separate backings. Crossing stores/RMW need their own established effect rules. |
| Unlocked memory RMW | Resolve/check, load, arithmetic, store. | Keep one target-incarnation/authority obligation across the admitted instruction; read/write are not automatically one indivisible event. If a later phase can transition, preserve its loaded value and phase or decline resumption. Never recompute by repeating a committed write. |
| Aligned memory XCHG / LOCK CMPXCHG | Explicit write-intent checks and supported SC atomic lowering; unqualified alignment cases report unsupported. | After the atomic operation completes, publish its specified register/flag effects exactly once, including an unsuccessful CMPXCHG comparison. A failed native exclusive attempt is different from an architecturally failed comparison. Native retry progress and shared-event representation remain CONC.2a work. |
| REP STOSQ | Each qword is checked/stored; then RDI advances according to DF and RCX decreases. A later fault leaves earlier iterations and those progress registers. | Resume only at a proven iteration/effect phase. Re-entering the original loop with its original count would replay stores. Zero-count execution must retain its no-access behavior. |
| PUSH and LEAVE | PUSH writes guest RSP before its checked store; LEAVE assigns RBP to RSP before its checked saved-value load. | Today's terminal contract does not promise an architectural restart snapshot. A resumable form needs pre-state or a qualified commit/restore phase. This is a future support requirement, not a demonstrated defect today. |
| Stack write and CALL/RET | Generated code updates bytes, origins, return protection and RSP in several host operations; stack stores can update marks before the data store. CALL also crosses native control flow. | No arbitrary host PC between these operations is automatically a coherent frame boundary. MEM.3 must identify which logical frame is installed, retired or abandoned. |
| Service checked copy | Whole-range preflight, then transfer and marks under the instance mutex. | Its all-or-nothing checked-transfer rule does not define guest instruction transactions. Multi-chunk services may already have committed earlier output or host effects when a later step fails. |

Sources: scalar and frame operations [S10], [S11], [S12], [S13], checked transfer [S13], existing partial-store and boundary assertions [S20]. Intel's REP description independently preserves iteration progress and specifies opcode-specific flag behavior for other repeated string forms. Those other forms are examples for later qualification, not newly supported instructions. [U10]

**Established input:** an effectful guard-growth or mapping transition must revalidate before continuing. **Proposed:** preserve guest addresses, required values, instruction identity and phase across that transition; end raw pointers/proofs before the mutation. Re-resolve the pending event against new permissions. Never reuse a pointer merely because its storage stayed alive, and never retarget an unfinished event to a replacement allocation at the same VA. If the pending phase cannot be reconstructed, terminate with the declared outcome rather than guess. [M1], [M2]

### 4.3 Four failure domains

| Domain | Present representation / boundary | Possible future guest delivery |
| --- | --- | --- |
| **Guest architectural condition** | An unmapped or denied admitted data access currently produces a terminal managed execution fault; current payload is not a Windows exception record. Other synchronous instruction faults need their own admitted semantics. | A qualified condition may become a Windows guest exception after precise state/effect capture and an exception dispatcher exist. Service errors follow the API's specified delivery, not automatic exception conversion. |
| **Forge execution-safety refusal** | Protected return overwrite, opaque-origin misuse, ABI restoration failure, callback ceiling or admitted-target violation. Current fault kinds/statuses can share the broad execution-fault envelope with memory faults. | Do not relabel these as Windows access violations. They remain terminal in the supported safety profile unless an explicit future compatibility policy changes the rule. |
| **Unsupported execution** | Unadmitted semantic/access/callback form has a tagged unsupported result; unsupported input can also be rejected during recovery/lifting. | Not a guest exception and not successful exit. A later feature may implement the missing case, but a guest handler cannot authorize it by changing RIP. |
| **Runtime or genuine host failure** | Invalid runtime association and resource/internal errors have runtime statuses; an unexpected host signal/crash is outside guest-fault recovery. A bounded outer C++ catch exists as described above. | Convert only a condition with an explicit guest policy and sufficient provenance. A native fault in the runtime/libc or an unclassified generated host operation must not be fabricated into a guest access fault. |

The current result ABI does not fully separate architectural and safety reasons into different top-level kinds. Preserve existing diagnostic meanings and make any finer distinction explicit in a future consumer. A host SIGSEGV address alone does not prove the guest instruction, failing guest VA, access width, committed effects, or whether a runtime bug occurred. [S07], [S12], [S13]

## 5. Guest frames, native frames, and nonlocal control

### 5.1 Two related frame systems

The diagram shows **logical associations before optimization**, not a one-to-one native stack layout. Ordinary recovered calls emit native calls, internal bodies can be inlined by O2, and `musttail` deliberately removes an extra native activation. [S10], [S19]

```mermaid
flowchart TD
    subgraph G["Guest stack and control"]
        G0["Outer synthetic boundary"] --> G1["Guest CALL return slot"]
        G1 --> G2["Protected callback return"]
        G2 --> G3["Callback guest calls"]
    end
    subgraph N["Native execution"]
        N0["Managed entry adapter"] --> N1["Translated caller and callee"]
        N1 --> N2["Host service activation"]
        N2 --> N3["Dispatcher and callback body"]
    end
    N0 -. validates .-> G0
    N1 -. owns expectations .-> G1
    N3 -. owns expectations .-> G2
    N3 -. executes .-> G3
```

| Object | Meaning and limits |
| --- | --- |
| Guest stack contents | Windows-layout values, guest return VAs and saved register bytes. Forge's marks separately constrain which bytes are concrete or protected. |
| Native call frame | Host ABI return state, spills and compiler temporaries; may own expected guest frame values and service cleanup. It can differ in size, count and lifetime from guest frames. |
| Recovered function boundary | Compiler evidence for reachable code, targets and ABI proofs. It is not automatically a live-frame record or an exception-handler entry. |
| Guest unwind metadata | PE function tables and unwind descriptions support recovery/admission. They describe guest prolog/epilog/stack behavior. Reachable handler-bearing functions are currently rejected for executable generation. |
| Protected return slot | Forge execution-safety state tied to guest bytes and their frame; a callback's synthetic marker is not an ordinary guest code address. |
| Saved-register origin | Evidence that the original incoming bytes were restored. Unwind codes naming a save location do not replace origin validation. |
| Guest continuation | A recovered, admitted control destination and required state. A native return address is an implementation continuation, not a guest VA that can be stored or selected by guest code. |

Sources: [S08], [S09], [S10], [S11], [S12], [S14], [S18].

### 5.2 Reconstruction, dispatch, and cleanup are separate operations

**Documented:** Windows x64 exception processing starts with a guest context and uses RIP, `RUNTIME_FUNCTION` tables, unwind descriptions and prolog/epilog position to reconstruct caller state. Language handlers/filters and cleanup have additional semantics and data. `RtlVirtualUnwind` and `RtlUnwindEx` serve different roles; recovering caller registers does not by itself execute language cleanup or choose a handler. [U05], [U06], [U07]

**Derived:** a Forge guest walker must operate on guest code/stack coordinates even when native frames are inlined or have different geometry. It must also preserve Forge's return/origin rules. A native Darwin unwinder can help release qualified native frames, but cannot automatically interpret guest Windows handler metadata or execute guest destructors. Guest handler entry might need a still-live guest establisher frame while a native bridge retains or rearranges its own frames. This needs a deliberate bridge contract, not just enabling LLVM `invoke`. [U02], [U05], [U06], [U07]

Even reconstructing nonvolatile machine state is not the entire cleanup problem. Microsoft's ABI notes that FPCSR/nonvolatile MXCSR changes can require finalizers; static unwind descriptors do not encode every such restoration. Forge currently lacks that guest FP state. A later consumer must define it explicitly rather than inheriting host ARM FP behavior. [U08]

### 5.3 Future behaviors used to test the contract

Every capability in this table is **Deferred**. Required mechanisms are **Proposed**, with qualification still needed.

| Future behavior | Required mechanism | Ownership consequences and present boundary |
| --- | --- | --- |
| Unwind several guest frames | Capture an admitted guest fault context; walk guest unwind metadata; run the chosen language dispatch/cleanup protocol; coordinate with native activations through explicit bridges. | Identify abandoned versus surviving frames; retain handler-visible stack/code; retire abandoned return protections, borrows and callback scopes once. Existing ordinary failure propagation does not perform guest unwind. |
| `setjmp`/`longjmp` from a particular CRT/toolchain | Qualify the exact guest buffer, saved state, frame identity, return-twice behavior, unwind policy and legal destination lifetime. Re-enter an admitted continuation through a bridge. | Saved state cannot outlive its destination frame/stack/code. Native `jmp_buf` is not a guest buffer. A jump that crosses native services must settle their obligations or remain unsupported. |
| Fault inside nested callback | Preserve the faulting callback's instruction/context and nested ownership; decide whether dispatch stays inside the callback or crosses its host boundary. | Current tagged result stops callback/service/outer guest execution via returns. Future handler execution must not restore outer state over callback effects or hide retained outer authority. |
| Nonlocal transfer across a guest/native boundary | Adapter-specific permission and a cleanup-capable boundary; distinguish valid guest behavior from a runtime's expressly forbidden jump. | A native service might own locks, temporary buffers, iterator state or irrevocable host effects. It cannot simply disappear. Reject unqualified crossings; do not promise arbitrary callback escape. |
| Guest stack switching or fibers | Separate thread identity from stack context; capture current continuation and state; establish destination stack bounds/incarnation and guest TIB view. | Retain suspended stack/frame metadata while needed, release old authority, and synchronize native continuation strategy. Changing guest RSP alone does not switch the native stack. |
| Resume after stack/code retirement | Validate saved stack/frame/code identity against live admission before consuming any pointer or return destination. | Retained backing alone does not revive retired execution. Reject stale continuations even if VA and bytes happen to match; never jump to an old native address. |

### 5.4 Nonlocal-jump names do not specify one ABI

Microsoft documents x64 `setjmp`/`longjmp` state and its unwinding extension, while also prohibiting `longjmp` from callbacks invoked directly or indirectly by Windows and jumps to a saving function that already returned. Portable C++ and Microsoft extension rules differ. A cross-callback negative case can therefore be the correct outcome, not a missing Windows feature. [U08], [U09]

GCC explicitly distinguishes its builtins from libc `setjmp`/`longjmp`. Its builtin buffer and allowed call patterns are different; a Forge adapter cannot infer their meaning from a familiar name. The upstream MinGW-w64 v10.0.0 x64 header includes frame/RIP/RSP, nonvolatile GPR, XMM6–15 and FP-control fields, with paths selected by SEH/UCRT/header configuration. Forge's Debian package and actual CRT provider must be pinned and compared before supporting any variant; upstream header inspection does not establish Debian patch parity or cleanup behavior. [U11], [U12], [S26]

### 5.5 Preserve native calls until evidence requires more

**Proposed:** retain native calls for normal execution, synchronous callbacks and terminal result propagation. Add logical frame/transition records when MEM.3 or a real exception/nonlocal consumer requires cleanup independent of an ordinary return. Selected resumption points may use explicit entry thunks or result propagation to a native bridge, without routing every guest instruction through a dispatcher.

A larger dispatcher/continuation engine should be evaluated if a required profile needs arbitrary admitted mid-function re-entry, native-frame abandonment across many boundaries, carrier/stack migration, or guest recursion that cannot fit a qualified native-stack budget. Compare an explicit bridge prototype with a small dispatcher prototype using the same guest cases, baseline/O2 semantics, cleanup observations, code size and cost measurements. No performance winner is claimed here. A single terminal fault or today's fixed 4 KiB stack does not justify a rewrite.

## 6. Host services and nested callbacks

### 6.1 Transition contract

The chain below keeps one logical guest thread for a synchronous same-thread callback. **Current** facts come from the cited implementation; additional authority/materialization requirements are **Proposed** refinements of MEM's accepted call boundary. [M1], [S03], [S09], [S10], [S17]

| Phase | State published or retained | Authority, mutation and completion rule |
| --- | --- | --- |
| **Guest → host service** | Publish the service's guest ABI inputs, relevant stack/frame coordinates, process/thread/invocation association, and admitted callback dispatch evidence. Current lowering passes ABI arguments, instance/thread and required dispatcher evidence; runtime association and shared/generated frame state supply the remaining ownership context. It does not publish a complete fault context. | End short borrows and affected proof/cache scopes before a mutation/callback/blocking-capable call. Service effects belong in the existing catalogue; an unknown summary is conservative. Release low-level map/event locks before guest re-entry. |
| **Host service prepares callback** | Retain process/thread/code/stack owners and guest-valued callback registration/arguments. Current `_initterm` reads each table slot separately through checked memory. Termination cleanup pops a registration before dispatch. | Complete each checked borrow before callback. Retained references may preserve ownership but grant no old mapping authority. Validate lifecycle and target evidence immediately before entry. |
| **Enter nested guest callback** | Current dispatcher reuses the invocation/thread, sets callback routing TLS, and builds a protected nested frame. The thunk retains service RSP, callback RSP, caller marks and saved nonvolatile expectations in its native activation. | Future scope admits fresh authority over the current mapping view. Re-entry never inherits a raw native data pointer from the parked outer scope. Respect the innermost callback ceiling and exact supported guest signature. |
| **Callback executes** | Same guest TLS/last-error identity, process memory and guest stack; nested calls form their own protected frames. | Callback may mutate accessible guest memory and use admitted services, including permitted protection changes. Writes/last-error/TLS effects are retained according to API semantics. It may not overwrite protected returns, access unadmitted outer-frame arguments, or alter sealed code. |
| **Normal callback → host continuation** | Validate callback RSP/return marker and nonvolatile restoration; retire callback protection; restore caller origin interpretation and service RSP; restore callback-routing TLS. | End callback authority. Preserve guest-visible callback effects. The service rechecks the pending result before iterating or continuing; any guest-memory access uses fresh checked resolution. |
| **Host continuation → outer guest** | Marshal the service result and apply guest ABI clobber/definedness rules. A CALL continuation validates/pops its return slot; an import tail transfer returns through the original frame's owner. Continue through the admitted native path. | Reacquire memory authority and revalidate affected assumptions before new guest accesses. A retained owner or unchanged numeric pointer does not suffice. |
| **Callback fault or terminal exit** | Preserve the nested tagged result; callback/service loops stop; generated outer callers propagate it. Current normal guest pop/restoration can be bypassed because the whole chain terminates. | Ordinary native returns still restore routing and service bookkeeping, and the outer runner leaves the invocation. Do not resume the outer guest or call success cleanup after a nested failure. Later nonlocal cleanup requires the abandonment contract below. |

The current callback frame is below the service's guest RSP on the same fixed stack. Its opaque return and bounded home area are different from a guest CALL's readable PE continuation. Current normal restoration restores only the specified ABI/frame state, not an old snapshot of guest memory, TLS or last error. A future writable-context feature must explicitly invalidate compiler facts affected by any allowed edits. [S09], [S10], [S11], [S17], [S25]

### 6.2 Blocking and retained operations

`Sleep` releases the instance lock before the native wait and implements no general quiescence acknowledgment. `WriteFile` stages input into host-owned chunks before native I/O and performs checked count write-back later; managed occurrence ownership keeps its descriptors alive. These are useful existing ownership patterns, not proof of a future revocation protocol. [S27]

**Proposed:** a blocking operation can retain process/thread/object/backing owners and owned input, but cannot retain ordinary guest access authority while waiting for a callback or mutation that requires its release. Separate a retained destination identity from current permission to write it. A later completion must use the API's declared target/retirement policy, not rediscover a replacement allocation by VA. On wakeup, observe terminal/cancellation state before reacquiring authority or entering guest code. No generic rule rolls back host I/O that already completed. [M1], [M2]

### 6.3 Foreign-thread callbacks and lifecycle serialization

Callbacks arriving on another host thread are **Deferred**. Each future adapter must choose attach a new admitted guest-thread identity, queue to an eligible existing thread, or reject the registration/mode before delivery. It must own a reference through completion, establish TEB/TLS/FP and stack state appropriate to that API, consult process/module shutdown admission, and prevent two carriers from sharing one mutable context. Current foreign-thread rejection must remain until this exists. [S03], [S21], [S25]. Proposal informed by [M2].

Low-level mutex release must not remove semantic lifecycle ordering. Today's `RUNNING` pin survives lifecycle-mutex release; termination cleanup's logical depth/budget survives its unlocked callback. Future DLL initialization/detach must likewise retain a logical owner and phase with explicit same-thread re-entry rules while releasing map/event/registry locks. A contender must relinquish authority before waiting for that lifecycle gate. A callback cannot wait for initialization whose completion is excluded by its own gate ownership. CONC.1 owns the broader proposed module lifecycle; EXEC adds no loader implementation. [S01], [S17], [M2]

## 7. Cleanup and continuation admission

### 7.1 Transition matrix

| Transition | Retained state | Retired obligations / propagation | Admission and support boundary |
| --- | --- | --- | --- |
| **Normal guest return** | Caller native continuation and surviving guest frame/stack state; returned values/effects. | Validate/pop the matching guest return slot, retire its protection, check nonvolatile bits/origins, end callee scopes. Outermost leave removes stack registration and restores invocation TLS. | Supported. Released ordinary return bytes retain data with concrete marks; callback return protection is cleared according to its special contract. |
| **Guest fault** | Classified diagnostic and completed effects; process storage may remain until close. A future dispatchable fault also needs qualified context/progress and handler-visible frame owners. | Current tagged propagation stops guest execution, returns through adapters, leaves invocation, closes captured descriptors; normal guest/CRT cleanup is not automatically run. | Supported as terminal outcome. Retained storage is not admission to resume. |
| **Unsupported execution** | Unsupported kind/status and any meaningful provenance; preserve earlier effects. | Propagate without converting to success or a guest exception; retire active invocation through the ordinary outer path. | Supported terminal classification; missing behavior remains unadmitted. |
| **Process exit / future thread exit** | Exit result and state needed by declared cleanup/completion consumers. | Current process exit propagates through returns, leaves invocation, finishes supported stream cleanup and closes descriptors. Future thread exit must close execution admission, drain authority and resolve owned operations before completion. | Current one-shot process exit is supported. Thread completion, reaping and object destruction remain separate deferred transitions. |
| **Callback failure** | Innermost failure/terminal outcome and earlier callback effects. | Stop all enclosing callback iteration; restore native routing and service bookkeeping on return; abandon normal guest-pop restoration because the execution chain terminates. | Current support is terminal propagation. Handler recovery/nonlocal callback escape is unqualified. |
| **Cooperative memory pause** | Same live native continuation, compiler-held values, declared progress and lifetime owners. | Publish completed effects; end relevant authority/borrows/proofs in the entire parked chain. | Deferred protocol. The pause does not permit register editing or changed-RIP entry. |
| **Future guest unwind/nonlocal jump** | Destination context, surviving frames, handler-visible data, explicitly retained external operations. | Enumerate crossed frames and retire their authority, callback records/routing, protected slots, temporary origins and service obligations once; execute only cleanup required by the chosen guest/runtime semantics. | Deferred. Native `longjmp` alone supplies none of this ownership proof. |
| **Resume same native continuation** | Untouched live native frame and its declared state. | Reacquire authority; discard stale native-pointer derivations; re-resolve affected guest accesses. No committed event is replayed. | Only ordinary synchronous return exists today. Cooperative resume needs qualification. |
| **Resume changed guest context** | Complete consumer-required guest state, validity/origins, effect phase and an admitted destination. | Reload/recompute every affected compiler-held value and proof; settle abandoned frames before transfer. | Deferred. Arbitrary guest RIP is never an unchecked native target. |
| **Close/reclaim** | Any explicitly retained external references still owning storage. | Stop admission and drain users; remove runtime borrows before freeing descriptors/bytes; reset safety metadata before storage or VA reuse under a new incarnation. | Current close rejects RUNNING and retires the loaded occurrence. Asynchronous drain and retained-operation protocols are deferred. |

Current anchors: [S01], [S02], [S06], [S09], [S11], [S12], [S17]. The future authority/retirement distinction is established in [M1]; concrete mechanisms remain proposals.

### 7.2 Correct cleanup when return paths are bypassed

**Proposed future invariant:** every crossable execution boundary owns an explicit cleanup responsibility, and every allowed exit discharges or transfers it exactly once. This can be implemented with scoped records, generated cleanup blocks, a native EH bridge, or propagated outcomes. EXEC does not select the representation before the first nonlocal consumer.

Before allowing a bypass, its implementation must account for:

1. Active and parked memory authority, short backing borrows, and pointer/proof caches. A skipped frame cannot remain counted as an active reader or later resume using old authority.
2. Native locks, staged service buffers, callback registrations and operation completion. Retained operations transfer to an owner that can complete/cancel them without the abandoned frame.
3. Invocation/attachment routing, callback depth and logical lifecycle ownership. A low-level mutex being unlocked does not mean the logical gate is complete.
4. Each abandoned frame's protected return slots, origin expectations and callback ceilings. Remove abandoned protections; do not erase surviving ancestor protection or turn opaque origins into concrete values.
5. Guest-language cleanup required by the selected runtime, separately from Forge's resource cleanup. Unsupported/host failure does not authorize running arbitrary guest destructors.

Current callback TLS restoration, termination-depth decrement and `leaveInvocation` are ordinary control-flow operations; raw host `longjmp` can bypass them. RAII works only on paths that actually execute its destructors under the chosen host control-transfer mechanism. A host catch around artifact entry does not establish this entire protocol. [S02], [S03], [S17], [U02], [U09]

For current terminal execution, individual guest slots may remain marked in retained storage after failure because no guest continuation is admitted and invocation retirement removes access. MEM.3 must not accidentally reuse those marks when a new stack incarnation is created. Future partial unwind, where ancestor frames continue, needs selective retirement rather than either leaking every mark or clearing the whole stack.

### 7.3 Admission of every future continuation

**Proposed:** admission checks must establish all applicable items below before executing a resumed guest instruction:

- The process/thread is still executable, not beyond its cutoff, and the correct carrier/attachment owns the destination invocation.
- The saved stack and destination frame incarnation are live; RSP, bounds, callback ceiling, return protections and origins match the selected continuation kind.
- The artifact/code identity is live and the sealed-image assumptions still hold. A retained code pointer is not permission to execute after retirement.
- The guest destination has compiler-established target evidence and a compatible entry/state contract. Checks cover sequential continuation assumptions as well as indirect target selection.
- Mapping authority is fresh; dependent mapping/permission/backing and safety assumptions are revalidated before use. Raw resolved pointers are discarded. Validation can be lazy per next access or proof, but cannot be skipped because an address is numerically unchanged.
- The saved effect phase permits this continuation. Pending results/flags/marks are committed once, and completed stores are not replayed.
- Any permitted register/context edits invalidate and reload dependent LLVM values and re-establish address facts and saved-state assumptions. Merely writing `registers[]` while optimized values remain live is not a context restore. If an edit invalidates a compiled-in proof or an eliminated path, reject it unless a separately qualified entry or variant has a compatible state contract; reloading slots cannot restore code eliminated by optimization.

An internal resume label at a cooperative point and an externally supplied RIP have different authority. A full Windows-style context API will need an explicit admitted set and diagnostics for destinations the AOT artifact cannot support. Unsupported control transfers must remain unsupported even if the target lies in executable guest memory. [M1]. Current target checks: [S10], [S14], [S16].

## 8. State representation choices

All performance assessments below are **qualitative hypotheses**. The compared approaches are policies for where authoritative state lives and where it becomes observable; none alone solves instruction effects or ownership cleanup.

| Dimension | Persistent explicit guest context | Compiler-held state, selected materialization | Compiler-held state, reconstruction metadata |
| --- | --- | --- | --- |
| Steady-state work | An always-observable context can require frequent stores and ordering constraints. Persistent slots can still be optimized between observation points. | Keeps local state in LLVM/native values; publishes only the subset a transition consumes. | Keeps local state while retaining values/recipes needed at mapped locations; metadata and liveness constraints are not free. |
| Spills/reloads | Potentially many, depending on observation policy and alias effects. | Concentrated at selected boundaries and reload after allowed state changes. | Register pressure/spills may rise to preserve recoverability; reconstruction pays on recovery. |
| Code/metadata size | Context and update code; still needs PC/effect identity. | Materialization blocks, boundary IDs and possibly specialized entry thunks. | PC/location maps, guest-value recipes, logical-frame/inlining and effect-phase information. |
| Supported fault locations | Only locations with coherent pre/post/partial state; having a struct does not define them. | Explicit checked failure edges and declared safe points are natural first locations. | Only locations covered by a complete, optimization-valid map and surviving values; arbitrary PCs remain unqualified. |
| Host calls/callbacks | Shared context makes selected publication straightforward, but outer and nested state still need distinct ownership. | Publish guest ABI inputs and needed frame state; retain outer native activation; reacquire on return. | Must locate values across helper/callback boundaries and distinguish nested activations. |
| Resumption | Feasible at admitted entries if all affected fields are complete and generated assumptions are reloaded. | Natural at existing native continuation; changed-state entry needs explicit thunks/reconstruction. | Potentially broader after reconstruction, but requires an actual restoration and re-entry mechanism. |
| Optimization/inlining | Frequent observation limits motion; truthful effects remain essential. | Preserves optimization within regions whose state is not externally visible. | Optimized duplication, eliminated values, inlined frames and code movement require maintained mappings. |
| Native stack | Ordinary native calls still consume it. | Same; selected bridges may remove some native dependence. | Metadata does not remove native activations or their stack use. |
| Cleanup proof | Easier to locate stored values, but no automatic frame/borrow teardown. | Explicit transition ownership and ordinary tagged returns fit current execution. | Must also recover abandoned-frame ownership; a value-location map is not a cleanup ledger. |

**Proposed choice:** continue the current hybrid: persistent managed GPR/origin storage and owned stack/result state; compiler-held flags/temporaries where legal; explicit materialization at real fault/transition consumers. Keep reconstruction metadata as a later measured alternative for recovery locations that cannot be covered economically by explicit boundaries. Do not build both as competing sources of architectural truth: each boundary identifies which stored fields or reconstruction recipes are authoritative and how edits invalidate the other representation.

### 8.1 Transferable QEMU technique

QEMU documents host-to-guest PC mapping and recovery of deferred target state at exception points. At the pinned source revision, instruction-start data and generated instruction-end offsets feed target-specific restoration; x86 records guest PC and condition-code operation identity. Some helper/fetch paths cannot supply a suitable generated host PC. [U04]

The transferable obligation is to preserve **both location and state** at every admitted recovery point. Forge's LLVM pipeline can merge, inline, move or delete operations, so its own map must survive those transformations and describe multi-operation effects. Importing QEMU's signal/`longjmp` mechanism would not supply the missing ownership protocol. QEMU's controlled TCG implementation is evidence for the technique, not qualification of LLVM AOT recovery.

### 8.2 Exact LLVM 23.1.5 review

Forge provisions **LLVM 23.1.5** while accepting stable LLVM 23.x for ordinary builds. This investigation retrieved the exact tag `llvmorg-23.1.5`, resolved to **`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`**, and inspected `StackMaps.rst`, `ExceptionHandling.md` and relevant `LangRef.md` sections. Exact-source access succeeded even though versioned release HTML was unavailable through the web lookup. This closes an EXEC documentary gap; it does not complete CONC.2a. [S28], [U01], [U02], [U03]

| Facility | Exact documented guarantee relevant here | Missing Forge obligation |
| --- | --- | --- |
| `llvm.experimental.stackmap` / patchpoint maps | Locations of explicitly supplied live operands at a designated generated location; register, spill, frame-address or constant forms. IDs pass through without uniqueness checks. AArch64 and Mach-O sections are documented; the facility remains experimental. | Guest register/flag/phase correspondence, logical frames, optimized copies, capture timing, surviving native activation and correct reconstruction. A map does not cover every native faulting instruction. |
| Stack-map memory effects | Default potentially read/write-all-memory effects constrain motion; weakening attributes changes that contract. Debug information is explicitly best effort. | Demonstrate event ordering and value completeness through Forge's O2 and object/link pipeline. Preserve sections/relocations and distinguish each activation; no current support inferred. |
| `invoke`, personalities and cleanup constructs | Target/runtime-defined exceptional edges and cleanup machinery; Windows EH uses specialized funclet semantics. | Implement guest Windows dispatch/unwind and a compatible Darwin native bridge. Audit C++/generated `noexcept`/`nounwind` boundaries. |
| `returns_twice`, SJLJ intrinsics, unwind tables | Particular IR control-flow and native-unwind mechanisms; SJLJ has its own target buffer. `uwtable(async)` concerns instruction-precise native unwind information. | Guest `jmp_buf` compatibility, origin/ownership cleanup, permitted guest destinations and full state recovery. |
| `musttail` | A tail-call guarantee preventing unbounded native stack growth for the corresponding recursive tail-call cycles. | Ordinary recovered recursion and callbacks still need a native-stack budget; this does not qualify general stack switching. |

No stack maps, patchpoints, deoptimization/statepoint mechanism or native-PC guest recovery machinery were found in the audited lifting/output/runtime sources. A future experiment must inspect actual optimized IR, native code and linked metadata and then demonstrate reconstruction at its declared points. Merely emitting a stack-map section or enabling host unwind tables is not acceptance. [S08], [S10], [S12], [S19], [U01], [U02], [U03]

## 9. Requirements by consumer

This table is the principal integration output. **Established inputs** keep their existing owner; EXEC refinements remain **Proposed** until reviewed. “Needed now” means in the named consumer, not new placeholder APIs in this documentation change.

| Consumer | Minimum information and boundary to preserve | Concrete present starting point | Deliberately deferred / dependency |
| --- | --- | --- | --- |
| **MEM.2b — Access and VM semantics** | Actual instruction identity, requested range/width/intent, first failure and classification; instruction-specific completed effects; explicit pointer/borrow scope. Growth/mutation slow paths retain needed values/phase, end old pointers and revalidate before pending access. Service summaries identify mutation, callbacks, blocking and retention. | `Step::rva`, scalar helper width/access arguments, checked fault producers, REP RDI/RCX progress, existing service catalogue. Carry attribution to a versioned diagnostic consumer when added; do not reinterpret table-origin fields or enlarge the ABI in place. | No full guest context, handler dispatcher or suspension API. Crossing stores/RMW still require their effect evidence. CONC.2a is not a prerequisite for the single-execution implementation. |
| **MEM.3 — Managed stacks** | Explicit stack ID/incarnation and frame/callback association; bounded RSP/ceiling state; named install/normal-retire/terminal-retire operations; safety metadata reset on reuse; guest exhaustion distinct from native-stack limits. | Existing protected returns/origin marks and generated saved expectations, plus runtime invocation registration. Preserve which state can remain native-local while normal returns are the only resumable control path. | Do not implement selective nonlocal unwind, fibers or concurrent stack transactions without a consumer. A larger guest reserve must not imply unlimited native recursion. |
| **CONC.3 — Authority and mutation coordination** | Ordered publication of completed memory/metadata effects and no remaining old authority, including parked callback ancestors; retained owners distinguished from access permission; same-native-continuation and instruction-phase rules; revalidation before resumption. | Current service/callback boundaries and instruction-scoped scalar borrow. Protocol adds its own scope/admission identity without equating it with stack incarnation or native thread ID. | Safe-point placement and emitted retry-loop progress need qualification. CONC.2a owns LLVM shared-event/helper/poll semantics; EXEC does not repeat that experiment. |
| **CONC.4 — Thread ownership and callbacks** | Separate thread/carrier/invocation/stack ownership; nested callback association; one mutable context per active carrier; completion after execution cutoff and required cleanup; adapter-specific foreign callback policy. Preserve logical lifecycle serialization. | Core thread/invocation tokens, managed occurrence pin, callback routing and current pending-result propagation. Move primary TLS/FP/CRT state only with the actual thread consumer. | Foreign-thread delivery, general thread exit, waits and shared-stack policy require their CONC gates. Same-process concurrent execution stays disabled. |
| **Later exception/context features** | Consumer-complete context with validity/origins, guest-PC/effect mapping, guest unwind/handler protocol, native bridges, selective abandoned-frame cleanup, admitted edited-context continuation and code/stack retirement checks. | Existing compile-time instruction/target evidence and guest unwind metadata provide inputs, not a ready dispatcher. | Full SEH/C++ EH, arbitrary context editing, nonlocal variants, fibers, asynchronous suspension and arbitrary native-PC recovery are deferred. |

### Accepted constraints this investigation preserves

- One process-owned address space; guest VA never becomes a native pointer in guest state.
- Authority, backing lifetime, mapping revision and stack incarnation remain distinct. Mutation completion cannot leave old CPU authority able to issue a revoked access.
- Instruction progress is separate from event atomicity. A coherent retirement boundary does not impose a universal transactional ISA model.
- Stack byte/origin/return protection is separate from page permissions. MEM.3 adds no concurrent metadata protocol.
- Sealed image/code assumptions and compiler-admitted targets continue to constrain every continuation.
- Ordinary managed execution remains one synchronous chain; low-level embedding contracts remain separately scoped. [M1], [M2]

## 10. Qualification plan

**All cases below are future experiments, not executed in EXEC.1.** Use pinned guest fixtures, Forge revision, LLVM revision, optimization mode and host configuration. Preserve baseline/O2 comparison and use the existing harness where it can observe the requirement. Test-only instrumentation must expose observations without silently changing the production semantic contract. Distinguish guest outcomes from build failure, host crash, timeout, unsupported cases and unavailable observations. Matching a finite set of cases establishes only that set.

### Q1. Successful store followed by faulting load

- **Hypothesis:** a terminal checked load fault preserves the earlier store and prevents all later guest effects, with attribution to the actual load.
- **Observations:** fixture instruction RVAs and widths; successful store bytes/marks; requested/failing load VA and intent; result class; a later sentinel store remaining absent; invocation/handle cleanup. Run baseline and O2 with distinct unmapped, denied and safety-refusal variants.
- **Acceptance:** exact expected earlier effects and first failure; no later effects, no success/exception reclassification, and ordinary teardown completes. Report which provenance fields are missing from today's interface rather than infer them from a host PC.
- **Limits:** no handler delivery, no mid-instruction retry, no arbitrary native interruption. A test-only site observation is not production diagnostic support.

### Q2. Multi-operation instruction and boundary crossing

- **Hypothesis:** supported REP STOSQ commits only complete admitted iterations; a crossing access obeys its named current or proposed contract without replay or fabricated contiguity.
- **Observations:** zero-count and partial-fault REP, both DF directions where admitted, RDI/RCX progress, byte/origin marks, original REP RVA and per-iteration width; scalar at a page/row/backing boundary with all bytes accessible and with a later denied/gap byte. Distinguish current cross-row unsupported from future MEM.2b crossing-load success.
- **Acceptance:** earlier iterations survive, failing/later effects match the instruction-specific rule, and an internal growth/retry prototype never repeats a completed store. Record the phase of PUSH/LEAVE separately before proposing restart support; terminal backing state is not assumed architectural pre-state.
- **Limits:** one selected REP form and scalar class do not qualify arbitrary vectors, split locked accesses, every x86 fault rule or shared-event ordering.

### Q3. Callback re-entry changes permissions

- **Hypothesis:** a callback that changes admitted writable-image permissions invalidates the outer execution's relevant pointer/proof scope before its next access.
- **Observations:** outer access; host service entry; callback identity, target and stack frame; successful protect to read-only; normal callback/service return; next outer write and its fault. Later repeat with introduced cache/span proof, plus a control where permission widens.
- **Acceptance:** callback writes and permission changes remain visible, outer access uses current authority, protected/immutable code changes remain unsupported, and no old native pointer bypasses checks.
- **Limits:** current single-thread path can check call-boundary semantics; it does not qualify concurrent revocation, arbitrary aliases or a future cache before that cache exists.

### Q4. Nested callback fault or terminal exit

- **Hypothesis:** the nested result prevents later callback/service/outer guest effects and releases all supported scopes through ordinary return propagation.
- **Observations:** at least two callback depths; prior output/write markers; innermost memory/safety fault, unsupported result and ExitProcess variants; pending-result preservation; callback routing/depth; invocation retirement; captured-descriptor EOF; process terminal state and no rerun.
- **Acceptance:** nested outcome retains its classification; earlier effects survive; success restoration does not overwrite failure state; no later callback executes; no active invocation/borrow remains. Retained storage until close is acceptable and is distinguished from leaked active authority.
- **Limits:** existing tests cover portions of this; re-execution is not evidence of guest SEH, native exception crossing or nonlocal cleanup.

### Q5. Quiescence, mutation and resumption

- **Hypothesis:** a future selected pause can relinquish all relevant authority without a full guest-register spill and then resume the same native continuation safely.
- **Observations:** deterministic scheduling around closure/acknowledgment, published effects, outer/nested scope counts, retained owners, protect/decommit/reuse, cached pointer invalidation and fresh admission. Include a loop with no service call and self-initiated mutation; distinguish old backing from replacement at the same VA.
- **Acceptance:** mutation completion follows drain; no old-authority access follows success; no self-wait deadlock or hidden parked outer lease; pending events never change target incarnation or replay; permitted register values remain correct on same-continuation return.
- **Limits:** requires the selected CONC.3 protocol and qualified helper/poll semantics. Controlled scheduling does not establish wall-clock bounds, shared x86 ordering or Windows SuspendThread/GetThreadContext behavior.

### Q6. Guest recursion approaching native-stack limits

- **Hypothesis:** MEM.3 can distinguish guest-stack exhaustion from a native runtime limit and reject safely before native stack failure.
- **Observations:** ordinary recursion, mixed service/callback nesting and tail-recursive controls; guest committed/reserved extent; native stack headroom or a justified conservative depth budget; baseline/O2 and relevant sanitizer configurations on the pinned host. Use bounded child-process experiments and later larger managed stacks where necessary.
- **Acceptance:** declared limit is enforced before consuming unsafe native headroom; result is distinct from guest page/stack fault; cleanup completes. Account for compiler/inlining/frame-size variation and minimum margin for failure reporting. A guest-byte budget alone is insufficient.
- **Limits:** today's fixed-guest-stack recursion fixture reaches its guest limit and does not qualify the host stack. Results apply only to measured/configured native call patterns; they do not prove arbitrary recursion or stack switching.

### Q7. Nonlocal transfer abandons several frames

- **Hypothesis:** one explicitly supported future bridge can retire crossed execution metadata while retaining the destination's valid frame and guest effects.
- **Observations:** a pinned toolchain/provider jump or a private bridge prototype with multiple guest frames and a declared host boundary; every acquired authority/borrow, callback route/depth, return slot/origin record, retained operation and target frame; stale stack/code/destination variants.
- **Acceptance:** each abandoned obligation is discharged or transferred exactly once; surviving protection is intact; no committed event repeats; code/stack retirement rejects re-entry. Unsupported or runtime-forbidden callback crossings fail explicitly. Guest language cleanup and Forge cleanup are observed separately.
- **Limits:** a synthetic bridge proves only its own protocol. Never claim general CRT `longjmp`, Windows unwind or raw host-jump safety from that result. This case runs only after an explicit follow-up authorizes the bridge; EXEC.1 adds none.

## 11. Recommended next task and unresolved decisions

### EXEC.2a — Qualify existing managed fault/effect boundaries

**Task type:** bounded qualification, following this documentation review; it can supply evidence alongside the established MEM work. **Suggested model:** GPT-6.2 Sol, high reasoning. Escalate a specific unresolved architectural finding to Astra/high; do not expand the harness into a continuation engine.

Start with **Q1 and the currently supported REP portion of Q2**. Reuse the process fixtures and private diagnostic hook to compare baseline/O2 results, prior effects, RDI/RCX progress, fault attribution available at the checked edge, and ordinary retirement. Record actual missing fields and the smallest later versioned diagnostic extension. No guest dispatch/resumption, new concurrency, stack switching, public context ABI or production admission change. Crossing-load implementation stays in MEM.2b; unsupported cases keep their current outcome.

The deliverable is a small fixture/observation change plus a revision-pinned evidence report that says which failure edges can support terminal diagnosis or a future internal retry and which require additional state. A missing observation is a qualification gap, not a passing result. Commit, push, open a focused PR against `main`, and return the PR URL, final commit, exact checks/results and blockers; leave it unmerged.

### Decisions left open

| Decision | Recommendation or evidence needed | Owning follow-up |
| --- | --- | --- |
| Exact diagnostic fault-site carrier and versioning | Preserve actual instruction identity and width; select the smallest compatible interface once the observation/diagnostic consumer is concrete. No unused fields now. | EXEC.2a evidence, then MEM.2b consumer |
| Which instruction-internal points can park/retry | Start at completed instructions; qualify REP iteration and any growth-triggering phase individually. PUSH/LEAVE need deliberate state treatment before restart. | MEM.2b/MEM.3 and CONC.3 |
| Native recursion guard mechanism and budget | Distinguish guest memory exhaustion from host call-stack limit; qualify before larger guest stacks are advertised as deeper-call support. | MEM.3 / Q6 |
| Logical frame records versus native-local state | Preserve native-local expectations for ordinary return; add independently owned records only when selective abandonment needs them. | MEM.3 boundaries, later exception consumer |
| Full context representation/reconstruction | Prefer selective materialization initially. Stack maps remain an evaluated candidate with exact-version/source support but no Forge qualification. | Later exception/context task |
| Cross-boundary nonlocal semantics | Pin compiler, runtime/provider, buffer ABI and permitted crossing before selecting a bridge. | Later nonlocal consumer / Q7 |
| Foreign callback and lifecycle gate policy | Adapter-specific attachment/dispatch/rejection and semantic gate ownership; no shared mutable context across carriers. | CONC.4 |

**Explicitly deferred:** Windows SEH/C++ handler execution; arbitrary guest context inspection/editing; generic guest `longjmp`; asynchronous suspension/cancellation; signals as guest-fault recovery; fibers and guest/native stack switching; arbitrary native-PC reconstruction; mutable/JIT guest code; a dispatcher/general continuation-engine rewrite; and same-process concurrent guest execution. No uncertainty here requires changing the accepted MEM sequence.

## 12. Review and publication record

This is a documentation-only source investigation. The implementation and tests cited above were inspected; none of the seven proposed experiments was run. The publication includes this report, its documentation-index entry, and minimal links from the owning MEM/CONC documents. Ordinary repository CI is allowed by the task; its actual status belongs in the PR/completion report, separate from architectural qualification.

### Memory and Resource Safety

The audit traced process-owned execution/stack/backing storage, compiler-native frame expectations, short scalar and checked-copy borrows, callback routing/registration lifetime, terminal propagation, descriptor completion, and close ordering. Existing single managed execution explains the scoped pointer lifetime. The proposed boundaries preserve separate authority and retention, forbid stale-pointer resumption and require exact cleanup for any future abandoned frame. This review establishes source-level obligations, not sanitizer coverage or a proof of asynchronous recovery.

## Source ledger

Repository links below are pinned to the audited main SHA. The relative links elsewhere make the report navigable; these pins identify the evidence even after implementation changes.

### Forge sources and accepted inputs

| ID | Source and inspected subject |
| --- | --- |
| [M1] | Guest memory specification: access/progress, calls, fault ordering, authority/retirement, sealed image, stacks and milestone ownership. |
| [M2] | CONC.1: source audit; proposed thread/callback ownership, lifecycle serialization, quiescence and qualification boundaries. |
| [S01] | Managed process occurrence, run/close admission, stream and descriptor completion. |
| [S02] | Core process execution, pending/terminal checks, outer catch, invocation leave, retirement. |
| [S03] | Thread/instance records, native TLS declarations and synchronous callback dispatcher. |
| [S04] | Core thread identity generation and runtime lifetime. |
| [S05] | Windows primary TLS and termination registry state. |
| [S06] | Invocation entry/leave and stack registration. |
| [S07] | Process/execution/result layouts; [runtime memory fault and stack descriptor](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/include/forge/runtime.h). |
| [S08] | Compiler context layout, entry initialization and nonvolatile capture. |
| [S09] | Generated callback thunk and normal versus terminal restoration. |
| [S10] | Translator register/flag handling, REP, calls, tails, returns and block flags. |
| [S11] | Guest memory data/mark operations, RMW, atomics and return-slot machinery. |
| [S12] | Tagged faults, unsupported/service failures, scalar boundaries and table annotation. |
| [S13] | Runtime checked preflight/transfer, callback stack rules and scalar resolution. |
| [S14] | Recovered group/call evidence; [decoded instruction identity](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/cfg.h). |
| [S15] | Managed execution and stack storage ownership. |
| [S16] | Callback spill invalidation; [image resolver selection](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/image_memory.cpp). |
| [S17] | CRT initializer dispatch; [termination registry and depth](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/compat/crt/termination.cpp); [guest-valued service buffer wrappers](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/include/forge/service_memory.h). |
| [S18] | Executable admission rejects reachable exception/termination-handler functions. |
| [S19] | Native output optimization and code generation. |
| [S20] | Process integration fixtures; [diagnostic hook and REP assertions](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/support/process.cpp). |
| [S21] | Runtime process admission, callback, result and close assertions. |
| [S22] | Lifted executable initializer/termination callbacks and top-level filter limitations. |
| [S23] | Captured descriptor cleanup and completion-kind assertions. |
| [S24] | Checked copies, stale invocation, stack reuse and detach-race assertions. |
| [S25] | Dynamic TLS nesting and foreign-thread assertions. |
| [S26] | Pinned Windows fixture toolchain/package definitions. |
| [S27] | Staged console writes; [Sleep implementation](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/compat/win32/services.cpp). |
| [S28] | Exact CI LLVM pin; [accepted build versions](https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/cmake/llvm.cmake). |

### Upstream contracts

Inspected December 5, 2026. Exact source revisions are recorded where available; current Microsoft/GCC documentation is a documentary contract, not a measured Windows/CRT behavior result.

| ID | Source/version and scope |
| --- | --- |
| [U01] | LLVM 23.1.5 `StackMaps.rst`, revision `392dfff97d29b59d77e5cac6d4b6ef2585fe7117`, blob `56c82e2863c3b412ee2d2ec7d0b733244fd9cbbb`: Definitions, intrinsics, Stack Map Usage, supported architectures and sections. |
| [U02] | Same LLVM revision, `ExceptionHandling.md`, blob `9445f491f5238f12744010b5f72a93336fb51f0b`: EH mechanisms, cleanups, native unwind frames, Windows runtime EH and SJLJ intrinsics. |
| [U03] | Same LLVM revision, `LangRef.md`, blob `61d23eeee39cc49abd46bdacaed4cf8bc32bccf5`: `invoke`, `returns_twice`, `nounwind`, `uwtable` and `musttail`. This is not the shared-memory qualification. |
| [U04] | QEMU revision `1774f2209b91274da1b83294a08ae1ab08995cd6`, translator Exception support; [host-offset mapping/restoration](https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/accel/tcg/translate-all.c), [x86 instruction-start records](https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/target/i386/tcg/translate.c), [x86 state restoration](https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/target/i386/tcg/tcg-cpu.c). |
| [U05] | Microsoft x64 exception handling: unwind data, prolog/epilog/body reconstruction and language-specific handlers. |
| [U06] | Microsoft `RtlVirtualUnwind`: caller-context reconstruction. |
| [U07] | Microsoft `RtlUnwindEx`: target-frame/IP unwind operation. |
| [U08] | Microsoft x64 calling convention: nonvolatile state, FP control/status, setjmp/longjmp distinctions. |
| [U09] | Microsoft `longjmp` and [setjmp](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/setjmp?view=msvc-170): saved-frame lifetime, Windows callback restriction and language-specific behavior. |
| [U10] | Intel SDM revision 090, Vol. 2B REP entry and Vol. 3A fault/exception descriptions. REP progress is instruction-specific; no universal transactional rule is inferred. |
| [U11] | GCC Nonlocal Gotos: builtin behavior differs from libc, buffer and call restrictions. |
| [U12] | MinGW-w64 upstream v10.0.0, revision `aa08f56da559016f10336dddca85d59f9bdc9e02`, x64 `setjmp.h`, blob `3869c0870a8c12482de9789183d45963c85902dc`. Debian patch/provider parity remains unqualified. |

[M1]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/docs/guest-memory-architecture.md
[M2]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/docs/research/concurrent-guest-execution-research.md
[S01]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/managed_process.cpp
[S02]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/process.cpp
[S03]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/instance.h
[S04]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/runtime.cpp
[S05]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/compat/process_state.h
[S06]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/registration.cpp
[S07]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/include/forge/process.h
[S08]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/execution_context.cpp
[S09]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/execution_context.cpp#L257-L304
[S10]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/lift.cpp
[S11]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/memory.cpp
[S12]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/execution_checks.cpp
[S13]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/guest_memory.cpp
[S14]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/recovery.h
[S15]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/core/process_image.h
[S16]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/group_analysis.cpp
[S17]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/compat/crt/initterm.cpp
[S18]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/lift/executable.cpp
[S19]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/compiler/src/output/executable.cpp
[S20]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/integration/test_process.py
[S21]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/unit/runtime_process.cpp
[S22]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/integration/test_executable.py
[S23]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/unit/runtime_console_process.cpp
[S24]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/unit/runtime_memory.cpp
[S25]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/unit/runtime_dynamic_tls.cpp
[S26]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/tests/differential/toolchain/Dockerfile
[S27]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/runtime/src/compat/win32/console.cpp
[S28]: https://github.com/RecastIR/forge/blob/95d6f5c0fc717566e6a77042f34450d3e3f09b63/cmake/ci_host.py
[U01]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/StackMaps.rst
[U02]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/ExceptionHandling.md
[U03]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[U04]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/tcg.rst
[U05]: https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170
[U06]: https://learn.microsoft.com/en-us/windows/win32/api/winnt/nf-winnt-rtlvirtualunwind
[U07]: https://learn.microsoft.com/en-us/windows/win32/api/winnt/nf-winnt-rtlunwindex
[U08]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170
[U09]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/longjmp?view=msvc-170
[U10]: https://cdrdv2-public.intel.com/874240/325462-090-sdm-vol-1-2abcd-3abcd-4.pdf
[U11]: https://gcc.gnu.org/onlinedocs/gcc/Nonlocal-Gotos.html
[U12]: https://github.com/mingw-w64/mingw-w64/blob/aa08f56da559016f10336dddca85d59f9bdc9e02/mingw-w64-headers/crt/setjmp.h
