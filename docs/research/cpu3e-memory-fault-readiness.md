# CPU.3e capability readiness and memory-event boundaries

## Baseline and evidence scope

This audit selects `main` at
[`49405676941d95289b7e6fd7d3993eed2519ae0f`](https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f),
the merge of CPU.3d PR #86. It records **source-observed readiness**, rather than
new execution results. The associated CPU.3e implementation report owns actual
commands, specimen identities, observations, costs and outcomes. Tests cited here
identify existing consumers and assertions; their presence does not imply that a
fresh run occurred.

Windows x64 to native macOS ARM64 remains the sole implementation target.
Supplemental execution on another host cannot supply the required native target
receipts. The fresh v3 CPU.3c captures, ordinary macOS ARM64 Debug/Release
baseline/O2 observations, corresponding independent references and combined
hosted acceptance outstanding after CPU.3d remain outstanding unless those exact
owners produce applicable new evidence.

### Consumed contract identities

The Git blob identities below identify the exact files consumed at the selected
baseline. They are content versions, not new contract or acceptance versions.
The linked documents retain their authority and decision-status distinctions.

| Area | Applicable contract and status | Baseline Git blob |
| --- | --- | --- |
| CPU.0; CPU.2 and CPU.4 requirements | [Guest CPU architecture](guest-cpu-architecture.md), especially §§4.3 and 4.5. CPU.2/CPU.4 are bounded obligations and future work in this report; no separate landed implementation is inferred. | `80422f6beb932f5e00d3bcab2cc15a25c69af202` |
| CPU.3 qualification | [Instruction qualification](../instruction-qualification.md), adopted CPU-D9 gate and reviewed observation contracts | `2f7a8c4cdfe3072feb1ecf02c3e05432854e4e97` |
| CPU.3 accounting | [Qualification implementation](../instruction-qualification-implementation.md); existing association and baseline files use schema version 2 | `44b12a2375d6a3f0097cf9968cc816c44c27cee7` |
| CPU.3c | [CPU.3c implementation](cpu3c-implementation.md); preserve native v3 freshness requirements and historical receipt versions | `6e98ac52eb91dbff962dab84ff56548b4e269257` |
| CPU.3d | [CPU.3d implementation](cpu3d-implementation.md); preserve its six sequence claims and original evidence | `66e54c26e51b8ab57c014c75a8a704acf55149ce` |
| MEM.2, MEM.2b, MEM.3 | [Guest memory architecture](../guest-memory-architecture.md), MEM.1b.3 reconciliation with implemented MEM.2a.1–MEM.2a.4 updates; MEM-Q11 accepts crossing scalar loads as a later MEM.2b change | `8500c1bf9e4f9aa45649d5ee526df1024172db13` |
| EXEC | [Execution-state research](guest-execution-state-research.md), EXEC.1; preserve distinction between terminal diagnostics, quiescence and resumption | `9a5bd45ee964bbc223a73c35d2855fef33c0c813` |
| Existing fault/effect consumer | [Managed fault/effect qualification](managed-fault-effect-qualification.md), EXEC.2a terminal observations and explicit diagnostic limits | `a09a9531319b4612f3f33ef1d74b90c43384de99` |
| CONC | [Concurrent execution research](concurrent-guest-execution-research.md), CONC.1; detailed concurrency mechanisms remain proposed | `f7228b42e224c1f6cfe3341960fec1cd39bdf4f0` |
| Current compiler contract | [Program architecture](../program-architecture.md) | `9548d8ebd457336da23f6c53eadd313a13682a38` |
| Current runtime contract | [Runtime architecture](../runtime-architecture.md) | `fdbba2b57753d56730aad0c71e0d1cb27faa2b5c` |

