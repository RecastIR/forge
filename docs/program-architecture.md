# Forge program architecture and design contracts

Forge recovers one selected PE function and its reachable statically resolved callees before creating LLVM IR. The private recovered group owns the decoded control flow and validated call sites. Register proofs, address planning, and emission all consume that group. [Recovery interface](../compiler/src/lift/recovery.h) · [Lifting entry point](../compiler/src/lift/lift.h)

## Current Architecture

```mermaid
flowchart TD
    input["Open and snapshot a PE"] --> inspect["Inspect imports and DLL search results"]
    input --> analysis["Analyze unwind records and executable ranges"]
    analysis --> report["Report ranges and findings"]
    analysis --> group["Select an entry and decode reachable blocks and resolved callees"]
    group --> proofs["Prove register and flag definitions"]
    group --> memory["Plan guest addresses and PE image accesses"]
    proofs --> emit["Emit guest bodies, entry adapters and shared image storage"]
    memory --> emit
    emit --> verify["Verify the Darwin ARM64 LLVM module"]
    verify --> publish["Publish LLVM IR"]
    verify --> link["Compile the PE-entry artifact and link the native startup and runtime"]
    link --> process["Run the Mach-O and propagate the guest result"]
    subgraph harness["Differential test harness"]
        variants["Verify baseline IR and produce verified O2 IR"]
        native["Compile with llc, link and run both native harnesses"]
        wine["Run the original Windows fixture under Wine"]
        compare["Compare exit status and both output streams"]
        variants --> native --> compare
        wine --> compare
    end
    publish --> variants
```

