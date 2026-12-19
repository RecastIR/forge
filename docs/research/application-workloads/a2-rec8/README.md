# A2.REC.8 · Which execution model for the first native qrencode run

**Choose function-based AOT, and change its entry contract.** Compile one
caller-independent body per guest function start. Select bodies through one image-wide
selector keyed by the full guest address at every indirect CALL whose target is not
proved. Keep the existing explicit guest state, guest stack and caller-checked return.
Keep today's proofs as optional direct edges. Do not migrate to general block
execution now. Do not build a second execution path until a pinned scenario needs one.

This is a research decision. It changes no production code, ABI, canonical contract or
roadmap. **It adds no application progress.** The last documented Release stop is
still `0x1749c` and the last documented Debug stop is still `0x3c88`. No qrencode
instruction has run natively.

[Predictions, replay and observations](replay.md) · [Results](results.txt) ·
[First-run output](first-run.txt) · [Fixture](shared-ret.s) ·
[Shared-tail fixture](shared-tail.s) · [Driver](probe.cpp) · [Cases](cases.py) ·
[Build recipe](build.bash) · [Retained bodies](emitted/)

## The decision in four lines

| | |
| --- | --- |
| **Decisive evidence** | In emitted IR, a shared helper's return path contains nothing about its callers. Return authority is entirely on the caller's side. With the group's mode switches held fixed, the helper body is byte-identical across nine variants that cover four caller sets. The check found four ways callers reach into a body, and a source read for the same pattern found seven more. All eleven are translation-time choices that a generic entry can fix. **The list is not proved complete.** [The check](#the-offline-check) |
| **Strongest objection** | **A stop is not fidelity.** #159 says "A guarded miss that stops a valid guest call fails this test", and #161 says "A guard that stops on a valid guest path cannot establish fidelity". The chosen model turns a translation refusal into a run-time stop for every target without a body, and 705 instruction sites in each PE have no lowering today. It runs strictly more than a refusal does. It does not make an uncovered path supported. Second, it keeps function shape: a transfer into the middle of another function, or a return that does not pair with its call, cannot run. Block execution would run both. No committed qrencode evidence shows either, and none rules them out, because nothing has executed. |
| **Remaining blocker** | Transfers are not what stands between Forge and S01. After any transfer model, S01 still needs static TLS with two callbacks, the entry's exception scope, about 40 uncatalogued imports, a guest stack larger than 4 KiB, XMM state and the missing instruction forms. [Path to S01](#staged-path-to-s01) |
| **Reversal condition** | A pinned scenario needs an entry that is not a function start, or a return that does not match its call. Then add block bodies as a fallback (the hybrid). A caller coupling that no translation-time mode can fix would reopen general block execution. [Rollback](#rollback-point-and-criteria) |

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

The options, as compared here. The specification names three. The first is split in
two because the committed work contains both forms.

| Option | Meaning in this record |
| --- | --- |
| Extend, by proof | Keep the caller-specialised contract. Admit each indirect site by a proof of its target or bounded set, as #148 to #162 do. |
| Extend, by per-site checked set | Keep the caller-specialised contract. Check the live value at one site against that site's enumerated bodies, as #164 does. |
| Function-based AOT with a generic entry **(chosen)** | Keep function bodies and host call and return. Compile each body without caller facts. Select by guest address image-wide. |
| General block execution | Guest PC in state. Every transfer that is not a proved direct edge selects a block body by PC, returns included. No function boundaries. |
| Hybrid | The chosen option first. Block bodies for transfers the function path cannot take, with a handoff between them. |

The chosen option is a function-based design. What separates it from a per-site checked
set is where the set comes from. A per-site set must be enumerated for each site, and
each body in it must be compatible with that site's facts. An image-wide set needs
neither, but only if a body does not depend on who calls it. That dependency is what
the offline check measured.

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
| That a register or flag is defined, at entry and after a selected call | **Open.** A policy choice. | [Approval items](#decisions-that-need-approval) |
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
| Return authority is caller-side | The three helper variants that were counted (`ret-A`, `ret-AB`, `marks-AB`) address no stack byte and compare nothing with a guest VA. The helper ends in six flag stores and `ret i1 true` ([body](emitted/helper-ret-AB.ll)). Caller A stores its return VA with protected marks, calls `@forge_guest_1000(ptr %context)`, then checks RSP, the slot and its marks ([body](emitted/callerA-ret-AB.ll)). |
| The body does not vary with its callers once the modes are fixed | One helper digest in nine variants: `ret-B`, `ret-AB`, `ret-BA`, `ret-ArunB`, `marks-Arun`, `marks-B`, `marks-AB`, `marks-BA` and `marks-ArunB`. They cover four caller sets (B, constant A with B, run-time A, run-time A with B), both call orders and two roots. |
| The comparison can see coupling | With a single constant caller the helper goes from four blocks to two and loses its conditional branch ([pruned](emitted/helper-ret-A.ll), [unpruned](emitted/helper-ret-Arun.ll)). |

Equal digests show that nothing varied **along the axes the cases vary**. They cannot
show that no other coupling exists. The source read below found several the cases
never exercised.

### What couples a body to its callers

Observed in the check:

| # | Coupling | Where | What a generic entry does |
| --- | --- | --- | --- |
| 1 | **Edge pruning from caller constants.** The pruned body carries no run-time check of the constant. Entering it with another value would silently take the wrong path. | [`call_inputs.cpp`](../../../../compiler/src/lift/call_inputs.cpp), [`branch_proof.cpp`](../../../../compiler/src/lift/branch_proof.cpp), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1012-L1016) | Off. A pruned clone may exist later as a guarded fast path. It is never selectable by address. |
| 2 | **Byte-origin tracking is group-wide.** One caller that saves a nonvolatile register changes every body in the group. Not predicted. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1174) | Always on. |
| 3 | **Memory route from caller pointer facts.** A store through an argument uses the stack-only route when every caller passes a stack pointer. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L328), [`address_fact.cpp`](../../../../compiler/src/lift/address_fact.cpp) | Use the resolver route unless the address derives from RSP inside the body. |
| 4 | **Definedness admission from caller summaries.** A read of a register that some path leaves undefined is refused at translation time. It is path-sensitive: the same two callers lift in one call order and are refused in the other. | [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp#L150), [`readSaved`](../../../../compiler/src/lift/lift.cpp#L201-L208) | Replace with a fixed contract. Policy choice. |

Read in the source after the run, the same kind, **not exercised by any case**:

| # | Coupling | Where | What a generic entry does |
| --- | --- | --- | --- |
| 5 | **"Has any recovered caller."** A body loads flags at entry and stores them at RET only when its incoming call-site list is not empty. A start reached only through a data pointer has no recovered caller, so its RET would store no flags. | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1085-L1091), [`emitReturn`](../../../../compiler/src/lift/lift.cpp#L939-L958) | Always load and store. |
| 6 | **Which flags a caller stores.** `storeFlags` writes only the flags that are defined in that caller. The callee loads all six. | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L595-L601) | Part of the definedness policy. |
| 7 | **Direction-flag guard, group-wide.** One body that sets DF adds a guard to every RET in the group. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1175), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L939-L943) | Always on. |
| 8 | **Callback parameter, group-wide.** One callback source adds an `i64` parameter to every body. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1176), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1168-L1190) | One uniform signature. |
| 9 | **Tail-jump parameter, group-wide and caller-derived.** One incoming tail jump anywhere adds a parameter to every body and changes where a body takes its entry RSP from. | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1060-L1065), [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1074-L1077) | One uniform signature. |
| 10 | **Registration-origin parameter.** | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1178-L1187) | One uniform signature. |
| 11 | **Definedness after a call is the intersection over the call's targets.** With an image-wide set the intersection is what every body in the image defines, which is close to nothing. | [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp#L60-L71) | Part of the definedness policy. |

