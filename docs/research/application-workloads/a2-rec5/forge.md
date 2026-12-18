# Where both qrencode builds stop, and what the stop asks for

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[rev.ng source trace](revng.md) · [Comparison](comparison.md) ·
[References and calculations](references.md)

RVAs are hexadecimal. **Measured** means an earlier compiler run recorded
it. **Modeled** means a script in one of the drafts derived it from the
recorded graph. **Read** means this study read it in source or a contract at
`31ee52a3`. Nothing ran for this study.

The three drafts are read-only sources:
[#151](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/README.md),
[#152](https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md) and
[#153](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md).

## Debug `0x3c88`

`3c81` loads the qword at `[1c1e0, 1c1e8)` into RAX and `3c88` calls
through RAX. The cell is writable `.data` with one DIR64 relocation and the
initial value `1aa50`, a recorded function entry.

### The stop

The [writable-cell contract](../../../program-architecture.md#writable-local-pointer-cells)
has four steps. Steps 1 and 2 pass. The refusal is step 3, the proof that
the eight bytes still hold their initial value at every execution of the
load.

| | Finding | Kind |
| --- | --- | --- |
| Where | The backward walk from `3c81` reaches the returning guest call at `42a3` in `main`, the call to `getopt_long`. | Measured |
| How far | 24 positions and 23 edges, against limits of 256 and 256. | Measured, reproduced by both models |
| Why | [`Prefix::interference`](../../../../compiler/src/lift/local_call.cpp#L66-L74) asks [`preservesImage`](../../../../compiler/src/lift/call_inputs.h#L36-L42) for every call it crosses. Only a returning import with a declared read-only effect answers yes, and a guest callee is never one. #153 finds the declaration on `atoi` and `_stricmp` alone. | Read |
| Error | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "unproved returning call effects". Recovery published `atoi` at `3c5d` and declined `3c88`. | Measured |

The stop is at the call *to* `getopt_long`. The walk never entered it.

### Measured stop versus modeled cost

Only the first row below is a compiler observation. The rest is what the
same walk would meet with each earlier obstacle removed.

| Obstacle, in the order the walk meets it | Figure | Kind |
| --- | --- | --- |
| Unproved effects of the call at `42a3` | 24 positions, 23 edges | Measured |
| Position and edge budgets inside settled `main` | 282 and 318 against 256 and 256 | Modeled, calibrated |
| The same through `__tmainCRTStartup` and `mainCRTStartup` | 453 and 511 | Modeled |
| [Pre-entry TLS callbacks](../../../../compiler/src/lift/local_call.cpp#L148-L151): two per image, rejected at the PE entry whenever any exist | — | Read and modeled |
| Stores through computed pointers that must be shown not to alias the cell | 317 at this site, 317 to 729 across the 37 Debug sites | Modeled |

Removing one obstacle exposes the next. All 37 Debug uses of the cell fail
the same way in the model. Only `3c88` has a measured refusal.

### Reconciling #151 and #153

The two drafts agree on every fact they both examined.

| Point | #151 | #153 | Reconciled |
| --- | --- | --- | --- |
| Census | 134 Debug, 126 Release | The same | Agree |
| Measured stop | `42a3`, 24 / 23 | The same | Agree |
| Sites over the 256 cap | 18 of 37 | All 37 | Different scope. #151 stops each walk at its function boundary. #153 follows every caller to the PE entry, as [production does](../../../../compiler/src/lift/local_call.cpp#L142-L157). With #151's scope #153 reproduces 18 of 37 exactly. |
| Does sharing proofs help? | No precision gain; 302 of 1,263 visits saved | No precision gain | Agree |
| Is a live check with a fault a policy change? | Yes | Yes | Agree |
| Verdict | Retain the per-site proof | Revise: admit the initial target under the live check | **Disagree** |

The disagreement is not about evidence. #151 holds that a check cannot
stand in for a preservation proof without a maintainer decision and stops
there. #153 holds that the preservation proof is the requirement that does
not scale and asks for that decision. Both name the same decision.

### #153's guard against a legitimate replacement

At its pin #153 proposes, for a cell that passes steps 1 and 2 and that no
decoded instruction stores to or takes the address of: admit the relocated
initial target without step 3, keep the existing full-width comparison
before the frame changes, and raise a control fault for any other value.
That condition was later replaced by one defined on the image alone. The
rule as the scope note sets it for its experiment is
[below](#what-was-approved-on-153-and-what-was-not).

The guard is sound in one direction only. Every execution that continues
past it took the admitted target, so no wrong body runs and every fact the
caller derived from that edge holds. It establishes nothing about the other
direction. Suppose the program legitimately stores the entry of another
function B into the cell:

* **Original program:** the call reaches B.
* **Today:** no program is produced.
* **Under the guard:** the translation runs up to the call, with every
  earlier effect committed, then raises `FORGE_RT_FAULT_CONTROL` before the
  return slot is written or RSP changes.

**What the fault record holds.** The class of the fault and nothing that
locates it. [`recordFault`](../../../../compiler/src/lift/execution_checks.cpp#L35-L42)
stores the result kind, the status and the fault class. It stores a
position only when a table origin is set, and
[`lowerCall`](../../../../compiler/src/lift/lift.cpp#L816-L819) sets one
only for a bounded table. The
[result's own comment](../../../../runtime/include/forge/process.h#L48-L53)
says the same: a bounded-call fault carries the call and the table origin,
and no other control fault carries a value. The live pointer is recorded
for no fault. So a replaced pointer ends the run with a control fault that
names neither the call nor the value found there
*([corrected, A5](corrections.md#a-decision-record))*.

That is a legal call lost to a new fault. #153 says so and #151's
[counterexample](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md#would-finite-dispatch-remove-the-need-for-preservation)
shows it. The structural condition does not exclude it. A store through a
pointer computed elsewhere can still reach the cell. The condition only
makes the initial value a well-founded guess.

In the terms of the [protocol](protocol.md#fact-classes), the guard takes a
class-O fact, the exact target, and uses it as the whole target set. Coverage of every *other* legal destination is not attempted. The live
comparison is class T and already exists.

**What a maintainer would authorize by accepting it:**

1. A control fault becomes an accepted outcome for a value recovery did not
   prove impossible at a scalar function-pointer cell. The
   [cell contract](../../../program-architecture.md#writable-local-pointer-cells)
   says today that this check "cannot supply missing recovery evidence".
   That sentence is the passage in direct conflict.
   [What the two policy texts say](#the-policy-texts-the-approval-touches)
2. A program that Windows runs to completion may stop mid-run with its
   earlier output already written. Before, it did not build.
3. For this shape, step 3 stops gating admission. That removes the
   preservation proof, the refusal of independent callback entries, the
   refusal at pre-entry TLS callbacks and both 256 budgets. The contract
   lists those refusals in step 3. The words "independent or unknown
   caller" are the compiler's
   [diagnostic](../../../../compiler/src/lift/local_call.cpp#L142-L146)
   for the first of them and do not occur in the contract
   *([corrected, D4](corrections.md#d-forge-facts-and-framing))*.
4. Nothing else changes: import precedence, candidate validation, the
   checked load, the comparison before frame mutation, fault order and the
   protected return all stay.

It does not authorize a dispatcher, a second target or any Release operand
form. Those need their own rules under either answer.

### What was approved on #153, and what was not

After the section above was written, #153's branch gained
[`rec5-scope.md`][scope] at `9d8e0d56`. It records that the maintainer
answered **yes** to the question above on 2026-12-18 and scopes an
implementation. The note says the answer "was given in the working
session, to a short form of this question" and "is not yet recorded on a
pull request". #153 had no comment or review when this section was
corrected, so that record is still owed
*([corrected, A1 to A4](corrections.md#a-decision-record))*.

**The yes is to an experiment.** The note opens: "This is the scope of
the next assignment. Nothing in it is implemented." The assignment "adds
one admission basis" to the cell contract, "proves it on synthetic
fixtures and measures it once on the Debug image", and "ends at the first
new refusal". Under the limits it carries forward, "the change stays a
draft. Nothing in it may be described as supported." So the session
answer allows that experiment, on the adjacent-load form. It is not
acceptance of the rule for production. It authorizes nothing for the
Release forms, which the note leaves out by name. This study writes "the
approval" and "approved" in that sense only, after the note's own
heading, "What was approved".

**The rule the note scopes is narrower than the question.** A cell is
*load-only* when four conditions hold, each a function of the image and
the cell and none of what discovery has decoded:

| | Condition, condensed from the scope note |
| --- | --- |
| L1 | Steps 1 and 2 pass unchanged. |
| L2 | Every executable section is immutable, and the evidence covers every byte of each. |
| L3 | Every place the code names the cell reads it. An LEA, a store, a read-modify-write or an exchange fails the cell. So does a matching byte pattern that no decoded instruction owns. |
| L4 | No relocation of any type resolves to an address inside the cell's eight bytes. |

| Verified against the scope note | Finding |
| --- | --- |
| The adjacent producer | **Kept.** The contract admits only a `MOV r64, [RIP + disp32]` immediately followed by a `CALL` through the same register, from recovery rooted at the PE entry, with RSP ineligible. The note keeps all of it. Step 4 keeps one test: the settled graph must show the same single producer, so a late edge that reaches the call around its load still refuses the site. The rule is keyed on the producer, not on the checked value. |
| A legal replacement | **Faults.** "A store through a pointer computed from something else can still change the cell. The program then runs to that call and takes a control fault before the frame changes. Windows would have called the new target." The note calls this "the approved change in guest-visible behaviour". |
| Fault attribution | **None is added.** "Emission does not change." The fault is the class-only record described above. |
| Readiness reporting | **Asked for at build time only.** "Record the basis with the call so that reports separate a proved cell from a checked one." That is a marking on the recovered call. No run-time report is specified. |
| The Release forms | **Excluded.** "The three Release operand forms. All 36 uses of `18170` stay without a rule." The stack-reload rule, the switch guards, a dispatcher, a second admitted target and retiring step 3 are excluded as well. |
| Every other cell | **Unchanged.** Step 3, its budgets and the eight-replay limit stay for every cell that fails L1 to L4. |

Still with the maintainer, in the note's own list: the durable record on
#153, clearance to read the two private images, the allocation, and how to
amend the two accepted policy passages.

**What stays open after the yes.** The answer covers one experiment on
one instance of the decision this section describes: a writable local
cell that the image only loads, called in the adjacent-load form, with
one admitted target. It does not settle whether that instance is
acceptable in production. It does not settle whether a fault may stand in
for a missing destination at any other transfer, for any larger set, or
for the same cell reached through another operand form.

### #156: experimental evidence that came later

[#156][impl] at `c906f759` implements the scoped rule on top of #153's
branch. It was read for these corrections. It is not part of this study's
evidence base, and nothing in the comparison depends on it.

**Everything in this table is as of `c906f759`.** The branch has moved
since. What changed is in the [dated note](#a-later-revision-of-156)
below, and the table is kept as it was read.

| | What #156 reported about itself at `c906f759` |
| --- | --- |
| Standing | "Synthetic evidence only. The application checkpoint has not run, and nothing here is supported." |
| Built | The rule in recovery with its diagnostic, the contract text and a decision-log entry. 36 synthetic contract tests passed, plain and sanitized. |
| Not run | The application checkpoint on the two images, executed controls for the fault side, the whole-executable differential case, the full build, lint, sanitizers and hosted checks. |
| The fault side | "The comparison and its position before the frame change are checked in IR. No test runs a translated program that takes the fault." |
| The marking | The recovered call carries a `loadOnlyCell` flag. Its diff touches no emission, runtime or command-line file, and the flag is printed only by the contract test executable. No readiness output shows it yet. |
| One narrowing | A value equal to the cell's RVA or preferred address anywhere in the executable bytes refuses the cell, whichever instruction owns it. On the archived Release ledger that strict rule would refuse `18170`: an unrelated instruction at `2880`, `lea rax, [rip + 0x18174]`, has a displacement equal to an RVA inside the cell. |
| TLS | Recovery no longer refuses a load-only cell because of TLS callbacks. Executable generation still refuses any image that has them, and both `qrencode` images have two. |
| Waiting for the maintainer | Clearance for the private images, the form of the policy amendment, whether the strict literal rule stands, and the durable record. |

So at `c906f759` the Debug rule existed as code that had passed synthetic
tests. Whether it admits `3c88` on the real image was not observed. Its
miss had never executed. Its effect on Release was nil by scope, and the
strict literal rule would work against extending it there.

#### A later revision of #156

*Noted on 2026-12-18. Not part of the evidence base. Nothing above was
changed to match it.*

#156's branch moved to `d7280ead` after the table above was written. Its
[report at that revision][impl-later] was read for the points below and
for nothing else.

| Point | What the later report says |
| --- | --- |
| The term | It no longer calls the cell *load-only*: "That name claimed more than the scan shows." The basis is now a **guarded initial target**. The scan excludes only the references the image itself makes, so a store through a computed alias can still install another legal pointer. This study keeps "load-only" for the proposal as the scope note and the first report wrote it. Its own protocol already named the candidate K2 "#153's guarded initial target". |
| Static reporting | Readiness output now carries the admission basis with the call, and both renderers print it. The report calls those rows static: "They say where a guard exists and what it expects. They are never a fault that a run observed." This replaces the *marking* row above, which is true of `c906f759` only. |
| Run-time attribution | [Still a gap][impl-attr]. "The recorded fault holds neither the call site nor the live value." A run that stops there cannot tell a legal replacement from an invalid address, or this guard from another control check. Closing it "changes emission and the runtime ABI". The report lists it as an open need and has not started it. |
| Standing | Unchanged in kind: experimental, synthetic evidence only, the application checkpoint pending clearance, no executed control for the fault side. It says the working-session answer "allowed this experiment" and "is not an approval of the basis". |

None of this changes a figure or a recommendation here. Whether the
class-only fault satisfies this study's veto V3 stays with the
maintainer.

### The policy texts the approval touches

Two passages are usually cited together. They are not the same kind of
text *([corrected, A6](corrections.md#a-decision-record))*.

**REC §5.2 is current contract text.** It sits in the accepted recovery
architecture and reads: "Existing bounded indirect proofs and terminal
outcomes can satisfy their own contracts. This investigation adds no
dispatcher, interpreter, JIT, speculation or trap-based substitute for a
missing destination. An unresolved continuation therefore remains a
blocker to a new execution claim"
([§5.2](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)).
Two things limit how far it reaches. The exclusion is scoped to "this
investigation", which is REC.1. And the sentence before it lets an
existing bounded proof satisfy its own contract. The guard does conflict
with it, because a fault for a value outside the admitted target is a
trap in place of a destination. The conflict is narrower than this study
first said: §5.2 does not forbid every later decision from adding one.

**REC-08 is a historical assessment.** It is a row of the INT.1b
[capability matrix](../../architecture-integration/int1b/capability-matrix.md#rec-08),
whose header pins it to baseline `9f292d08` and says: "This is a review
snapshot; canonical architecture, production admission and
evidence-derived registries retain authority." For indirect calls it
records the profile as supported with "live full-width target guards",
excludes "Arbitrary vtables, computed function-pointer targets and
unchecked dynamic dispatch", and names as a prerequisite a "Finite sound
target set, stable metadata and compatible incoming states". Its next
action is to "prove finite targets; do not infer closure from observed
traces". The guard admits a set of one member whose soundness is not
shown, and soundness is what that prerequisite asks for. REC-08 states
the gap more specifically than §5.2. By its own header it does not govern
admission.

Both the scope note and #156 list the two passages as awaiting an
amendment whose form is the maintainer's choice. Neither is amended at
`c906f759`. #156 changes the cell contract's own sentence and adds a
decision-log entry, so on that branch the contract and the two older
passages disagree until the amendment is made.

## Release `0x17901` and the twelve later reloads

`174d1` loads the `_stricmp` import slot `253b0` into RAX. `174d8` saves RAX
to `[rsp+38h]`. `174dd` calls it. Each of thirteen later sites reloads
`[rsp+38h]` and calls RAX. The first is `178fc → 17901`.

### The stop

[`Discovery::registerTarget`](../../../../compiler/src/lift/cfg.cpp#L416-L464)
looks for a producer of the call register: a same-block LEA, a guarded
pointer chain, a [reaching RIP-relative slot](../../../../compiler/src/lift/guarded_call.cpp#L135-L176)
or a table shape. The producer at `178fc` reads RSP-relative memory. No rule
at this pin recognizes that, so recovery cannot ask the question. The
measured result is `LIFT_UNSUPPORTED_CONTROL_FLOW` at `17901` after `174dd`
bound normally. *(Measured, per #151.)*

### Why a full definition makes the proof local

#152 explains the contrast with Debug. The save at `174d8` writes all eight
bytes of the slot inside the current activation, so nothing that happened
before it matters. What remains is small and structural:

* one reaching definition on every recorded path, with no path from the
  function entry that misses it;
* a slot in the current frame, with RSP restored on each return;
* only `_stricmp` crossed between save and reload, and `_stricmp` has a
  declared [returning effect](../../../runtime-architecture.md#returning-service-effects)
  that cannot write the slot;
* the ordinary import binding and a live comparison with the
  loader-published address.

The Debug cell is never redefined, so its proof owes everything since
process start. The Release slot is redefined once, so its proof owes only
what lies between the save and each reload.

### Two measures of that distance

The two drafts measure it differently, and the figures must not be joined
into one range *([corrected, D2](corrections.md#d-forge-facts-and-framing))*.

| Measure | Range over the thirteen reloads | Source |
| --- | --- | --- |
| **Intervening instructions**, which #153 counts as positions crossed between the save and the reload | 6, 13, …, 90. Reload *k* crosses 6 + 7(*k* − 1). | #153, [README L108][s153-readme] and the `crossed` column of [`reloads.tsv`][s153-reloads] |
| **Proof states in one saved walk** | 9, 16, …, 93, "and as many edges using F1 accounting, below 256 each" | #152, [README L134][s152-walk] |

Each step is seven in both, and each walk holds three more states than
its reload has intervening instructions. As published, this study wrote
"six to ninety-three positions" and gave #152 as the source. That took
the low end from one measure and the high end from the other.

### Three counts that must not be merged

| Count | What it is | Source |
| --- | --- | --- |
| **13 conditional offline identities** | #152: "13 of 13 saved CALL identities survive at both recorded image bases", each naming `msvcrt.dll!_stricmp`, "conditional on the managed entry and checked return contracts". An offline count on the listed caller graph. | #152, [README L3–L9][s152-head] |
| **13 provisional bindings** | The frozen experiment on [#129](https://github.com/RecastIR/forge/pull/129) "provisionally bound all thirteen, then stopped at JMP `0x175d2` before final guard validation and partition of this caller". A compiler observation of staging, not of publication. | #152, [README L11–L16][s152-head], reporting a frozen branch |
| **0 observed finalized reloads** | "No published edge has been observed for any of the thirteen." The current compiler evidence stops at the first, `17901`. | Measured |

The first is a statement about what the bytes imply under stated
contracts. The second is a compiler that got as far as staging. The third
is what has been published. #152's own decision names what would join
them: "one settled compiler attempt that revalidates all three guards and
the saved calls, partitions the caller and records actual published
slots", which it says "requires separate authorization"
([L141–L147][s152-walk]).

### Obligations that are not the call question

| Obligation | Evidence | Owner |
| --- | --- | --- |
| Switch recovery in `main` | Three computed jumps. `17478` is the documented held-base form. The byte guard at `175b9` and the image-memory guard at `178c8` match no [documented form](../../../program-architecture.md#bounded-indirect-branches). Until they do, nothing in `main` can publish. | Recovery, [#133](https://github.com/RecastIR/forge/pull/133) frozen, #152 |
| Startup | The stack probe at `c929 → d490` in Debug: no unwind record for the helper, and a read-modify-write of uninitialized stack. | MEM.4, MEM.3 |
| TLS | Two callbacks per image. Their dispatch is a separate contract. | Runtime, recovery |
| Services | 30 names outside the catalogue at 160 Debug and 155 Release sites, led by `memset`, `fputc`, `fputs` and `realloc`. | Runtime catalogue |

Every row stays open under every candidate in the
[comparison](comparison.md). They decide whether the application runs.
They do not decide how a call target is justified.

## What each stop asks for

| Site | Fact demanded today | Class today | Already checked at the transfer |
| --- | --- | --- | --- |
| Debug `3c88` | The cell holds `1aa50` on every path from process start | E, exact target | Full-width equality with the admitted target, before the frame changes |
| Release `17901` | The slot holds the `_stricmp` address on every path from the save | E, exact target | The same comparison against the loader-published slot value, for register import calls |

Both stops are proofs of an exact target. Neither is a proof about a set:
recovery never asks whether some *other* translated entry could correctly
take the call. The study first wrote "identity" here, which its protocol
defines more widely
([two senses](comparison.md#the-answer-fact-by-fact))
*([corrected, D6](corrections.md#d-forge-facts-and-framing))*.

## What call lowering assumes downstream

[`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) is where
the exact target is consumed. Each assumption below would need an answer
before any call could be dispatched on a live value.

| # | Assumption | Where | What a live-dispatched call would need |
| --- | --- | --- | --- |
| 1 | The target is one native body, called directly through [`callBody`](../../../../compiler/src/lift/execution_context.cpp#L54-L67). | L863–L866 | A checked map from guest address to body. Bodies in a group share one native signature, apart from an optional hidden origin operand. |
| 2 | A table site already dispatches on the live value, in two switches. [`checkedTableTarget`](../../../../compiler/src/lift/lift.cpp#L764-L786) switches on the full 64-bit guest address, and its default raises a control fault. [`callTableBodies`](../../../../compiler/src/lift/lift.cpp#L788-L813) switches again to one direct call per target, and its default is `unreachable` because the first switch has already excluded every other value *([corrected, D5](corrections.md#d-forge-facts-and-framing))*. | L764–L813 | Nothing new for a finite per-site set. This is a per-site dispatcher with 1,024 entries per list at most. |
| 3 | The live target is compared **before** the return slot is written. The comparison is emitted for a register call to an import and for a register call whose target a RIP-relative load proved. No other operand form has one. | [L827–L841](../../../../compiler/src/lift/lift.cpp#L827-L841) | The same order, and new lowering for every operand form that has no comparison today. |
| 4 | The caller saves and rechecks the non-volatile registers the callee is known to modify. A table site already takes the union over its returning targets. | L846–L853, L859, L882 | The same union, over the site's set. Nothing new in kind. |
| 5 | Whether the continuation exists depends on the callee's `mayReturn`. In lowering it selects a returning or a terminal arm. In recovery it decides whether the bytes after the call are decoded at all: a call to a callee with no known return is terminal, and its caller waits ([`recovery.cpp` L539–L545](../../../../compiler/src/lift/recovery.cpp#L539-L545)). The contract says "Only a possible return resumes decoding." A table site falls through if any target can return ([L575–L592](../../../../compiler/src/lift/recovery.cpp#L575-L592)). | L800–L810, L868 | The same rule over the site's set: a continuation if any member can return, and a terminal arm for each that cannot. A continuation forced where no member is known to return would decode bytes that nothing shows to be code *([corrected, D7](corrections.md#d-forge-facts-and-framing))*. |
| 6 | Which registers and flags are defined after the call comes from the callee's summary. A table call takes the [intersection over its targets](../../../../compiler/src/lift/call_flow.cpp#L56-L83). | L883–L886 | The weakest summary of any possible target. Reads the caller can prove defined today may become unprovable. |
| 7 | The return is the other half of the call: the caller's own activation checks RSP, the stored address and the slot's protection. | [`pushReturn` and `popReturn`](../../../../compiler/src/lift/memory.cpp#L236-L270), L841, L881 | Unchanged. It does not depend on which body ran. |
| 8 | A callee's entering sites are enumerated. Direct calls and table sites are recorded as edges, and entry facts are a meet over them. A walk that reaches a body with no such edge is refused with the diagnostic "independent or unknown caller". | [`local_call.cpp` L142–L146](../../../../compiler/src/lift/local_call.cpp#L142-L146), [`call_flow.cpp` L93–L109, L175–L211](../../../../compiler/src/lift/call_flow.cpp#L93-L211) | It depends on the form. A site that chooses among a compiled set adds one enumerated edge per member, as a table site does today, so the meet weakens and the enumeration stays. An independent entry or a process-wide lookup has no enumeration, and every proof that walks callers is refused for it. As published, this row said any function reached through a lookup "has an unknown caller", which merged the two ([what a run-time choice erases](comparison.md#what-a-run-time-choice-does-to-caller-knowledge)) *([corrected, F1 and D4](corrections.md#f1-caller-knowledge))*. |

Rows 4, 6 and 8 are class-O facts that lowering and recovery consume as
if they were class E. Row 5 is class O in lowering and class E in
recovery, where it decides which bytes are decoded. Rows 2, 3 and 7 are
class-T mechanisms that already exist and do not depend on which target
is taken. That split is the subject of the [comparison](comparison.md).

[scope]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md
[impl]: https://github.com/RecastIR/forge/blob/c906f759b32bd573fe02e5bc39a8bbdb063e5d12/docs/research/application-workloads/a2-rec5-load-only/README.md
[impl-later]: https://github.com/RecastIR/forge/blob/d7280ead3bb8963923148cbcbff038b5a6d4a3db/docs/research/application-workloads/a2-rec5-load-only/README.md
[impl-attr]: https://github.com/RecastIR/forge/blob/d7280ead3bb8963923148cbcbff038b5a6d4a3db/docs/research/application-workloads/a2-rec5-load-only/README.md#runtime-attribution
[s152-head]: https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md?plain=1#L3-L16
[s152-walk]: https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md?plain=1#L128-L147
[s153-readme]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md?plain=1#L104-L111
[s153-reloads]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/reloads.tsv
