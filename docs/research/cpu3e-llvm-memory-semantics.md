# CPU.3e memory effects and LLVM semantics

## Scope and baseline

This source audit starts at **`49405676941d95289b7e6fd7d3993eed2519ae0f`**,
the `main` revision containing merged CPU.3d PR #86. It concerns the existing
managed scalar-memory, terminal-result and bounded repeated-store paths. It
changes no production lowering, instruction admission, memory authority,
execution-state ABI or host target. Windows x64 to macOS ARM64 remains the
implementation target.

The [readiness matrix](cpu3e-memory-fault-readiness.md) records the authoritative
contracts and unavailable capabilities. The distinctions below apply to the
selected CPU.3e experiments; a source inspection is not native execution
evidence. Existing [CPU.3d artifacts](cpu3d-sequences/report.json) report LLVM
23.1.5 and retain their own source and tool identities. They do not establish
CPU.3e baseline/O2 parity and must not be relabeled as new observations.

## Architectural events and their realization

| Layer | Existing owner and representation | What the CPU.3e observer can establish |
| --- | --- | --- |
| Guest instruction | Recovered `Step`, instruction RVA and admitted encoding in the compiler | Fixture identity and the selected instruction site; generic runtime RIP is not exposed. |
| Architectural memory event | Width, access kind and effective guest address selected by `Translator` and `GuestMemory` | The event extent and operation prescribed by the specimen; one instruction can contain several events. |
| Authority and validation | Stack bounds/marks, generated immutable image lookup, and core process resolver/preflight | Whether the selected event completes, faults or remains unsupported under the current contract. |
| Internal fragments | `Cursor` segments in core guest memory | Checked service copies can traverse segments; translated scalar access still needs one eligible native row. |
| Native access | LLVM load/store with the admitted integer width and alignment | Resulting architectural bytes and fault observations; neither native instruction count nor microarchitectural access is certified. |
| Observable effects | Selected retained stack bytes/marks, REP progress and tagged process result | The declared committed effects before a fault and the absence of the subsequent sentinel. |
| Settlement | Managed process run, invocation leave, terminal process state and later close | Terminal result consistency and retirement, without granting renewed access to the terminated invocation. |

These layers do not have a one-to-one relationship. In particular, validation
may inspect multiple metadata rows without making multiple architectural guest
loads. Conversely, REP STOSQ performs multiple architectural stores before its
one guest instruction finishes. A successful private load may disappear after
optimization if all required observations remain equivalent. A required terminal
fault or retained committed write cannot disappear with it.

## Source paths exercised by the bounded slice

### Scalar loads and stores

[`GuestMemory::resolve`](../../compiler/src/lift/memory.cpp) first distinguishes
the stack domain. The stack path checks the exact requested byte extent before
forming the data and mark pointers. A load checks readable marks before loading;
a store checks protected marks before publishing its new marks and data. Loads
and stores use `Align(1)`, including unaligned guest accesses.

The nonstack path first tries the generated image resolver when one is present.
For managed execution a miss reaches
[`ExecutionChecks::processScalar`](../../compiler/src/lift/execution_checks.cpp).
It calls `forge_rt_resolve_process_scalar` with the guest address, byte count and
access mask. Its failure edge returns before a native load/store consumes the
pointer. Protection-enabled artifact paths deliberately omit the generated
shortcut and consult the runtime resolver for nonstack accesses; a test must
record which path its artifact selects.

The generated image resolver checks the selected row's size, the offset and its
write permission before returning an in-bounds native pointer. The runtime
[`scalar resolver`](../../runtime/src/core/guest_memory.cpp) checks the active
managed execution and invocation, then accepts a single nonstack segment with
the requested permissions and page state. Resolving a write can publish private
backing realization before the instruction's store. That operation is already
effectful and must not be described as a pure address lookup.

If no pointer can be returned, `forge_rt_report_scalar_boundary` performs the
existing checked access preflight and distinguishes a memory fault from an
unsupported accessible crossing. At this baseline, a fully accessible scalar
spanning multiple native rows returns `FORGE_RT_UNSUPPORTED`; it does not
reconstruct a value. The [existing crossing test](../../tests/integration/test_process.py)
also checks that an inaccessible suffix reports the applicable fault instead of
the accessible-crossing restriction. CPU.3e cannot convert that restriction into
positive MEM.2b qualification.