The native runtime ABI remains `FORGE_RT_ABI_VERSION == 1`. The artifact versions
declared by [process.h](../../runtime/include/forge/process.h) are 1 through 8;
the current `forge_rt_memory_fault` contains only `address`, `access` and
`reason`. `forge_rt_process_result` adds terminal kind/status/value and fault
class. Neither structure supplies a general instruction address, requested width,
complete flags, continuation, or a restart snapshot. MEM.2b explicitly requires
a versioned diagnostic extension rather than growing this result in place.

## Readiness matrix

The distinction between an accepted contract and an implementation is material
here: **MEM.2b crossing loads and MEM.3 guard growth are not implemented at this
baseline.** The usable production consumer is the existing managed terminal
execution path.

| Capability | Baseline readiness | CPU.3e disposition and existing consumer |
| --- | --- | --- |
| Scalar loads/stores whose complete extent resolves within an admitted row or fixed stack | Implemented, with strict stack metadata and current scalar width restrictions | Eligible for exact-value and selected-byte-effect qualification. `GuestMemory::load`, `loadSaved`, `store`; `test_process.py::test_scalar_faults` and stack fixtures. |
| Unmapped, extent-overflow and write-permission scalar failure | Implemented | Eligible terminal diagnostic observations. Preserve `{first failing address, access, reason}`, tagged outcome and lifecycle state. `test_scalar_faults`. |
| A process-image read denied by page/row policy | Not constructible using the admitted generated image contract | Block this experiment. Generated readable/writable sections are readable; unsupported no-access protection is not a way to manufacture a supported case. Do not relabel an unmapped row as a permission fault. |
| Outer return-slot, strict uninitialized-byte and stack-domain refusals | Implemented, semantically restricted | Eligible observations of Forge's current safety profile. They share `MEMORY/STACK`; they are not automatically Windows access-violation categories. `test_scalar_stack_boundaries`, `test_store_then_faulting_load`. |
| Earlier committed memory effects and suppression of later instructions after terminal failure | Implemented and privately observable | Priority consumer. Reuse `store_then_load`, P1/P2 observation and the successful sentinel control. |
| `REP STOSQ` committed iterations, pending count/destination and zero-count no-access behavior | Implemented for the admitted qword form | Eligible bounded partial-effect consumer. Reuse ascending/descending fixtures and `observe-repeat`. Do not generalize to other string instructions. |
| Failure-state arithmetic flags | No generally coherent terminal observation contract | Keep unavailable. `storeFlags` runs at selected supported call/tail/return boundaries, not every failure. Reading persistent flag slots would not establish the architectural flags at the failed instruction. |
| Destination-register effects at a failed load | Current lowering defers the destination write until memory checks/load complete; private slots exist | Source audit is available. Execution qualification needs a deliberately initialized destination and an existing retained-view observation with a reviewed scope. A slot's existence alone does not certify all failure-state registers. |
| PUSH/LEAVE working state at a terminal stack refusal | Lowering exists, but EXEC.2a's observation mode does not report RSP/RBP | Record the effect-order obligations below. A bounded private observer may qualify terminal working state; complete instruction restart or architectural rollback remains unavailable. |
| Fully accessible crossing scalar load | Accepted MEM-Q11 direction; production implementation pending | Block positive crossing-load semantics. Existing `test_scalar_crosses_image_intervals` expects `UNSUPPORTED` for a fully accessible crossing. Preserve this rejection until MEM.2b changes it. |
| Partly inaccessible crossing extent | Current boundary preflight reports its existing fault | Eligible rejection/first-failing-byte observations within the current contract. This does not establish successful fragment gathering, its destination boundary, or an executed crossing-load path. |
| Crossing store, RMW or atomic | Explicitly deferred/restricted | Preserve rejection and existing fault rules. No positive admission or semantic claim. |
| Guard-growth internal event retry | Accepted bounded MEM.3 obligation; no production mechanism | Block execution. There is no guard movement, growth implementation, dynamic stack geometry or qualified pending-event continuation. |
| General instruction restart, exception delivery or execution resumption | Unsupported | Preserve restriction. A terminal process cannot acquire continuation authority from retained bytes or its fault result. |
| Several guest threads accessing one address space | Unsupported by current managed profile | Keep single managed execution. Independent process isolation and internal locks do not qualify shared-memory event ordering. |