A different kind of limit, also observed: **exclusive ownership of bytes.** Two
inferred leaves that share a tail are refused in recovery before any lowering
([`leaf_recovery.cpp`](../../../../compiler/src/lift/leaf_recovery.cpp#L174)). It is
unchanged by this decision. Each body could own its copy of the tail, as
[INT2-D01](../../architecture-integration/int2/decision-register.md#int2-d01--shared-source-interpretation-qualified-native-realization)
already allows and as rev.ng does. Deferred until a consumer exists.

Two more facts are caller-side and stay there. The typed root sets a full-RAX
requirement on returns ([`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L939-L958)).
A caller captures and checks the nonvolatile registers its callee's summary says may
change ([`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L248)).

**What this adds up to.** Of the five predictions, P2 and P5 held, P1 held in substance
and failed as worded, P3 failed and P4 was wrong for one case
([scoring](replay.md#observations-against-the-predictions)). The mapping fixed in
advance says a failed P3 means every extra coupling is listed and priced. Eleven are
listed. Each is a mode, a signature choice or a policy, decided at translation time.
None is a property of the emitted return path. Implementing them is a bounded change.
Running with them is not free: with origin tracking on, the fixture modules grew by
57% and 63% (`ret-Arun` 40,762 to `marks-Arun` 63,894 bytes, `ret-A` 34,806 to
`marks-A` 56,590). **The list is this study's reading, and a twelfth item is
possible.** The next Goal's digest test is what would find it.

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
| Extend, either form | A helper with two callers already lifts, and its RET is shared. Shared bytes between two *functions* are refused by exclusive ownership. | The ownership rule. |
| Generic entry | The same, and the helper no longer depends on which callers exist. Shared tails would become per-body copies. | The ownership rule, deferred. No qrencode consumer is recorded. |
| Block | One block for the RET. It reads the slot, checks the marks and selects by address. The check that this return belongs to this call is lost, because there is no call frame to compare with. | A new return-integrity rule. Needs approval. |
| Hybrid | Function path as above. A failed return check hands off. | Two lowerings of every instruction. |

### 2 · The writable CALL at `0x1749c`

Sources: [#158](https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/README.md)
and [#159](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/README.md).
The CALL reads a relocated pointer in writable `.data` at RVA `0x18170`. Its initial
value is the unwind-backed wrapper at `0x16cc0`, which calls `msvcrt!__iob_func`
through a thunk. The committed [Release ledger](../a2-1/evidence/receipts.tar.xz)
classifies the 126 indirect CALL rows as 56 through the IAT, **33 through this one
cell**, 5 through initial pointer tables and 32 register calls with no classification.

The four live values, under the chosen model. This table describes a proposal.
Nothing in it is implemented.

| Value read at the CALL | Proposed outcome | Guest state touched |
| --- | --- | --- |
| The address of a function start that has a body | The body runs. The protected return, RSP check and pop are today's. | As Windows would. |
| The address of a body compiled under assumptions this arrival does not meet | Excluded by construction. Only generic bodies are selectable. | |
| A guest address with no body: an interior address, an undiscovered start, a refused body or an import | A stop before the return slot is reserved. **Coverage is incomplete, and the report must say so.** | None. |
| The read itself fails | The memory fault propagates unchanged, with read access and the faulting address. | None. |

The operand is read **once, before any stack mutation**. The current lowering already
has this order for a proved pointer table.
[`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) reads the live target
through `checkedTableTarget` first, calls
[`pushReturn`](../../../../compiler/src/lift/memory.cpp#L258-L260) second, and then
calls among the table's compiled bodies. A register call is guarded against its
expected value before the push in the same way. The selected call would keep that
order: compute the operand address, one checked eight-byte read, select on the full
64-bit value, then push.

**One thing must change from that path.** Today a table miss is
`FORGE_RT_FAULT_CONTROL` ([`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L776-L785)),
the same class as a failed return check. A miss at a selected call is a different
fact: the address may be perfectly valid and merely uncompiled. It needs its own
result, as #164 gave it with `FORGE_RT_UNSUPPORTED`. A read fault, a miss and a failed
return check would then be three results. Today they are two.

| Option | Valid unexpected target | First remaining blocker |
| --- | --- | --- |
| Extend, by proof | Refused at translation. | A proof of the cell's live value. #158 concludes "Keep the refusal". #159 keeps all four studied sites refused. |
| Extend, by per-site set | Stops. A legal target outside that site's enumerated set cannot run. | Enumerating the set at each of 70 sites, and a callee body that fits every site that can reach it. |
| Generic entry | Runs if it is a function start with a body. | Unknown past `0x174a2`. Nothing has been lifted beyond this stop. |
| Block | Runs if it is any decoded block start. | The same unknown, plus the migration itself. |
| Hybrid | As generic, then as block. | As generic. |

#159 states the alternative this decision takes. Its test says a design "can prove
that obligation locally or cover a larger domain with general entries".

**Compared separately, #164** at `ebd9a3ba` builds the per-site form for one synthetic
memory CALL: one read, a membership switch before the push, a stop with
`FORGE_RT_UNSUPPORTED` on a miss. Its record says "Decision pending", "Generated guest
execution is **untested**" and "Every current application count is unknown". It
measured +52 IR instructions and about +3,120 bytes of IR per added target at one
site. Nothing from that branch is combined here.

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
| Extend, by proof | Needs the index range, the latch preservation and all six arrival states. | The arrival contract (#162). Then the items below. |
| Extend, by per-site set | The eight initial slots give the set. The callee bodies still need facts that hold for every arrival. | The same arrival contract, for the callees. |
| Generic entry | Reads the slot, selects among compiled starts. The eight leaves are function starts. No index or arrival proof is needed for correctness. | Model-independent: #161 reports two later arithmetic instructions without a lowering, and #162 reports `memset` and `memmove` absent from the service catalogue. |
| Block | The same selection at block granularity. | The same two items, plus the migration. |
| Hybrid | As generic. | As generic. |

Under the last three options the first blocker left at this site is no longer a
transfer.

## One supported path, end to end

The direct-call path the check exercised, at `554f38bb`. "Owner" is where the fact is
decided and where it lives while guest code runs.

| Stage | Code | What it fixes |
| --- | --- | --- |
| Parse and analyse the PE | [`compiler/src/pe`](../../../../compiler/src/pe), [`compiler/src/analysis`](../../../../compiler/src/analysis) | Sections, exception records, imports, relocations. |
| Recover the selected entry's closure | [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp), [`cfg.cpp`](../../../../compiler/src/lift/cfg.cpp), [`leaf_recovery.cpp`](../../../../compiler/src/lift/leaf_recovery.cpp) | Function starts, blocks, resolved call sites. An unresolved site fails the request. |
| Analyse the group | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp), [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp) | Caller-derived definedness, pruning, memory routes, the group-wide modes. |
| Emit one LLVM function per guest function | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1168-L1200) | `forge_guest_<rva>(ptr context, …)`. The extra parameters depend on the group. |
| Lower a direct CALL | [`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) | Push the protected return, capture nonvolatiles, store flags, native call, propagate failure, verify and pop the return, check nonvolatiles. |
| Lower RET | [`emitReturn`](../../../../compiler/src/lift/lift.cpp#L939-L958) | Store flags if the body has guest callers, `ret i1 true`. |
| Verify and publish | [`executable.cpp`](../../../../compiler/src/lift/executable.cpp), [`compiler/src/output`](../../../../compiler/src/output) | Layout, readiness, the artifact. |

| Guest fact | Owner today | Generic entry | Block |
| --- | --- | --- | --- |
| **PC** | Nobody at run time. It is implicit in which native code is running. [`forge_rt_process_result`](../../../../runtime/include/forge/process.h#L46-L60) has no guest PC. For a bounded-call fault its `value` carries the call RVA and the table origin. | Still implicit. A stop needs the site and a 64-bit value. **Gap: `value` has room for one of them.** | A context field, written at every unproved transfer. |
| **Registers** | The context: `registers[16]`, loaded and stored through [`slot`](../../../../compiler/src/lift/lift.cpp#L142-L148). No register is an SSA value across instructions. | Unchanged. | Unchanged. |
| **Flags** | SSA `i1` values inside a body, joined by PHIs ([`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1034-L1063)). Before a call, the defined ones are stored to `flags[6]`. A body with guest callers loads all six at entry and stores at RET. | The same, unconditionally. | The context at every block edge. |
| **Validity** | Translation time, from caller summaries. Byte-origin marks in `registerMarks[16]` at run time when the mode is on. | A fixed contract. Marks always on. **Gap: the contract is a policy choice.** | No caller to derive from. The same gap, at every block. |
| **Memory** | [`GuestMemory::resolve`](../../../../compiler/src/lift/memory.cpp#L108) at run time. Stack range, then the generated image resolver, then the runtime scalar resolver. | Unchanged. | Unchanged. |
| **Stack** | Guest memory. A fixed 4 KiB at `0x70000000` ([`process.h`](../../../../runtime/include/forge/process.h#L25-L28)). | Unchanged. **Gap for S01 under every option:** the image reserves 2 MiB and probes with `___chkstk_ms`. | Unchanged. |
| **Return authority** | The caller. It writes the VA and marks, and after the native return checks RSP, VA and marks. | Unchanged. | The RET block. The marks check survives. The pairing with a call does not. |
| **Host temporaries** | LLVM values within one body. Across a call the caller's host frame holds only what it checks afterwards: the expected RSP and the captured nonvolatile values. It owns no guest value. | Unchanged. | Unchanged within a block. Nothing survives a block edge. |
| **XMM and x87** | **Gap: not in the context.** | Gap. | Gap. |

The stages that would diverge for a generic entry are the group analysis, the body
signature, the entry prologue and RET. The stages that would diverge for block
execution are those and also recovery, body emission and CALL.

## Reuse

Thirty-two responsibilities, each with its code and tests. **R** retained as is,
**A** adapted, **X** replaced, **D** deferred (not on the S01 path under that option).
The hybrid column is the generic column plus a block fallback, so it retains nothing
the generic column adapts. The classification is this study's judgment from reading
the source at `554f38bb`. Line counts are measured with `wc -l` over `.cpp` and `.h`
files.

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
| 10 | Per-instruction semantics and flag computation | [`integer.cpp`](../../../../compiler/src/lift/integer.cpp) (498), the instruction cases of [`lift.cpp`](../../../../compiler/src/lift/lift.cpp) (1,567) | R | A | A |
| 11 | Guest state layout | [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp) (469) | R | A | A |
| 12 | Body unit and signature | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1168-L1200) | A | X | A |
| 13 | Flag carriage across edges inside a body | [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L1034-L1063) | R | X | A |
| 14 | Entry definedness and call-flow meet | [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp) (280) | A | X | A |
| 15 | Caller-constant pruning | [`call_inputs.cpp`](../../../../compiler/src/lift/call_inputs.cpp) (322), [`branch_proof.cpp`](../../../../compiler/src/lift/branch_proof.cpp) (291) | D | D | D |
| 16 | Indirect-target proofs | [`local_call.cpp`](../../../../compiler/src/lift/local_call.cpp) (246), [`guarded_call.cpp`](../../../../compiler/src/lift/guarded_call.cpp) (535), [`frame_store.cpp`](../../../../compiler/src/lift/frame_store.cpp) (547), [`initializer_table.cpp`](../../../../compiler/src/lift/initializer_table.cpp) (328) | A | D | A |
| 17 | Address facts and static stack routes | [`address_fact.cpp`](../../../../compiler/src/lift/address_fact.cpp) (573), [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp) (1,244) | A | A | A |
| 18 | Group-wide modes | [`group_analysis.cpp`](../../../../compiler/src/lift/group_analysis.cpp#L1170-L1176) | A | A | A |
| 19 | Checked guest memory and fault order | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp) (372), [`execution_checks.cpp`](../../../../compiler/src/lift/execution_checks.cpp) (267), [`runtime/src`](../../../../runtime/src) | R | R | R |
| 20 | Guest stack model | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L236-L266), [`process.h`](../../../../runtime/include/forge/process.h#L25-L28) | A | A | A |
| 21 | Direct CALL and protected return | [`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) | R | X | R |
| 22 | RET | [`emitReturn`](../../../../compiler/src/lift/lift.cpp#L939-L958) | A | X | A |
| 23 | Nonvolatile capture and check | [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L248) | A | D | A |
| 24 | Import binding and services | [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp), [`runtime/src/compat`](../../../../runtime/src/compat) | R | R | R |
| 25 | Import identity as a guest-visible value | [`image_memory.cpp`](../../../../compiler/src/lift/image_memory.cpp#L437-L472) | A | A | A |
| 26 | Host-to-guest callbacks and initializers | [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L268-L286) | A | A | A |
| 27 | Emission, verification and packaging | [`executable.cpp`](../../../../compiler/src/lift/executable.cpp) (367), [`output/`](../../../../compiler/src/output) (1,290), [`target/`](../../../../compiler/src/target) (1,293) | R | A | A |
| 28 | Runtime process, startup and platform | [`runtime/src`](../../../../runtime/src) (10,708) | R | R | R |
| 29 | Process result and stop attribution | [`process.h`](../../../../runtime/include/forge/process.h#L46-L60) | A | A | A |
| 30 | Structural unit and integration tests | [`tests/unit`](../../../../tests/unit) (56 files), [`tests/integration`](../../../../tests/integration) (53 files) | A | X | A |
| 31 | Differential suites | [`tests/differential`](../../../../tests/differential) (364 files) | R | A | A |
| 32 | CPU-D9 claims and baseline | [contract](../../../instruction-qualification.md#bounded-architectural-form-identity) | A | X | A |

**Counts out of 32.**

| | Retained | Adapted | Replaced | Deferred |
| --- | ---: | ---: | ---: | ---: |
| Generic entry (chosen) | 16 | 15 | 0 | 1 |
| General block execution | 8 | 13 | 8 | 3 |
| Hybrid | 10 | 21 | 0 | 1 |

The hybrid replaces nothing because it keeps everything. Its cost is in the next list.
Neither form of extending the baseline has a column, because each keeps all 32 and
adds proofs or sets per site.

### New work, listed separately

Needed for S01 under **every** option. None of it is a transfer problem.

| # | Work | Evidence |
| --- | --- | --- |
| N1 | Static TLS with two callbacks | [A2.1 readiness](../a2-1/readiness.md#independent-loader-and-binding-findings) |
| N2 | The reachable `__C_specific_handler` scope at the entry | same |
| N3 | Imports. 74 eager imports against 30 catalogued services and 4 data exports. `memset` and `memmove` are among the missing. | same, and #162 |
| N4 | A guest stack that honours the 2 MiB reservation and the `___chkstk_ms` probe | [A2.1 inventory](../a2-1/inventory.md#state-and-memory-bounds) |
| N5 | XMM state and the forms that use it. Release spills XMM6 at `0x3173`. | same |
| N6 | Missing instruction forms. 705 sites in each PE have no ordinary lowering match, over 96 and 95 opcode names. Division, other multiply forms, rotates and SIMD are among them. | [A2.1 readiness](../a2-1/readiness.md#remaining-graph-cpu-and-runtime-exposure), [`docs/lifting.md`](../../../lifting.md) |
| N7 | A whole-executable comparison of S01 to S09 on both builds | [differential design](../../../../tests/differential/README.md) |

Needed only for the chosen option:

| # | Work |
| --- | --- |
| G1 | A generic entry mode: couplings 1 to 11 off, on or fixed, and one body signature. |
| G2 | Candidate start discovery over the image: exception records, direct CALL targets, the entry, TLS callbacks, initializers and relocated code pointers. |
| G3 | One shared selector function per image, and the selected CALL lowering that calls it. The proved-table path in `lowerCall` supplies the order of operations. The selector must be shared. An inline switch at each site would cost about 52 IR instructions per start per site by #164's measurement, and would make every selecting body change whenever a start is added. |
| G4 | A distinct result for a miss, with the site and the value. |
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

Ranked by expected cost to reach S01. **Every figure in this table is an estimate
from reading the code.**

| Rank | Option | Implementation | Requalification | Assumptions and what could break them |
| --- | --- | --- | --- | --- |
| 1 | **Generic entry** | 1,000 to 3,000 compiler lines and 1,500 to 5,000 test lines. Three to eight times #164. | No new instruction semantics. Whether the selected CALL is an expanded claim is an [approval item](#decisions-that-need-approval). Default-mode output must stay byte-identical. | The eleven couplings are close to all of them. Function starts can be found for the targets S01 uses. |
| 2 | Extend, by per-site set | #164's size for each operand form, then a set and compatible callee facts for each of 70 Release sites in three classes. | Per form. | A set can be enumerated at every site. The three `0x7e96` studies suggest the callee facts are the hard part. |
| 3 | Hybrid | Rank 1, then 3,000 to 6,000 more compiler lines for the fallback. | Rank 1, then every form the fallback can reach, in a second execution context. | The fallback covers only bodies that need it. |
| 4 | General block execution | 5,000 to 9,000 compiler lines changed or replaced. About 2,900 lines of ownership and proof code (rows 7 and 14 to 16) leave the S01 path. | Every qualified form in a new execution context. The structural tests rewritten. The accepted [A1 native result](../../architecture-integration/int3/README.md) re-established. | One body per block. No whole-image single function. |
| 5 | Extend, by proof | The measured chain that covered the saved-import class and three switches cost about 1,800 compiler and 5,200 test lines and published no call. Three classes remain in Release: one cell with 33 sites, 5 table sites and 32 register sites. | Per proof. | A proof exists for each class. #155 says of a cell the program writes that "no proof of an exact target can exist". If so, this option cannot reach S01 alone. |

## Feasibility risks

Measured in this study, reproducible from [`results.txt`](results.txt) and the fixture:

- About 3 KB of printed IR per fixture instruction where every function is reachable:
  86,527 bytes for 28 instructions in `ret-AB`, 97,845 for 30 in `marks-ArunB`. These
  fixtures are dominated by calls, which are the most expensive thing Forge lowers.
- Origin tracking on: +57% and +63% module bytes on two fixtures, and four
  register-mark checks added to a nine-instruction helper.

Measured elsewhere and cited, not combined: #164's +52 IR instructions per added
target per site, and its 2,320.5 µs to 2,430.5 µs median compile time for one or two
targets.

Estimates, to be measured by the next Goal and not tuned now:

| Risk | Generic entry | Block |
| --- | --- | --- |
| Code size | Release has 24,556 linear instructions and 250 function records. At the fixture ratio the whole image is on the order of 75 MB of printed IR. The ratio comes from call-heavy code and is probably high. | Higher. Flags are stored at every block edge. |
| Compile time and peak memory | Unknown at image scale. The largest module emitted in this study is 98 KB. | Unknown. A single function with a selection over every block is the known bad case. One function per block avoids it at a run-time cost. |
| State traffic | Registers are already in memory. Marks always on adds mark traffic to every body, at the measured growth above. Flags are loaded and stored at every entry and RET. | All of that, and six flag stores and loads at every block edge. |
| Selection frequency | Only at indirect CALLs without a proof. Direct calls stay direct. Release has 126 indirect CALL rows out of 1,358 CALL rows, 56 of them through the IAT. | Every RET and every unproved jump. |
| Selector size | One function with about 250 to 350 cases for this image. | One case per block start. |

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

Which objections survive a change to the function-entry contract. "Removed by
construction" describes the proposal. It has not been built or observed.

| Objection | Rested on | After a generic entry |
| --- | --- | --- |
| A looked-up body may have been specialised for other callers | The caller-specialised contract | **Removed by construction.** Selectable bodies carry no caller facts. This study lists which facts those are. |
| A looked-up call needs per-site eligibility and discovery-order independence | Per-site compiled sets | **Removed by construction** for eligibility. Order independence must be tested. Today order can change admission: `undef-AB` lifts and `undef-BA` is refused. |
| State must be made uniform at every transfer | An assumed cost | **Mostly paid.** #155's [comparison](https://github.com/RecastIR/forge/blob/7353a9056ef6b2e7ad579ed6fe9a6d5ba626f83b/docs/research/application-workloads/a2-rec5/comparison.md) says "Forge already keeps a uniform state at every call". For registers the emitted IR agrees. For flags it is not quite so: the retained caller stores five of six. |
| Host frames carry obligations a lookup cannot see | Host call and return | **Stays, and is the reason to keep function bodies.** The return check is caller-side and unchanged. |
| A discovered set is never provably complete | Any ahead-of-time model | **Survives.** A miss is a stop. |
| A stop on a valid guest path is not fidelity | Any checked model (#159, #161) | **Survives.** It is this decision's strongest objection. |
| Call effects must happen exactly once | Any model | Survives. To be met by reading once and stopping before the push. |
| Fault order must be preserved | Any model | Survives. To be met by the existing checked read. |
| Imports need service adapters | Any model | Survives. |
| A stop must be attributable | Any model | Survives. Needs more room than the result has. |
| Qualification claims name their execution context | CPU-D9 | Survives. Smaller for a generic entry than for block execution. |
| An unresolved transfer fails before emission | Current policy | Survives. An approval item. |
| rev.ng's code cannot be imported | GPL-2.0 and QEMU | Unaffected. Nothing is imported. |

#155 named its own reversal conditions. For "Retain the architecture": "An
application's required path contains a pointer the program supplies at run time."
For "Do not adopt block dispatch": "The question becomes indirect jumps or returns
rather than calls." This decision is consistent with both. It adopts a set of function
entries, which #155 left open for lack of a price, and offers an estimated price. It
does not adopt block dispatch, and it carries #155's second condition forward as its
own reversal condition.

## rev.ng, checked against its papers and source

Source at [`bb735a4c`](https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2),
the CC'17 discovery paper and the BAR'19 function-isolation paper. The source lines
were read from the public repository at that commit.

| Claim | Verified | Where |
| --- | --- | --- |
| One `root` function holds the lifted program | Yes | `lib/Lift/CodeGenerator.cpp` L254 to L263 |
| An unknown PC reaches a default case that calls `unknown_pc` | Yes | `lib/Lift/JumpTargetManager.cpp` L1099 to L1116 |
| `unknown_pc` prints and aborts. No interpreter or JIT follows. | Yes | `share/revng/support.c` L305 to L318 |
| The isolated-function dispatcher's default is a bare `unreachable` | Yes, in this source | `lib/FunctionIsolation/InvokeIsolatedFunctions.cpp` L212 to L224 |
| Isolated functions fall back to `root` by raising an unwind exception | In the paper. `revng_abort` in the pinned source still calls `_Unwind_RaiseException`. Whether isolated code at that commit reaches it was not established. | BAR'19 §III, `support.c` L522 to L538 |
| A block that belongs to several functions is cloned into each | In the paper | BAR'19 §III |
| The authors state that all jump targets cannot be enumerated statically | Yes | BAR'19 §II |
| 2.25× with isolation, 3.20× without, 6.11× for QEMU | Yes. SPECint 2006, Linux. | BAR'19 §IV |
| The fallback was used in the published run | Yes. 329,261 exceptions in `gcc` and 8,444 in `perlbench`, several from `setjmp` and `longjmp`. | BAR'19 §IV |

Two things follow. **Design precedent:** the faster configuration in the BAR'19 paper
was function bodies with native call and return and a selector over function entries,
with a block-level fallback for transfers that break function shape. That is this
decision's choice plus its reversal path, reached from the other side. The pinned
source differs from the paper, as #155's correction already records. **Not reused:**
no rev.ng or QEMU code, no dependency and no timing. The paper's fallback count on
`gcc` is the best public evidence that the function-shape objection is real for large
programs. qrencode is a small C program with no recorded `setjmp` use. That is an
absence of evidence, not a proof.

## Staged path to S01

Application progress is counted only against the pinned build and input.

| Stage | Work | Observable result |
| --- | --- | --- |
| 0 | This decision. | None for the application. |
| 1 | G1 to G5 in an internal mode, off by default. **The implementation Goal below.** | The last documented Release stop at `0x1749c` is replaced by a selected call or by the next independent refusal. A census names every refusal in the image by code and RVA. |
| 2 | Work the census in order of reach: N1 to N6, and import identities as selectable values. Each item is its own Goal with its own qualification. | Refusals reachable from the entry fall to zero for Release. |
| 3 | Decide the policy items. Admit generic entries to readiness and packaging. | A native Release executable exists. |
| 4 | N7. Run S01. Then S02 to S09 on both builds. | 1,740 stdout bytes, empty stderr, status 0, with matching lifecycle checks. |

Stage 1 does not make imports selectable. A register call whose legal target is an
import either keeps today's proof or stops. The A2.1 record counts 14 RAX calls in
Release `main` "consistent with `_stricmp`" and two R13 stream calls. #157 revalidated
13 saved calls of that kind.

Stage 1 turns the caller-by-caller sequence into one list. That is its value for the
next application as well: the census runs on any image.

### Rollback point and criteria

**Rollback point: the end of stage 1.** The generic mode is opt-in beside the existing
path. It adds no ABI field and changes no default output. Removing it restores
`554f38bb` behaviour exactly.

Roll back to proofs if:

- a body's digest still varies with its caller set after every listed coupling is
  fixed, and the cause is not a translation-time mode, signature or policy choice;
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

Recorded so that the escalation is a known step and not a redesign. It is a design
sketch. Every resume point is a place where the whole guest state is already in the
context.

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
in an experimental mode.**

**Preconditions, from the owners.** The Goal cannot start as written without them.

- Working answers to approval items 1, 2 and 4, valid **only inside the experimental
  mode**: a run-time stop for an uncovered target, a definedness rule at entry and
  after a selected call, and no nonvolatile check after a selected call.
- A ruling on item 7. Until then the Goal claims no qualification for the selected
  CALL and adds no `--require-qualified` selection.
- Access to the pinned Release and Debug images for the checkpoint. This study had
  none and assumes none.

**Baseline.** #157 at `554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761`, or its merge result.
A new internal opt-in, off by default. #164's opt-in exists only at the managed PE
entry and cannot be reused as it is. No ABI, readiness, publication or default-output
change.

**Build.** G1 to G5 above.

**Smallest meaningful test.** Two parts. Both must pass.

1. *Emitted.* For this study's 21 lifting cases and the fixture below, every body's
   digest in generic mode is the same whichever other bodies and callers the image
   contains. The four refusal cases keep a recorded outcome under the approved
   definedness rule.
2. *Executed.* One synthetic PE. A caller reads a writable, relocated cell once and
   calls through it. Target A is the initial value. Target B is installed by a guest
   store and has a different frame. Target C is referenced only by a relocated data
   pointer and has no recovered caller. Value D is a mapped address with no body. A
   fifth variant makes the cell unreadable. Translate once and execute against a
   Windows reference.

**The executed tier is not known to exist.** The PE-entry integration tests never
execute the generated guest. The
[function-level comparison](../../../../tests/differential/README.md#compare-a-lifted-function-with-wine)
calls one two-argument export and expects a normal completion. It documents no channel
for a stop record or a fault address. The Goal's first step is to establish a tier
that can enter the mode and observe those results. If none can without a readiness or
publication change, the Goal reports that and stops. It does not pass on emitted
evidence alone.

**Pass criteria.**

1. A, B and C run and match the reference in output and status. C stores its flags at
   RET although it has no recovered caller.
2. D stops before any stack write. The test observes the site and the value through
   an observer the test supplies. No ABI field is added.
3. The unreadable cell gives a read fault at the cell's address. It is a different
   result from D's.
4. Part 1 of the test.
5. With the mode off, every existing module is byte-identical to the baseline.
6. No new instruction semantics. Existing CPU-D9 selections are unchanged.

**Observable application checkpoint.** On the pinned Release build, statically, with
no guest execution:

- First re-observe the stop at the baseline. The `0x1749c` observation was made at
  #157's checkpoint `2884f0da`. Three compiler files changed between that commit and
  `554f38bb`, and #164 says "Every current application count is unknown".
- Then, in generic mode at both load bases, that stop is replaced either by a selected
  call in verified IR or by the next independent refusal with its code and RVA.
- The census reports a body or a refusal code for each function record (250 Release,
  321 Debug). For each indirect CALL inside an emitted body it reports proved,
  selected or import-valued. Sites inside refused bodies are counted under that body's
  refusal. The 126 and 134 rows of the linear ledger are the cross-check, and every
  row the census does not reach is listed.

**Stop conditions.**

- A body's digest varies with its caller set and the cause is not a translation-time
  mode, signature or policy choice. Stop and report it. It is input to this decision's
  reversal.
- Committed evidence shows a pinned scenario needs a non-start entry or an unpaired
  return. Stop and raise the hybrid.
- The Release census needs more than 15 minutes or 8 GiB on the development host.
  Stop and report the measurement. The thresholds are proposals.
- A precondition is declined. Do not start.

## Decisions that need approval

None is taken here. The recommendations are this study's.

| # | Item | Why it is a policy or ABI decision | Recommendation |
| --- | --- | --- | --- |
| 1 | A run-time stop for an uncovered CALL target, in place of a translation refusal | Today recovery refuses a guest call that lacks target evidence ([`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp#L541)), and [`docs/lifting.md`](../../../lifting.md) lists "other memory-indirect calls" as unsupported. The architecture's rule for indirect *branches* is that "An unresolved site fails the request before LLVM emission." A stop on a path Windows would run is not fidelity. | Allow inside the experimental mode. Before publication, require that readiness reports every reachable stop. A scenario that passes without reaching one is a scenario result, not a support claim. |
| 2 | The definedness contract at a generic entry and after a selected call | Today an undefined read is refused at translation time. After a call, definedness is the intersection over the targets. With an image-wide set that leaves almost nothing defined, and `0x1749c`'s continuation uses the wrapper's RAX. | Two alternatives. A run-time validity check through the existing mark lanes keeps the detection but turns a refusal into a stop, which is item 1's category. A fixed rule that every register is concrete at a function start and RAX is concrete after a selected call gives up the detection. `___chkstk_ms` takes its argument in RAX, so an ABI-only rule would refuse it. |
| 3 | Compiling every candidate start, not one group per selected entry | The [decision log](../../../program-architecture.md#decision-log) keeps one group because "Decoding every eligible function eagerly would make an unrelated unsupported body affect a working entry". | A refused body becomes an absent selector case and a census row. It does not fail the image. |
| 4 | Nonvolatile checks after a selected call | A check that stops on a callee that legitimately does not preserve is a fidelity loss. No check means the caller must treat every register except RSP as unknown afterwards. | No check. Treat registers as unknown. |
| 5 | A stop record with guest site and value | `forge_rt_process_result.value` already carries a call RVA and table origin for a bounded-call fault. It has no room for a site and a 64-bit target. It is versioned C ABI. | Defer the ABI change to stage 3. The experimental mode reports through a test observer. |
| 6 | Import identities selectable by guest value | An import address stored and called later must select the service. | Extend the existing function import slots. Decide at stage 2. |
| 7 | Execution context in CPU-D9 claims | The [contract](../../../instruction-qualification.md#bounded-architectural-form-identity) records an "execution context" and an "admitted leaf/proof context" per claim. A selected CALL admits `CALL64m` and `CALL64r` with an unproved target. | Owner ruling on whether that is an expanded claim, before the Goal executes one. |

## Limitations

- **Nothing was executed.** Every observation of Forge output here is emitted IR.
- The check uses synthetic images of at most 31 instructions. It varies six axes.
  Seven of the eleven listed couplings were found by reading, not by the check. More
  may exist.
- No qrencode byte was read. Every application fact is quoted from a committed record
  at the SHA given. Those records are themselves static, and several say so.
- The last documented stops were not re-observed at the baseline SHA.
- The absence of interior entries and unpaired returns in qrencode is an absence of
  recorded evidence. It is the reversal condition for that reason.
- The reuse classification and every cost range are judgment. Only the line counts,
  the two diff sizes, the ledger counts and the fixture byte ratios are measured.
- Candidate start discovery is not proved complete, and cannot be.
- The definedness contract is not designed. It is two alternatives.
- The Goal's executed test tier is not known to exist.
- rev.ng figures are from its papers and one pinned commit, on Linux.
- One host, one toolchain, one session. One separate automated review pass, by a second
  instance of the same model and not by a person, found most of the corrections in
  the third commit.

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