### Architectural destination and flag effects

[`Translator::move`](../../compiler/src/lift/lift.cpp) obtains a successful load
before its destination write. Register arithmetic with a memory source obtains
the load before computing arithmetic effects; memory arithmetic calls its
operation only after `GuestMemory::resolve` succeeds. These are source ordering
facts. They require the selected runtime observations to establish a dynamic
effect boundary.

Arithmetic flags generally live in the translator's SSA values. `storeFlags`
materializes them at selected call and return boundaries; a generic scalar
fault does not perform a complete flag materialization. Physical bytes in
`forge_rt_execution::flags` therefore do not establish a current architectural
RFLAGS snapshot after every terminal fault. CPU.3e must leave unobserved flags
unavailable. An observer must not turn incidental backing bits into a new CPU.2
state contract.

### Stack instructions and partial effects

The emitted order in `Translator::lowerStack` is instruction-specific:

| Form | Before the memory event | After successful memory completion | Observation limit |
| --- | --- | --- | --- |
| PUSH register/immediate | Read the source; calculate working RSP minus eight; write working RSP | Store completes | Existing working-RSP order is not a promise of architectural rollback or a resumable snapshot. |
| POP register | Use the current working RSP | Increment RSP and write the loaded destination | A failed read does not reach those emitted updates; full terminal-state qualification needs an admitted observation contract. |
| LEAVE | Set working RSP from RBP | Load saved RBP, increment RSP, then write RBP | The initial RSP update precedes the load; do not assert universal instruction-level rollback. |
| REP STOSQ | Check count; for a nonzero count obtain the admitted operands and DF-selected stride | Commit one complete qword, then update RDI and decrement RCX | Existing bounded observer covers completed iterations and the pending event, with no restart/resume claim. |

[`lowerRepeatedStore`](../../compiler/src/lift/lift.cpp) branches around the
entire access path for a zero count. A failed iteration leaves the earlier
completed qwords intact and does not execute that iteration's RDI/RCX updates.
The existing process tests observe forward and backward failures at the
protected outer return slot and independently test the zero-count/unmapped-RDI
case. They establish selected REP effects; they do not implement MEM.3 growth,
an internal retry, architectural instruction restart or execution resumption.

## LLVM-sensitive obligations