### Why the current managed path is eligible

The [scalar resolver](../../runtime/src/core/guest_memory.cpp) checks the current
managed view, thread and invocation before returning a pointer. It resolves at
most eight bytes in one non-stack segment. Effective permission intersects the
view ceiling with authoritative page state. A write resolution can publish
realization before the actual scalar store; that bookkeeping is a separate effect
from writing guest bytes. A miss reaches `forge_rt_report_scalar_boundary`, whose
complete preflight distinguishes a guest fault, an accessible but unsupported
crossing, and runtime misuse/resource failure.

The [managed run](../../runtime/src/managed_process.cpp) changes READY to RUNNING
before entering generated code. The occurrence remains pinned while its native
entry runs. It settles to EXITED only for a normal return or guest process exit;
other terminal results settle to FAULTED. A run or close while RUNNING is refused.
Neither a runtime failure nor `UNSUPPORTED` becomes a memory fault merely because
it shares the final FAULTED lifecycle state. Retained process storage survives
until close, while invocation and stack-registration authority have already been
retired.

## Observation boundaries and permitted claims

The existing [process integration test](../../tests/integration/test_process.py)
and [private harness](../../tests/support/process.cpp) provide three distinct
observation sources. CPU.3e should retain the distinctions instead of combining
them into a fabricated fully attributed fault record.

| Point | Available facts | Scope and limitations |
| --- | --- | --- |
| P0: public result after `forge_rt_process_run` | Tagged execution outcome; status; memory fault class; first failing VA, access and reason; returned scalar when applicable; final process state | No instruction RVA, width, retry phase or complete state. A host crash or timeout produces no successful P0 observation. |
| P1: production failure-helper return | Requested address, helper width/access/domain, production result, selected stack bytes/marks and existing REP fields | The test probe calls the real producer first. This is a synchronous private observation at an existing effectful helper boundary. Inline mark failures make no helper call and therefore have no P1. |
| P2: after invocation retirement and before close | Retained stack bytes/marks; REP RCX/RDI/DF in the existing repeat mode; retired invocation/routing and stack-registration count | The live process handle owns the borrowed view. This is private test observation of retained storage, with no renewed access or execution authority. Clear the pointer before close. |
| Fixture/source identity | Selected export/RVA, instruction bytes and operand width; defined input state and permitted access extent | Establish from the exact linked fixture/disassembly. This is not runtime instruction attribution. A reference must identify its own executed specimen independently of successful Forge translation. |

Arithmetic flag slots are explicitly excluded from general terminal comparisons.
The direction flag used by the selected REP form has its own current storage and
observation. Definedness/origin and value are distinct: matching raw bits from an
opaque register is not permission to claim that register is architecturally
available.

The following layers must stay distinct in evidence: one guest instruction, its
architectural memory events, permission/extent checks, internal segments, native
loads/stores, committed observations, and terminal settlement. For example,
preflighting a denied store does not establish that a native guest-data store
occurred, and checking each readable segment does not establish a successful
crossing scalar result.

## Bounded case selection and blocked obligations

These are six readiness families. The implementation selects exact fixtures,
inputs and reviewed claim identities; this inventory asserts no execution result.

