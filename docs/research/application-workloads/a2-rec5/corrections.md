# A2.REC.5 · Corrections and dispositions

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[Forge grounding](forge.md) · [rev.ng source trace](revng.md) ·
[Comparison](comparison.md) · [References and calculations](references.md) ·
[The count](../a2-rec5-callers/README.md)

**Research only.** Markdown was corrected. Nothing was implemented, built
or executed, and no policy changed.

An independent review of this study was posted on its pull request on
2026-12-18, in three comments:
[sections A to D](https://github.com/RecastIR/forge/pull/155#issuecomment-7843571990),
an [addendum on the caller count](https://github.com/RecastIR/forge/pull/155#issuecomment-7843716207)
and a [note on the updated head](https://github.com/RecastIR/forge/pull/155#issuecomment-7843769097).
The assignment that followed added three questions, F1 to F3.

This file answers every item. Each was checked against a primary source
before any passage was changed. Corrected passages carry a marker that
links back here. The protocol's criteria, vetoes, rows, predictions and
pins were not reworded. Its dated amendment is
[here](protocol.md#corrections-after-independent-review).

Dispositions use three words. **Corrected** means the review was right
and the text was changed. **Corrected, with a difference** means the text
was changed and this study's conclusion differs from the review's in a
stated way. **Unchanged** means nothing needed changing.

## What changed and what survived

| Conclusion | Now | Why |
| --- | --- | --- |
| Retain Forge's architecture. Do not adopt rev.ng's block dispatch or superset coverage. | **Survives** | B1 to B7 change details of rev.ng's isolated path. Two make it worse and none removes a veto. C1 to C3 remove estimates this verdict never rested on. |
| The title question's answer | **Reworded** | "Yes for the exact target and no for the target set." The earlier wording used identity in a narrower sense than the protocol defines (D6). |
| Import slots, the constructor list, pointer tables, cursor walks | **Survive** | No item bears on them. |
| Stack reloads: retain the proof | **Survives**, evidence corrected | Two measures of distance and three counts are now kept apart (D2, F3). |
| Debug cell, adjacent load: revise | **Status changes** | It is approved narrowly per #153's scope note, with a durable record owed. It is no longer written as open (A1 to A3). |
| Release cell forms: revise on the same condition | **Changes to insufficient evidence** | Outside the approval, three forms without lowering or ordering evidence, no measured refusal (A4). |
| A set of entries: insufficient evidence | **Survives**, and its reversal condition is **not met** | The follow-up could count no admitted fact (F1). It cannot show what a set costs (F2). |
| "A function reached through a lookup has an unknown caller" | **Withdrawn** for a per-site set | A site that lists a member adds an enumerated edge (F1). |
| "No admitted fact is lost per call site gained" | **Withdrawn** | Both builds stop in recovery. Nothing was admitted or gained (F1). |
| "A set costs a table and a filter, not proofs" | **Withdrawn** | The count reaches the register side of one helper (F2). |
| "K0+K3 is the only design that preserves a replaced pointer" | **Withdrawn** | All three combinations do, inside what they compile (D3). |
| The 5.20 MiB and 4.58 MiB superset estimates | **Withdrawn** | The published ratio is to natively compiled code (C1). |
| "The published price" of rev.ng's entry contract | **Withdrawn** | The paper credits LLVM's optimizations (B6). |

## F1. Caller knowledge

*Does a run-time choice erase caller knowledge?* **Corrected.**

| Asked | Finding | Where |
| --- | --- | --- |
| Distinguish the exact target chosen at run time, the possible targets at a site and the callers that can enter each body | They are three unknowns. A site that chooses among a compiled set makes only the first unknown. | [Comparison](comparison.md#what-a-run-time-choice-does-to-caller-knowledge) |
| Compare enumerated edges with an independent callback entry | Forge records a table site's targets as entered from that site and meets the caller's state into each entry ([`recovery.cpp` L548–L573](../../../../compiler/src/lift/recovery.cpp#L548-L573), [`call_flow.cpp` L93–L109, L195–L211](../../../../compiler/src/lift/call_flow.cpp#L93-L211)). Only a callback admitted independently starts from RSP alone ([L185–L193](../../../../compiler/src/lift/call_flow.cpp#L185-L193)). | The same section, and the [count](../a2-rec5-callers/README.md#rules-that-consult-a-caller) |
| Remove the contradictory claims | "Has an unknown caller" stood in the lowering table, the fact table and the cost section, against "listed edges lose nothing" in the follow-up. The first is withdrawn for a per-site set and kept for an independent entry and a process-wide lookup. | [Forge grounding, row 8](forge.md#what-call-lowering-assumes-downstream), [fact table](comparison.md#the-answer-fact-by-fact), [cost](comparison.md#the-most-consequential-unknown), [summary](README.md#verdict-on-the-architecture) |
| Trace caller-dependent branch pruning, returnability and continuation discovery | Traced through `proveInputBranch`, the terminal call with its waiting list, and the rule that only a possible return resumes decoding. | [Three steps](comparison.md#what-a-new-entering-site-can-still-do) |
| How a late predecessor could invalidate a conclusion | It revokes the branch decision. Recovery restarts from the selected root, the pruned arm is recovered, the callee may now return, and callers' continuations are decoded for the first time. Eight attempts are allowed. This is why the discovery-order veto stays open for a set. | [Five steps](comparison.md#how-a-late-predecessor-invalidates-a-conclusion) |
| Reconcile the two inventories for `__acrt_iob_func` | The archive labels 37 and 34 rows: in Release, 33 memory calls and the jump. #153's site table has 37 and 35 calls: the same 33 and two `call r13`. Neither is wrong. The union is 36 Release transfers through the cell. | [Inventory](../a2-rec5-callers/README.md#the-transfers-that-enter-the-helper) |
| The table: 12 and 12 direct, 37 and 35 through the cell, 0 and 1 tail jump, 49 and 48 | Reproduced from the archived rows. | The same |
| ECX defined on each listed transfer | Yes, on all 49 and 48: written 1 to 5 rows earlier in the same straight-line run, with no branch target after the write. | The same |
| All 72 call continuations consume RAX | Yes. Each reads RAX before anything writes it: 70 in the next row or after rows that do not name it, 2 after one unconditional jump. No conditional branch comes first. | The same |
| What survives for the helper | One fact in its body rests on callers, and every listed transfer supplies it. It has no conditional branch, its `ret` is on its only path, and its one callee is a catalogued import that returns. | [For the helper](comparison.md#what-this-leaves-for-__acrt_iob_func) |
| Describe the register result as a static inference | Done. Both builds stop in recovery at `3c88` and `17901`. No admission, loss or gained call site is claimed. The row "0 per 37, 0 per 35" is withdrawn. | [Result](../a2-rec5-callers/README.md#result) |

## F2. Cost of a checked set

*What does a checked set actually cost?* **Corrected. The answer is: not
established.**

| Asked | Finding | Where |
| --- | --- | --- |
| Separate register compatibility, evidence that a destination can occur, and coverage of every legal destination and incoming state | Three questions. The count answers the first, for the members it could decide by reading. | [Comparison](comparison.md#what-a-checked-set-costs) |
| Demonstrate it with one candidate from the inventory | `__p__fmode`. It reads no register and writes RAX, so it is register-compatible at all 72 cell sites. No archived instruction names the cell that holds its address, and its one entering transfer is a direct call from `pre_c_init`. Listing it adds nothing to coverage. It also returns a different kind of pointer, which registers do not show. | [The count](../a2-rec5-callers/README.md#three-questions-a-member-has-to-answer) |
| Reconcile 32 named addresses with 31 function entries | 25 in relocated cells, 4 formed by LEA and 3 for the PE entry and TLS callbacks make 32. One of the 25 is `__CTOR_LIST__`, a data label inside `.text`. 31 are function entries. | [The set](comparison.md#combinations-that-change-an-outcome), [inputs](references.md#calculations) |
| Recheck lookup bounds, storage and comparison counts under explicit assumptions | 31 entries in 496 B. At most 73 and 72 entries in 1,168 B and 1,152 B. At most 5 and 7 probes of a binary search. 1,550 to 3,650 Debug and 1,891 to 4,392 Release case arms with no filter. Four assumptions are stated. The published figures counted `__CTOR_LIST__` and used a formula that undercounts a membership search by one at n = 32. | [Storage](comparison.md#target-counts-and-lookup-storage), [arithmetic](references.md#calculations) |
| Keep address facts, per-site eligibility, discovery order, code growth and run-time cost visible | Each is listed with the reason the count does not close it. | [What stays unresolved](comparison.md#what-a-checked-set-costs) |
| The count alone cannot establish that a set costs only a table and a filter | Agreed. That sentence is withdrawn in the count, the comparison and the summary. | [Count](../a2-rec5-callers/README.md#result), [summary](README.md#what-is-left-open) |
| Revisit "only K0+K3 preserves a legal replacement" | It was wrong. K0+K4 and K0+K5 do too. K0+K3 ranks above them on one observation and two arguments, and its own cost is not established. | [Ranking](comparison.md#ranking-of-what-survives) |
| What evidence would change the ranking | Six kinds are listed, with the effect of each. | The same |
| Leave filter design and experiments to later work | Left. None is proposed. | [Summary](README.md#what-is-left-open) |

## F3. Evidence and decision record

**Corrected.** The four parts map onto sections A to D below.

| Asked | Finding | Where |
| --- | --- | --- |
| Reconcile #152 with #153 on the reloads | #153 counts 6 to 90 **intervening instructions**, 6 + 7(k − 1) ([README][s153-readme], [`reloads.tsv`][s153-reloads]). #152 counts 9 to 93 **proof states** ([L128–L147][s152-walk]). The study had merged them as "6 to 93 positions". | [Two measures](forge.md#two-measures-of-that-distance) |
| 13 conditional identities, 13 provisional bindings, zero finalized reloads | Three different things in #152: identities that survive under stated contracts, bindings made provisionally in a frozen run that then stopped at the jump `175d2`, and no published edge observed. | [Three counts](forge.md#three-counts-that-must-not-be-merged) |
| Separate the narrow approval from open policy decisions | See A1 and A2. | [Decisions](README.md#decisions-reserved-for-the-maintainer) |
| Describe #156 separately as later experimental evidence | See A1. It was read at `c906f759` and kept out of the evidence base. | [#156](forge.md#156-experimental-evidence-that-came-later) |
| Verify the adjacent producer requirement, legal replacement behavior, fault attribution, readiness reporting and Release exclusions | Each was verified against the scope note and is tabulated. | [Verification table](forge.md#what-was-approved-on-153-and-what-was-not) |
| Distinguish the current REC §5.2 contract from the historical REC-08 assessment | See A6. | [Policy texts](forge.md#the-policy-texts-the-approval-touches) |
| Recheck rev.ng at `bb735a4c` | See B1 to B7. | [Trace](revng.md) |
| Verify published baselines and citations | See C1 to C4. | [Comparison](comparison.md#cost), [references](references.md#publications) |

## A. Decision record

Checked against #153's [scope note][scope] at `9d8e0d56`, #156's
[report][impl] at `c906f759`, and Forge at `31ee52a3`.

| Item | Finding | Disposition |
| --- | --- | --- |
| **A1.** Status of the Debug row | The scope note records a yes for a load-only cell, says it was given in a working session and that a durable record is owed. #153 has no comment and no review, checked again on 2026-12-18. #156 implements the rule and calls its own evidence synthetic. | **Corrected.** [Row](README.md#recommendation-by-call-shape), [what was approved](forge.md#what-was-approved-on-153-and-what-was-not), [#156](forge.md#156-experimental-evidence-that-came-later), [records](references.md#work-that-appeared-during-the-study) |
| **A2.** Decision 1 is broader than the approval | The approval covers one cell shape, one target and one operand form. The general policy is not answered. | **Corrected.** The decisions are split into [answered narrowly and still open](README.md#decisions-reserved-for-the-maintainer). |
| **A3.** The rule sentence drops its qualifier, and the condition text is superseded | L1 to L4 read every executable byte and every relocation. Step 3 stays for every cell that fails them. | **Corrected.** [Rule](README.md#recommendation-by-call-shape), [K2 row](comparison.md#candidates-at-a-glance), [L1 to L4](forge.md#what-was-approved-on-153-and-what-was-not) |
| **A4.** "Keyed on the checked live value" is not the approved rule, and the Release forms are under-priced | The approved rule is keyed on the adjacent producer. The comparison is emitted only for a register call to an import or to a target a RIP-relative load proved ([`lift.cpp` L827–L841](../../../../compiler/src/lift/lift.cpp#L827-L841)). The note excludes all 36 uses of `18170`. | **Corrected, and the recommendation changed** to insufficient evidence. The review asked for the price to be shown. With the price unknown and no measured refusal at those sites, the protocol's definition of "revise" is not met. [Row](README.md#recommendation-by-call-shape), [work at each call](comparison.md#work-at-each-call) |
| **A5.** The miss is not attributed at run time | The guard's fault stores its class. A value is stored only for a bounded table, and it is the call site and table origin, never the live target ([`execution_checks.cpp` L35–L42](../../../../compiler/src/lift/execution_checks.cpp#L35-L42), [`lift.cpp` L816–L819](../../../../compiler/src/lift/lift.cpp#L816-L819), [`process.h` L48–L53](../../../../runtime/include/forge/process.h#L48-L53)). The scope note says emission does not change. | **Corrected, with an addition.** The K2 outcome column moves from reported missing coverage to a class-only guest fault. The protocol's V3 asks for an "attributed" fault and does not say which attribution, so whether K2 clears it is left with the maintainer. The same record serves the check K0 retains. [Record](forge.md#153s-guard-against-a-legitimate-replacement), [vetoes](comparison.md#vetoes), [outcomes](comparison.md#outcome-tables), [protocol](protocol.md#corrections-after-independent-review) |
| **A6.** REC-08 is missing from the fit table, and the §5.2 conflict is overstated | Both halves are right on the text. §5.2's sentence is scoped to "this investigation", and the one before it lets existing bounded proofs "satisfy their own contracts". REC-08 lists the prerequisite "Finite sound target set" and excludes "computed function-pointer targets". | **Corrected, with a difference.** REC-08 is added and the §5.2 conflict narrowed. This study does not call REC-08 "the more specific text" that governs. It sits in the INT.1b capability matrix, whose header gives baseline `9f292d08` and says: "This is a review snapshot; canonical architecture, production admission and evidence-derived registries retain authority." It is cited as a historical assessment that the approved rule does not meet, and the current contract is the cell contract. [Fit table](comparison.md#fit-with-accepted-contracts), [texts](forge.md#the-policy-texts-the-approval-touches) |
| **Housekeeping.** "A2.REC.5" names two pieces of work | It names this research, on #154 and #155, and the implementation scoped on #153 and drafted as #156. | **Corrected.** Said in the [summary](README.md#one-follow-up) and the [record](references.md#work-that-appeared-during-the-study). |

## B. rev.ng trace

Re-read at `bb735a4c`, and in `revng-qa` at `b5d1fb01`. Every statement
is about emitted IR unless it says otherwise. Nothing was compiled or
run.

| Item | Finding | Disposition |
| --- | --- | --- |
| **B1.** "The return address is not written" | `recompile-isolated` runs `drop-opaque-return-address` and one inlining pass, then global dead-code elimination and code generation ([`pipeline.yml` L835–L852][rv-pipe], [`CompileModulePipe.cpp` L171–L173][rv-compile]). The dead-store elimination the outliner's comment relies on is on the decompiler branch ([L326–L337][rv-dse]). So the store of the return address stays, followed by a store of `undef`. | **Corrected.** The slot is unspecified, not unwritten. V1 stands on the unchecked host return. [Trace](revng.md#a-recognized-function-entry), [veto row](comparison.md#vetoes), [safety table](README.md#memory-and-resource-safety) |
| **B2.** An indirect tail jump never reaches `function_dispatcher` | A tail-call edge with no destination ([`CFGAnalyzer.cpp` L940–L949][rv-cfg]); a call only when a symbol is named ([`IsolateFunctions.cpp` L230–L237][rv-jump]); the exit is `ret void` ([L393–L397][rv-anypc]). Correct under `root`'s trampoline, which re-dispatches ([`InvokeIsolatedFunctions.cpp` L78–L88][rv-ret]). Under another isolated caller the fall-through runs and the target never does. | **Corrected.** Stated as a reading of three code sites, unobserved. [Trace](revng.md#the-indirect-tail-jump), diagram, [outcome note](comparison.md#outcome-tables) |
| **B3.** Discovery does not leave indirect calls alone | The value analysis registers the PC written before every exit ([`RootAnalyzer.cpp` L992–L1005][rv-ra]). Call identification records a call block that ends in a switch as an indirect call ([`FunctionCallIdentification.cpp` L244–L274][rv-fci]). The manual's sentence is about one graph rewriting. | **Corrected.** rev.ng uses a per-site set as an optimization with the dispatcher behind it. [Step 5](revng.md#what-decides-which-guest-addresses-receive-a-translation), [K4 row](comparison.md#candidates-at-a-glance) |
| **B4.** "Three notes say checks should become optional" | The note occurs six times under `lib/`, each above an `IRBuilder` construction, and came in with commit `2ba5ca3e`, "Suppress selected `IRBuilder` checks". None concerns return addresses. | **Corrected.** The claim is removed. "No check" stands on its own citation. [Table](revng.md#the-source-against-the-publications) |
| **B5.** A third `unreachable` | It follows a call to a callee summarized as never returning ([`Outliner.cpp` L246–L252][rv-nr], [L366–L373][rv-nr2], [`IsolateFunctions.cpp` L223–L228][rv-nr3]). | **Corrected.** Three exits, in the trace, the diagram, the veto row and P1. |
| **B6.** The "published price" of the contract | The paper reports "an average speedup of 1.42×" from isolation and attributes it to "the optimizations that LLVM can apply thanks to the simpler and clearer control-flow in isolated functions". It does not divide the gain. | **Corrected.** The figure is withdrawn as a price. [Trace](revng.md#what-the-trace-establishes), [cost](comparison.md#the-most-consequential-unknown), [ranking](comparison.md#ranking-of-what-survives) |
| **B7.** "Exactly one callee" | The handler expects at most one call edge, emits nothing with none, and falls back to the dispatcher when the edge and the IR disagree ([`IsolateFunctions.cpp` L240–L297][rv-call]). | **Corrected.** [Step 8](revng.md#what-decides-which-guest-addresses-receive-a-translation) |
| **B7.** Function-entry exclusions | A candidate is left out when it is part of another function's graph, a direct-jump target, a return address or the address of a load ([`CollectFunctionsFromUnusedAddresses.cpp` L52–L117][rv-collect]). | **Corrected.** [Step 7](revng.md#what-decides-which-guest-addresses-receive-a-translation) |
| **B7.** "Seven PC handlers" | Seven architectures on two classes ([`ProgramCounterHandler.cpp` L904–L927][rv-pch]). | **Corrected.** [Table](revng.md#the-source-against-the-publications) |
| **B7.** The `Register.h` range | L1117–L1129 is the PC index for x86-64 and ARM. The general-register indices, x86-64 only, are at L655–L699. | **Corrected.** [Host assumptions](revng.md#what-would-need-independent-evidence-on-macos-arm64) |
| **B7.** The end-to-end test's guests | It translates and compares six cross-built Linux guests: ARM, MIPS in both byte orders, x86-64, s390x and i386. It translates and runs a native dynamic build and compares it with nothing. It never translates AArch64. Every input is position-dependent and unstripped ([test][rv-e2e], [`runtime.yml`][rv-qa]). | **Corrected.** The multi-ISA claims now name these guests. [Pipeline](revng.md#the-pipeline-that-produces-an-executable), [P6](comparison.md#the-same-call-and-return-on-two-guests) |

## C. Published baselines

Re-read in arXiv 2611.19577v1, the 2017 and 2019 rev.ng papers, and
x86recomp's `ARCHITECTURE.md` at its pin. Each study's hardware,
workload and comparison basis is kept beside its figure in the
[comparison](comparison.md#run-time-as-published).

| Item | Finding | Disposition |
| --- | --- | --- |
| **C1.** ElevatorII's 51× | The abstract says the output is 51× "the size of code compiled from source". The body compares with the natively compiled AArch64 build. The paper gives no ratio to its x86-64 input. | **Corrected.** The products of that ratio with `qrencode`'s `.text` are withdrawn. No native ARM64 build of `qrencode` is in the evidence, so nothing replaces them. [Code growth](comparison.md#code-growth), [calculations](references.md#calculations) |
| **C2.** The claimed contradiction | The table's totals are 8,816 s and 45,108 s. 1 − 8,816 ÷ 45,108 = 80.5% and 45,108 ÷ 8,816 = 5.12. They are one result. The other totals agree as well: 2.48×, 2.53×, 3.40× and 12.7× against 3,550 s native. | **Corrected.** The study's second claim, "2 to 3% hot code where the table gives 1.8%", is withdrawn too. The abstract says "2-3%" and the body gives 1.8% and 1.3%. That is a difference of precision inside the paper. [Publications](references.md#publications) |
| **C3.** The 7 to 27× misprediction figure | It belongs to the build without a profile. The paper does not tie it to returns, and of one benchmark it says mispredictions rise "in every class of branch, direct branches included". | **Corrected.** The figure is quoted with its setting, and its use as support for P6 is withdrawn. [Run time](comparison.md#run-time-as-published), [P6](references.md#predictions) |
| **C4.** x86recomp's range | The function-list bullet is L200–L202. L199 is the decoder. | **Corrected.** [K3 row](comparison.md#candidates-at-a-glance) |
| **C4.** The Zen 5 note | 44% of one game's store-to-load conflicts outside its frame limiter. 2.7% of work per frame in a frame-capped game. In another, a change within run-to-run noise. | **Corrected.** [Run time](comparison.md#run-time-as-published) |
| **C4.** The 2017 hardware | The i7-6820HQ, 32 GiB and ten runs belong to the timing table. The memory figures come from "preliminary testing" on `ls` with no machine named, and the paper says its test servers differ. | **Corrected.** Two rows. [Build time](comparison.md#build-time-and-memory) |

## D. Forge facts and framing

Checked at `31ee52a3`.

| Item | Finding | Disposition |
| --- | --- | --- |
| **D1.** The base's ancestry | 30 commits ahead of `main` at `2c834e19` and 2 behind, with merge base `827e96d7`. "80 ahead, none behind" holds only against the older `b06c66cd`. | **Corrected by amendment.** The pin table is protocol text and is not edited. [Amendment 14](protocol.md#corrections-after-independent-review), [commands](references.md#repeating-the-checks) |
| **D2.** "6 to 93 positions (#152)" | Two measures from two drafts, merged. | **Corrected.** See F3. |
| **D3.** "The only design studied" | The ranking table says yes for all three combinations. | **Corrected.** See F2. |
| **D4.** "independent or unknown caller" quoted as contract text | It is the compiler's diagnostic ([`local_call.cpp` L142–L146](../../../../compiler/src/lift/local_call.cpp#L142-L146)). The contract says "independent callback entries". | **Corrected.** [Grounding](forge.md#153s-guard-against-a-legitimate-replacement), [row 8](forge.md#what-call-lowering-assumes-downstream), [fact table](comparison.md#the-answer-fact-by-fact) |
| **D5.** Which switch has the fault default | `checkedTableTarget` (L764–L786) has it. `callTableBodies` (L788–L813) has the `unreachable` default that the first switch makes dead. | **Corrected.** [Row 2](forge.md#what-call-lowering-assumes-downstream), [the lowering](comparison.md#combinations-that-change-an-outcome) |
| **D6.** Two senses of identity | The protocol defines identity as the destination "or a finite set that contains it". The headline meant the single destination. | **Corrected.** The definition stands. The results say exact target and target set. [Two senses](comparison.md#the-answer-fact-by-fact), [verdict](README.md#verdict-on-the-architecture), [amendment 15](protocol.md#corrections-after-independent-review) |
| **D7.** May-return is not only an optimization fact | Recovery makes a call to a callee with no known return terminal and does not decode what follows ([`recovery.cpp` L539–L545](../../../../compiler/src/lift/recovery.cpp#L539-L545)). The contract says "Only a possible return resumes decoding." | **Corrected.** It is class O in lowering and class E in recovery. [Fact table](comparison.md#the-answer-fact-by-fact), [row 5](forge.md#what-call-lowering-assumes-downstream) |
| **D8.** Protocol integrity holds | Confirmed again after these corrections. The text above the departures heading is byte-identical to the published revision, and the departures section was only appended to. | **Unchanged.** |

## Addenda

| Item | Finding | Disposition |
| --- | --- | --- |
| **Caller-count addendum: what it reproduced** | Nothing to change. | **Unchanged.** |
| **The omitted Release tail jump** | Confirmed at `1852` in `openFile`, with `mov ecx, 0x1` at `1848`. 48 transfers enter the helper in Release. | **Corrected** in the count and the comparison. See F1. |
| **What it did not check:** the other 30 members' table, the 39 sites off the cell, the membership list | Still not independently checked. One member, `__p__fmode`, was re-read for F2 and matches its row. The counts 31, 20 and 11 were not re-derived member by member. | **Unchanged, and said so.** [Limitations](../a2-rec5-callers/README.md#limitations) |
| **"The count supports the rule approved on #153" and "loses no admitted fact"** | The direction is right for the register side. The wording is not: nothing was admitted. | **Corrected, with a difference.** The study says the rules would need one caller-derived fact and that every listed transfer supplies it. It does not say a fact was kept. |
| **Head update: renumbered lines** | Nothing to change. | **Unchanged.** |
| **"47" repeated in the comparison** | Confirmed. | **Corrected** to 48. |
| **#156 exists and A1 is sharper** | Confirmed. | **Corrected.** #156 is read and recorded. See A1. |
| **#153 still has no comment or review** | Confirmed on 2026-12-18. | **Unchanged.** The durable record is listed as owed. |

## Found while correcting

Not raised by the review. Each was found while its neighbour was being
checked.

| Finding | Correction |
| --- | --- |
| The comparison said isolated indirect calls to an import "leave through `root`", while its own R7 cell said the outcome is undefined. | The column now agrees with R7. [Columns](comparison.md#the-columns-that-do-not-vary-by-row) |
| The trace called a miss at an indirect call "the most common miss in isolated code". Nothing measures that. | Withdrawn. [P3](revng.md#what-the-trace-establishes) |
| "Cover a stated set and report the rest" was said of K2, whose fault names only its class. | Reworded to "stop on the rest". [Fact section](comparison.md#the-answer-fact-by-fact) |
| The ranking said every block "gains an unknown predecessor" under K0+K4. That repeats the F1 error at block level. | Reworded. [Ranking](comparison.md#ranking-of-what-survives) |
| The follow-up's own definition asked for "admitted facts lost per call site gained", which could not be produced on builds that stop in recovery. | Said in the [summary](README.md#one-follow-up) and the [comparison](comparison.md#the-most-consequential-unknown). |
| The safety table said rev.ng's isolated functions "drop" the return slot. | Corrected with B1. [Safety table](README.md#memory-and-resource-safety) |
| The documentation index said the follow-up counts "how many entries could take each computed call". | Reworded to register compatibility in [`docs/README.md`](../../../README.md). |

## Remaining unknowns

The full list, with the effect of each on the verdict, is in the
[summary](README.md#unresolved-evidence). The ones that carry weight:

| Unknown | Effect |
| --- | --- |
| What a checked set costs in Forge, and whether its filter can be order-independent | Holds the set at insufficient evidence. An order-dependent filter would turn that into "do not adopt" for this form. |
| Whether any member but the initial target can occur at a cell site | If none can, a set preserves nothing over the approved guard at those sites. |
| How the approved guard's stop is attributed at run time | Decides whether it clears V3 as the protocol wrote it. Left with the maintainer. |
| Anything at run time, including the guard's fault | Every cost statement about Forge is an estimate or an argument. The Debug rule's fault side has never executed. |
| The Release operand forms | Hold that row at insufficient evidence. |
| A workload with real mutable function pointers | The one condition that would reverse "retain". Two builds of one C program cannot test it. |

None of them touches "do not adopt rev.ng's block dispatch": its raw use
of guest addresses is read directly from source.

## Editorial pass

*Made on 2026-12-18, from `cdc5846d`.* No item above was reopened, and no
disposition was reworded. Five passages were made to agree with them.

| What | Before | Now | Where |
| --- | --- | --- | --- |
| The caller study's lead | It said the note "answers" the most consequential unknown. The summary and F1 said the requested measurement could not be made. | It says "admitted facts lost per call site gained" was not measured, because both builds stop in recovery. It lists what the count could establish: ECX written before each of the 49 and 48 recorded transfers into one helper, the Release tail jump at `0x1852` included, and RAX read on all 72 call continuations. | [Lead](../a2-rec5-callers/README.md), [result](../a2-rec5-callers/README.md#result) |
| "Settled by reading" | The comparison and the count called the register side "settled" for one helper. | Read, not admitted. Occurrence, coverage, discovery order and total cost are named as open. The 32 named addresses, the 31 entries and the conditional bounds of 73 and 72 are unchanged. The reversal condition stays unmet. | [Comparison](comparison.md#the-most-consequential-unknown), [count](../a2-rec5-callers/README.md#what-this-changes-in-the-study) |
| The #153 answer | "Approved narrowly", which could be read as acceptance of the rule. | A working-session yes to one experiment in the adjacent-load form: synthetic fixtures and one Debug measurement, in a draft that may not be described as supported. It is not production acceptance and gives no authority for the Release forms. The Debug row reads "revise, conditional on the open decisions". | [Summary](README.md#decisions-reserved-for-the-maintainer), [grounding](forge.md#what-was-approved-on-153-and-what-was-not) |
| #156 | Statements in the present tense, pinned in some places only. | Every observation is marked as of `c906f759`. One dated note links the later report at `d7280ead` for the term **guarded initial target**, static reporting, the run-time attribution gap and its standing. | [Dated note](forge.md#a-later-revision-of-156), [record](references.md#an-implementation-draft-opened-after-the-count) |
| Unknown 6, the effect of the V3 reading | "It does not change the recommendation, which the approval already covers." | If attribution to a class is not enough, the Debug revision first needs the fault to carry the call site and the live value. The reading stays with the maintainer. | [Unknowns](README.md#unresolved-evidence) |

**How to read the dispositions above.** Where they say "approved" or
"the approval", they mean the session answer as this section describes
it. Where they speak of #156, they mean `c906f759`.

**Not changed.** The protocol's criteria, predictions and pins. The dated
amendments. Every disposition for F1 to F3, A to D and the addenda. Every
figure. The architecture verdict and the recommendations for the other
call shapes.

**Remaining ambiguity.** Two points, both left with the maintainer:
whether a fault attributed only to its class satisfies V3, and whether
the experiment's one instance is acceptable in production.

## Checks

| Check | Result |
| --- | --- |
| Refs before the first edit and before the push | The pull request's head and base, `main`, #153, #154 and #156 had not moved. #157, #158 and #159 had appeared and were not read. |
| Repository instructions | `AGENTS.md` is the same at the evidence base, the published head and `main`. No nested instruction file applies. |
| Every item against a primary source | Done, as tabulated above. |
| Cited line ranges that were added or changed | Re-read at their pins. |
| Arithmetic | Recomputed. |
| Relative links and anchors in the eight Markdown files | Passed. |
| Protocol text above its departures | Byte-identical to the published revision. |
| Scope and whitespace | Only the two study directories and `docs/README.md`. `git diff --check` passed. |
| #154, #157, #158 and #159 | Not read. Independence from #154 is kept. |
| Trial merges with the heads of #154, #156, #157, #158 and #159 | No conflict in any. Only the result was read. |
| #153's record | Still no comment and no review on 2026-12-18. Its head is still `9d8e0d56`. |
| The rev.ng diagram | **Not rendered.** No renderer was installed. |
| Build, tests, `make format-check`, `make lint`, `make sanitize`, guest execution, hosted jobs, native qualification | **Not run.** Markdown only, and the assignment forbids them. |

[scope]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md
[impl]: https://github.com/RecastIR/forge/blob/c906f759b32bd573fe02e5bc39a8bbdb063e5d12/docs/research/application-workloads/a2-rec5-load-only/README.md
[s152-walk]: https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md?plain=1#L128-L147
[s153-readme]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md?plain=1#L104-L111
[s153-reloads]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/reloads.tsv
[rv-pipe]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L835-L852
[rv-dse]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L326-L337
[rv-compile]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/CompileModulePipe.cpp#L171-L173
[rv-cfg]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/CFGAnalyzer.cpp#L940-L949
[rv-jump]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L230-L237
[rv-anypc]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L393-L397
[rv-ret]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L78-L88
[rv-ra]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/RootAnalyzer.cpp#L992-L1005
[rv-fci]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/FunctionCallIdentification.cpp#L244-L274
[rv-nr]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L246-L252
[rv-nr2]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L366-L373
[rv-nr3]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L223-L228
[rv-call]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L240-L297
[rv-collect]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/CollectFunctionsFromUnusedAddresses.cpp#L52-L117
[rv-pch]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Model/ProgramCounterHandler.cpp#L904-L927
[rv-e2e]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/test/configuration/revng/end-to-end-translation.yml#L9-L53
[rv-qa]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/configuration/revng-qa/runtime.yml#L12-L56
