# A2.REC.5 · Can Forge separate AOT coverage from indirect-call optimization?

[Criteria fixed first](protocol.md) · [Forge grounding](forge.md) ·
[rev.ng source trace](revng.md) · [Comparison](comparison.md) ·
[References and calculations](references.md) ·
[Corrections and dispositions](corrections.md)

**Research only.** Nothing was implemented, built or executed. No
execution policy changes. Windows x64 to native macOS ARM64 AOT remains the
sole production path. This study decides nothing.

Evidence base: [#150](https://github.com/RecastIR/forge/pull/150) at
`31ee52a3`. Read-only sources:
[#151](https://github.com/RecastIR/forge/pull/151),
[#152](https://github.com/RecastIR/forge/pull/152) and
[#153](https://github.com/RecastIR/forge/pull/153). Primary implementation
study: rev.ng at `bb735a4c`.

**Corrected on 2026-12-18 after an independent review.** The review found
this study behind on the decision record, wrong on several rev.ng and
ElevatorII facts, and in contradiction with itself on two points. Every
item was checked against primary sources and is answered in the
[dispositions](corrections.md). Corrected passages are marked where they
stand. An editorial pass the same day made the follow-up's lead agree with
this summary, tied the #153 answer to its experiment and dated the #156
observations ([record](corrections.md#editorial-pass)).

| | After the corrections |
| --- | --- |
| **Survives** | The architecture verdict: retain, and do not adopt block dispatch or superset coverage. The recommendations for import slots, stack reloads, the constructor list, pointer tables and cursor walks. |
| **Changes** | The Debug cell shape is no longer written as an open question: #153's scope note records a working-session yes to one experiment on it. That is not production acceptance. The Release cell forms move from "revise on the same condition" to **insufficient evidence**. The reversal condition for a set of entries is **not met**, where the study had said it was. |
| **Withdrawn** | "A looked-up function has an unknown caller", for a per-site set. "No admitted fact is lost per call site gained." "A set costs a table and a filter, not proofs." K0+K3 as "the only design" that preserves a replaced pointer. The 5.20 MiB and 4.58 MiB superset estimates. The "price" of rev.ng's entry contract. |

**The decision on #153.** #153's later commit `9d8e0d56` holds a
[scope note][scope] that records one answer, given in a working session:
yes to an experiment. In it a writable local cell that the image only
loads, called *load-only*, is admitted on its relocated initial target, in
the adjacent-load form, without the prefix proof. The note scopes the
experiment as an assignment: prove the rule on synthetic fixtures, measure
it once on the Debug image, and end at the first new refusal. It says the
change "stays a draft" and that "Nothing in it may be described as
supported". It leaves the Release operand forms out by name, and says a
durable record on a pull request is still owed.

So the answer allows one experiment. **It does not accept the rule for
production, and it does not authorize the Release forms.** Where this
study writes "the approval" or "approved", after the note's own heading,
it means that answer and no more.

[#156](https://github.com/RecastIR/forge/pull/156) implements the
experiment. Every statement about #156 in this study is about its
revision `c906f759`, where it reports synthetic evidence only, unless it
names a later one
([dated note](forge.md#a-later-revision-of-156)). As first published,
this study wrote the decision as open. That is corrected
[below](#decisions-reserved-for-the-maintainer) and in
[Forge grounding](forge.md#what-was-approved-on-153-and-what-was-not).

**Other studies.** [#154](https://github.com/RecastIR/forge/pull/154) is
another draft for this assignment. It was not read, so the two are
independent. Three more drafts appeared while the corrections were being
written: #157, #158 and #159. None was read.
[Record](references.md#work-that-appeared-during-the-study)

**The follow-up was run.** After publication the
[count](../a2-rec5-callers/README.md) proposed [below](#one-follow-up) was
authorized and made. It was first reported here as answering the unknown
this study calls most consequential. It does not. Both builds stop in
recovery, so it could count nothing that Forge admitted. What it gives is
a static reading of one helper
*([corrected, F1](corrections.md#f1-caller-knowledge))*.

## Recommendation by call shape

The shapes are the seven rows of #153's census. Sites are Debug / Release.

| Call shape | Sites | Recommendation | Decisive evidence |
| --- | ---: | --- | --- |
| Import slot, called from memory, an adjacent load or a held register | 84 / 65 | **Retain** | The loader-published slot fixes the exact target. Every design studied tests imports first. Nothing is gained by changing it. |
| Stack slot holding a saved import, reloaded before each call | 0 / 13 | **Retain** the proof of the exact target. A rule is missing, not a design. | The slot is fully redefined inside the activation, so the proof is local. Its length has two measures: 6 to 90 intervening instructions (#153) and 9 to 93 proof states (#152). #152 reports 13 conditional identities, 13 provisional bindings in a frozen run and no finalized reload. A guard would change no outcome, because `main` cannot publish until its switch guards are admitted *([corrected, D2](corrections.md#d-forge-facts-and-framing))*. |
| Writable local cell, adjacent load then register call | 37 / 0 | **Revise**, conditional on the [open decisions](#still-open). A working-session yes allows one experiment on a load-only cell in this form, per #153's scope note. It is not production acceptance. | The stop is a proof of the exact target whose cost is the whole program prefix. The check that makes a wrong target impossible already exists. **Status:** the durable record is owed. At `c906f759`, #156 has synthetic tests only. No application checkpoint has run, and no fault from a replaced pointer has been executed *([corrected, A1 to A3](corrections.md#a-decision-record))*. |
| The same cell called from memory or a held register | 0 / 35 | **Insufficient evidence** | Changed from "revise on the same condition". The session answer is tied to the adjacent-load experiment, and its scope note leaves these forms out by name. Nothing authorizes them. Neither form has a comparison today, so each needs lowering and ordering evidence of its own. No refusal has been measured at these sites: Release stops at `17901` first. #156's literal rule, as of `c906f759`, would refuse this cell as archived. The one tail jump through the cell is not a call and needs the tail-call frame contract as well *([corrected, A4](corrections.md#a-decision-record))*. |
| Constructor list walked from memory | 1 / 1 | **Retain** | It is already a proved table with a per-site dispatch on the full guest address. |
| Pointer table read by index | 4 / 4 | **Insufficient evidence** | An index-bound proof or a set of entries would each admit it. Neither was examined or priced. |
| Cursor walks, a mutable callback cell, a service result | 8 / 8 | **Insufficient evidence** | For a cell the program writes at run time, no proof of an exact target can exist. Only a set of entries can run it, and what a set costs in Forge is [not established](comparison.md#what-a-checked-set-costs). |

#153 prints 36 in the fourth row: 35 calls and one tail jump. This table
counts calls
([reconciliation](references.md#one-census-table-that-does-not-sum)).

The rule behind the table: **prove the exact target where the proof is
bounded by the function. Where the proof is bounded only by the program, a
check at the transfer can stand in for it, and only for a case that has
its own lowering, its own ordering evidence and its own approval.** As
published, the rule ended at "check at the transfer", without the
qualifier. The qualifier is what the Release forms lack.

## Verdict on the architecture

**Retain** Forge's function-level, proof-carrying AOT architecture.
**Do not adopt** rev.ng's block dispatch or superset coverage.
**Insufficient evidence** to adopt or reject a checked set of function
entries.

The answer to the title question is **yes for the exact target and no for
the target set**. As published it read "yes for identity and no for
coverage", which used identity in a narrower sense than the protocol
defines ([two senses](comparison.md#the-answer-fact-by-fact))
*([corrected, D6](corrections.md#d-forge-facts-and-framing))*.

* **Which single destination a call takes is an optimization fact that
  Forge consumes as an admission fact.** Both `qrencode` stops are
  refusals to prove the exact target. Lowering then checks the live
  target anyway, in the right order, before the frame changes. Three more
  facts are in the same position, and a fourth, whether the callee can
  return, is an optimization fact in lowering and an admission fact in
  recovery ([table](comparison.md#the-answer-fact-by-fact)).
* **That the compiled set holds every legal destination cannot move to
  the transfer.** No check can create a translation. The sources examined
  settle it in three ways only: prove the exact target or a bounded
  table, translate every byte, or cover a stated set and stop on the
  rest.

So Forge can let the guest compute a destination and guarantee that **no
wrong code runs**, with mechanisms it already has. It can guarantee that
**the legal call is preserved** only where it proves the exact target or a
complete table, or where it has compiled every destination the guest
could name. Between those lies a stop at run time. Whether that stop is
acceptable has been allowed for one experiment and is open as policy
([decisions](#decisions-reserved-for-the-maintainer)).

**What a run-time choice costs in caller knowledge.** A site that chooses
among a compiled set leaves every member's callers enumerated. It makes
one thing unknown: which member runs. Only an independent callback entry
or a process-wide lookup gives up the enumeration
([comparison](comparison.md#what-a-run-time-choice-does-to-caller-knowledge)).
This is why a per-site set is not ruled out by Forge's proofs, and also
why it is not free: each listing site is a new predecessor that can
weaken a member's facts and force recovery to replay.

### Why not rev.ng's design

[The trace](revng.md) follows one indirect call and three transfers through
the source at `bb735a4c`. It reads the emitted IR. Nothing was compiled or
run.

* It does separate coverage from optimization, in `root`: every translated
  block accepts the same in-memory state from any predecessor. It also
  enumerates targets at individual exits, indirect calls included, and
  uses them as an optimization with the dispatcher behind them.
* It proves no coverage. A guest code address with no translation prints
  and aborts ([path](revng.md#an-address-with-no-translation)).
* As implemented it fails three vetoes fixed in advance. Guest memory is a
  raw host access at the guest's own address. On an x86-64 guest an address
  outside the guest's code is jumped to natively. In isolated functions
  three exits are a bare `unreachable`, the host return is unchecked, and
  an indirect tail jump is a host return that can resume the wrong
  continuation
  *([corrected, B1, B2 and B5](corrections.md#b-revng-trace))*.
* Its published speed is for a same-ISA host: 2.25× native with isolation
  and 3.20× without, on SPECint 2006. That run had an exception fallback
  and a return check that the source no longer has. The paper does not
  say what the uniform entry contract costs, and this study no longer
  derives a figure for it
  *([corrected, B6](corrections.md#b-revng-trace))*.
* Its own end-to-end test translates six cross-built Linux guests and no
  AArch64, position-independent, stripped or PE input
  *([corrected, B7](corrections.md#b-revng-trace))*.
* Its host assumptions are ELF, one linker, libgcc unwinding and a signal
  handler that leaves by `longjmp`. None was tested on macOS ARM64, and
  two cannot transfer whatever the host: mapping the guest at its own
  addresses and jumping into host libraries
  ([list](revng.md#what-would-need-independent-evidence-on-macos-arm64)).

The corrections make the isolated path look worse in two places and
remove no veto. The diagram of its transfer paths is in the
[trace](revng.md#trace-2-three-transfers).

### Why not superset coverage

ElevatorII has Forge's guest and host ISAs and the only coverage argument
that needs no discovery. It publishes output 51× the size of natively
compiled code and 2.48× to 3.40× native run time, on SPEC. It gives no
ratio to its input, so no size for `qrencode` follows from it
*([corrected, C1](corrections.md#c-published-baselines))*. It keeps no
caller-derived fact at any entry, so Forge's definedness proofs would have
nothing to stand on. Its behavior for a target that does not decode is not
stated.

The argument against it here does not rest on the withdrawn estimates. It
rests on the entry contract: every byte offset becomes an entry with no
enumerated caller.

### What is left open

A checked set of function entries, written K0+K3 in the comparison, is
one of three combinations that would preserve a legally replaced pointer
under Forge's existing checks. The other two cover more and have no
consumer in these builds
*([corrected, D3](corrections.md#d-forge-facts-and-framing))*.

What is known about its cost is small. Its storage is bounded: 31 entries
in 496 bytes, and at most 73 and 72 entries in 1,168 and 1,152 bytes, with
at most seven probes *(estimate, under
[stated assumptions](comparison.md#target-counts-and-lookup-storage))*.
For one helper, the one entry fact that rests on callers is supplied by
every listed transfer *(read, not admitted)*.

What is not known is larger: the address facts of every member, which
members are eligible at which site, whether the sets can be defined
independently of discovery order, how much code they add, what they cost
at run time, and whether any member other than the initial target can
occur at any cell site. **The follow-up does not show that a set costs
only a table and a filter**
*([corrected, F2](corrections.md#f2-cost-of-a-checked-set))*. Filter
design and experiments are later work.

## Strongest objection

**To retaining the architecture.** It has a ceiling this evidence cannot
see. A pointer the program supplies at run time, such as a callback or a
C++ virtual call, has no exact target to prove. Each build of this one
small C program has one cell that the program itself writes, and seven
more sites with no nameable target. Retaining on that evidence may be
optimizing for the wrong workload.

**To the revision the experiment tries.** It replaces "no program" with "a program
that may stop partway, with its earlier effects committed". The fault that
stops it names its class and no call site or value. The
[cell contract](../../../program-architecture.md#writable-local-pointer-cells)
says the live check "cannot supply missing recovery evidence", and that
sentence has not been amended. And it buys little: with the exact target
granted at both anchors, the application still meets TLS callbacks, the
startup stack probe, two unadmitted switch guards and 30 services outside
the catalogue.

**To this study's own earlier text.** It proposed carrying the guard to
the Release forms as "one rule keyed on the checked live value". That
priced three operand forms as if they were the one that already has a
comparison. They are not, and the proposal is withdrawn.

## Counterexample and reversal conditions

**Counterexample to the guard.** A program stores the entry of another
function B into the cell through a computed pointer. Windows calls B. The
translation runs to the call and stops with a control fault. No decoded
store with a known destination does this in either build, but 317 stores
through computed pointers precede `3c88` in the model and are not shown to
miss the cell. The scope note accepts this outcome for the experiment on
a load-only cell and calls it "the approved change in guest-visible
behaviour".

| Recommendation | Reverses if |
| --- | --- |
| Retain the architecture | An application's required path contains a pointer the program supplies at run time. Proofs of an exact target cannot admit it at any budget, and a set of entries stops being optional. |
| Insufficient evidence on a set of entries | **Not met.** As fixed in advance: the follow-up's count of admitted facts lost per call site gained. If few, put the set to the maintainer. If many, close it. The follow-up could count no admitted fact, because neither build passes recovery. As published, this row said the condition was met. It was not, as defined. The set stays at insufficient evidence *([corrected, F1 and F2](corrections.md#f2-cost-of-a-checked-set))*. |
| Revise the Debug cell shape | A store with a known destination writes the cell, or one of the 42 Debug and 41 Release relocated values the archive does not record points at it, or an executable byte pattern matches its address. Then the cell is not load-only. |
| Insufficient evidence on the Release cell forms | Lowering and ordering evidence for each form, a measured refusal at one of the 35 sites, and an approval that names them. Any one missing keeps the row where it is. |
| Retain the stack-reload proof | The switch guards in Release `main` are admitted. The reload then becomes the binding stop and should be decided together with the cells. |
| Do not adopt block dispatch | The question becomes indirect jumps or returns rather than calls. Block entries are what those need. |
| Do not adopt superset coverage | A guest with fixed-width instructions. Decoding every aligned word there is an ordinary linear sweep. No source read here measures one. |

## Unresolved evidence

Each item says what its answer would do to the verdict.

| # | Unknown | Effect on the verdict |
| --- | --- | --- |
| 1 | **What a checked set costs in Forge.** Address facts, per-site eligibility, discovery order, code growth and run-time cost are all unpriced. The follow-up read the register side for one helper. | Keeps "insufficient evidence" on a set of entries. It cannot move to adopt or reject until these are examined. It does not touch the retain verdict. |
| 2 | **Whether any member but the initial target can occur at a cell site.** No store, relocation or address formation is seen to put one there. | If none can, a set preserves nothing over the guarded initial target at those sites, and the set's case rests on other shapes. |
| 3 | **The true size of the image-closed set.** #153 names 32 addresses per build, of which 31 are function entries. 42 and 41 relocated cells have no recorded value, so the bound is 73 and 72 entries. | Bounds storage only. No verdict depends on it. |
| 4 | **Whether a per-site filter can be defined independently of discovery order.** Not examined. | If it cannot, a set of entries fails V8 and "insufficient evidence" becomes "do not adopt" for that form. |
| 5 | **Anything at run time.** No guest has run under any strategy. There is no profile, no hot-call count, no emitted code size and no timing for either build. No fault from a replaced pointer has been executed, in either revision of #156 read here or anywhere. | Every cost statement about Forge stays an estimate or an argument. The approved Debug rule is unobserved on its fault side. |
| 6 | **How the stop is attributed at run time.** Forge's control fault carries its class only. The protocol's veto asks for an "attributed" fault and does not say which attribution. | Decides whether the guard clears V3 as written. If attribution to a class is not enough, the Debug revision would first need the fault to carry the call site and the live value. Left with the maintainer. |
| 7 | **The Release operand forms.** No lowering, no ordering evidence and no measured refusal. | Keeps that row at insufficient evidence. |
| 8 | **What rev.ng's compiled program does** at a store of `undef`, at `unreachable`, and after an indirect tail jump. It was not built. | None on the verdict. V2 alone removes K4 in both forms, and it is read from source without the back end. |
| 9 | **ElevatorII's miss and memory model, input-relative size, and translation cost.** Not stated in the paper. | None on the verdict, which rests on its entry contract. It leaves K0+K5's rank on a fixed-width guest open. |
| 10 | **Workloads with real mutable function pointers.** Each build has one cell that the program writes, with one call through it. There is no C++ dispatch and no callback table. | This is the reversal condition for retaining the architecture. Two builds of one C program cannot test it. |
| 11 | **Other guests.** The walk through AArch64 and ARM/Thumb is an argument from public definitions. rev.ng's test translates no AArch64 guest. | None on the Windows x64 verdict. P6 is held by argument only. |

## Decisions reserved for the maintainer

This study decides none of them. The list is split by what the record
shows *([corrected, A1 and A2](corrections.md#a-decision-record))*.

### Answered for one experiment, per #153's scope note

**An experiment on a load-only writable cell in the adjacent-load form.**
The working-session answer lets recovery admit such a cell on its
relocated initial target without the prefix proof, in a draft that proves
the rule on synthetic fixtures and measures it once on the Debug image. A
value that differs at the call raises a control fault, including a legal
replacement written through a computed pointer. Steps 1 and 2 of the cell
contract stay, and step 4 keeps one test: the settled graph must show the
same single producer
([what was approved](forge.md#what-was-approved-on-153-and-what-was-not)).

The answer does not accept the rule for production. The note says the
change "stays a draft" and that "Nothing in it may be described as
supported". It does not authorize the Release operand forms, which the
note leaves out by name.

This is the case this study listed as its decision 2, and one instance of
its decision 1, answered as an experiment. The note itself says the
answer "is not yet recorded on a pull request". #153 has no comment and no
review.

**The build-time marking.** The note asks that the basis be recorded with
the call, "so that reports separate a proved cell from a checked one".
That answers the first half of this study's decision 3 in direction. At
`c906f759`, #156 carried a flag that no readiness output printed. Its
later report says readiness prints the basis, as static evidence
([dated note](forge.md#a-later-revision-of-156)).

### Still open

1. **The durable record of that answer**, on #153 or elsewhere.
2. **The general policy.** May a translated program stop at run time when
   the live value at an indirect transfer is outside the set compiled for
   the site, where today the build is refused? One experiment is allowed.
   The policy is not answered, and neither is production acceptance of
   that one instance. This study does not read the experiment as the
   policy.
3. **How the two accepted policy texts are amended.** The cell contract
   says the live check "cannot supply missing recovery evidence". REC §5.2
   excludes a "trap-based substitute for a missing destination" for its
   own investigation. The scope note names both and leaves the form of the
   amendment to the maintainer. REC-08 is a historical assessment and
   needs no amendment to stay accurate about its date
   ([texts](forge.md#the-policy-texts-the-approval-touches)).
4. **Run-time attribution.** The fault names its class. Whether it must
   also name the call site and the live value, and whether valid code that
   was not compiled for the site must be told from an address that is not
   code. Neither the scope note nor #156 at `c906f759` raised the first.
   #156's later report lists it as an open need and has not started it.
   Emission and the runtime ABI would have to change. Whether the
   class-only fault satisfies the protocol's veto V3 is the maintainer's
   reading to make.
5. **The Release operand forms**: 33 calls from memory, 2 through a held
   register and 1 tail jump. The session answer does not authorize them.
   This study no longer proposes one rule for them.
6. **What #156 listed as waiting at `c906f759`**, which is its own to
   raise: clearance for the two private images, and whether its strict
   literal rule stands. That rule would refuse `18170` as archived. Its
   other two items are 1 and 3 above
   ([as reported](forge.md#156-experimental-evidence-that-came-later)).
7. **The stack reloads in Release.** A local proof as #152 describes, or
   a guard. The session answer covers neither. This can wait for the
   switch guards.
8. **Whether a checked set of entries is worth examining further.** The
   condition this study fixed for putting it forward was not met. It is
   listed so that the question is not lost, not because the evidence
   supports a yes. Filter design and experiments would be new work and
   are not proposed here.

Unchanged and not open here: every admission rule, limit, hold and
quarantine. TOOL and Darwin stay postponed.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen outside the
build. [#132](https://github.com/RecastIR/forge/pull/132) stays failed,
incomplete and **UNCONFIRMED**.
[#112](https://github.com/RecastIR/forge/pull/112) stays suspended. JIT and
interpreter fallback stay out of production scope. A2.REC.6 is not begun
here.

## One follow-up

**Run after publication · Count what an unknown caller would cost on the
two frozen builds.** It was proposed here and not begun when this study
was published. [The count](../a2-rec5-callers/README.md) reports it. The
definition below is unchanged, so the result can be read against it. It
is left unnumbered, because the names nearby are taken. #153's later
commit gives the name A2.REC.5 to an implementation assignment, so that
name now means this research and that implementation. A later draft
carries A2.REC.6. The count is independent of both. Neither needs the
other.

**Read against its own definition, the follow-up did not deliver its
figure** *([corrected, F1](corrections.md#f1-caller-knowledge))*. The
checkpoint below asks for "admitted facts lost per call site gained".
Neither build passes recovery, so there was no admitted fact and no
gained site to count. The count reported what the rules would need
instead, which is a different and weaker thing. The definition also
speaks of an "unknown caller", which is the wrong name for a member of a
per-site set. Neither branch of "what each result means" can be claimed.
No further follow-up is proposed here.

It needs no decision first and changes no admission rule. It is a
read-only count.

* **What.** List every rule in recovery and lowering that consults the
  identity of a caller. This study found three groups: definedness of
  registers and flags at entry, cell and frame-store proofs that walk to
  callers, and return-address reads resolved against known continuations.
  For each member of the image-closed set in each build, count the
  admitted facts that rest on such a rule. For each of the 50 Debug and 61
  Release sites that do not call through an import slot, record how many
  members could take the call.
* **Application checkpoint.** For Debug `3c88` and the other 36 sites on
  cell `1c1e0`, and for the 35 Release sites on cell `18170`: the number of
  entries that could take each call, and the number of admitted facts lost
  if `1aa50` and `16cc0` take an unknown caller. One figure per build
  summarizes it: **admitted facts lost per call site gained.**
* **What each result means.** If only the initial target could take the
  call at all 72 sites, a set adds nothing over a single guarded target on
  this application, and the question closes for `qrencode`. If no fact is
  lost, a set costs a table and should be put to the maintainer.
* **Stopping condition.** Stop when both builds are tabulated. Stop
  earlier, and report it, at the first rule whose answer would need a
  guest to run or an admission rule to change. No recovery rule, service,
  operand form or limit is added. One research slot.

## Limitations

* One serial investigation. Read-only upstream access and committed Forge
  evidence. No prototype, script, build, guest execution or hosted job.
* Every statement about rev.ng's run-time behavior is a reading of the
  code that emits the IR. What its back end does with that IR was not
  established, and nothing was run. Its dependencies are not pinned by
  its tree.
* Every statement about what Forge would admit, lose or gain at the two
  anchors is a reading of the rules. Both builds stop in recovery.
* #156 was read at `c906f759` for what it reports and for which files it
  changes. Its code was not reviewed for correctness, and none of its
  tests was run here. Its later revision `d7280ead` was read only for the
  [dated note](forge.md#a-later-revision-of-156).
* ElevatorII, x86recomp and N64Recomp were read as documents.
* The combinations in the comparison are analyses. None exists as code.
* Two builds of one C program from one toolchain. They say nothing about
  C++ dispatch, other runtimes or how often pointers are rewritten.
* Published performance figures keep their own hardware, workload and
  baseline. None is a prediction for Forge.

## Memory and Resource Safety

No code, test, build file or dependency changed. This section records what
the analysis found about lifetimes and access, since two of the designs
studied depend on them.

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Guest memory access | Forge's core resolves each guest range to a scoped native view. Generated code borrows it for one access. | rev.ng and x86recomp's x64 mode use the guest address as a host address, or add it to a base without a bound. That is the veto V2. No surviving design changes Forge's resolver. | Read in source and in a document. Not executed. |
| Lookup storage | The module would own an immutable table, as it owns a bounded table today. Call sites borrow it. | No new owner, no run-time mutation and no lifetime beyond the module's. Forge's form today is a per-site switch, which holds no table at all. | Read in [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L764-L813). No such table was built. |
| Register reads at an entry | A register read is admitted only when every entering site defines it. Lowering then reads the shared context slot with no run-time check. | A site that listed a member without defining what the member reads would break that guarantee. This is why a set needs a filter and why the independent entry refuses such bodies. For one helper the listed transfers all define the one register it reads. | Read in [`call_flow.cpp`](../../../../compiler/src/lift/call_flow.cpp#L175-L211) and in the archived instruction rows. Nothing was admitted, so no access was exercised. |
| The control fault's record | Core owns the fault record. Generated code writes it before stopping. | The guard's fault stores its class and no value. Only a bounded-table fault stores a call site. As published, this study said the record names the call site and the live value. It does not. | Read in [`execution_checks.cpp`](../../../../compiler/src/lift/execution_checks.cpp#L35-L42) and [`process.h`](../../../../runtime/include/forge/process.h#L48-L53). No fault was raised. |
| Execution context | One context per invocation, shared by nested bodies through a pointer. | A looked-up call passes the same pointer a direct call passes. It adds no owner and no retained borrow. | Read in [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L54-L67). |
| Return slot | The calling activation owns its protected slot and checks it on return. | Independent of which body ran. Unchanged by every surviving design. rev.ng's isolated functions return through the host stack and compare nothing, which is the veto V1. Their emitted IR leaves the guest slot's content unspecified. As published, this row said they "drop" the slot, which the source does not show. | Read in [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L236-L270) and in rev.ng's source. rev.ng was not compiled. |
| Host unwinding as a control transfer | In rev.ng a C runtime function raises through generated frames to a landing pad in `root`. | Not adopted. Forge's admitted tails use `musttail`, which removes frames an unwinder would walk. Destruction order across such a transfer was not examined, because nothing here proposes it. | Read only. |
| Host signals as a control transfer | In rev.ng a SIGSEGV handler leaves by `longjmp`. | Not adopted. Forge's Darwin startup owns the process's signal policy. | Read only. |

No sanitizer ran. No component was instrumented or exercised.

## What was checked

| Check | Result |
| --- | --- |
| Pins and upstream heads, before the first commit and before publication | No upstream head moved. #153's branch gained one commit, which is recorded and was read. #154 appeared, which is recorded and was not read. |
| The same, before and after the corrections | The pull request's head, its base, `main`, #153, #154 and #156 had not moved. #157, #158 and #159 appeared. They are recorded and were not read. |
| Every review item against a primary source | Done for F1 to F3, A1 to A6, B1 to B7, C1 to C4, D1 to D8 and both addenda. Results are in the [dispositions](corrections.md). |
| Every cited upstream line range re-read at its pinned revision | Passed as published: 48 ranges in rev.ng, 6 in its QEMU fork, 4 in x86recomp, 12 in Forge. Every range the corrections add or change was re-read at its pin. Paper figures come from the copies whose hashes are in the references. |
| Arithmetic | Recomputed: the set sizes and bounds, storage, probes and case arms, the 49 and 48 transfers, the reload distances and ElevatorII's timing ratios |
| Protocol integrity | The text above the protocol's departures section is byte-identical to the published revision |
| Relative links and their anchors resolve in the branch tree | Passed |
| Links to the drafts and their anchors, at the revisions named | Passed |
| Other external links | Every pinned GitHub file and commit exists. Five of six other links loaded when the study was published. The 2016 DOI redirects to its publisher, which refused the automated request. They were not all fetched again for the corrections. |
| The rev.ng diagram | **Not rendered.** No renderer was installed. Its syntax was read by eye. |
| Trial merges with the heads of #154, #156, #157, #158 and #159 | No conflict in any. Only the result was read. |
| The editorial pass, from `cdc5846d` | The pull request's head and base, `main`, #153 and #154 had not moved. #156 had moved to `d7280ead`, and #160 had appeared and was not read. Links and anchors were checked again, and the counts 49 and 48, 72, 32 and 31, and 73 and 72 were compared across the files. |
| Scope of the diff | Only this directory, the follow-up's directory and two entries in `docs/README.md` |
| Whitespace | `git diff --check` passed |
| Build, tests, format, lint, sanitizers, guest execution, hosted jobs, native qualification | **Not run.** Markdown only, and the study's constraints forbid them. |

## Files

| File | Holds |
| --- | --- |
| [protocol.md](protocol.md) | Criteria, vetoes, table rows and predictions, committed before any source was read. Departures are listed at its end. |
| [forge.md](forge.md) | Where each build stops, the measured stop against the modeled cost, #153's guard, and what call lowering assumes |
| [revng.md](revng.md) | One indirect call and three transfers through rev.ng's source, with a diagram, a mapping to Forge's owners and a comparison with its papers |
| [comparison.md](comparison.md) | Six candidates and three combinations: vetoes, outcome tables, what a checked set costs, what a run-time choice erases, application effect, cost, other guests |
| [references.md](references.md) | Revisions, dependency provenance, paper hashes, every calculation, prediction results |
| [corrections.md](corrections.md) | The review's items one by one: what was checked, what changed, what survived and where the study disagrees |
| [The count](../a2-rec5-callers/README.md) | The follow-up, added after publication: a static reading of one helper's entering transfers and of which members are register-compatible at each site |

[scope]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md