| Family | Meaningful selected obligation | Existing route / retained limitation |
| --- | --- | --- |
| 1. Scalar value and access extent | Successful narrow load/store, distinguishable surrounding bytes, exact little-endian result, permitted byte changes and baseline/O2 parity | `image.s` load/store forms and the fixed-stack consumer. A surrounding sentinel observes only its declared window, not all possible memory. |
| 2. Scalar terminal failure | Unmapped read, overflowing extent, write-permission refusal and protected/uninitialized stack refusal; correct category and first failing address | Public result plus applicable P1. Read-permission and full instruction-site diagnostic cases remain blocked. |
| 3. Prior effect then failure | Prior home-slot store persists; failed load does not produce a successful result; later sentinel does not execute; retirement preserves the selected evidence | `stack.s::store_then_load`; success control proves the later sentinel is observable when reached. |
| 4. REP partial effects | Completed qwords persist; failed/remaining iterations do not store; RCX/RDI/DF identify the pending iteration; zero count performs no access | `repeat_to_address`, `repeat_down_to_address`; terminal observations do not establish restartability. |
| 5. Stack-dependent failure | Instruction-specific working-RSP/operand/origin ordering for PUSH/LEAVE; distinct successful and unsuccessful cases where observable | Existing stack forms exist. A terminal private observer must declare precisely what it observes; native flags and complete CPU state remain excluded. Guard growth is blocked. |
| 6. Crossing boundaries | Existing wholly accessible-crossing rejection, partly inaccessible first-byte failure and adjacent exact-extent controls | Positive crossing load and byte reconstruction remain blocked on MEM.2b. Stores/RMW/atomics retain restrictions. No fake fragment implementation is introduced. |

### Instruction-specific effect ordering

The following order is source-observed in
[`Translator::lowerStack` and `lowerRepeatedStore`](../../compiler/src/lift/lift.cpp)
and [`GuestMemory`](../../compiler/src/lift/memory.cpp). It defines the current
working implementation boundary; it does not invent an architectural rollback or
resumption guarantee.

| Form | Before event | Event and completion-dependent effects | Required qualification boundary |
| --- | --- | --- | --- |
| Scalar register load | Compute effective guest address; retain existing destination | Resolve/check memory, load selected width, then write destination/origins | A fault before the destination write must not invent a loaded value. A fresh initialized destination is needed to compare retained state. |
| Scalar store | Compute address/source and origins | Bounds, authority and mark checks precede guest data store. Stack marks are updated after refusals and before the final store. | Observe bytes and marks together at a declared boundary; do not model arbitrary interruption between native operations as a supported guest fault. |
| Memory arithmetic | Obtain operands needed before access | Memory checks/load precede arithmetic and associated destination/flag computation | A persistent flag slot is not a sufficient terminal flag observer. Preserve distinct read/write intent where the current form requires it. |
| PUSH | Read saved source and origins; subtract eight from working RSP and publish that RSP | Checked store uses the already decremented address | Terminal working RSP can be changed even when the store fails. A future event retry must not subtract again. |
| LEAVE | Publish working RSP from RBP | Checked saved-value load; only on success increment RSP and restore RBP/origins | A failed load can leave the prepared RSP. A future retry must retain that phase and avoid duplicate completion effects. |
| REP STOSQ | Read count; zero count bypasses the event; retain source/origins, destination and DF-derived stride | Check/store one qword, then update RDI and decrement RCX; loop | The pending event has not committed, earlier iterations have. Retry must not replay completed iterations or reset the original count. |

### MEM.2b crossing obligations retained without execution

When the owner implements MEM-Q11, use distinguishable bytes across actual
admitted backing boundaries for each selected width and crossing position. Record
the exact non-wrapping guest extent, effective address calculation, alignment,
authority over every byte, little-endian reconstruction, first and later fragment
failure, and the instruction-specific destination/effect boundary. Protect bytes
immediately outside the permitted extent where the implemented profile can do
so. Verify that the intended crossing path executes and compare independent
baseline/O2 artifacts.

Neither current `UNSUPPORTED` nor a service transfer's all-or-nothing preflight
qualifies a scalar gathering implementation. No-overread is an architectural
extent claim; this work makes no microarchitectural activity claim.

### MEM.3 retry obligations retained without execution