The LLVM language rules relevant here are pointer bounds, alignment, load/store
semantics, function memory attributes and poison. The official
[language reference](https://llvm.org/docs/LangRef.html) states those rules;
the [CPU.3d audit](cpu3d-llvm-semantics.md) identifies the immutable upstream
LangRef source used by that earlier experiment. CPU.3e's concrete obligations
come from the Forge owners and selected observations below.

| Optimization or assumption | Obligation in the selected production path | Required evidence and limits |
| --- | --- | --- |
| Dead-store elimination | A prior guest write that remains observable in retained process-owned storage must still be present at the declared observation boundary. | Compare the complete selected byte window and marks at the fault edge and after retirement. A scalar return alone is insufficient. |
| Load elimination | Eliminating a dead loaded value must preserve a required validation failure and terminal result. | A faulting load with an otherwise dead destination still needs the expected structured failure. Retaining a load instruction is not itself the obligation. |
| Load widening | The architectural event must not require authority over bytes beyond its original extent. | Exercise the exact end of the admitted extent and inaccessible neighbors. Report semantic extent, without inferring the shape of physical or speculative host accesses. |
| Speculation | An untaken guest memory path must not introduce a new observable fault. | A selected no-access path, such as zero-count REP, must complete without entering the event. A taken path provides a separate fault control. |
| Reordering | Committed earlier effects, failing-event effects and later sentinels must remain distinguishable. | Compare the fault edge and terminal retained storage separately; a later sentinel must remain absent after terminal failure. |
| `inbounds` | Guest addresses remain integer calculations; native GEP preconditions apply only after the relevant bounds checks. | Audit dominance for stack/image pointer creation and test invalid guest extents through defined failure paths. An invalid guest address must not become native pointer UB. |
| Alignment and pointer attributes | Scalar byte-addressable accesses must not acquire unjustified stronger alignment or dereferenceability promises. | Inspect the actual baseline and O2 module attributes for the selected cases. `Align(1)` in the source is not a general proof about optimizer inference. |
| Function memory attributes | Resolver effects, result publication and retained writes must remain observable. | The emitter adds no broad manual purity promise to these external runtime calls. Inspect generated attributes and compare outcomes rather than requiring textual call counts. |
| Poison and undefined behavior | Defined guest faults must remain explicit control flow; unsupported accesses must remain classified. | Bounds checks precede pointer dereference. Stack mark `cttz` uses the nonzero form only on the failure edge, where at least one invalid byte was established. Verify modules and execute negative extents separately. |

The existing image resolver uses unsigned range comparisons. It checks
`size >= width` together with `offset <= size - width`; a wrapped intermediate
subtraction alone is not admission. Effective guest address arithmetic uses
ordinary integer add/multiply/subtract operations. The core access preflight
checks request extent overflow before copying. These relationships must be
preserved in the selected emitted artifacts; they do not independently qualify
every address form.

CPU.3d demonstrated elimination of its private stack and helper while preserving
four scalar projections. CPU.3e's managed process buffers have a different
lifetime and observable consumers. The earlier disappearance of private stores
is therefore neither a defect to repair nor permission to discard the selected
retained writes in this task. No general volatile, atomic or optimization
barrier is needed to express the existing managed observation boundary.

## Existing observer and optimizer interaction

The [process integration driver](../../tests/integration/test_process.py) already
redirects calls to `forge_rt_report_scalar_boundary` and
`forge_rt_resolve_process_scalar` to narrow test adapters and inserts one entry
view capture. The [existing process harness](../../tests/support/process.cpp)
delegates to the production operation before reading a failed result. It records
the request width/address/access, tagged fault and bounded stack window. This
is observation of the existing mechanisms, not a second access implementation.

The observer is inserted **before** `opt -S -passes=verify,default<O2>,verify`.
Consequently its observations are part of the optimized test module's effect
contract. Results from that module must be labeled as instrumented observations;
they cannot by themselves prove that an uninstrumented module retains every
internal store or callback. The uninstrumented tagged-result path is a useful
separate control. Baseline/O2 evidence must name the exact observer digest,
input artifacts, optimizer command, output artifacts and execution result.

`printRetired` observes retained owner storage after the active invocation and
routing have been removed, and before the process is closed. It checks that no
stack allocations remain registered. The owner still retains the bytes and
marks, and the harness clears the borrowed view before releasing it. These
checks do not reactivate a guest memory handle and do not authorize inspection
after close.

Generic instruction attribution is narrower than the request address:
`ExecutionChecks::tableOrigin` is set for particular bounded-table operations,
not for every scalar instruction. An experiment with one uniquely selected
faulting instruction can bind the outcome to that fixture site. It must label
that binding as specimen attribution, not a runtime-provided RIP. A mutated
site/width identity should fail that binding even if the memory-fault category
matches.

## Defect handling and evidence interpretation

No executed native macOS ARM64 production divergence is established by this
audit. Source-level concerns remain obligations until a retained specimen,
reference and target outcome demonstrate a mismatch. Any actual divergence
belongs in the CPU.3e defect inventory with the original source/IR/artifacts and
first observed difference. Production corrections belong to the owning CPU,
CPU.2, MEM or EXEC work and are not folded into this qualification change.

A timeout, native crash, translation rejection, unsupported accessible crossing
or harness failure cannot count as the expected architectural memory fault.
Matching scalar values cannot make an optimized successful return equivalent
to a baseline terminal failure. Independently missing baseline or O2 execution
remains incomplete evidence.

## Executed independent reference and observer controls

[`memory_event_reference.py`](../../tests/integration/memory_event_reference.py)
reuses the existing section-local `ReferenceCode` and independent LLVM export
parser to execute the original `stack.exe` and `image.exe` instruction bodies.
It requires pinned Unicorn 2.1.4 and creates a fresh engine per input. The
original PE bytes, LLVM export output, source digests, model configuration and
raw structured observations are retained by the capture.

| Reference subset | Executed observations | Independently compared fields |
| --- | ---: | --- |
| Scalar reads and read-only store | 5 | Three little-endian load results, one unmapped load, one write-permission failure, untouched literal bytes, exact invalid-event width and instruction address |
| Scalar byte/word/dword/qword store/readback | 8 | Two offsets per width, truncated result and the complete selected 32-byte memory window |
| Prior store, dependent load and later sentinel | 4 | Two input values with a successful load or unmapped load, prior bytes, later-sentinel suppression and reference destination preservation |
| Original-body semantic mutations | 5 | Removed prior store, changed access width, removed terminal fault, changed fault site and widened permitted extent |

These are **17 original-reference executions and five executed controls**. The
invalid-memory hook records the actual emulator access, address, width and RIP;
the returned `UcError` must agree with the hook category. Invalid instruction,
fetch failure, timeout, exhausted instruction budget and completion mismatch
remain infrastructure/reference failures. The helper removes the hook and
collects the pinned binding's callback cycles before another input; the tests
check engine release for both successful and failed executions.

The byte formulas use an ordinary mapped x86 stack with an explicit return
sentinel. Unicorn has no Forge initialization marks or protected synthetic
return bytes. Its page-rounded literal mapping also cannot establish a fault
at the original section's sub-page tail. The overflow, protected/uninitialized
stack, partial REP and accessible-cross-row rejection obligations therefore
have separately labeled **Forge contract formulas**, including an independent
integer-bitvector calculation of committed bytes and marks. The REP and
crossing families report zero executed x86 counterparts. This is not a claim
of Windows exception or guard-page equivalence.

Pure `validate_capture` recomputes the complete ordered observation and mutation
matrices, binds selected bodies to retained original PE bytes, checks observer
source identities, and recomputes those independent contract formulas. It needs
neither Unicorn nor native tools. The
[`reference tests`](../../tests/integration/test_memory_event_reference.py)
exercise replay in a separate process that blocks Unicorn imports, and reject
missing/reordered inputs, stale source, corrupt original bytes, wrong width,
wrong fault attribution, missing effects, infrastructure failure relabeled as
a fault, fabricated retry/crossing success and unexecuted controls. All 25 tests
passed with the fresh original-fixture capture during implementation. Without
Unicorn, ten pure comparison/replay tests pass with that capture and the fifteen
emulator tests explicitly skip; without a supplied capture, three pure checks
still run and the seven receipt-replay tests also explicitly skip.

## Supplemental baseline REP finding

The [supplemental inspection producer](cpu3e-memory-events/capture_linux.py)
also executes explicitly retargeted x86-64/Linux versions of the production
managed IR. Its original baseline `repeat_to_address` and
`repeat_down_to_address` zero-count runs report an ABI guard where O2 returns
the expected pattern. This is a preserved **supplemental divergence**, not a
replacement for native macOS evidence and not an ordinary memory-fault success.

The first established difference is around the saved opaque incoming RDI value.
The baseline IR initializes it with `freeze i64 poison`, reads the saved value,
calls the guest body, and compares the restored RDI against that saved value.
In the original `005-repeat_to_address/baseline.linux.o`, the initialization
stores RAX into the guest RDI slot; the later comparison uses RAX after it has
been repurposed for the process-result address. The corresponding Darwin object
uses a comparison of the loaded RDI value with itself. The source IR and both
objects must be retained together: the Linux result does not establish a
Darwin execution failure, and inspecting a Darwin object does not establish
its successful execution. The original IR, objects and disassembly remain in
the [initial divergence bundle](cpu3e-memory-events/initial-divergence.zip).

The diagnostic controls replace the opaque initialization with `freeze i64 0`
in separate test artifacts. Both public REP directions then match their
expected outputs in baseline and O2. That result localizes the observed issue;
it does not establish that concretizing opaque input is an accepted production
solution. A separate valid-IR control replaces the earlier home-slot store's
payload with zero while retaining the store and marks path: four nonzero cases
out of the eight prior-store inputs detect the missing byte effect independently
in each optimization configuration. The remaining zero-value cases are retained
and are not misreported as byte differences.

This observation belongs with the CPU/CPU.2 opaque-value and LLVM code-generation
investigation. Diagnostic concretization used to localize it is separately
identified and cannot replace the original evidence. CPU.3e does not modify
production initialization or lowerings, insert general barriers, delete the
zero-count specimen, or turn the failing baseline into qualified evidence.
