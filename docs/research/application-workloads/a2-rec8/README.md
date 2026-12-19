# A2.REC.8 · Which execution model for the first native qrencode run

**Choose function-based AOT, and change its entry contract.** Compile one
caller-independent body per guest function start. Select bodies through one image-wide
table keyed by the full guest address at every indirect CALL whose target is not
proved. Keep the existing explicit guest state, guest stack and caller-checked return.
Keep today's proofs as optional direct edges. Do not migrate to general block
execution now. Do not build a second execution path until a pinned scenario needs one.

This is a research decision. It changes no production code, ABI, canonical contract or
roadmap. **It adds no application progress.** The last documented Release stop is
still `0x1749c` and the last documented Debug stop is still `0x3c88`. No qrencode
instruction has run natively.

[Predictions, replay and observations](replay.md) · [Results](results.txt) ·
[Fixture](shared-ret.s) · [Shared-tail fixture](shared-tail.s) · [Driver](probe.cpp) ·
[Cases](cases.py) · [Build recipe](build.bash) · [Retained bodies](emitted/)

## The decision in four lines

| | |
| --- | --- |
| **Decisive evidence** | In emitted IR, a shared helper's return path contains nothing about its callers. Return authority is entirely on the caller's side. With two compile-time switches held fixed, the helper body is byte-identical across nine caller sets with different live state. Everything that does couple a body to its callers is one of four listed compile-time choices. [The check](#the-offline-check) |
| **Strongest objection** | The choice keeps function-shaped assumptions and enforces them with stops. A transfer into the middle of another function, or a return that does not pair with its call, cannot run. General block execution would run both. No committed qrencode evidence shows either on a pinned scenario, and none rules them out, because nothing has executed. |
| **Remaining blocker** | Transfers are not what stands between Forge and S01. After any transfer model, S01 still needs static TLS with two callbacks, the entry's exception scope, about 40 uncatalogued imports, a guest stack larger than 4 KiB, XMM state and the missing instruction forms. [Path to S01](#staged-path-to-s01) |
| **Reversal condition** | A pinned scenario needs an entry that is not a function start, or a return that does not match its call. Then add block bodies as a fallback (the hybrid). A fifth caller coupling that cannot be switched off would reopen general block execution. [Rollback](#rollback-point-and-criteria) |

## What was asked and how it was answered

The [specification](#refs-and-scope) asks which ahead-of-time execution model Forge
should implement next to reach its first correct native qrencode run, S01. It names a
working hypothesis: compile blocks against explicit guest state, branch directly on
known edges, select compiled bodies by guest PC elsewhere, and so defer function
isolation.

**The hypothesis is half right.** Selecting compiled bodies by guest address against
explicit state is what removes caller-specific proofs. That part is adopted. The other
half does not apply to Forge. rev.ng lifts into one function and isolates functions
later as an optimisation. Forge starts from the other end. It already has explicit
state, function bodies with unwind-backed starts and a checked return path. It has no
isolation step to defer. What it has is a **caller-specialised entry contract**, and
that is the part to change.

The three required options, as compared here:

| Option | Meaning in this record |
| --- | --- |
| Extend function-based AOT | Keep the caller-specialised contract. Admit each indirect site by its own proof or bounded target set, as #150 to #164 do. |
| Function-based AOT with a generic entry **(chosen)** | Keep function bodies and host call and return. Compile each body without caller facts. Select by guest address image-wide. |
| General block execution | Guest PC in state. Every transfer that is not a proved direct edge selects a block body by PC, returns included. No function boundaries. |
| Hybrid | Function bodies first. Block bodies for transfers the function path cannot take, with a handoff between them. |

The chosen option is a function-based design. It is listed apart from the first row
because it is a different contract with a different cost, and conflating the two is
what made the earlier comparisons inconclusive.

## Which proofs checked execution can replace

| Application fact Forge proves or needs today | Under the chosen model | Why |
| --- | --- | --- |
| The exact target, or the complete set, at an indirect CALL | **Replaced by a check.** | The operand is read once at the call and selected against every compiled start. |
| That a writable cell keeps its value from its last write to the call | **Replaced.** | The live value is read. Its history no longer matters. |
| The range of a table index | **Replaced.** | The slot read is an ordinary checked memory read. |
| The state in which each caller arrives | **Replaced.** | The body assumes nothing about its callers. |
| That a callee preserves nonvolatile registers | **Replaced or kept as a check.** A policy choice. | Registers live in the context. The caller reloads them. |
| That a return pairs with its call | Already a run-time check. | [`popReturn`](../../../../compiler/src/lift/memory.cpp#L262-L266) |
| Memory validity and fault order | Already run-time checks. | [`GuestMemory::resolve`](../../../../compiler/src/lift/memory.cpp#L108) |
| That an incoming register or flag is defined | **Open.** A policy choice. | [Approval items](#decisions-that-need-approval) |
| That a body exists for the target | **Not replaced.** | A miss is a safe stop. Coverage stays incomplete. |
| That every instruction in a reachable body has a qualified lowering | **Not replaced.** | No transfer model lowers an instruction. |
| Loader facts: relocations, import slot ownership, stable code bytes | **Not replaced.** | They describe the image, not a run. The [stability contract](../../../guest-memory-architecture.md#executable-content-stability-contract) stays. |
| Service semantics of each import | **Not replaced.** | |

## The offline check

The riskiest reuse assumption was that an existing function body is caller-independent
apart from the proofs at its entry. If caller facts leaked into bodies in ways nobody
had listed, keeping function bodies would be the expensive route and a clean block
lowering the cheap one.

The check runs real recovery and lifting from `554f38bb` on small synthetic PEs and
compares the verified LLVM functions. A helper with one RET has caller A (shallow
frame, constant argument) and caller B (deeper frame, run-time argument, RBX in use).
The predictions were committed before the first run at `6f5199b5`.
[Full record](replay.md).

Evidence class: **emitted**. Nothing was executed.

| Finding | Observation |
| --- | --- |
| Return authority is caller-side | No helper variant addresses a stack byte or compares anything with a guest VA. The helper ends in six flag stores and `ret i1 true` ([body](emitted/helper-ret-AB.ll)). Caller A stores its return VA with protected marks, calls `@forge_guest_1000(ptr %context)`, then checks RSP, the slot and its marks ([body](emitted/callerA-ret-AB.ll)). |
| The body is caller-independent once two switches are fixed | One helper digest across nine caller-set variants: B alone, A and B in both orders, and A with a run-time argument alone and beside B, over two different roots. |
| The comparison can see coupling | With a single constant caller the helper loses a block and its conditional branch ([pruned](emitted/helper-ret-A.ll), [unpruned](emitted/helper-ret-Arun.ll)). |

### What couples a body to its callers

Observed in the check:

| # | Coupling | Where | What a generic entry does |
| --- | --- | --- | --- |
| 1 | **Edge pruning from caller constants.** The pruned body carries no run-time check of the constant. Entering it with another value would silently take the wrong path. | [`call_inputs.cpp`](../../../../compiler/src/lift/call_inputs.cpp), [`branch_proof.cpp`](../../../../compiler/src/lift/branch_proof.cpp), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1012-L1016) | Off. A pruned clone may exist later as a guarded fast path. It is never selectable by address. |
| 2 | **Byte-origin tracking is group-wide.** One caller that saves a nonvolatile register changes every body in the group. Not predicted. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1174) | Always on. |
| 3 | **Memory route from caller pointer facts.** A store through an argument uses the stack-only route when every caller passes a stack pointer. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L328), [`address_fact.cpp`](../../../../compiler/src/lift/address_fact.cpp) | Use the resolver route unless the address derives from RSP inside the body. |
| 4 | **Definedness admission from caller summaries.** A read of a register that some path leaves undefined is refused at translation time. It is path-sensitive: the same two callers lift in one call order and are refused in the other. | [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp#L150), [`readSaved`](../../../../compiler/src/lift/lift.cpp#L201-L208) | Replace with a fixed entry contract. Policy choice. |
| 5 | **Exclusive ownership of bytes.** Two inferred leaves that share a tail are refused in recovery before any lowering. | [`leaf_recovery.cpp`](../../../../compiler/src/lift/leaf_recovery.cpp#L174) | Unchanged for now. Each body could own its copy of the tail, as [INT2-D01](../../architecture-integration/int2/decision-register.md#int2-d01--shared-source-interpretation-qualified-native-realization) already allows and as rev.ng does. Deferred until a consumer exists. |

Read in the source and not exercised by the check:

- The typed root sets a full-RAX requirement on returns
  ([`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L939-L958)). It concerns the
  root, not arbitrary callers.
- A caller captures and checks the nonvolatile registers its callee's summary says may
  change ([`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L248)).
  That is caller-side, like the return check.
- A body with guest callers loads all six flags at entry
  ([`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1085-L1091)). Whether it may
  read one before defining it is decided from caller summaries
  ([`require`](../../../../compiler/src/lift/lift.cpp#L259-L266)). This is coupling 4
  for flags.

One prediction failed and one was wrong, and both are recorded in the
[replay notes](replay.md#observations-against-the-predictions). The failed one found
coupling 2. Under the mapping fixed in advance, each extra coupling is to be listed
and priced. The price is small: it is a mode that already exists, and the nine
identical digests were produced with it on.

## The three cases

Existing committed evidence only. No caller was traced further. The specification's
phrases "usable B, incompatible B, absent B, failed read" and "Release passage at
`0x1749c` remained unverified" do not appear verbatim in the committed records. The
mapping below is this study's reading of them.

### 1 · Two callers share a RET with different live state

Sources: [REC.1 ledger](../../block-recovery/README.md), [REC.1a](../../block-recovery/rec1a.md),
[INT2-D01](../../architecture-integration/int2/decision-register.md#int2-d01--shared-source-interpretation-qualified-native-realization),
and this study's check.

| Option | Behaviour | First remaining blocker |
| --- | --- | --- |
| Extend | A helper with two callers already lifts, and its RET is shared. Shared bytes between two *functions* are refused by exclusive ownership. | The ownership rule. |
| Generic entry | The same, and the helper no longer depends on which callers exist. Shared tails would become per-body copies. | The ownership rule, deferred. No qrencode consumer is recorded. |
| Block | One block for the RET. It reads the slot, checks the marks and selects by address. The check that this return belongs to this call is lost, because there is no call frame to compare with. | A new return-integrity rule. Needs approval. |
| Hybrid | Function path as above. A failed return check hands off. | Two lowerings of every instruction. |

### 2 · The writable CALL at `0x1749c`

Sources: [#158](https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/README.md)
and [#159](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/README.md).
The CALL reads a relocated pointer in writable `.data` at RVA `0x18170`. Its initial
value is the unwind-backed wrapper at `0x16cc0`, which calls `msvcrt!__iob_func`
through a thunk. The [A2.1 inventory](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
says the address check on this cell "matters particularly for 34 Release calls".

The four live values, under the chosen model:

| Value read at the CALL | Outcome | Guest state touched |
| --- | --- | --- |
| The address of a function start that has a body | The body runs. The protected return, RSP check and pop are today's. | As Windows would. |
| The address of a body compiled under assumptions this arrival does not meet | **Cannot occur among selectable bodies.** Only generic bodies are in the table. | |
| A guest address with no body: an interior address, an undiscovered start or a refused body | An attributed stop before the return slot is reserved. **Coverage is incomplete, and the report must say so.** | None. |
| The read itself fails | The memory fault propagates unchanged, with read access and the faulting address. | None. |

The operand is read **once, before any stack mutation**. The current lowering already
has this order for a proved pointer table.
[`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) reads the live target
through `checkedTableTarget` first, calls
[`pushReturn`](../../../../compiler/src/lift/memory.cpp#L258-L260) second, and then
calls among the table's compiled bodies. A register call is guarded against its
expected value before the push in the same way. The selected call is that table path
with the image-wide set in place of one table's targets: compute the operand address,
one checked eight-byte read, select on the full 64-bit value, then push. A fault, a
miss and a failed return check stay three different results: a memory fault, an
unsupported stop and a control fault.

| Option | Valid unexpected target | First remaining blocker |
| --- | --- | --- |
| Extend | Stops or is refused. A target outside the site's proved set cannot run. | A proof of the cell's live value. #158 concludes "Keep the refusal". #159 keeps all four studied sites refused. |
| Generic entry | Runs if it is a function start with a body. | Unknown past `0x174a2`. Nothing has been lifted beyond this stop. |
| Block | Runs if it is any decoded block start. | The same unknown, plus the migration itself. |
| Hybrid | As generic, then as block. | As generic. |

**Compared separately, #164** at `ebd9a3ba` builds the per-site form of this check for
one synthetic memory CALL: one read, a membership switch before the push, a stop with
`FORGE_RT_UNSUPPORTED` on a miss. Its record says "Decision pending", "Generated guest
execution is **untested**" and "Every current application count is unknown". It
measured +52 IR instructions and about +3,120 bytes of IR per added target at one
site. Its set is per site, so a legal target outside that site's set still stops. That
is the difference from an image-wide table. Nothing from that branch is combined here.

### 3 · The indexed CALL at `0x7e96` and its six arrivals

Sources: [#160](https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6a/README.md)
(bounded synthetic control),
[#161](https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/README.md)
and [#162](https://github.com/RecastIR/forge/blob/40da36e1deecfdf46e49ccbf60859d187f2ba811/docs/research/application-workloads/a2-rec6c/README.md).

The control proves an eight-way index in a closed synthetic graph. #161 carries the
proof to the recorded loop only "on successful, preserving returns" and finds the
first gap to be "who may enter, and with what state". #162 then finds that the
committed records "do not establish the contract at `0x35cd` for all six transfers".
Three studies ended in a conditional result and an unadmitted edge.

| Option | Behaviour | First remaining blocker |
| --- | --- | --- |
| Extend | Needs the index range, the latch preservation and all six arrival states. | The arrival contract (#162). Then the items below. |
| Generic entry | Reads the slot, selects among compiled starts. The eight leaves are function starts. No index or arrival proof is needed for correctness. | Model-independent: #161 reports two later arithmetic instructions without a lowering, and #162 reports `memset` and `memmove` absent from the service catalogue. |
| Block | The same selection at block granularity. | The same two items, plus the migration. |
| Hybrid | As generic. | As generic. |

Under every option the first blocker left at this site is no longer a transfer.

## One supported path, end to end

The direct-call path the check exercised, at `554f38bb`. "Owner" is where the fact is
decided and where it lives while guest code runs.

| Stage | Code | What it fixes |
| --- | --- | --- |
| Parse and analyse the PE | [`compiler/src/pe`](../../../../compiler/src/pe), [`compiler/src/analysis`](../../../../compiler/src/analysis) | Sections, exception records, imports, relocations. |
| Recover the selected entry's closure | [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp), [`cfg.cpp`](../../../../compiler/src/lift/cfg.cpp), [`leaf_recovery.cpp`](../../../../compiler/src/lift/leaf_recovery.cpp) | Function starts, blocks, resolved call sites. An unresolved site fails the request. |
| Analyse the group | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp), [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp) | Caller-derived definedness, pruning, memory routes, the origin mode. |
| Emit one LLVM function per guest function | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1168-L1200) | `forge_guest_<rva>(ptr context, …)`. |
| Lower a direct CALL | [`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) | Push the protected return, capture nonvolatiles, store flags, native call, propagate failure, verify and pop the return, check nonvolatiles. |
| Lower RET | [`emitReturn`](../../../../compiler/src/lift/lift.cpp#L939-L958) | Store flags, `ret i1 true`. |
| Verify and publish | [`executable.cpp`](../../../../compiler/src/lift/executable.cpp), [`compiler/src/output`](../../../../compiler/src/output) | Layout, readiness, the artifact. |

| Guest fact | Owner today | Generic entry | Block |
| --- | --- | --- | --- |
| **PC** | Nobody at run time. It is implicit in which native code is running. [`forge_rt_process_result`](../../../../runtime/include/forge/process.h#L54-L60) has no guest PC field. | Still implicit. A stop needs the site and the value. **Gap: no field carries them.** | A context field, written at every unproved transfer. |
| **Registers** | The context: `registers[16]`, loaded and stored through [`slot`](../../../../compiler/src/lift/lift.cpp#L142-L148). No register is an SSA value across instructions. | Unchanged. | Unchanged. |
| **Flags** | SSA `i1` values inside a body. Stored to `flags[6]` before a call and at the return of any body that has guest callers. Loaded at such a body's entry. | Unchanged. | The context at every block edge. |
| **Validity** | Translation time, from caller summaries. Byte-origin marks in `registerMarks[16]` at run time when the mode is on. | A fixed entry contract. Marks always on. **Gap: the contract is a policy choice.** | No caller to derive from. The same gap, at every block. |
| **Memory** | [`GuestMemory::resolve`](../../../../compiler/src/lift/memory.cpp#L108) at run time. Stack range, then the generated image resolver, then the runtime scalar resolver. | Unchanged. | Unchanged. |
| **Stack** | Guest memory. A fixed 4 KiB at `0x70000000` ([`process.h`](../../../../runtime/include/forge/process.h#L25-L28)). | Unchanged. **Gap for S01 under every option:** the image reserves 2 MiB and probes with `___chkstk_ms`. | Unchanged. |
| **Return authority** | The caller. It writes the VA and marks, and after the native return checks RSP, VA and marks. | Unchanged. | The RET block. The marks check survives. The pairing with a call does not. |
| **Host temporaries** | LLVM values within one body. Across a call the caller's host frame holds only what it checks afterwards: the expected RSP and the captured nonvolatile values. It owns no guest value. | Unchanged. | Unchanged within a block. Nothing survives a block edge. |
| **XMM and x87** | **Gap: not in the context.** | Gap. | Gap. |

The trace shows why the change is narrow. The stages that would diverge for a generic
entry are the group analysis and the entry prologue. The stages that would diverge for
block execution are those two and also recovery, body emission, CALL and RET.

## Reuse

Thirty-two responsibilities, each with its code and tests. **R** retained as is,
**A** adapted, **X** replaced, **D** deferred (not on the S01 path under that option).
The classification is this study's judgment from reading the source at `554f38bb`.
Line counts are measured with `wc -l` over `.cpp` and `.h` files.

| # | Responsibility | Code and tests | Generic | Block | Hybrid |
| --- | --- | --- | :-: | :-: | :-: |
| 1 | PE parsing and validation | [`pe/`](../../../../compiler/src/pe) (2,216 lines) | R | R | R |
| 2 | Image analysis, exception directory | [`analysis/`](../../../../compiler/src/analysis) (550) | R | R | R |
| 3 | Relocation and load-base application | [`image_memory.cpp`](../../../../compiler/src/lift/image_memory.cpp) (1,550 with header) | R | R | R |
| 4 | Image regions and protected slots | same | R | R | R |
| 5 | Root selection | [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp) (2,364) | A | A | A |
| 6 | Block decoding and CFG | [`cfg.cpp`](../../../../compiler/src/lift/cfg.cpp) (1,244) | R | A | A |
| 7 | Ownership of bytes by one function | [`leaf_recovery.cpp`](../../../../compiler/src/lift/leaf_recovery.cpp) (384) | A | X | A |
| 8 | Jump-table and bounded-table recognition | [`jump_table.cpp`](../../../../compiler/src/lift/jump_table.cpp) (460), [`bounded_table.cpp`](../../../../compiler/src/lift/bounded_table.cpp) (765) | R | A | R |
| 9 | Operand decoding | [`operands.cpp`](../../../../compiler/src/lift/operands.cpp) (383) | R | R | R |
| 10 | Instruction lowering and flag computation | [`integer.cpp`](../../../../compiler/src/lift/integer.cpp) (498), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp) (1,567) | R | A | A |
| 11 | Guest state layout | [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp) (469) | R | A | A |
| 12 | Body unit and signature | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1168-L1200) | A | X | A |
| 13 | Flag carriage across control flow | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L595) | R | X | A |
| 14 | Entry definedness and call-flow meet | [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp) (280) | A | X | A |
| 15 | Caller-constant pruning | [`call_inputs.cpp`](../../../../compiler/src/lift/call_inputs.cpp) (322), [`branch_proof.cpp`](../../../../compiler/src/lift/branch_proof.cpp) (291) | D | D | R |
| 16 | Indirect-target proofs | [`local_call.cpp`](../../../../compiler/src/lift/local_call.cpp) (246), [`guarded_call.cpp`](../../../../compiler/src/lift/guarded_call.cpp) (535), [`frame_store.cpp`](../../../../compiler/src/lift/frame_store.cpp) (547), [`initializer_table.cpp`](../../../../compiler/src/lift/initializer_table.cpp) (328) | A | D | R |
| 17 | Address facts and static stack routes | [`address_fact.cpp`](../../../../compiler/src/lift/address_fact.cpp) (573), [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp) (1,244) | A | A | A |
| 18 | Byte-origin tracking mode | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1174) | A | A | A |
| 19 | Checked guest memory and fault order | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp) (372), [`execution_checks.cpp`](../../../../compiler/src/lift/execution_checks.cpp) (267), [`runtime/src`](../../../../runtime/src) | R | R | R |
| 20 | Guest stack model | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L236-L266), [`process.h`](../../../../runtime/include/forge/process.h#L25-L28) | A | A | A |
| 21 | Direct CALL and protected return | [`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) | R | X | R |
| 22 | RET | [`emitReturn`](../../../../compiler/src/lift/lift.cpp#L939-L958) | R | X | A |
| 23 | Nonvolatile capture and check | [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L248) | A | D | A |
| 24 | Import binding and services | [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp), [`runtime/src/compat`](../../../../runtime/src/compat) | R | R | R |
| 25 | Import identity as a guest-visible value | [`image_memory.cpp`](../../../../compiler/src/lift/image_memory.cpp#L437-L472) | A | A | A |
| 26 | Host-to-guest callbacks and initializers | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L268-L286) | A | A | A |
| 27 | Emission, verification and packaging | [`executable.cpp`](../../../../compiler/src/lift/executable.cpp) (367), [`output/`](../../../../compiler/src/output) (1,290), [`target/`](../../../../compiler/src/target) (1,293) | R | A | A |
| 28 | Runtime process, startup and platform | [`runtime/src`](../../../../runtime/src) (10,708) | R | R | R |
| 29 | Process result and stop attribution | [`process.h`](../../../../runtime/include/forge/process.h#L54-L60) | A | A | A |
| 30 | Structural unit and integration tests | [`tests/unit`](../../../../tests/unit) (56 files), [`tests/integration`](../../../../tests/integration) (53 files) | A | X | A |
| 31 | Differential suites | [`tests/differential`](../../../../tests/differential) (364 files) | R | A | A |
| 32 | CPU-D9 claims and baseline | [contract](../../../instruction-qualification.md#bounded-architectural-form-identity) | A | X | A |

**Counts out of 32.**

| | Retained | Adapted | Replaced | Deferred |
| --- | ---: | ---: | ---: | ---: |
| Generic entry (chosen) | 17 | 14 | 0 | 1 |
| General block execution | 8 | 13 | 8 | 3 |
| Hybrid | 12 | 20 | 0 | 0 |

The hybrid replaces nothing because it keeps everything. Its cost is in the next list.

### New work, listed separately

Needed for S01 under **every** option. None of it is a transfer problem.

| # | Work | Evidence |
| --- | --- | --- |
| N1 | Static TLS with two callbacks | [A2.1 readiness](../a2-1/readiness.md#independent-loader-and-binding-findings) |
| N2 | The reachable `__C_specific_handler` scope at the entry | same |
| N3 | Imports. 74 eager imports against 30 catalogued services and 4 data exports. `memset` and `memmove` are among the missing. | same, and #162 |
| N4 | A guest stack that honours the 2 MiB reservation and the `___chkstk_ms` probe | [A2.1 inventory](../a2-1/inventory.md#state-and-memory-bounds) |
| N5 | XMM state and the forms that use it. Release spills XMM6 at `0x3173`. | same |
| N6 | Missing integer forms, CDQ and IDIV among them | [`docs/lifting.md`](../../../lifting.md) |
| N7 | A whole-executable comparison of S01 to S09 on both builds | [differential design](../../../../tests/differential/README.md) |

Needed only for the chosen option:

| # | Work |
| --- | --- |
| G1 | A generic entry mode in group analysis and the body prologue (couplings 1 to 4 off or fixed). |
| G2 | Candidate start discovery over the image: exception records, direct CALL targets, the entry, TLS callbacks, initializers and relocated code pointers. |
| G3 | The image-wide table and the selected CALL lowering. The proved-table call path in `lowerCall` is the starting point. |
| G4 | An attributed stop for a miss. |
| G5 | A census observer over an image: bodies emitted, refusals by code, sites by class. |

Needed in addition for block execution: guest PC in the context, a block-level body
unit, a PC selection loop, RET by selection, flags in the context at every edge, a
return-integrity rule without call pairing, and nested entry for callbacks. For the
hybrid: G1 to G5, the block list for the fallback subset, and the handoff.

### Cost ranking

Two measurements anchor the estimates. Both are `git diff --shortstat` on committed
history.

| Measured change | `compiler/src` | `tests` | What it bought |
| --- | --- | --- | --- |
| Merge base `827e96d7` to #157, 41 commits | +1,815 −149 in 18 files | +5,228 −69 in 25 files | The chain #148 to #157. Its [last documented checkpoint](../a2-rec5-release/README.md) has 13 saved calls revalidated, none published, and the stop at `0x1749c`. |
| #157 to #164, 4 commits | +358 −103 in 9 files | +952 −6 in 3 files | A per-site checked selection for one synthetic memory CALL. |

| Rank | Option | Implementation (estimate) | Requalification (estimate) | Assumptions |
| --- | --- | --- | --- | --- |
| 1 | **Generic entry** | 1,000 to 2,200 compiler lines and 1,500 to 4,000 test lines. Three to six times #164. | No new instruction form. One review of the execution context recorded in existing claims. Existing default-mode output must stay byte-identical. | The four couplings are the only ones. Function starts can be found for the targets S01 uses. |
| 2 | Hybrid | Rank 1, then 3,000 to 6,000 more compiler lines for the fallback. | Rank 1, then every instruction form the fallback can reach, in a second execution context. | The fallback covers only bodies that need it. |
| 3 | General block execution | 5,000 to 9,000 compiler lines changed or replaced. About 2,900 lines of ownership and proof code (rows 7 and 14 to 16) leave the S01 path. | Every qualified form in a new execution context. The structural tests rewritten. The accepted [A1 native result](../../architecture-integration/int3/README.md) re-established. | One body per block. No whole-image single function. |
| n/a | Extend with proofs | Small per site. **The number of sites is not bounded by evidence.** Release has 34 unresolved indirect sites and Debug 18 ([inventory](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)). | Per proof. | Each site class needs its own study, as #158 to #162 did. |

These are engineering estimates from reading the code. They are not measurements.

## Feasibility risks

Measured in this study, on fixtures of 28 to 31 instructions where every function is
reachable:

- 48 to 52 emitted IR instructions per guest instruction, and 3.0 to 3.3 KB of printed
  IR per guest instruction. These fixtures are dominated by calls, which are the most
  expensive thing Forge lowers.

Measured elsewhere and cited, not combined: #164's +52 IR instructions per added
target per site, and its 2,320.5 µs to 2,430.5 µs median compile time for one or two
targets.

Estimates, to be measured by the next Goal and not tuned now:

| Risk | Generic entry | Block |
| --- | --- | --- |
| Code size | Release has 24,556 linear instructions and 250 function records. Extrapolating the fixture ratio gives on the order of one million IR instructions for the whole image. The extrapolation is from call-heavy code and is probably high. | Higher. Flags are stored at every block edge. |
| Compile time and peak memory | Unknown at image scale. The largest module Forge has emitted in this study is 98 KB. | Unknown. A single function with a selection over every block is the known bad case. One function per block avoids it at a run-time cost. |
| State traffic | Unchanged from today. Registers are already in memory. | Six flag stores and loads at every block edge. |
| Selection frequency | Only at indirect CALLs without a proof. Direct calls stay direct. Release has 126 indirect CALL sites out of 1,358 CALL sites. | Every RET and every unproved jump. |
| Table size | About 250 to 350 entries for this image. | One entry per block start. |

rev.ng's published 3.20× (without isolation) and 2.25× (with isolation) slowdowns
against native are SPECint 2006 on Linux, same-ISA, with QEMU's lifter. They show the
direction of the cost of selecting at every return. They are not Forge estimates.

## Reconciling #154 and #155

[#154](https://github.com/RecastIR/forge/blob/e3fa4bd400601db29e8722de4f0bbe2d9884d64d/docs/research/application-workloads/a2-rec5-aot/README.md)
concluded "Evidence is insufficient to select a new production architecture" and
conceded: "A closed region with general entries could sidestep that entire
target-preservation problem". The corrected
[#155](https://github.com/RecastIR/forge/blob/7353a9056ef6b2e7ad579ed6fe9a6d5ba626f83b/docs/research/application-workloads/a2-rec5/README.md)
concluded "Retain Forge's function-level, proof-carrying AOT architecture", "Do not
adopt rev.ng's block dispatch or superset coverage" and "Insufficient evidence to
adopt or reject a checked set of function entries".

Which objections survive a change to the function-entry contract:

| Objection | Rested on | After a generic entry |
| --- | --- | --- |
| A looked-up body may have been specialised for other callers | The caller-specialised contract | **Gone.** Selectable bodies carry no caller facts. This study's check shows which facts those are. |
| A looked-up call needs per-site eligibility and discovery-order independence | Per-site compiled sets | **Gone.** One image-wide table. The order check in this study gave identical bodies. |
| State must be made uniform at every transfer | An assumed cost | **Already paid.** #155 says so itself: "Forge already keeps a uniform state at every call". Confirmed here in emitted IR. |
| Host frames carry obligations a lookup cannot see | Host call and return | **Stays, and is the reason to keep function bodies.** The return check is caller-side and unchanged. |
| A discovered set is never provably complete | Any ahead-of-time model | **Survives.** A miss is a stop. |
| Call effects must happen exactly once | Any model | Survives. Met by reading once and stopping before the push. |
| Fault order must be preserved | Any model | Survives. Met by the existing checked read. |
| Imports need service adapters | Any model | Survives. |
| A stop must be attributable | Any model | Survives. Needs a field that does not exist. |
| Qualification claims name their execution context | CPU-D9 | Survives. Smaller for a generic entry than for block execution. |
| Policy text says an unresolved site fails before emission | Current policy | Survives. An approval item. |
| rev.ng's code cannot be imported | GPL-2.0 and QEMU | Unaffected. Nothing is imported. |

#155 named its own reversal conditions. For "Retain the architecture": "An
application's required path contains a pointer the program supplies at run time."
For "Do not adopt block dispatch": "The question becomes indirect jumps or returns
rather than calls." This decision is consistent with both. It adopts a set of function
entries, which #155 left open for lack of a price, and supplies the price. It does not
adopt block dispatch, and it carries #155's second condition forward as its own
reversal condition.

## rev.ng, checked against its papers and source

Source at [`bb735a4c`](https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2),
the CC'17 discovery paper and the BAR'19 function-isolation paper.

| Claim | Verified | Where |
| --- | --- | --- |
| One `root` function holds the lifted program | Yes | `lib/Lift/CodeGenerator.cpp` L254 to L263 |
| An unknown PC reaches a default case that calls `unknown_pc` | Yes | `lib/Lift/JumpTargetManager.cpp` L1099 to L1116 |
| `unknown_pc` prints and aborts. No interpreter or JIT follows. | Yes | `share/revng/support.c` L305 to L318 |
| The isolated-function dispatcher's default is a bare `unreachable` | Yes, in this source | `lib/FunctionIsolation/InvokeIsolatedFunctions.cpp` L212 to L224 |
| The paper's isolated functions fall back to `root` by raising an unwind exception | Yes, in the paper. The pinned source still has `_Unwind_RaiseException` in `revng_abort`. | BAR'19 §III, `support.c` L522 to L538 |
| The authors state that all jump targets cannot be enumerated statically | Yes | BAR'19 §II |
| 2.25× with isolation, 3.20× without, 6.11× for QEMU | Yes. SPECint 2006, Linux. | BAR'19 §IV |
| A block that belongs to several functions is cloned into each | Yes | BAR'19 §III |
| The fallback was used in practice | Yes. 329,261 exceptions in `gcc` and 8,444 in `perlbench`, several from `setjmp` and `longjmp`. | BAR'19 §IV |

Two things follow. **Design reuse:** rev.ng's own faster configuration is function
bodies with native call and return and a table of function entries, with a block-level
fallback for the transfers that break function shape. That is this decision's choice
plus its reversal path, reached from the other side. **Not reused:** no rev.ng or QEMU
code, no dependency and no timing. Its fallback count on `gcc` is the best public
evidence that the strongest objection is real for large programs. qrencode is a small
C program with no recorded `setjmp` use. That is an absence of evidence, not a proof.

## Staged path to S01

Application progress is counted only against the pinned build and input.

| Stage | Work | Observable result |
| --- | --- | --- |
| 0 | This decision. | None for the application. |
| 1 | G1 to G5 in an internal observer mode, off by default. **The implementation Goal below.** | The Release stop at `0x1749c` is replaced by a selected call or by the next independent refusal. A census names every refusal in the image by code and RVA. |
| 2 | Work the census in order of reach: N1 to N6. Each item is its own Goal with its own qualification. | Refusals reachable from the entry fall to zero for Release. |
| 3 | Approve the policy items. Admit generic entries to readiness and packaging. | A native Release executable exists. |
| 4 | N7. Run S01. Then S02 to S09 on both builds. | 1,740 stdout bytes, empty stderr, status 0, with matching lifecycle checks. |

Stage 1 turns the caller-by-caller sequence into one list. That is its value for the
next application as well: the census runs on any image.

### Rollback point and criteria

**Rollback point: the end of stage 1.** The generic mode is opt-in beside the existing
path. It adds no ABI field and changes no default output. Removing it restores
`554f38bb` behaviour exactly.

Roll back to proofs if:

- a body still varies with its caller set after couplings 1 to 4 are fixed, and the
  cause cannot be removed in the mode;
- default-mode output changes by a single byte;
- the owners decline every form of run-time stop for an uncovered target.

Escalate to the hybrid if:

- a pinned scenario needs a transfer to an address that is not a function start and is
  not an edge inside one function;
- a pinned scenario needs a return that does not pair with its call;
- the census cannot find function starts for targets the application uses.

Reopen general block execution only if the hybrid's fallback would cover most of the
image. Then two paths cost more than one.

### Where a hybrid would resume

Recorded so that the escalation is a known step and not a redesign. Every resume point
is a place where the whole guest state is already in the context.

| Failure | Resume point | State and effects |
| --- | --- | --- |
| The selected target has no function body but has a block body | After the return is pushed. A nested selection loop runs block bodies until PC equals the call's next address and RSP equals the expected value. Then the function caller performs its usual return check. | The read and the push have happened once. The loop starts at the target's first instruction. |
| A return does not pair with its call | The callee has returned. Its flags are stored. The request to continue at the address in the slot propagates up the native frames the way a fault does today, to the nearest selection loop. | The RET's pop is applied once, by the handoff. No caller frame is resumed. |
| An unproved jump inside a body misses | At the jump. Flags are stored first. | No effect has been applied. |

What this costs is a second lowering of every instruction that a block body can
contain, with flags in the context, and its qualification. That is why it waits for a
consumer.

## The implementation Goal

**A2.EXEC.1 — Caller-independent function entries with image-wide checked selection,
in observer mode.**

- **Baseline.** #157 at `554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761`, or its merge
  result. An internal opt-in, off by default, as #164 used. No ABI, readiness,
  publication or default-output change.
- **Build.** G1 to G5 above.
- **Smallest meaningful test.** One synthetic PE. A caller reads a writable, relocated
  cell once and calls through it. Target A is the initial value. Target B is installed
  by a guest store and has a different frame. Target C is referenced only by a
  relocated data pointer. Value D is a mapped address with no body. A fifth variant
  makes the cell unreadable. Translate once. Execute the translation against its
  Windows reference at the lowest executed tier that can enter the mode. The
  [function-level comparison](../../../../tests/differential/README.md#compare-a-lifted-function-with-wine)
  with a selected root is the candidate. The PE-entry integration tests never execute
  the generated guest and are not enough. If no executed tier can enter an opt-in mode
  without a readiness or publication change, report that first and stop.
- **Pass criteria.**
  1. A, B and C run and match the reference in output and status at two load bases.
  2. D stops before any stack write, with the site and the value reported.
  3. The unreadable cell gives a read fault at the cell's address and nothing else.
  4. Adding or removing a caller leaves every other body's digest unchanged. This
     study's 25 cases become that regression test.
  5. With the mode off, every existing module is byte-identical to the baseline.
  6. No new or expanded instruction form. CPU-D9 selections are unchanged.
- **Observable application checkpoint.** On the pinned Release build, under the
  existing application clearance, and with no guest execution: the PE-entry stop at
  `0x1749c` is replaced either by a selected call in verified IR at both load bases or
  by the next independent refusal with its code and RVA. The census reports, for all
  250 Release and 321 Debug function records, a body or a refusal code, and for each
  of the 126 and 134 indirect CALL sites whether it is proved, selected or refused.
- **Stop conditions.**
  - A fifth caller coupling appears and cannot be fixed inside the mode. Stop and
    report it. It is input to this decision's reversal.
  - Committed evidence shows a pinned scenario needs a non-start entry or an unpaired
    return. Stop and raise the hybrid.
  - The Release census needs more than 15 minutes or 8 GiB on the development host.
    Stop and report the measurement. The thresholds are proposals.
  - Any policy item below is declined. Stay in observer mode and publish nothing.

## Decisions that need approval

None is taken here.

| # | Item | Why it is a policy or ABI decision | Recommendation |
| --- | --- | --- | --- |
| 1 | A run-time stop for an uncovered target, in place of a translation refusal | [Program architecture](../../../program-architecture.md#bounded-indirect-branches) says "An unresolved site fails the request before LLVM emission." A stop on a path Windows would run is not fidelity. | Allow in observer mode now. Before publication, require that readiness reports every reachable stop. A scenario that passes without reaching one is a scenario result, not a support claim. |
| 2 | The generic entry contract for definedness | Today an undefined incoming read is refused at translation time. | Decide between a run-time validity check through the existing mark lanes and a fixed rule that every register is concrete at a function start. The first keeps today's guarantee. `___chkstk_ms` takes its argument in RAX, so an ABI-only rule would refuse it. |
| 3 | Compiling every candidate start, not one group per selected entry | The [decision log](../../../program-architecture.md#decision-log) keeps one group because "Decoding every eligible function eagerly would make an unrelated unsupported body affect a working entry". | A refused body becomes an absent table entry and a census row. It does not fail the image. |
| 4 | Nonvolatile checks after a selected call | A check that stops on a callee that legitimately does not preserve is a fidelity loss. No check means the caller must treat every register except RSP as unknown afterwards. | No check. Treat registers as unknown. |
| 5 | A stop record with guest site and value | `forge_rt_process_result` has no such field. It is versioned C ABI. | Defer the ABI change to stage 3. Observer mode can report through the observer. |
| 6 | Import identities selectable by guest value | An import address stored and called later must select the service. | Extend the existing function import slots. Decide at stage 2. |
| 7 | Execution context in CPU-D9 claims | The [contract](../../../instruction-qualification.md#bounded-architectural-form-identity) records an "execution context" and an "admitted leaf/proof context" per claim. | Owner review of whether a generic entry is an expanded claim. |

## Limitations

- **Nothing was executed.** Every observation of Forge output here is emitted IR.
- The check uses synthetic images of at most 31 instructions. It varies six axes.
  A coupling on another axis would not have shown.
- No qrencode byte was read. Every application fact is quoted from a committed record
  at the SHA given. Those records are themselves static, and several say so.
- The absence of interior entries and unpaired returns in qrencode is an absence of
  recorded evidence. It is the reversal condition for that reason.
- The reuse classification and every cost range are judgment. Only the line counts,
  the two diff sizes and the fixture ratios are measured.
- Candidate start discovery is not proved complete, and cannot be.
- The proposal for definedness is not designed. It is two alternatives.
- rev.ng figures are from its papers and one pinned commit, on Linux.
- One host, one toolchain, one session.

## Memory and Resource Safety

No production code changed. The only new C++ is the offline driver.

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| [`probe.cpp`](probe.cpp) image | `AnalyzedImage` owns the `ParsedImage` through `std::unique_ptr`. The lifter borrows it for the call. | Sound. The image outlives the module. Destruction is in reverse declaration order. | 25 cases exit 0 or 1 as expected. Not run under a sanitizer. |
| `probe.cpp` LLVM objects | `LLVMContext` is declared before the module that borrows it. | Sound. The module is destroyed first, on every exit including the two catch paths. | Same. |
| Emitted code | Never loaded or run. | No guest memory, stack or return slot exists at run time in this study. | By construction. |
| Scratch files | Under `build/tmp`, which is ignored. Subprocesses have 30 s limits. | Nothing is written outside the scratch directory and standard output. | Replay from a clean directory gave identical results. |
| Proposed design | Not implemented. | The proposal moves no ownership: the context, guest stack and return slot keep their current owners. The selected call must keep the read before the push. That is pass criterion 2 of the Goal. | Unverified until built. |

## Refs and scope

| Item | Value |
| --- | --- |
| Specification | A2.REC.8, as given for this study. It is not in the repository. |
| Baseline and draft base | #157, `554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761`, branch `codex/a2-rec5-release` |
| Against `origin/main` (`2c834e19d4447bebfe357259e9e3d32433e3f754`) | 41 commits ahead and 2 behind, merge base `827e96d753a96bbbc25a75735c802431c7b38947`. The two commits only on main are a documentation note. The 41 change 18 files in `compiler/src` and 25 in `tests`: saved-import revalidation, switch guards, frame stores and the CRT services of #148 to #157. None of it is on main. |
| Compared separately | #164, `ebd9a3ba74ea58d5ad619f5ef7c494f1795862a7` (baseline plus 4 commits) |
| Reconciled | #154, `e3fa4bd400601db29e8722de4f0bbe2d9884d64d`. #155 corrected, `7353a9056ef6b2e7ad579ed6fe9a6d5ba626f83b`. |
| Case records | #158 `65b2edda`, #159 `3cab1da3`, #160 `1e8854cc`, #161 `d7812d50`, #162 `40da36e1` |
| rev.ng | `bb735a4cc038168918d2d478d3e75d258bc669e2` |
| Pre-registration commit | `6f5199b5f32e0c7c20b8d2dd94a9f449f678939f` |

Not done, by scope: guest execution, a full build, hosted runs, Mac qualification
slots, private images, new dependencies, and any change under `compiler/`, `runtime/`,
`cli/`, `tests/` or the canonical architecture documents.