MEM.3 must first supply growth, authority revalidation, guard/bounds updates and
the pending event's qualified live continuation. CPU.2 owns sufficient operand,
origin and working-state availability; EXEC owns execution admission and
retirement. The selected retry must preserve prior effects, re-resolve memory
authority, complete bytes/marks/progress exactly once, and settle unsuccessful
growth without manufacturing completion. PUSH and LEAVE require their prepared
RSP phase explicitly. These are blocked obligations, not synthetic positive
evidence and not new mandatory hosted checks.

## Reference, LLVM and acceptance constraints

An independent formula can establish a scalar value, byte layout or requested
extent. Fresh Unicorn can establish the selected x64 instruction's behavior under
its configured memory model. Neither supplies Forge's strict return-slot/origin
policy, Windows exception delivery or native macOS execution. Existing managed
runtime controls can establish the current Forge-specific safety and settlement
contract. Native Windows and Wine references apply only to their documented
execution/observation profiles; any deliberately faulting native specimen needs
the existing isolated subprocess and bounded-execution machinery with structured
outcomes.

LLVM may remove private storage and unused native accesses where all required
guest observations survive. The relevant obligations are retained prior writes,
required faults and their order, exact access scope, untaken-path behavior and
the selected completion boundary. The current helper declarations are effectful
and pointer borrows remain scoped; introducing `readnone`, unsupported
dereferenceability/alignment, universal volatile or general barriers is not a
qualification technique. CPU.3d's eliminated private stack is not evidence that
an observed terminal fault may be removed.

The existing thirteen hosted selections remain unchanged in purpose: seven
bounded observation claims and six CPU.3d sequence claims. New supported claims
reuse existing association kinds, reviewed observer succession, baseline
transitions and evidence-derived accounting. No blocked crossing, retry, complete
terminal-state or instruction-site claim becomes a mandatory native gate. A
successful unsupported-case rejection may be qualified as that rejection only.

## Source identity and ownership audit

The following implementation and observer files were inspected at the selected
baseline. CPU.3e changes to an observer require the existing reviewed-contract
transition; a new digest alone does not constitute review.

| Baseline file | Git blob |
| --- | --- |
| `runtime/include/forge/process.h` | `a15a36cb9662ac71bc049debae8ace6e8597cd95` |
| `runtime/include/forge/runtime.h` | `287a6666ceb4179c6e9e7f4a8f1c5655e6ab67f6` |
| `compiler/src/lift/lift.cpp` | `1c76e4a97a8f8c0c0d5bed3e532490a072fec90f` |
| `compiler/src/lift/memory.cpp` | `3c9d0e3e17ef28f5b41a937efff2b16f314c1011` |
| `compiler/src/lift/execution_checks.cpp` | `79ea96bf8b32290eac98f466d987bca7ea97e1e9` |
| `compiler/src/lift/execution_context.cpp` | `a93ebc2eecbe08a8eebc4765bc8fdbbff0e36830` |
| `runtime/src/core/guest_memory.cpp` | `e4f1bec7941b805104bb930020e2648f627274cf` |
| `runtime/src/managed_process.cpp` | `feca8e5ed0a8aef998ae585436955694bc3f1184` |
| `tests/integration/test_process.py` | `cb17787fcbb21e3c5640af7aba366173d36ba361` |
| `tests/support/process.cpp` | `1e271f2eb1922b126682de5bc46f218cc11c0ba9` |
| `tests/fixtures/stack.s` | `11b16e1d51247c0130827f2f2c73fe22a016e5a3` |
| `tests/fixtures/image.s` | `d12564da6b3ece50a13597d24ea3dbe81f4aa4ae` |

The managed occurrence owns its view and backing; private probes borrow them
synchronously during the call or while the retained process is still open.
Memory authority ends with invocation retirement even though the bytes survive.
This audit introduces no runtime state owner, no writable public context and no
new memory-access implementation. A discovered production divergence belongs in
the CPU.3e defect inventory with the original specimen and evidence retained;
the appropriate CPU, MEM, EXEC or CONC owner supplies its later correction.