| Stage | What it owns and what crosses the boundary |
| --- | --- |
| File input and PE parsing | Validates the open descriptor, captures physical identity, and snapshots file bytes. [Snapshot and parse policies](#pe-snapshot-and-stage-policies) [Input](../compiler/src/pe/input.h) · [Image contract](../compiler/src/pe/image.h) · [Parser](../compiler/src/pe/pe.cpp) |
| Inspection and analysis | Inspection produces a detached module and DLL dependency report. Function analysis retains the image and discovers candidate function ranges. [Discovery rules](inspection.md#function-discovery) [Inspection](../compiler/src/pe/dependencies.cpp) · [Range discovery](../compiler/src/analysis/analysis.cpp) |
| Recovery | Select an exact eligible start and decode only reachable blocks and resolved callees. The recovered functions retain validated ranges, ordered instructions and CFG successors, including parallel edges. Each resolved call records its caller, block, instruction and continuation. Guest targets identify the callee and the evidence for its address. External targets identify the IAT slot, owning descriptor and service binding. The guest return address is the RVA immediately after the call, adjusted by the guest image base. Recovery follows that address as a continuation only when the callee can return. A returning call needs an in-function continuation. A terminal call can end at the exclusive end of the function. Each guest callee’s incoming-site index refers to its callers’ records. [Recovery](../compiler/src/lift/recovery.cpp) · [CFG discovery](../compiler/src/lift/cfg.cpp) |
| Group analysis | For the selected entry contract, compose register-bit and flag effects to a fixed point and propagate caller definitions. The address worklist uses the selected guest base, argument and return facts, and recovered continuations to determine stack access routes and select image bytes. Finish relocation, permission and budget checks before creating an LLVM module. [Group analysis](../compiler/src/lift/group_analysis.cpp) · [Call-flow proof](../compiler/src/lift/call_flow.cpp) |
| LLVM emission | Select the Darwin ARM64 data layout, declare the guest bodies, and emit the adapter and shared image resolver. Each body lowers the recovered CFG using the proofs and checked memory routes. The module owns its LLVM globals and their initialization. [Body emission](../compiler/src/lift/lift.cpp) · [Image storage](../compiler/src/lift/image_memory.cpp) · [Entry adapters](../compiler/src/lift/execution_context.cpp) |
| Verification, CLI and publication | Verifies and hands off the generated module. The CLI owns options, diagnostics rendering, and exit status. [Compiler interfaces and publication](#compiler-interfaces-and-publication) [Lift executor](../cli/src/commands/lift_execution.cpp) · [Publication](../compiler/src/output/publication.cpp) · [Core contract tests](../tests/unit/lift.cpp) |
| Generated code and native execution tests | Checked stack operations, image lookup, traps and any image initializer are emitted into the LLVM module. Only the CLI links CLI11. LLVM supplies PE/DWARF readers, MC decoding and IR services. Native test rules invoke `opt` and `llc` and link an ARM64 harness. The Wine reference environment belongs to testing. Function lifts publish IR. Executable lifts run the configured optimizer, ARM64 backend, and native linker, verify the Mach-O and atomically publish it. [CLI dependencies](../cli/CMakeLists.txt) · [Compiler dependencies](../compiler/CMakeLists.txt) · [Generated memory operations](../compiler/src/lift/memory.cpp) · [Native build rules](../tests/CMakeLists.txt) |
| Native runtime | The compiler and runtime build independently and share the service catalogue and ABI headers. Generated ARM64 code calls linked C adapters and, for a managed artifact, borrows the process-owned execution context and bound image. The host or standalone startup adapter drives the process ABI. The runtime architecture owns the component and lifetime contracts. [Runtime component boundaries](runtime-architecture.md#runtime-component-boundaries) · [Import-to-adapter path](runtime-architecture.md#from-pe-import-to-native-call) · [Function-entry ownership](runtime-architecture.md#function-level-entry-ownership) |

### Exception scopes at the PE entry

An AMD64 unwind record that declares an exception or termination handler must include its complete aligned handler RVA. Function discovery marks a truncated record invalid. Executable readiness reports the entry's unwind and language-handler RVAs even when instruction recovery stops first. For a version 1 exception handler, Forge follows a file-backed RIP-relative jump thunk to its owning named import. When KERNEL32 or MSVCRT supplies `__C_specific_handler`, Forge checks the declared count against the available bytes. For a single filter scope it records the protected half-open range, the filter's eligible function entry and the in-function continuation. Reporting the scope requires loader-stable function table entries and unwind metadata for both the owner and the filter, as well as stable thunk bytes and import identity. If the filter metadata can change, the report retains the declared count and explains why the scope could not be verified. [Scope analysis](../compiler/src/analysis/exception_scope.cpp)

A reachable language handler prevents executable publication. The generated fault path can return a tagged failure to the host. Invoking the guest filter also requires a faulting guest PC and Windows exception context, a guest-frame walk, and defined resume or unwind behavior for the filter's result. [Executable admission](../compiler/src/lift/executable.cpp)

### Recovering a called leaf without unwind metadata

Group discovery obtains the PE loader-write ranges once for recorded-function and inferred-leaf checks. A recorded body must have a disjoint half-open extent, including any padding or inline data. This applies to standalone entries, recursive roots and callees reached through either call kind. A write starting at the exclusive end is disjoint. An overlap in a callee is reported at the originating call with the target and first overlapping RVA. An overlap in a standalone entry produces `LIFT_IMAGE_MEMORY` with its recorded extent, unless a register-call or jump-table proof provides a more specific diagnostic.

Windows x64 can unwind a true leaf by simulating its return. Such a function can omit its exception-directory record. Forge still requires an eligible unwind record for the externally selected entry. It follows reachable resolved calls to exact recorded entries first. The remaining exact call targets supply the only starting points for leaf inference. PE analysis continues to report the observed records and gaps. [Windows x64 unwindability](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention#unwindability)

The shared CFG decoder starts at the target, inside one file-backed executable section. Its window ends at the first observed function boundary, the end of file-backed bytes, or 64 KiB from the entry, whichever comes first. Ineligible or conflicting records also fence decoding. A trailing partial runtime-function record leaves the set of claimed ranges incomplete, so only recorded functions can be recovered from that image. Each candidate may decode up to 4,096 distinct reachable instructions. The full encoding of each reachable instruction must be free of base relocations and loader-written slots, including the TLS index and import address table. The group claims the half-open byte spans of reachable instructions. A branch can skip embedded data, padding, or another independently called leaf. The original source-level boundary and ownership of skipped bytes can remain unknown. An overlap between distinct entries rejects the lift, including a shared instruction tail. [Leaf recovery](../compiler/src/lift/leaf_recovery.cpp)

Every branch and fallthrough must stay within the window and land on an instruction boundary. At least one reachable plain return is required. Loops may return to the entry or run forever along one path. A wholly return-free graph, an edge below the entry, or fallthrough beyond the window has insufficient evidence. When decoding fails at an internal fence, Forge can inspect up to 15 file-backed bytes in the same section to establish that an instruction crosses it. The diagnostic identifies the in-window bytes and the originating call. An invalid encoding retains its decoder error. The group identifies a function by its image and explicit entry RVA.

The supported instruction and operand model must establish that every reachable instruction preserves RSP and all nonvolatile GPRs until RET. Every explicit integer source, destination and effective address must use modeled operands. Reads of nonvolatile registers are allowed. Partial and conditional writes, pushes, pops, and save/restore pairs disqualify the candidate. Stack arguments, caller-provided pointers and PE data use ordinary checked memory semantics. Nested calls, unresolved transfers, and unmodeled instructions, including SIMD and floating-point control operations, prevent inference. A validated leaf joins the ordinary group with its recovery origin, bounded section view, CFG and incoming call sites. Multiple calls share one guest body. [Operand model](../compiler/src/lift/operands.cpp) · [Recovery contract](../compiler/src/lift/recovery.h)

### Statically resolved register calls

While tracing, Forge checks that a register call has a possible producer before decoding its continuation. Recovery then checks the finished graph, including boundaries discovered later through branches or jump tables. A `CALL64r` can read the full-width GPR last written by a RIP-relative `LEA64r`. Only the single-byte `90` and the supported alignment NOPs may appear between them. A branch or table edge entering after the LEA starts a separate block and breaks the proof.

The pinned MinGW startup also loads a pointer from a RIP-relative cell, dereferences it in the same register, tests it against zero, and branches past its call when null. Recovery follows this chain when both pointer fields occupy read-only, non-executable image data and each has exactly one matching DIR64 relocation, clear of loader writes. Up to four independent register-only argument setup instructions may intervene on the nonnull path. An alternate incoming edge anywhere after the first load through the call invalidates the proof. The call retains its runtime target equality check and the original guest argument setup. This resolves a call made by guest startup. The PE TLS directory independently identifies callbacks for loader dispatch. [Guarded pointer proof](../compiler/src/lift/guarded_call.cpp)

The caller must have a recorded extent in immutable, file-backed executable code free of base fixups and known loader writes. A dynamic relocation table with an unknown write footprint prevents this proof. For the LEA form, recovery adds the signed 32-bit displacement to the **end of the LEA** and checks that the result fits in an RVA. For the guarded loads, it resolves the relocated fields against the preferred image base. Both targets must pass the same unwind and leaf discovery rules as a direct target. The selected guest base plays no part in discovery.

The caller owns one record per call instruction. Its evidence RVA identifies the LEA or first pointer load for a register call, or the call instruction for a direct call. The callee’s incoming index and interprocedural proofs borrow that record. During emission the original instructions compute the guest register. At the CALL the actual register value must equal the selected guest base plus the validated callee RVA. A mismatch traps before the return slot or RSP changes. Successful calls share the existing guest body and activation checks. [Execution and failure tests](../tests/integration/test_indirect.py)

### Writable local pointer cells

Only recovery rooted at the original PE entry can admit a `MOV r64, [RIP + disp32]` immediately followed by `CALL` through the same register. RSP is ineligible. Every incoming edge must pass through that one full-width producer. A second definition of the same value cannot justify an edge around the load.

1. **Establish ownership.** Validate the ordinary and delay import index first. Any intersection with a descriptor's address table, its null terminator or the aggregate IAT directory retains the import path and its diagnostics. An invalid index or a failed binding never authorizes guest dispatch.
2. **Validate the candidate.** The entire aligned qword must have private, readable, writable, non-executable, file-backed storage. Exclude shared, noncached or discardable sections, directory bytes, recorded functions, loader writes and conflicting or dynamic fixups. One exact DIR64 relocation and the preferred-base value must identify a stable, immutable, unwind-backed guest function entry. This rule admits neither inferred leaves nor import thunks as local targets.
3. **Prove the bytes up to the load.** A call admitted on a [guarded initial target](#guarded-initial-target) skips this step. That basis is experimental. For every other cell, walk backward through decoded fallthroughs, explicit branches, table edges and every admitted caller to PE entry. Check loop iterations, including paths through resumed calls. The walk charges up to 256 distinct function and instruction pairs and 256 predecessor edges per site. A scalar RIP-relative store needs a known, disjoint byte interval within the image. Checked stack-only pushes and CALL frames cannot alias the cell. A scalar MOV through RBP or RSP requires a separate [frame-store proof](#frame-stores-during-recovery). Reject possible overlaps, unknown effects, independent callback entries, pre-entry TLS callbacks and exhausted budgets. An earlier returning call requires a validated [service effect](runtime-architecture.md#returning-service-effects) that preserves private image data. Entering the current activation follows the caller prefix without assuming anything about a completed call.
4. **Settle before publication.** Stage an eligible target on the ordinary return worklist. Repeat the proof on the settled graphs before partitioning. Check for additional callback origins before exposing the group, including partial results. A lost proof discards the attempt and blocks that site on replay. After eight such invalidations, recovery refuses further local candidates. Caller-input revocation also rebuilds these proofs. Only settled attempts reach the binding observer. For a guarded initial target the repeated test is the single adjacent producer alone, and callback origins do not apply.

The recovered guest call records the MOV as evidence, the next PC as its continuation, the cell and its admission basis: prefix proof or guarded initial target. [Readiness reports](diagnostics.md#writable-cell-calls) carry all of it. Only a possible return resumes decoding. The load still uses checked guest memory, the cell stays writable, and guest argument setup and the target body retain their normal semantics. The existing 64-bit live register check compares against the selected guest base plus target RVA before changing RSP or writing the return slot. A mismatch reports `FORGE_RT_FAULT_CONTROL`. Behind a step 3 proof the check cannot fire in a guest that keeps to the proved paths. For a guarded initial target nothing shows that the cell still holds its initial value, and the check alone relates the live value to the admitted target. In both cases it compares against one target that recovery established. It never selects a target, and it cannot supply ownership, validation or a destination that recovery did not find. Stack reloads, memory-indirect calls and tail jumps have separate rules.

For example, the mapped errno write allowed on a managed `atoi` return is disjoint from a private image cell. The proof still checks the caller’s store of EAX and all earlier predecessors. A resolved `strlen` call has no declared preservation guarantee and stops the walk.

[Local proof](../compiler/src/lift/local_call.cpp) · [Recovery](../compiler/src/lift/recovery.cpp) · [Synthetic contract](../tests/integration/test_local_call.py)

#### Guarded initial target

**Experimental.** This admission basis exists to be measured on [#156](https://github.com/RecastIR/forge/pull/156). It is not accepted policy, and no call admitted on it is supported. [Section 5.2](research/block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid) and [REC-08](research/architecture-integration/int1b/capability-matrix.md#rec-08) exclude it as written and are unchanged. A working-session answer on 2026-12-18, recorded in the [scope on #153](research/application-workloads/a2-rec4-independent/rec5-scope.md), allowed the experiment. No approval is recorded on a pull request. [Report and open decisions](research/application-workloads/a2-rec5-load-only/README.md#decisions-that-remain)

For a cell that passes steps 1 and 2, recovery scans the image for anything that names the cell. When the scan finds nothing, recovery admits the relocated initial target without step 3. The admission basis is a **guarded initial target**: recovery knows what the cell held when the image was loaded, and generated code compares the live register with that one value before RSP or the return slot changes.

**This is not a proof that the cell is constant.** The cell stays private, writable guest memory. A store through a pointer computed from something else can replace its contents with another legal function pointer, for example another recorded function entry. Windows would call the replacement. Forge raises `FORGE_RT_FAULT_CONTROL` at the call and the guest stops. A program that does nothing invalid can therefore behave differently under Forge. The fault is the same one an invalid value raises, and it [names neither the site nor the value](diagnostics.md#writable-cell-calls).

The scan reads the image and the cell alone. It never reads what recovery has decoded, so discovery order cannot change its result. Recovery runs it once per cell and reuses the result in every replay.

**What the scan excludes.** Each row is a way the image itself can name the cell. Finding any of them leaves the cell on step 3.

| Excluded | How it is found |
| --- | --- |
| Code that can differ from the scanned bytes | Any writable or discardable executable section. Every executable section is scanned over its whole virtual extent, including the zero-filled tail. |
| A store through an operand that names the cell | A modeled integer store whose RIP-relative operand overlaps any of the eight bytes. |
| A write whose extent recovery does not model | Any other instruction that can write memory through a RIP-relative operand that starts in the cell or up to 63 bytes below it. |
| The cell's address formed in code | An LEA of any of its eight bytes. |
| The cell's address or RVA as a value in code | A 32-bit value equal to its RVA. A 64-bit value equal to its preferred address. A 32-bit value equal to that address after zero or sign extension. |
| A displacement into the cell that no instruction owns | A four-byte field that names the cell as a RIP-relative displacement and belongs to no decoding. |
| The cell's address in relocated data | A DIR64 value that resolves to any of its eight bytes. A fixup of another type, or conflicting fixups, anywhere in the image. |

The scan reads a signed 32-bit displacement at every byte offset and allows a trailing immediate of 0, 1, 2 or 4 bytes. Targets use signed 64-bit arithmetic and are judged by their low 32 bits, which is what an address-size prefix keeps. The two differ only in an image that spans more than 2 GiB. Every instruction that decodes with such a field as its RIP-relative displacement is judged, at every alignment. A load, a compare, a test and a call or jump through the cell only read it.

**The literal rule is strict for this experiment.** A matching value refuses the cell wherever it appears in code, even when an instruction owns it as a displacement. The ModRM byte before a RIP-relative displacement is also an accumulator-immediate opcode, so the image cannot show which decoding executes. A false match refuses, which is safe. Whether the rule stays is an open decision.

**What the scan does not exclude.** None of these appears in the image as a reference to the cell.

* A store through a register or a stack slot that holds a computed address. The address of a neighbouring object plus an offset is enough.
* A write made on the guest's behalf by a runtime service that receives such a pointer.
* A bit-test instruction whose register operand selects a byte outside its own operand.
* An address kept in data without a relocation.
* A processor state save that starts more than 63 bytes below the cell.

Each leads to the control fault described above when the stored value differs from the admitted target. The scan also depends on content-stable code, like every other recovery fact.

**What stays.** Import precedence in step 1. Validated private storage, the one exact DIR64 relocation and the one eligible unwind-backed target in step 2. The adjacent full-width load. The single-producer test, repeated in step 4 after discovery settles. The checked guest load, the fault order, the 64-bit comparison before RSP or the return slot changes, and protected returns. The 256-position and 256-edge budgets, the refusal of independent callback entries and the refusal of pre-entry TLS callbacks belong to the step 3 walk. They are not consulted for a guarded initial target, because no prefix is walked.

**A failed scan is not an error.** The cell keeps step 3 exactly as written, with its budgets and the eight-replay limit. A refusal there also names the first reference found, for example `the image scan refused a guarded initial target: store at 0x103b`.

#### Frame stores during recovery

For a scalar MOV store of 1, 2, 4 or 8 bytes with a single RSP or RBP base and a signed displacement, [frame analysis](../compiler/src/lift/frame_store.cpp) asks whether **every byte** lies in guest stack storage on every path that reaches the store. Executable mappings must keep the [stack](../runtime/include/forge/process.h) and private PE reservation disjoint at the selected base. This is a recovery fact only. Guest address calculation, access checks, data, marks and faults keep their existing semantics. No per-function address facts from later group analysis feed discovery.

Let `S` be RSP at the current activation's entry. The stack occupies `[0x70000000, 0x70001000)`. A PE root without incoming calls starts at `0x70000fd8` with `floor = -4056`. With direct CALL origins, the [checked frame reservation](../compiler/src/lift/memory.cpp) guarantees the eight-byte return slot and 32 bytes above it. A nested entry can be near the stack bottom. Start with `floor = 0` in that case. Reject unknown, independent, tail or provisional origins. Allow an entire interval only inside `[S + floor, S)` or `[S + 8, S + 40)`, excluding the live return slot.

* Start with RSP offset zero. Track 64-bit immediate ADD/SUB and checked PUSH/POP. An adjustment alone grants no storage. Successful stack operations and CALL reservations can lower `floor`. Bound tracked offsets to `[-4056, 0]`. Even at the bottom of the stack, none of these intermediate bases can underflow. Decode a signed disp32 and compute both store endpoints in signed 64-bit arithmetic before checking containment.
* Only a full-width LEA from unindexed RSP establishes RBP. A write through any alias loses it. Reject a pivot or unequal RSP offsets. Joins retain a common RBP definition and offset and the weakest proven depth. Propagate losses around backedges, including edges to the entry.
* Crossing a CALL needs a returning import or an admitted direct guest call with a decoded route to RET. Nested direct calls need their own return evidence. Failed calls, diagnostic continuations, provisional targets and cycles without a return cannot supply it. [On successful resumption](../compiler/src/lift/lift.cpp), the return checks restore RSP. The service bridge leaves RBP intact. Modified guest nonvolatiles must match saved bits and marks. This says nothing about earlier writes by the callee. The local proof still checks the call's image effects separately.

Collect predecessors on demand from the staged CFG, then solve forward from the entry or previously settled inputs. One local proof shares at most 1,024 frame positions and 4,096 edge visits across stores, including origin checks, return searches, duplicate edges and repeated propagation. Failure or exhaustion refuses the proof. Partitioning, replay and later attempts never reuse these facts. The original 256-position, 256-edge and eight-invalidation limits still apply independently.

### Direct tail transfers

An unconditional relative jump inside a recorded function remains a local CFG edge. A jump outside its extent can select a translated guest body or a validated import thunk. A guest-body transfer requires an exact, eligible, unwind-backed entry in file-backed executable memory. Both source and destination require immutable code. A dynamic relocation table with an unknown write footprint prevents proof. Every exception-directory row identifying the target and its complete parsed unwind record must be in immutable file-backed storage, free of base relocations and loader writes. The target extent passes the same overlap, relocation and loader-write checks as a called function. Recovery records the jump instruction and target on a block terminator with no local successor or continuation. Executable readiness exposes resolved jump targets in `tail_transfers`, including progress before a later dependency fails. A rejected recursive tail edge is omitted from this list. An unrecorded guest entry or an interior address cannot establish the guest-body proof. Inferred leaves retain their bounded local-branch rules.

The return worklist propagates a reachable RET or a returning import back along tail edges. Only an architectural CALL resumes decoding at its next instruction. Register-bit and flag effects compose across the jump. Address analysis carries the live registers, spill facts and original frame coordinates into the target. A full-width read of the protected guest return slot records the reading function. If the value is dereferenced, image selection follows incoming tail edges back to each CALL that created the slot and selects the requested bytes at its continuation. Native callback and outer entry frames contribute no guest continuation. Recovery rejects a guest transfer cycle containing a cross-function tail edge.

LLVM lowers a guest-to-guest jump to a `musttail` body invocation followed by an immediate native return. Bodies share the same execution context, original frame RSP and active callback ceiling. A nested guest CALL uses that frame RSP to check shadow space even if an earlier body changed the live RSP. The original caller checks the return marker and every nonvolatile potentially written along the tail chain. A terminal or fault outcome skips its normal continuation. [Recovery](../compiler/src/lift/recovery.cpp) · [Lowering](../compiler/src/lift/lift.cpp) · [Executable fixture](../tests/fixtures/executable-tail-jump.s)

### Conditional branch evaluation during recovery

Recorded AMD64 function discovery can select one edge of an in-function signed `JLE` before either successor enters the worklist. Starting at the branch, it examines up to 32 contiguous preceding instructions in the same straight-line region. This local proof starts with unknown inputs and mutable memory. Calls, block entries and other transfers bound its window. The evaluator accepts 32- and 64-bit integer moves, copies, subtraction and comparison, RIP-relative address formation, and validated RIP-relative qword pointer loads. Narrow writes discard the affected register fact. Unsupported instructions conservatively discard register and flag facts. An absent definition, an unsupported predicate or exhausted evidence retains both successors. [Evaluator](../compiler/src/lift/branch_proof.cpp)

Image-address facts carry a symbolic guest base. Full-width subtraction of two such addresses cancels that base. Integer arithmetic wraps at operand width, and a dword destination zero-extends. Signed comparison uses the operand width of the flag-producing CMP, including when its subtraction overflows. Pointer fields require one exact DIR64 fixup, stable private immutable data and exclusion of loader-written or conflicting ranges. The PE parser excludes overlapping section ranges, and the runtime permits protection changes only on eligible writable pages, which preserves the [sealed-image contract](guest-memory-architecture.md#sealed-image-contract). The proof also requires stable instruction bytes and excludes dynamic relocations. Loads, address checks, stores, flags and calls preceding the branch follow their ordinary lowering and fault contracts. [Pointer validation](../compiler/src/lift/guarded_call.cpp) · [Managed page protections](runtime-architecture.md#managed-guest-page-protection)

The original decoded Jcc owns its proof and operand-definition RVAs. An admitted edge into the sequence after its first required definition revokes the proof. Discovery queues the omitted successor even when the newly discovered predecessor enters code already decoded. Return continuations and table targets take part in the same check. The graph grows until discovery settles, then partitioning, return analysis, calls, memory selection, readiness and emission consume the effective successors. Independently admitted callees and lifecycle roots retain their own reachability.

A recorded guest body can also select an in-function `JE`, `JNE` or signed `JLE` immediately following a 32- or 64-bit register/immediate `CMP`. Recovery collects register values at each admitted direct, resolved register, bounded-table or tail transfer. The last 32 straight-line caller instructions can establish an integer through an immediate move, register copy or self-XOR. A dword write defines the full GPR by zero extension. Narrow writes discard the destination fact. Calls and block entries bound the caller window. The selected root and independently admitted initializer or termination callbacks supply unknown inputs. PE TLS directory entries describe a separate loader invocation, which remains gated. [Call input analysis](../compiler/src/lift/call_inputs.cpp)

One shared body can use a value only if all its admitted origins agree at the comparison width. A bounded backward walk checks that every decoded path to the comparison carries the entry register, including edges back to the entry. An ordinary guest call stops this walk. A bound returning import can carry a nonvolatile GPR through its checked return. The CMP sets the flags on every admitted edge to the Jcc. Guest loads, faults, writes and calls along those paths execute normally.

Discovery rechecks caller definitions and callee paths as CFG edges and return continuations appear. Before handing off either a recovered group or a partial failure, it meets the final admitted origins, including callbacks found during ordered scan and forwarded registration. Losing a proof records its cause and restarts recovery from the selected root with that branch open. This rebuilds returnability, calls, and published bodies together. Both the callee predecessor walk and the incoming call ancestry walk have a 256-edge budget. Recursive groups and exhausted walks yield unknown. After eight invalidated attempts, the final pass disables caller-dependent proofs, including at comparisons first reached during that pass. Local signed comparisons keep their own proof rules. The recovery regressions cover both graph budgets, replay exhaustion and late call-site evidence in an unpublished body when discovery fails. [Regression fixture](../tests/fixtures/executable-call-input-limits.s)

Executable diagnostics expose the comparison, contributing definitions, pointer fields, original destinations and outcome in `branch_proofs`. For a caller-dependent branch, `incoming` gives the register, width, value and defining instructions at each guest call. The record identifies the selected and omitted RVAs. `revoked_branch_proofs` retains the earlier evidence, restored successor and reason. Finalized functions retain this evidence if another body later fails recovery. `execution_imports` reports services encountered through recovered transfers, including an identified binding failure. `load_imports` reports the original descriptors and IAT slots. The existing `imports` list also includes bindings encountered during eager admission. [Startup measurements](../tests/differential/fixtures/startup/README.md#startup-comparison-results)

### Imported call recovery

The production service catalogue binds imports by normalized DLL and exact symbol. Its declaration identifies services that require a managed process. A validated terminal IAT call such as `ExitProcess` ends its path. A guest call suspends its fallthrough until a reachable `RET` in the callee proves that execution can resume there. This also handles recursive groups. An independent branch or jump-table edge can still reach the bytes after a terminal call. Recovery borrows the selected declaration. Address analysis and LLVM emission read the same argument locations and widths, with the CALL push accounting for their eight-byte difference in stack coordinates. The runtime supplies statically typed native adapters. [Windows x64 service contract](runtime-architecture.md#12e--windows-x64-abi-bridge)

Pointer analysis reads argument facts before any service write or volatile clobber. It selects proven non-executable image data with the required permissions. For runtime-obtained managed data pointers, the service direction determines which eligible sections receive backing. Both paths retain protected holes and mapping budgets. Stack buffers use the current activation and byte marks. Read-only calls preserve disjoint saved pointers. Output and in/out calls invalidate possibly overwritten saves before subsequent instructions can use them as evidence.

The PE reader walks ordinary and delay descriptors with bounded, eight-byte thunk reads. Each descriptor records its source RVA and file offset, DLL spelling and normalized identity, original lookup RVA and first IAT RVA. The position of a symbol identifies its lookup entry and slot in the owning snapshot. An IAT call triggers the full identity walk. Function discovery alone can skip symbol details. Loader-write exclusions use the same descriptor and thunk reader and also protect slots when the aggregate IAT directory is absent.

The parsed image builds the binding index on its first executable import lookup. All lifts of that snapshot share the immutable result or the same ownership failure. Recovery attaches the requesting instruction to its own copy of a failure.

The binding index checks both table extents, matching indices and terminators, and disjoint slot ownership. Each ordinary and delay descriptor must have stable destination fields and table terminators. The null descriptor terminating each directory must also survive relocation and loader writes. A slot claimed by a TLS index, a load-config field or delay-module handle cannot supply an executable binding. Unbound entries must agree. An unbound image with no original lookup table can identify a name through its IAT. A bound ordinary descriptor needs a separate, intact lookup table disjoint from bound address storage. The descriptor, DLL name, hint/name record and lookup entries through the selected slot must survive relocation and loader writes. An unbound shared lookup slot is consumed before the loader replaces it. Inspection reports a bound slot without lookup identity as `{"unresolved": true}`. Malformed records yield a PE diagnostic. A valid slot for an unsupported service yields a lifting diagnostic with the call and import identity.

For a RIP-relative memory CALL in an unwind-backed caller, recovery adds the signed displacement to the end of the decoded instruction and looks up the exact IAT slot. The caller’s canonical site holds either a guest target or an external service with its descriptor and slot. Only guest targets have incoming guest edges and body-return summaries. An external transfer supplies explicit generated and carried register and flag masks. The existing fixed point composes those effects through joins, loops and nested guest returns. [Runtime contract](runtime-architecture.md#lifted-last-error-services)

A direct `CALL rel32` can also reach an ordinary linker thunk containing exactly `FF 25 disp32`. Recovery verifies the six instruction bytes in immutable executable image storage, checks for overlaps with runtime-function records, inferred instructions, other thunks, base relocations and loader writes, and binds the RIP-relative destination through the same IAT lookup. The caller retains its single guest return slot and its original continuation. Non-returning imports terminate the caller’s path at the call instruction. This proof applies to the single-instruction thunk at the direct call target. [Recovery](../compiler/src/lift/recovery.cpp) · [Native service fixture](../tests/fixtures/executable-import-thunk.s)

A direct unconditional `JMP rel8` or `JMP rel32` leaving a recorded function can reach the same six-byte thunk. Readiness records the thunk RVA as the tail target together with its IAT slot, DLL and export. A stable thunk whose export lacks a catalogue binding reports the transfer instruction, thunk, slot and import identity at the failed binding. A failure inside an admitted callback keeps its source transfer in the partial readiness report. The failing jump carries its own destination and import identity. Register-indirect tail jumps still require a separate control-flow proof.

Inside a recorded function, a near memory jump can address the ordinary IAT directly. Recovery decodes `FF 25 disp32` or `48 FF 25 disp32`, adds the signed displacement to the end of that instruction and validates the RIP-relative operand, caller bytes, complete slot ownership and import identity through the ordinary binder. The service catalogue supplies its signature, managed-process requirements and return behavior. The jump ends the block. Its `tail_transfers` row carries the instruction RVA, IAT slot, DLL and export, with `target_rva` set to JSON null. Binding failures carry the jump's complete bytes and available import evidence. The relative jump and direct IAT forms share the same service bridge.

The import bridge decodes arguments from the live guest stack. At a tail jump, the fifth argument occupies `[RSP+40]`, above the original return address and four home slots. An ordinary guest CALL carries proven stack arguments into the wrapper at their callee-entry offsets. A DWORD store establishes four bytes of a slot. A QWORD pointer requires eight initialized, concrete bytes at the call. An intervening partial store can invalidate the address proof while leaving those bytes defined. Managed data-buffer services check the resulting guest VA. The jump leaves RSP untouched. Service success returns control to the activation that owns the return marker and nonvolatile checks. Only that activation consumes the return slot for an ordinary guest caller. Process termination, adapter failure and guest memory faults propagate before the caller resumes. The instruction after the jump supplies no local continuation. A callback has four home slots. An implicit argument read past their known end is rejected during lifting, just like an explicit load. A callback may allocate outgoing stack space for a nested call. [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170) · [Executable regression](../tests/fixtures/executable-import-tail.s)

Recovery saves a failed tail binding and explores the guest caller's continuation because the wrapper might return. A CFG failure in that continuation owns the primary diagnostic. When the caller CFG succeeds, recovery reports the wrapper's saved binding error before lowering. A failing tail inside a managed callback carries only its own import evidence. If its displacement falls outside the guest RVA space, the import fields are absent. The caller site and callback target still identify the registration or initializer that admitted the callback.

Initializer, registration and cleanup tails use the managed callback protocol below. A forwarded registration uses the proven incoming guest transfer as its origin. An initializer or cleanup callback builds its frame below the live service RSP, bounded by the original activation. A callback that terminates or faults supplies the pending execution result. Function-only lifting retains its managed-process requirement for these services.

An address argument without guest-memory access is ordinary data at the bridge. `msvcrt.dll!__setusermatherr` passes its handler as such an argument, so its call or tail adds no guest edge and the handler body is not recovered. The runtime only retains the value. Admitting a service that can deliver a CRT math error would need its own target proof and callback contract. [Math-error registration](runtime-architecture.md#legacy-msvcrt-math-error-handler-registration)

For a PE-entry executable, recovery can also trace up to 256 distinct predecessor instructions through branches, jump-table edges and loops to a full-width RIP-relative load of one ordinary function IAT slot. Each incoming path must carry that same slot. A [writable local pointer](#writable-local-pointer-cells) requires separate evidence and cannot substitute for a failed binding. The proof rejects an uninitialized path, register clobbers (including partial writes and volatile registers across calls), and ambiguous identities. The process loader publishes the slot's read-only guest value. Before pushing the return address or invoking the service, generated code compares the live register against that value and reports a control fault on mismatch. [Register-call fixture](../tests/fixtures/executable-import-register.s) · [Runtime contract](runtime-architecture.md#imported-function-addresses)

### Bounded indirect calls through pointer tables

For an ordinary memory CALL in an unwind-backed caller, Forge can prove a reverse traversal of an aligned array of guest function pointers. Recovery recognizes the decoded register roles and control flow. A RIP-relative address or an immutable relocated cell supplies the base. The low DWORD of the header supplies the count. A DWORD of all ones selects a forward qword scan for NULL. The zero guard precedes cursor initialization. The cursor and end pointer occupy distinct nonvolatile registers, and the returning loop subtracts eight before testing for another iteration. Recovery checks incoming edges again on the completed CFG, including edges discovered after a callee returns. The current supported instruction shapes are exercised in the [SDK-free fixture](../tests/fixtures/executable-bounded-call.s).

The call-site record owns its slot range and sorted eligible target RVAs. Validation reads loader-visible bytes, checks exact DIR64 fields, and accounts for zero-filled tails. Recovery reserves explicit counts before reading slots and charges each nonterminating sentinel entry as it scans. Duplicate slots count toward the limits of 1,024 entries per list and 4,096 per caller. The final NULL probe is allowed at either limit. The image planner uses the recovered extent for the header and scan reads. In immutable executable sections, it enables relocation only for validated table slots outside function extents and protected metadata. Writable data uses the normal process backing.

The live header selects the traversal. If a counted table changes to sentinel layout, the scan can terminate at any aligned NULL within the original slot range. An initially sentinel-terminated table also admits a scan read of its original terminator. An out-of-range probe faults before reading guest memory. The CALL reads the current slot through checked guest memory and dispatches on its full guest VA at the selected image base. The caller owns one architectural return address and its shadow space. All alternatives share the ordinary call-frame and return checks. Returning alternatives contribute register, flag and address facts to the caller. Terminal exits and faults propagate through the activation. A zero-trip list has no required target. A NULL or unadmitted target at an executed CALL raises a guest control fault. The executable readiness JSON includes the table range and initial targets in `bounded_calls`. A failed CALL inside an admitted callback identifies the inner instruction and its incoming call site. If the inner CALL has its own table proof, both recovery and image-planning diagnostics describe that table. The incoming table supplies the evidence when the inner CALL lacks a table proof. A source-stability or PE initialization failure that precedes target recovery identifies the unresolved CALL and leaves its destination absent.

For a forward register CALL, two RIP-relative LEAs establish the first slot and exclusive endpoint in distinct nonvolatile registers. An equality branch skips the empty interval. Each iteration loads a qword through the cursor, tests that same register, skips the CALL on zero, adds eight to the cursor and branches back to the load while the cursor differs from the endpoint. Recovery checks the completed graph for other entries into the sequence, including edges that appear when another guest call gains a returning continuation. Image planning checks eight-byte alignment of both endpoints at the selected guest base, including an empty interval. The original load checks its slot against the recovered interval. At the CALL the dispatcher compares the live register with that site's admitted guest VAs before pushing the guest return address. A qword store through the same cursor between the NULL guard and CALL uses the recovered interval and the ordinary guest write-permission check. A failed managed access reports the bounded CALL and table alongside the fault address, access and reason. A successful store can change the slot for a future load. The current call still uses the value already in the register. Forward readiness records include `pointer_load_rva`. An aligned empty range can sit at the exact end of an eligible section, even when another section starts there. It selects zero bytes. A reached call with zero admitted targets faults. [Forward-call fixture](../tests/fixtures/executable-forward-call.s)

A persistent-cursor walk calls through a register that it loads from a slot selected by a writable cursor cell. The pinned MinGW startup inputs use this shape in their destructor helper. [Startup results](../tests/differential/fixtures/startup/README.md#persistent-destructor-cursor) Recovery looks back from the register CALL, skipping padding NOPs, for four instructions: a RIP-relative qword load of the cell into a cursor register, a qword load through that register into the target register, a self-TEST of the target, and a JE whose destination lies beyond the CALL. That destination is the NULL exit. A JE to the CALL's own continuation is the forward-loop shape and never forms a cursor proof.

The cell must be aligned, non-shared writable section data that lies outside recorded functions, PE directories and loader-written fields. It needs an exact DIR64 fixup and no conflicting relocation. Its relocated initial value selects the array that recovery inspects, up to and including the first validated NULL qword. The slot, relocation, executable-target, function-overlap and budget rules of the other forms apply. An initial NULL is a valid empty walk and admits no target. The terminator must occupy a complete readable qword, which can be a loader-zero-filled tail. The recovered span ends after the terminator. The discovery limits bound only this inspection, not the number of times the guest loop runs.

The CALL has no NULL-skip edge to its continuation, so recovery treats it as terminal until an admitted target returns with evidence. Every body reachable from the target must be free of deferred failures, and each inferred leaf among them must reach RET in a probe decode. After discovery drains a body's pending paths, it validates that body's bounded calls against the decoded instructions and incoming edges. It repeats the check when a returning call exposes more paths. A failed nested loop proof withholds return evidence from that target. When it is the caller’s only target, the outer CALL stays terminal and the ordered call scan can report the nested CALL with its incoming call site.

On the completed CFG, a returning walk must continue with this loop update: a reload of the same cell, an LEA that adds eight, a load at displacement eight through the reloaded cursor into the target register, a store of the advanced cursor to the cell, a self-TEST, and a JNE back to the CALL whose fallthrough is the NULL exit. Recovery checks incoming edges again after it settles, including edges that appear when another call gains a returning continuation. Only sequential edges and that backedge may enter the instructions after the cell load and before the exit. Without a returning target, the whole range stays protected, which also rejects edges into unrelated code placed between the CALL and the exit. A final recovery check reports a terminal table CALL with a returning target as an internal defect.

Generated code keeps every original load, increment, store and test in order and reads the live cell and slots through checked guest memory. A callee can therefore change the cursor or any slot through an alias. Later loads see those writes, a later invocation continues from the stored cursor, and each managed process starts from its own initial image. Before each executed slot load, generated code checks that the effective address is eight-byte aligned and lies within the recovered span. A failed check is a guest memory fault at that address with reason `FORGE_RT_FAULT_TABLE_ALIGNMENT` or `FORGE_RT_FAULT_TABLE_RANGE`, attributed to the CALL and the initial array.

The checks follow the guest's own operations:
- Storing an unusable cursor does not fault. A NULL cursor faults at its first dereference.
- An earlier NULL slot ends the walk.
- If the terminator is replaced with an admitted target, the walk calls it, but the next probe falls outside the span and faults before reading, even when the following bytes are mapped and NULL.
- At the CALL, dispatch compares the live 64-bit register with that site's admitted guest VAs at the selected base. An unadmitted value, including one that matches only after truncation, raises a control fault, as does any nonzero slot in an empty walk.
- Calls use the ordinary call-frame, return-address and ABI checks. A terminal or faulting callee ends the walk before the loop update.

The array can live in non-shared writable data or in an immutable section. In an executable section, image planning relocates only the validated slots before the terminator. Readiness rows add `cursor_cell_rva`, `terminator_rva` and, for a returning walk, `next_pointer_load_rva`. Their `last_rva` ends after the terminator. [Cursor-call fixture](../tests/fixtures/executable-cursor-call.s)

### CRT initializer table reachability

A recovered call to the catalogue's initializer service adds native-to-guest edges to the same function group. A predecessor walk examines up to 256 instructions per endpoint to prove the values of RCX and RDX from full-width RIP-relative address formation or immutable DIR64 pointer cells. All endpoint proofs in a caller share its predecessor index, built on the first cross-block lookup. A pointer cell can span the initialized prefix and loader-zero tail of its section. Each bound must have the same value on every path into the call. Each slot in the half-open range occupies eight bytes of readable PE data. An initial NULL has no fixup. A nonzero initializer requires one exact DIR64 relocation and an admissible executable target. The ordinary function and leaf checks establish the body and recursively resolve its dependencies. A partial readiness report retains the table and its initial target RVAs even when a target body fails validation. The recovery budget counts repeated slots, up to 1,024 per call site and 4,096 per caller. [Table proof](../compiler/src/lift/initializer_table.cpp)

Function-only lifting reports that the import needs a managed process before following any initializer. The table can be writable. Its initial contents establish the set of guest entry RVAs admitted at that site. Generated code checks both live bound arguments and switches on the full relocated guest VA read by the CRT. A shared body used by ordinary callers and the CRT must meet both entry contracts. A callback may save and restore incoming nonvolatiles, enters with a nested guest frame and receives no argument registers, stack arguments or defined arithmetic flags. Its return value is ignored. A call with admitted callbacks invalidates caller spill facts that could have changed through guest aliases. Empty and all-NULL tables preserve those facts on normal return, apart from the slot overwritten by CALL itself. [Execution and ownership](runtime-architecture.md#crt-initializer-callback-design)

### Retained termination callbacks

Recovery proves RCX at a call to `msvcrt.dll!_onexit` from a bounded local instruction prefix. Supported definitions include a RIP-relative function address, a relocated pointer cell, full-width register copies and a proved null. Either a self-XOR of the 32-bit register or a 32- or 64-bit immediate zero defines a null address. Partial-register writes leave upper bits unproved. A shared guest registration wrapper may forward its incoming RCX unchanged. Recovery then proves each direct caller separately and passes that caller’s instruction RVA as a hidden operand of the translated wrapper. An indirect or unresolved origin receives a diagnostic. Callback bodies must satisfy the ordinary executable target, instruction recovery and guest-frame checks. [Proof and scheduling](../compiler/src/lift/recovery.cpp)

The generated lookup matches both the registration instruction and its wrapper origin, then compares the live VA against the target at the selected guest load base. Registration checks this evidence before retaining the guest value. Cleanup checks the same pair again and invokes the corresponding module-owned translated thunk. Only guest values survive a registration call. The initializer service continues to use the table and dispatcher associated with its own import site. [Code generation](../compiler/src/lift/lift.cpp) · [Process-owned handler registry](runtime-architecture.md#legacy-msvcrt-termination-handlers)

### Bounded indirect branches

An unwind-backed function can dispatch through a table of signed 32-bit offsets. The pinned MinGW GCC emits this contiguous sequence for the seven-case C switch in both fixture configurations.

```asm
cmp     rcx, 6
ja      default_case
lea     r8, [rip + table]
movsxd  rax, dword ptr [r8 + rcx * 4]
add     rax, r8
jmp     rax
```

Recovery matches decoded operands. ADD must form the value consumed by JMP using the same base as the signed displacement load. Unsigned JA leaves indices 0 through the immediate bound on its fallthrough. A 32-bit register CMP requires a 32-bit copy immediately after JA that zero-extends the compared value into the actual address index on every incoming path. Two paths can both prove `ECX <= 1` while one still reaches the load with `RCX = 0x100000001`. Signed guards, unrelated index arithmetic, absolute VA tables and calls through tables are unsupported. [Recognition and entry validation](../compiler/src/lift/jump_table.cpp)

The split-address and held-base sequences use a 32-bit CMP with a sign-extended byte immediate and unsigned JA. A register comparison requires a dword self-copy on the in-range edge. With a nonvolatile register holding the table base, MOVSXD then loads into the index register from that base plus four times the index. [Held-base and frame controls](research/application-workloads/a2-rec1/README.md)

For a split address, the register comparison and self-copy must both use EAX. Alternatively, a frame-relative comparison must reload the identical RBP-relative dword into EAX with only JA intervening. Both paths establish a bounded, zero-extended RAX. A separate LEA scales it by four before the first RIP-relative table address replaces it. The unscaled indexed dword read into EAX, CDQE and a second RIP-relative LEA of the same table supply the ADD. [Register-guarded split address](research/application-workloads/a2-rec2a/README.md)

Only the frame slot and held base require a definition before CMP. Discovery walks backwards through decoded fallthroughs and explicit predecessors for a single full-width LEA defining RBP from RSP or the table register from RIP, respectively. Unknown entry values, alias writes, conflicting definitions and walks exceeding 1,024 distinct instruction positions fail that proof. A returning call must preserve the nonvolatile register under the existing ABI checks. Discovery rechecks any required producer and every guard against the completed graph before partitioning, including case backedges and resumed call paths.

The current recovery policy requires an unwind-backed function extent for table targets. An inferred leaf's decode window can contain unclaimed bytes belonging to another function. At an indirect jump in such a leaf, the diagnostic identifies the source CALL and reports the leaf's jump RVA, bytes, and missing extent. [Leaf recovery](../compiler/src/lift/leaf_recovery.cpp)

The table must fit in file-backed, immutable, non-executable data in one section. Each complete four-byte entry must be free of loader writes and base fixups. Conflicting fixups at an entry produce `INVALID_PE` with the dispatch instruction, table RVA and first affected index. The recorded code range must also be stable. A PE advertising a Dynamic Value Relocation Table has an unknown loader write footprint. Forge rejects table recovery in that image, including when the table is identified by section index at offset zero. A PE initialization failure at a recognized dispatch retains the JMP location and the table range. Recovery adds each sign-extended little-endian entry to the table RVA and schedules the destination in the same validated function. Existing instruction extents and pending leaders detect overlapping decodes. The limit is 1,024 entries per site and 4,096 entries per function, counting duplicates.

CFG discovery drains direct paths, resolves pending register jumps in RVA order and follows their targets. Each scheduled leader records explicit incoming edges separately from ordinary fallthrough. Before partitioning, recovery checks every proof against those leaders. If a table edge and an instruction extent overlap, the diagnostic identifies the dispatch, its entry index and both conflicting RVAs. An edge to the CMP rechecks the bound. Any edge entering the sequence after the CMP can bypass part of the proof and rejects the lift, including edges found through a later table. An unresolved site fails the request before LLVM emission. The recovered block owns the comparison, guard, load and table RVAs and an ordered successor for each index. Repeated targets retain their indices. The original JA owns the out-of-range edge. [CFG discovery](../compiler/src/lift/cfg.cpp) · [Recovered-group tests](../tests/unit/recovery.cpp)

Group analysis selects the proven table byte span for its indexed load. The generated code still performs the checked four-byte read, signed extension and 64-bit ADD, including its flags. An LLVM switch compares the computed guest VA with the selected load base plus each distinct destination RVA. A mismatched address traps. Flag PHIs take their inputs from the actual emitted predecessor edges after any memory or register checks. [LLVM emission](../compiler/src/lift/lift.cpp) · [Execution and failure tests](../tests/integration/test_jump.py)

### One call group in practice

In `functions/sequence`, `call_sequence` passes the address of a live stack local to `pair`. The helper dereferences it and calls `increment` twice. The entry and its helper reach the same `increment` body and its writable PE counter. The internal `forge_lifted_<rva>(ptr)` adapter takes seven register slots and allocates a fresh invocation context. The optional external `forge_lifted(i64, i64)` wrapper supplies RCX/RDX and returns RAX. Nested bodies share the invocation's registers, flags and checked stack. Each calling activation retains its expected return slot and the nonvolatile values it must check. At a nested call Forge checks RSP alignment and shadow space, pushes the guest VA of the next instruction, and validates the frame on return. Each emitted `forge_guest_<rva>` body receives the same guest-state pointer. [Fixture source](../tests/differential/fixtures/functions/sequence.cpp) · [Call lowering](../compiler/src/lift/lift.cpp) · [Stack checks](../compiler/src/lift/memory.cpp)

Register and flag proofs apply to reads on every incoming path. A shared helper can carry the caller's flag through without reading it, including when another caller enters with that flag undefined. Runtime byte marks protect opaque incoming nonvolatile values during saves and restores. Image stores require concrete bytes. [Call-flow contract](design-guide.md#forge-specific-decisions) · [Register and stack checks](../tests/integration/test_stack.py)

The counter has a different lifetime. The resolver maps guest VAs to selected immutable spans or writable sections after checking the full access width and permissions. Supported PE relocations affect the initial bytes, and protected loader slots remain inaccessible. All accesses to the counter's writable section use one module-owned backing. Repeated entry calls see prior writes. Starting a fresh native harness process initializes the module again. This fixture uses the ordinary entry. Checked-memory entries bind the initialized writable backing to one occurrence and reject a second process claiming it. The manifest's first and last argument pairs are both `0 1`. The counter's intervening writes change the expected output from `33` to `141`. Separate lift requests create separate modules and backings. [Image storage and initialization](../compiler/src/lift/image_memory.cpp) · [Expected sequence](../tests/differential/manifests/functions_sequence.json)

The Windows reference executes the whole fixture under Wine. The native side calls the selected export's lifted group through the declared harness signature. For enabled cases, baseline and O2 must each match the validated reference's exit status and raw stdout/stderr for the specified PE configuration. The evidence binds those observations to the PE and IR digests. The optional Unicorn CTest compares function-level machine-code results separately. A passing function comparison establishes behavior for those inputs and observations. The harness cannot convey an arbitrary nonzero Windows exit. The `native_executable` suite independently launches linked PE-entry translations and checks their native exit status and fault diagnostics. [Case contracts](../tests/differential/cases.json) · [Comparison and artifact rules](../tests/differential/README.md#compare-a-lifted-function-with-wine) · [Unicorn test scope](testing.md#function-level-verification)

## Architectural Assessment

The component refactor at `c62956b` established one parsed image, a private core library, structured failures, and separate publication. That refactor left internal CFG and state-analysis extraction for later work. Revision `2288fa0` extracted reachable CFG discovery, and Task 8 added interprocedural call-flow proofs. Group recovery and preparation now reuse both components before LLVM emission. The earlier lifting evaluation chose to retain LLVM MC and Forge's semantics, and to add recovery techniques when a fixture demonstrates a need. Its historical fixture counts and instruction coverage describe its pinned revision. [Component guide](design-guide.md#where-does-the-change-belong) · [Lifter decision and follow-up criteria](binary-lifting-evaluation.md#decision-and-integration-boundaries)

| Gap and source | Consequence and recommended change | Alternative, dependency, timing and cost |
| --- | --- | --- |
| Guest callees invalidate volatile address and stack-spill facts. The two pointer-free last-error services invalidate volatile facts and spills that may overlap the eight-byte CALL return slot. A nested entry has frame-relative RSP. Independently lifted entries also receive separate image storage. [Address planning](../compiler/src/lift/group_analysis.cpp) · [Image memory](../compiler/src/lift/image_memory.h) | Conservative address selection can admit more image data into the resolver or exceed a lifting budget. Independent entries cannot promise coherent global writes. Preserve current guards and ownership. Refine an alias proof only for a demonstrated precision loss. If multiple entries must share state, emit them against one image instance and test cross-entry writes. | A per-function image copy would break aliases. A process-wide singleton conflates independent programs. The call and image suites exercise the current lifetimes. Extra alias proofs (medium effort) and multi-entry storage (high effort and risk) wait for a fixture that requires them. |
| Unwind-backed ranges, unknown executable gaps and inspection's dependency graph express different kinds of evidence. Inspection distinguishes a located DLL, a system DLL classified as `external_api`, and an unresolved API-set contract. An export can also name a forwarder. [Function ranges](../compiler/src/analysis/analysis.h) · [Dependency report](../compiler/src/pe/dependencies.h) | More permissive discovery could turn unresolved edges into executable guesses. Retain the evidence and conflicting candidates with any new inference. Resolve a guest external against an explicit ABI and service implementation before emitting a call. | Bounded leaf recovery uses resolved call evidence and validated instructions. Additional recovery strategies and external service binding require their own evidence. |
| Native resolution supplies target/layout before entry adapters and structures. Native loads use that layout; image tails retain the current Mach-O realization. [Target configuration](../compiler/src/target/configuration.h) · [Stack loads](../compiler/src/lift/memory.cpp) · [Image initializer](../compiler/src/lift/image_memory.cpp) | A different triple alone cannot establish correct byte order, native ABI, loader initialization or OS effects. Validate target-sensitive types against independently target-compiled native definitions. | HOST.1 separates current native product/ABI mechanisms; Darwin remains the only production implementation. COFF/PE and Windows ABI execution remain HOST.2a. [Host contracts](host-architecture.md) |
| Step locations and diagnostic bytes survive failures. Successful emission retains RVA-based names for functions and blocks. Optimization can merge or erase those values. The harness already records artifact identity. [Decoded steps](../compiler/src/lift/cfg.h) · [Diagnostic validation](../tests/differential/lift_diagnostics.py) · [Coverage gate](../tests/differential/coverage_report.py) | A later transformation needs a source identity and validation contract independent of LLVM names. Reuse the recovered group for source locations and the current artifact records for transform evidence. | An LLVM-only map loses erased instructions. A compulsory per-instruction sidecar adds cost without a reader. **Task C**, after B's identities, before relying on transformed provenance. Medium effort. Test stale evidence and ambiguous origins. |

## Ownership and platform boundaries

The private compiler library owns image facts, recovery and the plan for emitted code. Live registers, stacks and image backing follow the selected runtime entry contract. [Runtime ownership and borrowing](runtime-architecture.md#resource-ownership-and-borrowing)

1. **Per input image.** Keep bytes, PE sections, raw relocations, imports and exports under the policy that reads them. Keep function ranges, record indices, conflicts, optional symbols and executable gaps in the existing analysis. A relocation describes a loader fixup. A selected guest load base is an input to lifting. A recovered function's identity is its image and start RVA. Debug names and native symbol spellings can change independently. For stored evidence use the snapshot digest and function start RVA so a different build at the same path cannot inherit the identity. [Image and relocation model](../compiler/src/pe/image.h) · [Analysis model](../compiler/src/analysis/analysis.h)
2. **Per selected group.** A function's in-memory identity is the source snapshot and its start RVA. One noncopyable `RecoveredFunctionGroup` borrows the caller's live analyzed image, owns its LLVM MC decoder resources, and owns the CFGs and call records. The mapped section and instruction bytes borrow the snapshot. Opcode names borrow the decoder's instruction table. The CFGs are destroyed before the decoder. Lookup by instruction RVA and the ordered incoming-site index both refer to the same call record. A consumer that retains evidence beyond this scope needs snapshot identity and value locations, such as an instruction RVA and extent. Keeping recovery private and scoped to the requested entry lets analysis-only clients inspect ranges without paying to decode them. [Recovery contract](../compiler/src/lift/recovery.h)
3. **Per lift and execution.** Register and flag proofs borrow recovered call sites. Image selection borrows sections and selecting steps while it checks access widths, permissions, relocation exclusions and budgets. Its finished plan owns relocated initialized bytes and accessible intervals. These facts depend on guest semantics, the entry contract and the guest load base. Native pointer layout, LLVM globals, resolver instructions and Mach-O initialization belong to emission. The recovered group and proofs can be released before the caller uses the verified module. [Group preparation](../compiler/src/lift/group_analysis.h) · [Image plan](../compiler/src/lift/image_memory.h) · [Execution state](../compiler/src/lift/execution_context.h)

### PE snapshot and stage policies

`InputFile` validates the opened descriptor and copies its bytes into owned
storage. `ParsedImage` owns the captured physical file identity, the snapshot,
the LLVM COFF reader that borrows it, and the validated `forge::Module`
records. A checked RVA mapping borrows a section and bytes for the lifetime
of the image. The parser distinguishes file-backed data from zero-filled
extents. The CLI closes the descriptor after acquisition. Replacing the file
on disk after that point leaves discovery and lifting on the same snapshot.

`ParsePolicy::Inspection` reads the import and export tables and rejects
a partial exception record. The dependency report retains detached module
metadata. `ParsePolicy::FunctionAnalysis` validates the file-backed extents
it consumes, skips the import, delay-import, and export directories, reads
relocations and TLS, and turns recoverable exception-record defects into
findings. Image planning can still protect loader-written import slots.
`AnalyzedImage` owns the parsed image and the discovered ranges. Analysis
requests optional DWARF enrichment. The lifter reuses the checked ranges
and bytes without reopening the path.

RVAs are 32-bit image-relative quantities. File offsets, guest VAs, and
native pointers retain their own widths and ownership. Convert guest VAs to
RVAs with the selected image base and checked range arithmetic. Use `mapRva`
for file-backed bytes. [PE ownership and mapping](../compiler/src/pe/image.h) ·
[Analysis model](../compiler/src/analysis/analysis.h)

### Platform and transformation boundaries

| Concern | Current assumption | Extension boundary |
| --- | --- | --- |
| Source ISA | The decoder uses `x86_64-pc-windows-msvc`. Forge models register views, partial writes, flags and instruction effects. | A 32-bit x86 guest needs its own decoder mode, widths, address arithmetic and tests. A 64-bit output pointer cannot define a 32-bit guest address. |
| Source format and OS ABI | PE32+ supplies layout, unwind records and loader fixups. Windows x64 supplies argument registers, stack arguments, shadow space and nonvolatile rules. | Select format evidence and source calling rules independently. A PE32 guest needs appropriate discovery and an explicit calling convention. |
| Recovered semantics | Checked guest addresses, memory effects and control flow describe the supported machine behavior. The wrapper signature is supplied by the caller. | Keep architectural effects and unresolved facts available without inferring source-language types, object lifetimes or intent. |
| Target ISA and layout | The resolved native target configures the module before native structures/IR are constructed; the current profile retains `arm64-apple-macosx11.0.0`. LLVM lowers it to native instructions. | Recover guest facts independently. Validate module configuration and native ABI/layout agreement before product generation; never retarget an already constructed module by replacing its triple. |
| Target OS ABI and services | Function tests supply a native entry point. Standalone Mach-O output links the PE-entry artifact with the startup and runtime archives. | The compiler proves the guest call and emits its ABI transition. Compatibility implements the Windows-visible effects. Darwin supplies native mechanisms. [Runtime contract](runtime-architecture.md#runtime-component-boundaries) |

The lifter recovers the group from analyzed ranges, then prepares the facts needed for LLVM generation. Verification and transformation produce the candidate for backend lowering, native linking and packaging. Resolve the target machine and authoritative layout before target-sensitive IR construction, then preserve that configuration through verification, optimization and native output. [HOST.1 configuration and admission](host-architecture.md#configuration-and-resolution) Implement packaging only when a program has an entry point and bindings for its required services.

The existing verifier belongs immediately after emission. Canonicalization and conventional LLVM optimizations can consume verified IR and produce a separately verified candidate. A Forge pass that uses relocation or call evidence must state which recovered facts it needs and which mutations invalidate them. A compatibility rewrite for an external service needs a concrete binding. For example, a file-read replacement must reproduce the byte count, buffer contents, error behavior and file-position change that its callers observe. Target-sensitive optimization follows selection of the target layout. LLVM's verifier establishes structural validity. Behavioral validation compares executions. [Generation and verification](../compiler/src/lift/lift.cpp) · [Existing verify, O2 and code-generation order](../tests/CMakeLists.txt)

For a **compatibility transformation**, record its input identity, assumptions, promised observables and comparison oracle. Preserve the same defined results, memory effects and traps within the declared scope. For **modernization**, specify the intended difference, permitted inputs and affected observations before applying the change. Compare unaffected behavior to the old reference and the changed behavior to an independently specified expectation. A verifier failure, unmet assumption, missing observation or unexplained change disqualifies the candidate. Keep the canonical input and the failed stage's evidence. ML-guided pass selection belongs at this same decision point. LLM-assisted analysis can suggest a target or repair for review, with its evidence recorded as an inference until validated.

The [PATCH.1 binary transformation contract](binary-transformation.md) applies
this rule to a bounded precompilation guest-byte stage: immutable original,
exact stage applicability, privately prepared derived bytes, fresh ordinary
parse/recovery/admission, retained provenance and separate modified qualification.
Existing parsed or recovered objects are never mutated behind their borrowed
storage. Production buffer admission, original-source publication protection and
qualified MEM sealed-code enforcement remain PATCH.2 gates; no production patch
interface or runtime code mutation is enabled by the research model.

For provenance, the durable anchor is the input image, function RVA, instruction range and, for a transfer, the recovered edge and its kind. Group analysis reports its input path and requested entry even when invoked independently of emission. An instruction failure can also identify the actual nested function, block, instruction bytes, file offset and attempted target. Add LLVM annotations only where a consumer can use them. A guard may be synthetic, an inlined operation may have several origins, and a deleted instruction may have no output location. The evidence accompanying an optimized artifact should identify its canonical input and the transformation that produced it, even when a precise instruction mapping is unavailable. [Diagnostic schema](diagnostics.md#function-lift-diagnostics) · [Callee and target regressions](../tests/integration/test_functions.py)

## Guest invocation and memory

This section describes the current lowering. The [guest virtual memory architecture](guest-memory-architecture.md) defines the target address-space model, access strategies and stack contracts, and identifies which rules below are current limits.

### Guest stack memory

#### Invocation adapters

The register-state entry retains `forge_lifted_<hex RVA>(ptr)` through optimization.
Its four-byte-aligned pointer addresses RAX, RCX, RDX, R8, R9, R10, and R11
as seven consecutive 64-bit slots in that order. Signatureless callers supply the incoming
slots and observe writes in place.

The import-free typed entry exports
`extern "C" int64_t forge_lifted(int64_t, int64_t)`. It wraps the register-state
entry, places the caller’s arguments in RCX and RDX, and returns all 64 bits
of RAX. The caller declares that signature as an entry contract. It supplies
no evidence about the original PE function’s source prototype.

The adapter initializes one invocation context. Other GPRs are private to that
invocation. RSP starts at the guest stack entry address, condition flags start
undefined, and incoming nonvolatile GPRs can carry opaque byte origins. All recovered
guest bodies share this context across calls. Each LLVM call activation retains its
own expected frame values. The runtime-enabled typed entry adds [instance and thread
identity](runtime-architecture.md#function-level-entry-ownership).

#### Register and flag proofs

Register slots carry values along the path that executes. A backedge to the
first guest instruction resumes with the current register values. A worklist
intersects register bits and flags until their availability stabilizes. It
includes the initial ABI state at a loop entry. At a join, every incoming path
must define the observed bits of a register read. For example, one path can
write AL and AH separately and another can write AX before a shared AX read.
CMOVcc requires the source and old destination to be defined at the operand
width, even when an earlier comparison fixes the condition.

Flags follow the same all-path rule. LLVM flag PHIs receive a value for each
incoming edge. This includes both edges when a conditional jump targets its
own fallthrough. A CL shift with a possible effective count of zero requires
a prior ZF definition for a later ZF read. A possible count above one prevents
a later SETO. A count that can reach the operand width prevents reading CF
after an 8- or 16-bit SHL or SHR. An overwritten or unused undefined flag
has no effect on eligibility.

#### Stack layout and access

An invocation using stack storage starts with a downward-growing 4 KiB guest stack in
`[0x70000000, 0x70001000)`. Entry RSP is `0x70000fd8` (8 modulo 16). The eight bytes
at that address are reserved for the synthetic return slot. The next 32 bytes are the
caller-provided shadow space and are available for guest stores. Only the protected
return slot starts initialized, with an internal return marker. This fixed geometry is the
current contract. PE-sized stacks with guard growth are [planned for
MEM.3](guest-memory-architecture.md#target-stack-contract).

Stack memory operands use 64-bit guest addresses. Base and index must be defined GPRs
when present. Index scales are 1, 2, 4 or 8 and displacement is signed.
Effective-address arithmetic wraps at 64 bits. LEA computes the integer expression
without accessing storage. Managed code can read the primary thread’s NT_TIB self
pointer through a 64-bit MOV from GS:[0x30]. Other segment overrides, absolute-only
data addresses and address-size overrides are unsupported.

Each executed stack load or store must fit entirely in the mapped range and avoid the
outer synthetic slot. Unaligned accesses use x86 little-endian byte order. A store
initializes exactly its bytes, and a read requires every requested byte to have been
written earlier on that execution path. Re-entering a guest block retains its memory.
Starting a new invocation resets validity. These rules form the current strict profile,
which does not distinguish [machine-defined from application-initialized
bytes](guest-memory-architecture.md#byte-state-dimensions). An access below live RSP uses the same
bounds and validity rules. Windows considers this area volatile during asynchronous
activity. [Windows x64 stack
usage](https://learn.microsoft.com/en-us/cpp/build/stack-usage?view=msvc-170)

#### Calls, returns, and saved registers

A guest CALL requires a 16-byte-aligned RSP and 32 bytes of outgoing shadow space
below the current frame's return slot. It pushes the guest virtual address of the
following instruction and enters the callee with RSP at 8 modulo 16. The first four
integer or pointer arguments use RCX, RDX, R8 and R9. At callee entry the fifth
argument is at `[rsp+0x28]`, the sixth at `[rsp+0x30]`. A narrow argument or return
requires only the bits its consumer reads. The caller allocates and releases the
outgoing argument area. [Windows x64 calling
convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention)

Guest code can read live nested return addresses as ordinary guest bytes. When a
full-width copy of a return VA is used to read the caller’s code, Forge selects the
requested bytes at each possible resolved call continuation. This also covers
constant displacements, tracked register and stack copies, and a proved return value
carried in RAX. Multiple callers can share a helper. Reading or returning the VA
alone embeds no code. Partial reads of the slot produce ordinary numerical values. If
a transformation loses the connection to the continuation, subsequent accesses use
the existing [PE image memory](#pe-image-memory) checks. The selected code bytes
remain read-only and subject to the usual section, relocation, and mapping limits.

A write or read-modify-write overlapping any live return slot fails, including
through a pointer into an ancestor's frame. RET checks RSP, the stored address, and
protection on all eight bytes before it releases the slot, pops eight bytes, and
resumes the matching caller. Released bytes retain their value until overwritten.
Recursive calls share one bounded stack and have distinct return slots. Exhausting
the stack fails on the executed path. Invalid accesses trap in a function lift and
propagate a tagged failure in a managed process artifact.

Every nested call and the typed outer entry validate the incoming bits and byte
origins of modified nonvolatile GPRs (RBX, RBP, RSI, RDI, R12–R15). The outer
signatureless entry permits guest changes to these private registers. The outer
return checks its protected synthetic boundary. Unsupported return forms fail during
lifting.

Opaque incoming bytes can be saved to the stack or another register. They cannot be
used as addresses, arithmetic operands, or observable results before they become
concrete. LLVM `freeze` supplies stable backing bits. Plain MOV and stack transfers
preserve the marks alongside the bits. Swapping two saves or overwriting a byte with
a literal fails restoration even if the bits match. To return from a signatureless
invocation, every exposed byte must be concrete. For example, overwrite R10 after
using it to save RBX. All four shadow slots can be read once initialized.

### PE image memory

#### Guest addresses and backing

RIP-relative operands use the selected guest load base plus the **next** instruction
RVA and the signed displacement. LEA returns that integer VA, with a 32-bit
destination taking its low 32 bits. The CLI uses the preferred PE base. Core callers
can set `LiftRequest::guestLoadBase` for deterministic rebasing. A PE marked
`IMAGE_FILE_RELOCS_STRIPPED` requires its preferred base. Requesting another base
produces `LIFT_IMAGE_MEMORY`.

Readable, non-discardable data sections contribute their virtual extent. The first
`min(rawSize, virtualSize)` bytes come from the PE file. Remaining bytes start at
zero. Section characteristics determine writability, including for sections with
unconventional names. A little-endian unaligned access can cross the
initialized-prefix/zero-fill boundary. Each access must fit one permitted interval
within one section. [PE section
layout](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-table-section-headers)

`ImageMemory` merges selected immutable spans and writable sections by RVA. The
finished plan owns relocated bytes and permitted intervals. In a function lift, each
writable section has one mutable backing global shared by its aliases. Fully
initialized sections can use a static LLVM initializer. A large virtual tail uses
zero-backed storage and is marked `externally_initialized` to keep the optimizer from
materializing it. Ordinary entries and the module constructor share an idempotent
initializer for the materialized bytes and fixups. An early call from another native
constructor sees the PE initial state and keeps its writes. Checked entries
synchronize initialization in the descriptor accessor before publication. Successive
entry calls see prior writes, including via reloaded or indexed pointers. A fresh
native artifact starts with the PE initial state.

Managed process artifacts use immutable backing templates and sparse initialization
fragments. Registration materializes writable backing for each process and binds the
generated resolver to its interval table. See [managed
registration](runtime-architecture.md#12f--process-lifecycle-integration).

#### Address selection

A fixed immutable load embeds its requested bytes under the [sealed-image
contract](guest-memory-architecture.md#sealed-image-contract). For a computed access, Forge can
select the immutable byte spans or writable sections reached by up to eight proven
guest addresses. It tracks address copies, constant offsets, small masked indices,
conditional selections, and complete pointer values saved to known stack slots. It
also recognizes a zero index produced by 32- or 64-bit XOR or SUB of a register with
itself. For a 32-bit immediate ADD or SUB, the offset wraps at 32 bits and the
register write clears the upper half. A load through a pointer selected between two
immutable tables can embed only the bytes read from those tables. LEA alone embeds no
bytes. Proven stack accesses consume no image budget. Address analysis follows
register arguments across resolved calls. Distinct offsets from a nested frame’s
entry RSP meet at a branch using ordinary stack/image resolution. A pointer passed to
another frame uses its guest address and may reach PE data after arithmetic.
Recursive entry addresses and ordinary numeric alternatives widen to unknown once
their finite bound is exceeded.

The control-flow worklist shares a spill map when copying a block state. Writes and
joins detach it only when a fact changes. Joins union possible values. An ordinary
spill is known when every incoming path establishes it. A path that saved a
continuation can still select those code bytes if another path leaves the spill
unknown. An overlapping write, including a numeric alias, invalidates the affected
saves. An unknown write address discards the spill map. Collect spans after the
worklist stabilizes. Keep stack-only routing proofs distinct from numeric address
facts. A zeroing idiom or 32-bit arithmetic can yield a known offset while the access
still needs stack/image dispatch.

An unknown incoming value, an unbounded index, or more than eight alternatives can
require conservative mapping. The analysis recognizes a full-width load from a validated
MSVCRT data import slot as an address of process-owned storage. Other pointers loaded
from image fields remain unknown. In particular, a writable pointer initialized by a
`DIR64` relocation can change between calls. Scalar reads through unknown pointers
select eligible data sections and readable executable literals identified by a
reachable RIP-relative LEA. Writes through unknown pointers select eligible writable
data. Managed calls and imported tails accept runtime-obtained guest VAs for ordinary
checked service buffers. Unknown service inputs select eligible non-executable data,
with current mappings and permissions checked at each use. [Managed service data
addresses](runtime-architecture.md#managed-service-data-addresses)

#### Limits and access checks

The aggregate initialized image-data budget is 32 MiB, and the aggregate writable
virtual extent is limited to 256 MiB. Immutable mappings retain a 32 MiB extent limit
and an 8 MiB limit per whole executable section. Exceeding a budget produces a lift
diagnostic.

At execution, a binary search finds the last mapped interval starting at or below the
guest address. The complete access must fit that interval and have the required
permission before the resolver returns a native pointer. Protected holes split
intervals even within a shared backing. Lookup takes logarithmic time in the number
of intervals. The guest memory architecture [classifies this resolver and the runtime
path](guest-memory-architecture.md#how-the-current-paths-classify) among its access strategies.

Proven and implicit stack accesses use the checked invocation stack. Other accesses
dispatch by guest address across sorted, disjoint intervals. Read-modify-write
operands share the same arithmetic semantics as register operands. The emitted guard
continuation is the actual predecessor of a successor’s flag PHI.

#### Relocations and protected fields

AMD64 `ABSOLUTE` relocation records supply padding. Each applicable `DIR64` field
takes its original little-endian 64-bit value plus the difference between the
selected and preferred image bases, modulo 2⁶⁴. Reading any part of the field
observes those relocated bytes. A relocated pointer remains a guest VA and goes
through the usual permission and range checks on dereference. Instruction bytes that
overlap a relocation remain ineligible for lifting. A narrow read or a field spanning
initialized and zero-filled bytes still uses the complete loader-visible relocation
field. Metadata-derived addresses stay relative to the preferred base. Apply the
selected base to relocation values, RIP-relative accesses, and resolver intervals.

Ordinary loader-written import address slots, delay-import slots and handles, TLS
index storage, the load-config security cookie, recognized Control Flow Guard slots,
and unsupported relocation fields remain protected. A fixup in executable bytes or PE
directory metadata stays excluded. Overlapping fixups protect the bytes covered by
the conflict. Adjacent globals in the same section remain accessible. A direct access
that intersects the conflict fails lifting with `INVALID_PE`. A computed access to
protected, unmapped, or out-of-bounds bytes fails on the executed path, as does a
computed store to immutable memory. Guest stack saves can carry opaque incoming
register bytes. Persistent image stores require concrete bytes. Function-wrapper
entries retain loader-write protection for ordinary IAT reads and writes. A
[proved executable function IAT read](#imported-call-recovery) uses the slot
published by managed registration.

### Standalone PE headers

Standalone artifacts register exactly the first `SizeOfHeaders` bytes of the
validated PE snapshot as read-only data at the selected, nonzero guest image base.
Direct reads, computed reads, and supported read-only service arguments share the
same mapping. This includes the DOS stub, NT headers, section table, and
file-alignment padding within `SizeOfHeaders`. Bytes between this range and the first
section are outside Forge’s mapping. A rebase moves the mapping and preserves the
original header contents, including the preferred `ImageBase` field. A relocation or
loader write targeting these bytes prevents executable compilation. The header counts
toward the aggregate image limits.

## Compiler interfaces and publication

`generateIR(analyzedImage, request, context)` takes an exact discovered start RVA, an
explicit runtime opt-in (default false), and an entry mode, `RegisterState` or
`WindowsX64I64Pair`. It validates the selected range, unwind and relocation
constraints, translates the function, verifies the LLVM module, and returns exclusive
ownership of that module. Declare the caller-owned `LLVMContext` before the returned
module so the context survives its destruction. The verified module no longer borrows
the input bytes. The CLI preflights the output.

Publication serializes the completed module to a sibling temporary, checks writing
and closing, and replaces the destination by rename. Publication protects the input
directory entry as opened and the captured physical file identity, including when a
caller changes working directories. A failed publication preserves an existing
output. Diagnostics retain the supplied path spelling.

`PublicationIdentity` detaches those two paths and the descriptor-derived physical
file ID from `ParsedImage`. It contains no executable bytes, LLVM references or
semantic facts. The existing reader already closes its descriptor after snapshot
acquisition; this record adds no descriptor lifetime requirement. It preserves
the existing path re-resolution and check-to-rename limitations and does not claim
inode pinning or protection from an adversarial concurrent directory replacement.
Content hashes and equal file contents do not replace physical identity checks.

`generateExecutableIR` selects the header RVA and returns a verified process module
with an owned readiness report. `publishIR` can save that module for inspection.
`publishNativeObject` can emit its ARM64 Mach-O object using the same baseline or O2
code generation used by `publishExecutable`. The final linking step requires an Apple
Silicon host. [Compiler interface](../compiler/src/lift/lift.h) · [Native output
interface](../compiler/src/output/executable.h)

Those publication functions borrow the caller's module and image. For earlier
release, construct `NativeCompilation` with the complete module, a detached
`PublicationIdentity`, output mode and copied toolchain configuration. Successful
construction means LLVM verification and IR writing/closing completed in private
staging; no external tool has run. Destroy any no-longer-needed frontend owners,
then the module before its context, and call `publish`. That method runs the same
O0/O2 optimizer/code-generation/link path, validates the native output and rechecks
input protection before replacement. One attempt consumes the handoff even on
failure, and its destructor cleans staging. Ordinary failure preserves the previous
destination. Abrupt process termination can leave private staging; it does not
publish an incomplete candidate or add crash-resume guarantees.

The CLI uses this boundary: analysis and input bytes are released after generation,
and LLVM ownership ends after serialization and before backend launch. Recovery,
decoder and group-analysis owners were already local to generation. The owned
readiness report and diagnostic/profiling values can outlive those objects.
When profiling is selected, `forge.compilation-lifetimes.v1` records completed
analysis, module and context release observations before the final unchanged
`forge.compilation-profile.v1` record. These markers observe destruction points;
they do not claim allocator pages were returned to the OS. Historical measurement
captures retain their original producer and stream contracts.
[Before/after inventory and measurements](research/compilation-backend-lifetimes.md)

The implemented guest is AMD64. LLVM MC opcode names and operand layouts follow LLVM
23. Rerun decoder and behavioral tests when upgrading LLVM. The [platform
boundaries](#platform-and-transformation-boundaries) identify the separate Windows
guest and macOS output triples.

## Design Contracts

| Principle | Enforceable today | Extension contract |
| --- | --- | --- |
| Recover once, transform separately, retarget independently. | Decode each reachable function once within the request, including recursive targets. | Reuse the source facts. Derive layout-sensitive IR per target and retain canonical input so each transformation can be reproduced. |
| Keep source semantics distinct from target services. | Review guest VAs and Windows call frames separately from native pointers and the Darwin wrapper. | A new target or service bridge must demonstrate its own ABI and observable effects. |
| Give program state an owner and a lifetime. | Test a callee reading its caller's stack, a fresh invocation, and repeated entry calls observing an earlier global write. These expose accidental copies and resets. | Multiple entries that share globals must name the same image instance. |
| Keep binary evidence independently of LLVM IR. | Keep raw records, conflicting ranges and user-selected entry contracts distinguishable. | Keep identities needed by later consumers available when LLVM removes a value. |
| Declare what a transformation may change. | The baseline and O2 variants use the same fixture observations. | A new pass declares assumptions, allowed differences and its oracle so a reviewer can judge the result. |
| Surface unsupported and invalid behavior precisely. | Preserve stage, category, code and location. A call into the middle of an already decoded instruction is invalid. A direct target with insufficient leaf evidence remains unsupported. Out-of-bounds computed loads trap on execution. | Keep unresolved recovery visible. An enabled case that becomes unsupported remains a failure. |
| Preserve provenance where evidence supports it. | Check diagnostic bytes and file offsets against the PE snapshot. | Report synthetic, merged or unavailable origins accurately, including when diagnosing an optimized run. |
| Introduce an abstraction for a concrete consumer. | Reuse the private core, parser, CFG and LLVM types. Extract responsibilities with a distinct owner or lifetime. | Add a shared interface when a second implementation serves a demonstrated use case. |
| Preserve behavioral and differential coverage. | Keep positive and negative cases. Compare both native variants with the same reference for each enabled configuration. A verifier can accept IR that loses a carry flag or resets a global. | Add independent observations for each new capability. |
| Keep platform choices at identifiable boundaries. | Keep file offsets, RVAs, guest VA widths and native pointer layouts separate. | Generalize for a second ISA, format or runtime against a real input, a defined ABI and an execution oracle. |

## Decision Log

| Decision | Alternatives considered and rationale |
| --- | --- |
| Bind the initializer dispatcher at the recovered import call. | The module supplies a trusted native function operand when it calls the CRT adapter. Its dispatch cases and translated bodies have the module's lifetime. Existing registration already binds the process image and execution view. This keeps artifact layouts v1–v4 and requires no process registry or additional execution context. |
| Use existing domain objects plus lightweight recovered-group metadata. | Keeping facts solely in LLVM metadata would couple recovery to emission and optimizer retention. A dedicated instruction IR would add another instruction representation and a translation step to validate. The private group supplies those locations and edges over the existing CFGs. |
| Give each process exclusive writable backing and one execution context. | A module-global backing retains writes across hosts. Per-process allocation lets independently running instances share the compiled translation and its immutable bytes. The runtime publishes each image transactionally and retires its borrows on close. [Process lifecycle](runtime-architecture.md#12f--process-lifecycle-integration) |
| Keep one group per selected entry for now. | Decoding every eligible function eagerly would make an unrelated unsupported body affect a working entry. Linking independently generated modules to share mutable state would duplicate backing and initialization. A future multi-entry request must specify the image instance and entry contracts first. |
| Keep the existing lifter and conservative call-boundary proofs. | The earlier evaluation found that a replacement engine still leaves PE recovery, state policy and ABI transitions to Forge. Whole-program alias analysis would add complexity before a failing fixture establishes a need. Retain the LLVM MC path and the checked resolver. [Prior evaluation](binary-lifting-evaluation.md#decision-and-integration-boundaries) |
| Specify guest memory as one process-owned address space with independent page state, explicit backing and scoped access proofs. | A rewrite, a single host arena covering the guest address space and hypervisor-based mapping were rejected. The established and reconciled decisions are recorded with the specification. [Guest memory decisions](guest-memory-architecture.md#decision-log) |
| Validate transformations in the existing differential harness first. | A production registry would have no current client. A mandatory instruction map after O2 would imply precision the optimizer can erase. The current harness already retains canonical IR, both compiler inputs and independent observations. [Artifact checks](../tests/differential/coverage_report.py) |
| Evaluate a guarded initial target for writable pointer cells. **Experimental, not accepted.** | The [independent study](research/application-workloads/a2-rec4-independent/README.md) found that the prefix proof accumulates obligations about one program's data. 37 Debug sites share one cell, and each needed its own walk to PE entry. The committed ledger shows no named store, address formation or literal for that cell. It cannot show the bytes it does not decode or the relocated values it does not record. Sharing or caching the proofs reduced repeated work but kept the same obligations. A dispatcher or a second admitted target would add a mechanism and a policy that no site needs. A scan of the instructions decoded so far would depend on discovery order, so the scan reads the image alone. Calling such a cell load-only was rejected as a name: the scan excludes named references, never a store through a computed alias, so the basis is called a guarded initial target and reports carry it. Excusing a matching literal that an instruction owns as a RIP-relative displacement was rejected for this experiment: the ModRM byte before such a displacement is also an accumulator-immediate opcode, so the image cannot show which decoding executes. The cost is a guest-visible difference: when a computed alias replaces the cell with another legal function pointer, Windows calls it and Forge raises a control fault. The fault does not identify the site or tell a legal replacement from an invalid address. A working-session answer recorded in the [#153 scope](research/application-workloads/a2-rec4-independent/rec5-scope.md) allowed the experiment. Approval on a pull request, the amendment of [Section 5.2](research/block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid) and [REC-08](research/architecture-integration/int1b/capability-matrix.md#rec-08), the literal rule and production acceptance are [outstanding](research/application-workloads/a2-rec5-load-only/README.md#decisions-that-remain). |

## Migration Plan

### Task B — Program model and lifting boundaries

The recovery contract test exercises call-site order, fallthrough continuations, recursion, parallel CFG edges, diagnostic locations, and source lifetimes without creating LLVM IR. The native and differential suites exercise the execution contracts across the boundary, including caller-stack aliases, nonvolatile checks, rebased return addresses, and persistent image writes. [Recovery contract test](../tests/unit/recovery.cpp) · [Nested frame tests](../tests/integration/test_stack.py) · [Image tests](../tests/integration/test_image.py) · [Differential obligations](../tests/differential/coverage-baseline.json)

### Task C — Transformation and provenance contracts

- **Objective and scope.** Use the baseline/O2 comparison as the first consumer. Reuse its existing PE digest, selected entry, run identity, IR hashes, per-stage results and exact streams. Record the actual LLVM tool version and pass pipeline for each variant alongside the existing evidence. Keep its assumptions tied to the selected target layout, entry contract and fixture observations. [Runner](../tests/differential/differential.py) · [Variant validation](../tests/differential/coverage_report.py)
- **Review order.** First cross-check the recorded pipeline against the variant and the actual compiler input. Baseline verifies canonical IR. O2 runs `default<O2>` on verified IR and verifies its output. Then use a nested-call fixture as the first source-mapping consumer. Trace one canonical call to its guest call site and callee. After optimization, report an origin only when the evidence supports it. These changes can be reviewed separately from any future production pass.
- **Acceptance and regression coverage.** Reject a mislabeled optimization, swapped or stale PE/IR evidence, a false callee byte offset, and a transformation that passes LLVM verification but changes a defined result. Attribute failures to the appropriate stage, retain the canonical module, and report both variants independently. Baseline and O2 must match the same validated Wine observation. Keep any later modernization expectation separate from that compatibility gate. [Diagnostic validation](../tests/differential/lift_diagnostics.py) · [Stale-variant regressions](../tests/differential/test_coverage.py) · [Native negative tests](../tests/differential/test_native_differential.py)

## Deferred Work

- **Additional platforms.** Evaluate PE32 x86 to a 64-bit target, other executable formats, and other native targets against representative binaries when independent reference execution is available.
- **Full executable and OS compatibility.** Multiple external entries, cross-module calls, broader indirect dispatch, loader startup, TLS execution, unwinding, Windows API implementations and application packaging each need a concrete consumer and end-to-end observations. The current DLL inspection report remains useful input to that work.
- **General guest virtual memory.** Reservation, commitment, page-state runs, PE-sized managed stacks and concurrent access follow the [guest memory roadmap](guest-memory-architecture.md#migration-roadmap).
- **Broad transformations.** A custom semantic IR, pass registry, plugin framework, ML/LLM integration and automated modernization remain future decisions. Revisit them when a specific transformation, its required facts, and its success and failure criteria can be named.

<a id="int2-proposed-integration-boundaries"></a>
<a id="int2-integration-boundaries"></a>

## INT.2 accepted integration boundaries

**Accepted INT2-D01/D02/D03/D07, December 9, 2026 (EST).** The
[explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts the source/proof/native identity mapping, consumed startup naming,
image-admitted guest handoff and coherent provider state domains with frozen
two-image composition. The [decision record](research/architecture-integration/int2/decision-register.md)
retains their conditions, exclusions and open implementation, qualification and
empirical obligations. These requirements reconcile existing owner contracts
without changing the current compiler or authorizing a general dynamic loader.

Guest-only compiler admission binds an immutable interpretation to the same
parsed image before recovery constructs its decoder. HOST's native target
resolution neither supplies guest-image proof nor needs to run for inspection/
recovery alone. The concrete handoff is specified in
[guest architecture](guest-architecture.md#int2-accepted-admitted-guest-handoff).

REC instruction identity describes interpreted source, not function ownership.
Function/region and block views can change when roots or graph knowledge grow.
Analysis proof contexts describe incoming states and all positive/negative
dependencies. BUILD uniquely owns each context-qualified native realization.
The complete mapping and split/new-root/conflict/cross-unit rules remain in
[BUILD's identity contract](research/compilation-unit-contracts.md#int2-accepted-source-and-native-identity-amendment);
this guide introduces no second identity schema.

The source basename currently becomes an emitted guest startup default.
A selected guest-visible name is therefore semantic input to its support/startup
consumer, separate from immutable content and physical publication protection.
PATCH retains original protection while a derived image undergoes full ordinary
admission and new analysis. Unchanged instruction bytes do not preserve proofs
when roots, bindings or other semantic knowledge change.

A bounded serial unit implementation may preserve current exclusive-body
admission. The frozen two-image scope is one executable and one provider with
no imports, entry point or TLS, under one address space and managed chain.
Its image-qualified callable/data bindings and coherent state domains follow
the [provider owner](runtime-provider-architecture.md); no general dynamic loader
or provider framework is authorized. In either case, full eager-import/closure checks, executable
stability, terminal propagation, ABI compatibility and atomic publication remain
requirements. These are accepted architectural requirements for future
implementation; each path still needs its applicable implementation and qualification.
