# Six ways to cover a computed call, judged on the same evidence

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[Forge grounding](forge.md) · [rev.ng source trace](revng.md) ·
[References and calculations](references.md)

Candidates, vetoes, criteria and table rows are the ones fixed in the
[protocol](protocol.md) before any source was read. RVAs are hexadecimal.

Every figure carries a label. **Observed** is committed Forge evidence or
pinned source read for this study. **Published** is a paper's own
measurement, quoted with its hardware, workload and baseline. **Estimate**
is arithmetic shown in [References](references.md#calculations).
**Unknown** is stated as unknown. Nothing was built or executed.

Classes in the outcome tables: **RB** refuse the build · **MC** missing
coverage reported · **GF** guest fault · **EP** execution preserved ·
**UB** undefined, which is a veto · **n/s** not stated by the source.

## The answer, fact by fact

The question asks which facts must hold before execution, which can be
checked at the transfer and which only optimize. This table answers it for
one indirect call in Forge. "Today" is the evidence base at `31ee52a3`.

| Fact | Class it needs | Class today | Why |
| --- | --- | --- | --- |
| Bytes and instruction boundaries of every translated body, and that the code cannot change | E | E | A check at the transfer cannot repair a body that was decoded wrongly. |
| Which guest addresses own a translation, and what each entry requires of the incoming state | E | E, per site | The transfer check needs something to compare against. |
| That this set holds **every** legal destination of the site | E, if the legal call must be preserved | E, as one exact target or one bounded table | No check can create a translation. Without this fact a miss on a legal destination is a behavior change. |
| The live full-width address is in the set | T | T | It is a comparison. [Lowering][lower] already emits it before the return slot is written. |
| Import precedence | T | T | Published import addresses are reserved outside the image, so the test is on the value. |
| Order of load, load fault, check, return write and frame change | T | T | Fixed by [`lowerCall`][lower]. |
| The return reaches the caller's own continuation | T | T | The [protected return slot][calls]. It does not depend on which body ran. |
| This caller's state meets this entry's requirements | T, if the pairs are tabulated at build time | E: callers are enumerated | Both sides of each pair are known when the module is emitted. |
| The exact target | O | **E** | The check does not need it. Lowering uses it to emit one direct call. |
| Which non-volatile registers the callee modifies | O | **E** | Saving and checking all eight is always sound. |
| Whether the callee can return | O for choosing a returning or a terminal arm. **E for decoding** the continuation. | **E** | Recovery resumes decoding after a call only when a return is possible ([contract][cell]). A continuation forced where no return is known would decode bytes that nothing shows to be code, which is the first row of this table *([corrected, D7](corrections.md#d-forge-facts-and-framing))*. |
| Which registers and flags are defined after the return | O under machine semantics | **E** | The register always holds bits. Forge's [strict profile][regproofs] refuses a read it cannot prove defined. That is a Forge policy, not a guest requirement. |
| Which sites can enter a function | O for the check at the transfer. E for every fact Forge derives as a meet over those sites. | **E** | Recovery records each direct call and each table site as an entering edge, and derives entry definitions, caller constants, the [cell][cell] walk and [frame stores][frame] from them. A site that chooses among a compiled set adds edges and keeps this fact. An independent entry or a process-wide lookup gives it up ([below](#what-a-run-time-choice-does-to-caller-knowledge)) *([corrected, F1 and D4](corrections.md#f1-caller-knowledge))*. |

Five facts in bold are consumed before execution today. Four are needed
only to optimize or to satisfy a Forge policy. The exact target is one of
them, and both `qrencode` stops are refusals to establish it. The fifth,
whether the callee can return, is an optimization fact in lowering and an
admission fact in recovery.

**Two senses of "identity"**
*([corrected, D6](corrections.md#d-forge-facts-and-framing))*. The
[protocol](protocol.md#terms) defines identity as knowing "the
destination, or a finite set that contains it". By that definition a
bounded table is identity, and identity is a coverage claim for one site.
This study's summaries used the word for the narrower thing: which single
destination is taken. From here on the two are named apart. The **exact
target** is the one destination. The **target set** is the finite list a
site may take. Forge needs the set before execution and the exact target
only to optimize.

One fact cannot move. Coverage has to be settled before execution, and the
sources examined settle it in only three ways:

1. **Prove it.** K0 and K1 prove the exact target or one bounded table.
   Either is a complete set for its site. The proof grows with the
   program prefix.
2. **Cover everything.** K5 translates every byte offset, so no legal
   destination inside the text can be missing.
3. **Cover a stated set and stop on the rest.** K2, K3 and K4 do this. Done
   with checks, it guarantees that no wrong code runs. It does not
   guarantee that a legal call is preserved. How much the stop reports
   differs: x86recomp and rev.ng's `root` name the address, and K2's fault
   names only its class.

No source examined proves that a set is complete for a computed target
except by proving the exact target or a bounded table. rev.ng measures
coverage and aborts on a miss
([trace](revng.md#an-address-with-no-translation)). x86recomp reports the
missing address so that it can be added by hand. ElevatorII avoids the
question by translating everything.

## Candidates at a glance

| | Targets discovered by | Coverage rests on | Entries that accept the incoming state | Miss |
| --- | --- | --- | --- | --- |
| **K0** Forge proofs and bounded tables | Decoded operands, relocated cells, table extents, per site | A proof that the site reaches one target or one bounded table | The proved targets only. Their facts were derived for the enumerated callers. | No build. A retained check faults if the proof was wrong. |
| **K1** Shared static analysis | The same | The same premises, summarized once | The same | The same |
| **K2** #153's guarded initial target | The relocated initial value of a cell that the image only loads. At #153's pin the condition was that "no decoded instruction stores to or takes the address of" the cell. The rule the scope note sets for its experiment replaces it with [L1 to L4](forge.md#what-was-approved-on-153-and-what-was-not), which read every executable byte and every relocation *([corrected, A3](corrections.md#a-decision-record))*. | Nothing. The initial value is a well-founded guess. | The one target, in the adjacent-load form | Control fault before the frame changes. Its record holds the fault class only. |
| **K3** Function-level lookup | x86recomp: a disassembler's function list, exports and a per-game manifest ([L200–L202][x86-list]). N64Recomp: supplied symbols ([README][n64]). | The supplied list | Every listed function: one body per function over a context structure | x86recomp: fatal, with the address ([L28–L32][x86-goals]). N64Recomp: left to the runtime's lookup, n/s. |
| **K4** rev.ng block dispatch | Constants in code and data that pass an executable-address test, plus fall-through and call-site successors. A value analysis also covers the program counter written before each exit, indirect calls included, and may enumerate that exit's targets ([trace](revng.md#what-decides-which-guest-addresses-receive-a-translation)) *([corrected, B3](corrections.md#b-revng-trace))*. | Nothing. Measured in 2016 at 89.56% to 95.37% of a reference (published). | `root`: every registered block start. Isolated: every function entry. | `root`: print and abort. Isolated, as emitted IR: `unreachable` at an indirect call, and a host return at an indirect tail jump. |
| **K5** ElevatorII superset | No discovery. Every byte offset of the text is decoded. | Construction, for targets inside the translated text | Every offset: 33 pinned values are canonical at each boundary | n/s for an offset that is out of range or does not decode |

### What Ghidra, manifests, symbols and profiles may do

[V7](protocol.md#disqualifying-outcomes) allows each to propose, refute or
guide. None may be the sole basis of a completeness claim.

| Source | What it supplies | Limit |
| --- | --- | --- |
| Ghidra function list | Candidate entries. x86recomp starts from it. | A heuristic. It misses functions reached only through computed pointers and can name data as code. Every candidate would still need Forge's own entry validation. |
| Manifest | Entries a person adds after a run reports a missing address | It is a user override. [AGENTS.md](../../../../AGENTS.md) requires overrides to stay separate from observed facts and forbids application-specific assumptions in generic stages. The loop needs guest execution to find each gap. |
| Symbols | N64Recomp requires them. On Windows x64 the image's own function table plays this role for every non-leaf function. | A stripped PE has exports and unwind records. Leaf functions have neither. Forge's 321 and 250 recorded entries already come from this evidence. |
| Profile | Which targets were reached. ElevatorII uses one to order optimization. | It shows what ran, never what cannot. ElevatorII's best figure uses a profile taken from the same inputs it is measured on, which limits how far that figure generalizes. No profile of `qrencode` exists, because the application does not run. |

## Vetoes

A veto applies to a candidate as its source implements it.
"✗" is triggered, "–" is not, "?" is not established by the source read.

| | V1 | V2 | V3 | V4 | V5 | V6 | V7 | V8 | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K0 | – | – | – | – | – | – | – | – | [Contracts][cell] at the evidence base. |
| K1 | – | – | – | – | – | – | – | – | Same outcomes as K0. A summary must not use a fact that depends on the edge under review. Both drafts keep that rule. |
| K2 | – | – | – if a fault attributed to its class is enough | – if the site is marked as checked at build time | – | – | – | – under L1 to L4 | **V3.** The fault is defined. It is attributed to a class and to no call site or value ([record](forge.md#153s-guard-against-a-legitimate-replacement)). The protocol asks for a "defined and attributed" fault and does not say which attribution it means, so this mark depends on the reading and is left with the maintainer. **V4.** The only report is the build-time marking the scope note asks for. **V8.** The condition as first proposed depended on what had been decoded. L1 to L4 are a function of the image and the cell, and [step 4][cell] still requires the single producer on the settled graph *([corrected, A3 and A5](corrections.md#a-decision-record))*. |
| K3, x86recomp, 32-bit guest | – | – | – | – | ? | – | – | – | One 4 GiB reservation makes `base + A` total ([L135–L141][x86-arena]). The return address is pushed and the host return is used. No return check is described. No completeness is claimed, so V7 is not triggered. |
| K3, x86recomp, x64 mode | – | **✗** | – | – | ? | – | – | – | The document says lifted code adds the address to the base without masking and that a wild pointer would reach host memory ([L974–L978][x86-x64]). The mode is marked in progress. |
| K3, N64Recomp | – | ? | ? | – | ? | – | – | – | The README leaves the lookup and its miss to the runtime. |
| K4, `root` | – | **✗** | – | – | – | – | – | – | Guest memory is a raw host access at the guest's own address. On an x86-64 guest an address outside the guest's code is jumped to natively ([trace](revng.md#an-address-with-no-translation)). |
| K4, isolated | **✗** | **✗** | **✗** | – | – | – | – | – | **V1.** The host return is unchecked. After a call, and after an indirect tail jump out of a host-called function, control continues at the host caller's fall-through whatever the guest program counter holds. **V3.** Three exits are a bare `unreachable`. Both are read from the emitted IR and neither was observed running ([trace](revng.md#an-unexpected-entry-into-a-translated-block)). As published, this cell said the return address "is not written". The IR keeps that store and follows it with a store of `undef`, so the slot's content is unspecified *([corrected, B1, B2 and B5](corrections.md#b-revng-trace))*. |
| K5 | – | ? | ? | – | – | – | – | – | The paper describes a bounds check and a table load. It does not say what follows a failed check, nor how guest memory is mapped. |

**K4 is removed from ranking in both forms.** K3 for a 64-bit guest and K5
cannot be cleared from the sources read. The protocol ranks a changed
design as a separate candidate and charges the change to it. The ideas
that survive are therefore ranked as
[combinations](#combinations-that-change-an-outcome) with Forge's own
checks, where the vetoed mechanisms are replaced by ones Forge already
has.

## Outcome tables

The scenario is one indirect call whose pointer the guest loads from
writable memory. The image's code is immutable. A row describes a program
in which that scenario can occur.

### Class of each outcome, as each source implements it

| Row | K0 and K1 | K2 | K3, x86recomp 32-bit | K4 `root` | K4 isolated | K5 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 unchanged A | EP when [step 3][cell] holds. RB otherwise, which is both builds today. | EP | EP | EP | EP | EP |
| R2 legal B, entry independent of the caller | RB | GF, class only. A legal call is lost. | EP | EP | EP | EP |
| R3 B translated only for another caller | RB | GF, class only | Cannot arise. One body per function, state in a context structure. | Cannot arise | Cannot arise for registers. The return slot's content is unspecified in the emitted IR, and the host return is unchecked (V1). | Cannot arise |
| R4 valid B, no translation | RB | GF, class only | MC, fatal with the address | MC, print and abort | UB | Cannot arise inside the text. Outside it, n/s. |
| R5 invalid address | RB. The retained check would fault. | GF, see below | MC, not told apart from R4 | x86-64 guest: native jump to the raw address (V2). Other guests: abort. | UB | n/s |
| R6 pointer load faults | GF at the load | GF at the load | n/s | Host fault on a raw pointer (V2) | The same (V2) | n/s |
| R7 import address | EP for an import slot, which is tested first. RB for a local cell that holds an import address. | The same, with GF in place of RB | EP through the thunk region | Native jump into a host library. Same-ISA only. | UB for a computed call. Where the call edge already names the symbol, the call raises through the host unwinder, and reading did not settle whether `root` resumes. | Native call, detail n/s |
| R8 interior of a translated function | RB | GF, class only | MC | EP at a registered block start. MC elsewhere. | UB | EP |
| R9 late predecessor | Re-proved on the settled graph. RB if the proof is lost. | RB if the edge bypasses the load. Otherwise the live check decides. | Live value decides | Live value decides | Live value decides | Live value decides |

The "K4 isolated" column is for an indirect call, which is the scenario.
An indirect tail jump out of an isolated function takes a different path:
a host return, which is correct under `root`'s trampoline and resumes the
wrong continuation under another isolated caller
([trace](revng.md#the-indirect-tail-jump)).

Against K0, K2 changes R1 from a refusal to preserved execution wherever
step 3 cannot be proved. It turns every other refusal into a stop at run
time and preserves no execution in rows R2 to R8.

**The K2 column was MC as published, and is GF now.** Rows R2 to R5, R7
and R8 end in the same control fault, and its record holds the class
only. Nothing at run time reports missing coverage or tells one row from
another. The report that exists is at build time: the scope note asks for
each such site to be marked as checked and not proved
([what was approved](forge.md#what-was-approved-on-153-and-what-was-not))
*([corrected, A5](corrections.md#a-decision-record))*.

### The columns that do not vary by row

| | Full 64-bit address decides | Checked access order | Import precedence | Protected return |
| --- | --- | --- | --- | --- |
| K0, K1, K2 | Yes. Compared against the selected base plus the target RVA. | Load, load fault, comparison, return write, frame change ([L825–L841][lower]) | Before any local rule ([step 1][cell]) | Yes. The caller's own activation checks RSP, the stored address and the slot's protection. |
| K3, x86recomp | The guest is 32-bit. A dense table is indexed by the offset into the text. | n/s | By address region | The return address is pushed. No check is described. |
| K4 `root` | Yes. The dispatcher switches on the whole program counter. | Unchecked load, store of the return address, then dispatch | By an executable-range test, then a native jump | Not applicable. A return is dispatched like any jump. |
| K4 isolated | Yes, in the function dispatcher | Unchecked | Only where the recovered call edge names the symbol: a call of `dynamic_<symbol>`. A computed call to an import address reaches the function dispatcher's default, as R7 says. | None. The host return address is the continuation, and the guest program counter is not compared with it. |
| K5 | A bounds check and a table load, as published | n/s | n/s | None. Every return goes through the table. |

### First difference, frame and effects at each stop

| Outcome | First observable difference from the original | Guest frame at the stop | Effects already committed |
| --- | --- | --- | --- |
| RB | No program exists. | None | None |
| GF under K2, for any value but the admitted target | The original enters B. The translation stops with `FORGE_RT_FAULT_CONTROL`. The record holds the fault class. It holds neither the call site nor the live value. | RSP unchanged. Return slot not written. | Everything before the call, including the pointer load |
| MC under the combinations | The original enters B. The design would stop and report. A bounded-table fault already records its call site, so a set site could record its own. Naming the live value needs emission that no fault has today. | The same | The same |
| GF for R5 under K0 and K2 | The original writes the return address, then faults fetching at the target. Forge stops before the write. Forge delivers no guest exception today, so both end the process. The reports differ. | Original: RSP lowered by eight. Forge: unchanged. | Everything before the call |
| MC in rev.ng `root` | The original continues. The translation prints the address and aborts. | The return address is already stored and the program counter set. | The call's own effects as well |
| MC in x86recomp | The original continues. The translation ends with the address. | n/s | n/s |

Forge's control fault does not tell R4 from R5. In the original program a
call to valid code continues and a call to an unmapped address faults. A
test of the live value against the image's executable ranges would
separate them on the miss path only. rev.ng makes exactly this test
([`support.c` L430–L439][rev-isexec]) and then misuses the result. Forge's
fault does not carry the live value, so such a test needs new emission as
well. Whether Forge should locate the fault at all, and whether it should
report the two cases differently, are decisions for the maintainer.
Neither #153's scope note nor #156 at `c906f759` raised the first. #156's
later report lists it as an open need
([dated note](forge.md#a-later-revision-of-156)).

## Combinations that change an outcome

Each takes one coverage idea and places it under Forge's existing checks:
the checked load, the comparison before the frame changes, import
precedence and the protected return. None is implemented anywhere. None was
prototyped. Each is charged the changes it needs.

| Row | K0+K3: a checked set of function entries | K0+K4: checked block entries | K0+K5: checked superset |
| --- | --- | --- | --- |
| R1 | EP | EP | EP |
| R2 | EP when B is in the site's set. MC otherwise. | The same | EP |
| R3 | MC. B has a translation, but not one with a caller-independent entry, so it is not in the set. | The same | Cannot arise. No entry is specialized. |
| R4 | MC at run time, with the address | The same | MC only for an offset that does not decode |
| R5 | GF | GF | GF |
| R6 | GF at the load | GF at the load | GF at the load |
| R7 | EP. Published import addresses are tested first and reach that service's bridge. | The same | The same |
| R8 | MC | EP at a recovered block start. MC elsewhere. | EP where the offset decodes |
| R9 | Live value decides | Live value decides | No discovery |

**K0+K3** is the only combination that changes a row any census site can
exercise. Its parts:

* **The set.** The entries the image can name without arithmetic: code
  addresses in relocated cells, code addresses formed by a RIP-relative
  LEA in decoded code, the PE entry and the TLS callbacks. #153 defined this
  set as its strategy S2b and [counted it][s153-sets] *(observed)*:

  | Named by | Per build |
  | --- | ---: |
  | Distinct code addresses in relocated cells | 25 |
  | Distinct code addresses formed by a RIP-relative LEA | 4 |
  | The PE entry and two TLS callbacks | 3 |
  | **Named addresses** | **32** |
  | Of those, a data label inside `.text`: `__CTOR_LIST__`, one of the 25 | 1 |
  | **Function entries** | **31** |

  A set of entries holds the 31. The thirty-second address is not code
  and cannot be entered. #153 also gives an upper bound, 74 in Debug and
  73 in Release, for the case that each of the 42 and 41 cells with an
  unrecorded value holds a new code address. With `__CTOR_LIST__` left
  out that is 73 and 72 entries: 31 + 42 and 31 + 41
  *([amended](protocol.md#amendments-after-the-follow-up);
  [corrected, F2](corrections.md#f2-cost-of-a-checked-set))*.
* **Why it is not a proof.** A program may form a code address by
  arithmetic. An LEA in code that was never decoded is not seen. The claim
  is conditional on those premises, and a miss is reported.
* **The entry contract.** Every member is entered with the registers its
  own body reads, and with nothing that a particular caller happens to
  define. That requirement is read from the body and its direct callees,
  not from any caller. As published, this bullet gave every member "an
  unknown caller from the start". Forge's only such contract, the
  independent entry, defines RSP alone and would refuse at least 20 of
  the 31 members
  ([count](../a2-rec5-callers/README.md#the-image-closed-set-member-by-member)).
  A site that lists a member is a known entering site of it, so the
  member's callers stay enumerated
  ([below](#what-a-run-time-choice-does-to-caller-knowledge)).
  **V8 is open here.** The published contract kept discovery monotone by
  assuming nothing about any caller. A filter judged against entries that
  are meets over the admitted sites feeds back on itself. The filter has
  to be defined so that no member's entry or return summary depends on
  which sites include it. That was not examined
  *([amended](protocol.md#amendments-after-the-follow-up))*.
* **The per-site filter.** A site's set is the members whose requirements
  the site's state meets and whose return summary defines what the
  continuation reads. Both sides are known at build time. The filter keeps
  the continuation's facts as strong as the site demands, at the price of
  reporting a miss for a member that would leave a read undefined.
  The count shows it is needed and new. Three members leave RAX
  undefined, and at least six besides the initial target are
  register-compatible at each of the 72 cell sites. Forge's table
  analysis has no filter today. It meets every target, at entry and at
  return *([amended](protocol.md#amendments-after-the-follow-up))*.
  Being register-compatible is the weakest of three conditions
  ([below](#what-a-checked-set-costs)). How the filter should be defined
  is left to later work.
* **The lowering.** A bounded table already has the shape, in two
  switches ([L764–L813][tables-code]). `checkedTableTarget` switches on the
  full-width guest address with a control fault as its default.
  `callTableBodies` then switches to one direct call per target, with an
  `unreachable` default that the first switch makes dead. A list holds
  at most 1,024 entries. K2 is the one-member case, which lowering emits
  as a single comparison
  *([corrected, D5](corrections.md#d-forge-facts-and-framing))*.

**K0+K4** adds R8 for block starts. No census site has an interior target:
every candidate target that #153 could name is a recorded entry or an
import. Its consumers would be indirect jumps and returns, which this
question does not cover.

**K0+K5** has the strongest coverage argument and gives up every
caller-derived fact. An entry at an arbitrary offset has no enumerated
predecessor, so Forge's strict definedness proofs would have nothing to
stand on.

## What a checked set costs

*([corrected, F2](corrections.md#f2-cost-of-a-checked-set))* As published,
this study concluded from the follow-up that a set "costs a table and a
per-site filter, not proofs". The count cannot carry that conclusion. It
answers one of three questions about a member, for one helper, by
reading.

| Question about listing member M at site S | What settles it | State of the evidence |
| --- | --- | --- |
| **Register compatibility.** Does S define what M reads, and M what S's continuation reads? | M's body and S's straight-line run | Read for the 72 cell sites: 9 Debug and 7 Release members by reading, 18 and 20 not decided |
| **Evidence that M can occur at S.** | A store, relocation or address formation that puts M's address where S loads it | **None for any member but the initial target.** #153 found no store whose destination is known to be either cell. |
| **Coverage.** Does S's list hold every legal destination, in every incoming state it can arrive with? | A proof about every write to the cell | **Absent**, and no check supplies it. This is the first fact a set would have to trade against a located miss. |

[One member](../a2-rec5-callers/README.md#three-questions-a-member-has-to-answer)
shows the gap. `__p__fmode` reads no register and writes RAX, so it is
register-compatible at all 72 sites. Nothing is seen to put its address
in the cell those sites call through, and listing it would bring no site
closer to holding every legal destination. It would add 72 arms and 72
entering edges for no execution that is known to exist.

**What stays unresolved, and is not priced by any figure here:**

| Open item | Why the count does not close it |
| --- | --- |
| Address facts | A set joins the pointer facts of every member's arguments and result. Forge decides them in an analysis that runs only after recovery succeeds, and recovery stops at both anchors. `__p__fmode` and the helper already differ here: one returns a pointer to an integer, the other a stream. |
| Per-site eligibility | Whether RDX and R8 are defined at a site is a flow fact across joins and callees. 18 Debug and 20 Release members are undecided for that reason. |
| Discovery order (V8) | Membership depends on entry and return summaries that depend on which sites list the member ([below](#what-a-run-time-choice-does-to-caller-knowledge)). No order-independent definition was examined. |
| Code growth | One arm per member per site, and possibly a second body for a member whose entry facts weaken. Neither was measured. Forge's emitted size is not recorded for either build. |
| Run-time cost | A search and the capture of all eight non-volatile registers at each site. Neither was measured. The application does not run. |
| Evidence of occurrence | The count has none, as above. Without it a list is a guess that happens to type-check on registers. |

So the cost of a set is **not established**. Storage is the one part that
can be bounded from the inventories, and it is small
([below](#target-counts-and-lookup-storage)). Filter design and any
experiment are later work.

## What a run-time choice does to caller knowledge

*([corrected, F1](corrections.md#f1-caller-knowledge))* As published, this
study said in several places that a function reached through a lookup has
an unknown caller, and in the follow-up that entering it through listed
edges loses nothing. The two contradict each other. Three different things
were being called by one name.

| What is unknown before execution | A site that chooses among a compiled set | An independent callback entry | A process-wide lookup |
| --- | --- | --- | --- |
| **The exact target** this execution takes | Unknown. Chosen at run time among the site's members. | Not applicable. No guest site makes the transfer. | Unknown |
| **The targets this site can take** | Known: the site's list. Any other value faults. | Not applicable | Known only as every registered entry |
| **The sites that can enter this body** | Known: its direct calls and every site that lists it | **Unknown.** The entry assumes RSP and nothing else. | **Unknown.** Any site that uses the lookup may enter. |

A run-time choice among a compiled set removes the first row and neither
of the others. Forge's bounded tables already work this way:

- Recovery stages each table target from the table's call site, by the
  same step as a direct call
  ([`recovery.cpp` L548–L573](../../../../compiler/src/lift/recovery.cpp#L548-L573)).
- Flow analysis visits every target of a site with the caller's state at
  that call ([`call_flow.cpp` L93–L109](../../../../compiler/src/lift/call_flow.cpp#L93-L109))
  and meets it into the target's entry
  ([L195–L211](../../../../compiler/src/lift/call_flow.cpp#L195-L211)).
- Only a callback that was admitted independently starts from RSP alone
  ([L185–L193](../../../../compiler/src/lift/call_flow.cpp#L185-L193)).

So "a looked-up function has an unknown caller" is withdrawn for a
per-site set. It stands for the independent entry and for a process-wide
lookup, which is what K0+K5 and rev.ng's `root` are.

### What a new entering site can still do

Listing a member at a site adds a predecessor to that member. Every
caller-derived fact is a meet over predecessors. A new one keeps the fact
or weakens it. It never strengthens it. Three steps in recovery depend on
callers, and a weakened fact can travel through all three.

| Step | What a caller decides | Where |
| --- | --- | --- |
| **Branch pruning** | When every admitted caller passes the same constant in a register, a `cmp reg, imm` and its conditional branch are decided, and the other arm is not recovered. | [`cfg.cpp` L529–L547](../../../../compiler/src/lift/cfg.cpp#L529-L547), [`call_inputs.cpp` L109–L149](../../../../compiler/src/lift/call_inputs.cpp#L109-L149) |
| **Returnability** | If the callee's only `ret` is on the arm that was not recovered, the callee has no known return. A call to it is terminal and the caller is put on a waiting list. | [`recovery.cpp` L539–L545](../../../../compiler/src/lift/recovery.cpp#L539-L545) |
| **Continuation discovery** | The bytes after a terminal call are not decoded. They are decoded only once a return is found. A table site falls through if any target can return. | [L575–L592](../../../../compiler/src/lift/recovery.cpp#L575-L592), [L664–L687](../../../../compiler/src/lift/recovery.cpp#L664-L687), [contract][cell] |

### How a late predecessor invalidates a conclusion

Take a site found late: a new member of a set, a newly proved table
target, or a direct call in bytes that were only just decoded. Suppose it
passes a different constant in the tested register, or none that is
known.

1. Validation collects each branch decision again over the callers as
   they now stand. It finds a conflicting or an unknown incoming value and
   revokes the decision
   ([`call_inputs.cpp` L130–L142, L180–L187, L199–L225](../../../../compiler/src/lift/call_inputs.cpp#L130-L225)).
2. Recovery does not patch the graph. It starts a fresh discovery from the
   selected root with that branch open, so that "already-partitioned
   bodies and return continuations are rebuilt together"
   ([`call_inputs.h` L19–L24](../../../../compiler/src/lift/call_inputs.h#L19-L24)).
3. The arm that was pruned is now recovered. If it holds a `ret`, the
   callee can return, each waiting caller resumes, and the bytes after
   each of those calls are decoded for the first time.
4. Those continuations may hold further calls, tables and sets, which add
   predecessors of their own.
5. After eight invalidated attempts the final pass turns caller-dependent
   proofs off
   ([`recovery.cpp` L1064–L1072](../../../../compiler/src/lift/recovery.cpp#L1064-L1072),
   [contract](../../../program-architecture.md#conditional-branch-evaluation-during-recovery)).

So one late predecessor can overturn more than one branch. It can overturn
the callee's non-return, the absence of its callers' continuations, and
whatever was concluded about the bodies those continuations reach. Forge
handles this soundly today, by replay on the settled graph. The price is
attempts, of which it allows eight.

**This is why V8 stays open for a checked set.** A set's membership at a
site is to be filtered by each member's entry requirement and return
summary. Both are caller-derived for that member. Listing the member adds
the site to its predecessors, which can weaken its entry facts, reopen a
branch, change its return summary, and so change whether it passes the
filter at this site or at another. Whether a definition of the filter
exists that reaches the same sets in every discovery order was not
examined. Nothing in this study shows that it does.

### What this leaves for `__acrt_iob_func`

None of the three steps has anything to act on in this helper. It has no
conditional branch. Its `ret` is on its only path. Its one callee is a
catalogued import that returns an address. One fact in it rests on its
callers: ECX is defined at entry. Every transfer listed for it writes ECX
first ([inventory](../a2-rec5-callers/README.md#the-transfers-that-enter-the-helper)).

| Entry | ECX at entry | The read of ECX at its third instruction |
| --- | --- | --- |
| Enumerated edges: 12 direct calls and the 37 Debug or 35 Release calls through the cell, with the Release tail jump | Defined on every edge, so defined in the meet | Admissible |
| Independent callback entry | Not defined | Refused, and the build with it |

A late predecessor could invalidate one conclusion here: that ECX is
defined at entry. It would have to be a transfer that does not write ECX.
None of the 49 Debug or 48 Release transfers is one.

That is all the follow-up establishes for this helper. It is a **static
inference** from the rules and the archived instruction rows. Both builds
stop in recovery at the evidence base, so Forge admitted no fact and
gained no call site. "Admitted facts lost per call site gained" is
unmeasured, not zero.

## Application effect

No execution is claimed anywhere in this section.

| | Debug `3c88` and its family of 37 | Release `17901` and twelve reloads |
| --- | --- | --- |
| K0 | Stops at `3c88` *(measured)*. | Stops at `17901` *(measured)*. No rule recognizes the producer. One more rule for an exact target, the local stack proof #152 describes, would give thirteen conditional identities. `main` still could not publish. |
| K1 | Stops at `3c88`. Sharing saves visits and adds no precision. The first obstacle is the unproved effect of one call. | As K0. There is nothing to share. |
| K2 | The refusal disappears *in the model*. #153 infers that the next refusal is the guest's own `fprintf`, after 32 of the 37 calls. | Does not apply as written. The same guard against the published `_stricmp` address is the import analogue and the same decision. |
| K0+K3 | The same edge. No decoded store with a known destination writes the cell, so the result is the same as K2 here *(observed in [#153's cell table][s153-cells])*. | The reload needs no stack proof to be safe. The live value is tested against published import addresses. |
| K0+K4, K0+K5 | As K0+K3 | As K0+K3 |

Where each remaining obligation goes:

| Obligation | Under K0 | Under K2 or K0+K3 |
| --- | --- | --- |
| Service effects on image data | A premise of every cell proof. In the Debug family, 28 catalogued services lack a declaration and 30 are outside the catalogue *(#153)*. | No longer a premise of the call. It disappears from this question. |
| Services that are not implemented | Open: 30 names at 160 Debug and 155 Release sites | Open, unchanged. This is what the application meets next. |
| TLS callbacks | Reject the cell proof at the PE entry. Their dispatch is a separate contract. | Stop gating the call. The dispatch contract stays open. |
| Startup stack probe at `c929` | Open | Open, unchanged |
| Switch guards in Release `main` | Two of three match no documented form. Nothing in `main` can publish. | Open, unchanged. The frozen experiment on #129 staged all thirteen reloads and still stopped at the jump `175d2`. |
| New under K2 | — | A build-time marking of every checked site. The scope note asks for it. At #156's `c906f759` the recovered call carried the flag and only a test executable printed it. Its later report says readiness prints the basis as static evidence and that run-time attribution is not built ([dated note](forge.md#a-later-revision-of-156)). |
| New under K0+K3 | — | An entry requirement for every set member that is read from its own body, a per-site filter that does not depend on discovery order, evidence that each listed member can occur, a located miss, and a readiness report that marks such sites as unproved |

**P4 held.** Granting the exact target at both anchors leaves TLS, startup, switch
and service obligations open in both builds. The call question is
necessary for the application and far from sufficient.

## Cost

### Inputs

All observed, from the frozen inventories.

| | Debug | Release |
| --- | --- | --- |
| `.text` bytes | 106,952 | 94,120 |
| Recorded function entries | 321 | 250 |
| Instruction rows in the archived linear disassembly | 28,239 | 24,556 |
| Indirect call sites | 134 | 126 |
| Sites that do not call through an import slot | 50 | 61 |
| Function imports | 69 | 69 |
| Addresses named by the image-closed rule | 32 | 32 |
| Of those, function entries, after leaving out `__CTOR_LIST__` | 31 | 31 |
| Cells whose value the archive does not record | 42 | 41 |
| Entries if every such cell held a new function entry | 73 | 72 |

### Target counts and lookup storage

Estimates, under four assumptions that are choices of this study
*([corrected, F2](corrections.md#f2-cost-of-a-checked-set))*:

1. **Storage** is `entries × entry width` for one shared table. A sparse
   entry is a 64-bit guest address and a 64-bit body reference, 16 bytes.
   A dense entry is 8 bytes. Forge's lowering today is a per-site switch
   and holds no such table, so this column prices a form Forge does not
   emit.
2. **Comparisons** are probes of a balanced binary search over n sorted
   full-width addresses, at most ⌊log₂ n⌋ + 1. Each probe is one compare
   and up to two conditional branches. A chain of equality tests would
   take up to n. Which form LLVM picks for a switch is unknown.
3. **The upper bound** on the set assumes every cell with an unrecorded
   value holds a distinct new function entry, that every LEA that forms a
   code address is in the archived disassembly, and that no code address
   is formed by arithmetic. The last two are premises of the set, not
   facts.
4. **No per-site filter** is applied, because none is defined.

| Design | Entries | Storage, Debug | Storage, Release | Probes at most |
| --- | --- | --- | --- | --- |
| K0, K2: one target per site | 1 | none | none | 1 |
| K0+K3, image-closed set | 31, at most 73 and 72 | 496 B, at most 1,168 B | 496 B, at most 1,152 B | 5, at most 7 |
| K0+K3 over every recorded entry | 321 and 250 | 5,136 B | 4,000 B | 9 and 8 |
| Import addresses | 69 | 1,104 B | 1,104 B | 7 |
| K3 as x86recomp builds it: dense, one entry per text byte | 106,952 and 94,120 | 855,616 B | 752,960 B | bounds check and one load |
| K0+K4: block starts, from rev.ng's published 4.22 instructions per block | 6,692 and 5,819 | 107,072 B | 93,104 B | 13 |
| K0+K4, upper bound: every instruction row | 28,239 and 24,556 | 451,824 B | 392,896 B | 15 |
| K0+K5: one entry per text byte | 106,952 and 94,120 | 855,616 B | 752,960 B | bounds check and one load |

As published, the K0+K3 row gave 32 entries, 512 B, and at most 74 and
73 entries in 1,184 B and 1,168 B. Those counted `__CTOR_LIST__` as an
entry.

In the per-site form Forge emits, the measure is case arms. If every
non-import site listed all 31 entries, Debug would hold 50 × 31 = 1,550
arms and Release 61 × 31 = 1,891. At the upper bound it is 50 × 73 =
3,650 and 61 × 72 = 4,392. Each is before any per-site filter.

Lookup storage is small under every design. It does not separate them,
and it is the only part of a set's cost that these inventories bound
([what stays unresolved](#what-a-checked-set-costs)).

### Code growth

| Design | Figure | Label |
| --- | --- | --- |
| K0, K2 | No added bodies | Observed by reading: the target body is already emitted. |
| K0+K3 | One switch arm per listed member per site: between 1,550 and 3,650 arms in Debug and 1,891 and 4,392 in Release with no filter. Whether a member whose entry facts weaken needs a second body is not known. | Unknown. The arm counts are estimates. No emitted size is measured. |
| K0+K5 | ElevatorII's output is 51× the size of code compiled natively from source for the same benchmark, and 43× to 57× by benchmark. The paper gives no ratio to the x86-64 input. No figure for `qrencode` follows: no native ARM64 build of it is in the evidence. | Published, for SPEC. As published, this study called the ratio "51× the input's code" and multiplied both builds' `.text` by it. Those byte counts are withdrawn *([corrected, C1](corrections.md#c-published-baselines))*. |
| K0+K5, decode work | 106,952 decode starts against 28,239 archived instruction rows: 3.79 times as many in Debug. 3.83 in Release. | Estimate |
| Forge's own emitted size for either build | — | Unknown. No committed measurement. |

ElevatorII reports that 96.9% of its emitted code was never reached, 1.8%
was on confirmed paths and 1.3% was candidate landing sites *(published,
in the body of the paper; its abstract says "2-3% hot code")*.

### Work at each call

| Design | Added at an indirect call | Label |
| --- | --- | --- |
| K0, and K2 in the adjacent-load form | Nothing. One full-width comparison is already emitted for a register call to an import or to a target that a RIP-relative load proved ([L827–L838][lower]). | Observed by reading |
| K2 carried to the Release forms | New lowering for each of three forms: a call from memory, a call through a register loaded elsewhere, and a tail jump. None has a comparison today. Each needs its own evidence for the order of load, fault, check and frame change. Not priced *([corrected, A4](corrections.md#a-decision-record))*. | Unknown |
| K0+K3 | A range test for import addresses, then a search of at most 7 probes, or a switch that LLVM may lower as a table. Which form LLVM chooses is unknown. | Estimate |
| K0+K3, non-volatile registers | Capture and check of all eight, where today only the callee's known-modified subset is handled. The size of today's subsets is unknown. | Estimate |
| K0+K5 | A bounds check, a table load and an indirect branch, on every indirect branch **and every return** | Published description |

State transfers do not change. Forge's bodies already share one context
through a pointer and every body takes the same leading argument
([`ContextLayout::callBody`][ctx]). A direct call already leaves the guest
state where a callee can read it. A looked-up call adds no transfer.
*(Observed by reading. No measurement.)*

Lost optimization differs by form. A per-site switch whose arms are direct
calls keeps each arm visible to LLVM. A shared table reached by an
indirect branch does not. rev.ng's notes record that register allocation
on its single function can be prohibitively slow and its compile step
disables one loop optimization
([trace](revng.md#the-source-against-the-publications)).

How often a miss would occur on `qrencode` is unknown. Which of its
indirect calls are hot is unknown. The application does not run. One
static fact bears on it: the largest family, 37 Debug and 35 Release
sites, calls the C runtime's stream accessor through MinGW's
`__imp___acrt_iob_func` cell *(observed, #153)*. That is a call made
before a formatted write, not one inside an inner loop.

### Build time and memory

| Source | Figure | Hardware and workload | Label |
| --- | --- | --- | --- |
| Forge, K0 | The Debug family's 37 walks visit 21,872 positions, of which 1,218 are distinct, and carry 96,624 tagged premises, of which 4,389 are distinct. | [#153's model][s153-summary] | Observed in a model, not in the compiler |
| Forge, K1 | A shared proof took 60 µs against 14 µs for one demand, and 1,909 µs against 826 µs for 64. A finite set took 3 µs and 14 µs. | [#153's synthetic harness][s153-timing] | Observed in a harness, not in the compiler |
| K2 | One scan of the decoded instructions for stores to the cell and for its address | — | Estimate |
| K0+K3 | One pass over 99 and 98 relocated cells and over the decoded LEAs, repeated to a fixed point. At most 3,650 and 4,392 site-and-member checks in each round. The number of rounds, and whether replays from the root add to them, is not known. | — | Estimate |
| rev.ng 2016 | About 110 s for one ARM program of 305 KiB on average | AMD Opteron 8378, 32 GiB, coreutils, static | Published |
| rev.ng 2017, time | 44.57 s for `ls` built for x86-64, 31.59 s on a development branch | Intel i7-6820HQ at 2.7 GHz, 32 GiB, ten runs | Published |
| rev.ng 2017, memory | For `ls`: 1.78 GiB on MIPS and 1.19 GiB on ARM, reduced to 899 MiB and 476 MiB on a development branch, in what the paper calls preliminary testing | Not stated. The paper says its test servers have differing hardware, and it gives the machine above for timing only *([corrected, C4](corrections.md#c-published-baselines))*. | Published |
| ElevatorII | Translation time and memory | — | Not stated |

### Run time, as published

Neither row is a measurement of Forge. Each keeps its own baseline.

| Source | Slowdown against native | Setting |
| --- | --- | --- |
| rev.ng 2019 | 2.25× isolated, 3.20× `root` only, 6.11× QEMU | SPECint 2006. GCC 4.9.3. x86-64 Linux to x86-64 Linux. Intel Xeon L5420 at 2.50 GHz, 24 GB. QEMU 2.5.0, LLVM 7.0. Three runs. |
| ElevatorII | 2.48× with a profile, 3.40× without, 2.53× Box64 0.4.1, 12.70× QEMU-user 8.2.2. By benchmark 1.4× to 6.9× with the profile and 1.4× to 9.6× without. | SPECrate 2026 Integer, 11 of 14 benchmarks, 45 reference inputs. x86-64 to AArch64. 64-core Ampere Altra at 3.0 GHz, 64 GB. GCC 13.3.0 at `-O2`. Median of three. |

ElevatorII has Forge's guest and host ISAs. For its build **without** a
profile it reports that "mispredictions rise by 7 to 27×" on four
benchmarks. The same passage says every guest return and indirect branch
is dispatched through the address table. The paper does not say the rise
is in returns, and of a fifth benchmark it says mispredictions rise "in
every class of branch, direct branches included". As published, this
study called the figure return mispredictions and gave the table as the
cause. Neither is in the paper
*([corrected, C3](corrections.md#c-published-baselines))*.

x86recomp reports, on one Zen 5 host, that a change to how flags are
spilled at calls removed 44% of one game's store-to-load conflicts outside
its frame limiter. Work per frame fell 2.7% in a frame-capped game. In
another game the frame time changed by less than run-to-run noise
*(published in its design document, [L226–L229][x86-zen])*. So state kept
in memory at call boundaries had a measurable cost in one program and
none in another *([corrected, C4](corrections.md#c-published-baselines))*.

### The most consequential unknown

**P5 held, in a changed form.** The lookup is cheap under every design.
Forge already keeps a uniform state at every call, which is all a
function-level lookup needs. What Forge was expected to pay for a
caller-independent entry was not time. It was **proofs**.

As published, this section began: "A function that can be reached through
a lookup has callers that no proof enumerates." That is true of a
process-wide lookup and of an independent entry. It is not true of a site
that chooses among a compiled set, whose sites are enumerated
([above](#what-a-run-time-choice-does-to-caller-knowledge)). It also said
rev.ng "pays the difference between 3.20× and 2.25×" for a uniform state,
which the paper does not say
([trace](revng.md#what-the-trace-establishes)). Both sentences are
withdrawn *([corrected, F1](corrections.md#f1-caller-knowledge) and
[B6](corrections.md#b-revng-trace))*.

The unknown is therefore narrower than "what an unknown caller costs". For
a per-site set it has two parts: how far each member's caller-derived
facts weaken once the listing sites join its predecessors, and whether
the sets can be defined without depending on discovery order. As
published, this section listed three groups of caller-derived facts:

1. reads of registers and flags at entry that are proved defined because
   every known caller defines them;
2. [cell][cell] and [frame-store][frame] proofs that walk through the function to
   its callers;
3. return-address reads that are resolved against each known continuation.

When this was written, the number of admitted facts in these groups was
not recorded anywhere. The test was fixed in advance. If the number is
small, K0+K3 costs a table. If it is large, K0+K3 trades each call site
it admits for refusals elsewhere.

**Counted after publication.**
[The count](../a2-rec5-callers/README.md) read the rules and both builds
*([amended](protocol.md#amendments-after-the-follow-up))*.

* **Seven rules consult a caller, not three groups.** Caller constants,
  registration wrappers and address facts were not listed.
* **For one helper, the recorded transfers supply the one register it
  reads.** The two cell targets are one function, `__acrt_iob_func`. One
  fact in it rests on callers: ECX is defined at entry. All 49 Debug and
  48 Release transfers that enter it write ECX first, the Release tail
  jump at `1852` included, and all 72 call continuations read RAX. That
  is read from the instruction rows. It is not an admission. As
  published, this bullet read
  "No admitted fact is lost per call site gained" and counted 47 Release
  sites. Nothing was admitted or gained, because both builds stop in
  recovery, and the Release count left out the tail jump at `1852`
  *([corrected, F1](corrections.md#f1-caller-knowledge))*.
* **That holds only for enumerated edges.** Entered through Forge's
  existing independent entry, the helper is refused, with at least 20 of
  the 31 members.
* **Two parts were not counted.** Address facts and the upper bound of
  each site's set need the group analysis that runs only after an anchor
  is admitted.

As published, this section concluded: "So at the two cell targets K0+K3
costs a table and a per-site filter, not proofs." That is withdrawn. The
count reads the register side for one helper. Whether another member can
occur, whether a set covers every legal destination, whether it can be
defined independently of discovery order and what it costs in total all
[stay open](#what-a-checked-set-costs).

**How it was defined.** One read-only pass per build, with no change
to admission. For each member of the image-closed set, count the admitted
facts in its body that depend on an enumerated caller, by the three groups
above. For each of the 50 and 61 non-import sites, record the size of its
filtered set. The decisive figure is admitted facts lost per call site
gained. This is the [follow-up](README.md#one-follow-up).

**What the follow-up could and could not deliver.** The decisive figure
needs admitted facts and gained call sites. Neither build passes
recovery, so the pass had neither to count. It delivered what the rules
would need, read from the instruction rows. The test fixed in advance,
"if the number is small, K0+K3 costs a table", was therefore never run as
defined, and its small-number branch cannot be claimed.

## Other guest instruction sets

Nothing in this section was observed in Forge. Forge has one guest. The
statements about other ISAs come from their public definitions and from
how the sources read here handle them.

### The same call and return on two guests

| Step | Windows x64, `call qword ptr [mem]` | AArch64, `blr x16` |
| --- | --- | --- |
| Where the target comes from | A memory operand of the call itself | A register. Any load was an earlier, separate instruction. |
| Load and its fault | Part of the call. Its order against the check matters (V5). | Not part of the call |
| Membership check | On the full 64-bit value | On the full 64-bit value |
| Return address | Written to the guest stack. RSP falls by eight. | Placed in the link register. No memory write. No stack change. |
| What protects it | A [protected stack slot][calls]. A write that overlaps it fails. | Nothing comparable. The link register is an ordinary register. A non-leaf callee stores it in its own frame and may then reuse it. |
| Return | Pops the slot. Forge checks the stored address and resumes the caller natively. | A branch to a register, by convention the link register. The check is a comparison of that register with the activation's expected continuation. |
| Frame facts | 16-byte alignment and 32 bytes of shadow space | 16-byte alignment. No shadow space. |

The membership check and the defined miss carry over unchanged. The
ordering rule, the return protection and the frame facts are properties of
the x64 call instruction and the Windows x64 ABI. This matches CPU.0, which
assigns call and return machine effects to the ISA and stack and
preservation proofs to the guest ABI
([§4.4][cpu44]), and which records for a Windows ARM64 guest: "The x64 execution record and
return-stack model cannot be reused unchanged"
([§7][cpu7]).

**P6 held by argument only**
*([corrected, C3](corrections.md#c-published-baselines))*. As published,
this line added "with one published figure in support". That figure was
ElevatorII's misprediction rise, which the paper does not tie to returns.
On a link-register guest a return is a branch to a register. A design that pairs it with its
call can check it by comparison and return natively. A design that does
not must look every return up. rev.ng's call recognition is written for
both conventions: it looks for a store of the next address to the link
register or to the top of the stack
([trace](revng.md#trace-1-one-indirect-call)). ElevatorII does not pair
them: it sends every guest return through its address table. It publishes
no cost for returns alone. No source read here measures an AArch64 guest.

What rev.ng's own test shows is narrower than "written for both
conventions" *([corrected, B7](corrections.md#b-revng-trace))*. Its
end-to-end test translates six cross-built Linux guests and compares their
standard output with QEMU's: ARM, MIPS in both byte orders, s390x, x86-64
and i386. The first four keep the return address in a register. It builds
an AArch64 guest and never translates it
([which guests](revng.md#the-pipeline-that-produces-an-executable)). The path it tests is the
isolated one, where a guest return is a host return that nothing checks.
So the test is evidence that the recognition works on small programs for
those guests. It is not evidence for a checked return on any of them, and
it says nothing about AArch64 or about a PE guest.

### One stress case: ARM and Thumb

On a 32-bit ARM guest the low bit of a branch target selects the
instruction set. The same bytes decode differently in each. A translation
keyed by address alone would run the ARM translation of a Thumb entry,
which is V1.

rev.ng carries the mode in the key. Its address type has separate kinds
for ARM and Thumb code and derives the kind from the low bit of the
program counter ([`MetaAddress.h` L554–L580][rev-meta]). CPU.0 asks for the
same thing: recovery needs "guest-address/mode identity" ([§4.4][cpu44]).

Two consequences for the candidates:

* Every lookup design needs the key to be the pair of address and mode.
  That is a change to an identity, not to the mechanism.
* Superset coverage has a different price on each ISA. On x86-64 every
  byte offset is a possible start, and ElevatorII's size ratio was
  measured on that guest. On AArch64 every instruction is four bytes and
  aligned, so decoding every aligned word is an ordinary linear sweep. On
  ARM with Thumb it is two decodings per region. **By the number of
  possible starts, the coverage problem this study examines is hardest on
  the one guest Forge has.** A design chosen for x86-64 should not be
  assumed necessary elsewhere. This is an argument from the encodings. No
  source read here measures a superset on a fixed-width guest.

MIPS delay slots stress a different part. The instruction after a
jump-and-link executes before the transfer, and it can also be a branch
target of its own. N64Recomp duplicates it. rev.ng's call recognition
allows one instruction for it. Neither changes the lookup.

### What is reusable

| | Reusable across guests | Guest-specific | Kept apart |
| --- | --- | --- | --- |
| Discovery | Closure over addresses the image names, to a fixed point. Typed set edges with an explicit unknown remainder ([REC D4][recd4]). | Recognizing address formation in code: one LEA on x64, a page-and-offset pair on AArch64 | Relocation records and the function table belong to the executable format |
| Transfer | Membership of the full-width key. A defined, attributed miss. | The key's mode component. The order of the call instruction's own effects. | Import binding belongs to the platform's services |
| Entry contract | The idea of a caller-independent entry and a per-site filter | Which registers are non-volatile, the frame facts, what a return is | Host code generation and native layout |
| Faults and memory | The classes of outcome | Fault order and progress. Memory ordering between guest and host, which is CPU.4. | — |

This is consistent with the [guest composition][ga-dims], which keeps
machine family, execution mode, platform, ABI and executable format as
independent dimensions, and with its rule that a guest address is never
equated with a native one ([§4][ga-addr]). K4 and x64-mode K3 break that
rule as implemented. The combinations keep it.

One conflict is worth recording. The composition validates one execution
mode with the machine family and says: "No mixed-mode transition is
admitted." ARM and Thumb change mode at an indirect branch. The stress case
is therefore outside what the composition admits today, whichever lookup
is chosen. It would need the mode to be part of a code address's identity,
as rev.ng has it.

CPU.0 defers multi-ISA feasibility to CPU.5 until a consumer exists.
Nothing here is a reason to bring it forward.

## Fit with accepted contracts

| Contract | K2 and K0+K3 |
| --- | --- |
| [REC §5.2][rec52], current contract text: "This investigation adds no dispatcher, interpreter, JIT, speculation or trap-based substitute for a missing destination." | **Conflict, narrower than first stated.** Both use a fault in place of a missing destination, and K0+K3 is also a dispatcher. The sentence is scoped to the REC.1 investigation, and the one before it lets existing bounded proofs "satisfy their own contracts". It does not forbid a later decision. |
| [Cell contract][cell], current contract text: the live check "cannot supply missing recovery evidence" | **Conflict.** Under both, the check is all the evidence there is for values outside the set. This is the sentence that accepting the rule would have to rewrite. |
| [REC-08][rec08], a historical assessment in the INT.1b capability matrix: prerequisite "Finite sound target set", exclusion "computed function-pointer targets" | **Not met, and not governing.** K2's set of one is finite and not shown sound. K0+K3's set is finite and not shown complete. The matrix is a review snapshot at baseline `9f292d08` and says the canonical architecture keeps authority *([corrected, A6](corrections.md#a-decision-record))*. |
| CPU.0 [§4.4][cpu44]: do not "introduce arbitrary target execution to overcome a missing proof" | K2 runs one validated entry. K0+K3 runs validated entries only. Neither runs an arbitrary target. Whether a validated set counts is a reading for the maintainer. |
| [REC D4][recd4]: typed edges with target-knowledge states and an explicit unknown remainder | **Fits.** A set edge whose remainder faults is already representable. |
| [REC D6][recd6]: eligibility needs incoming state, outgoing mechanisms and continuation contracts | K0+K3 must state all three for a set member. The count states the incoming registers and the returned RAX for the members it could decide. Address facts are not counted *([amended](protocol.md#amendments-after-the-follow-up))*. |
| AGENTS.md: never report a guessed result as verified | The readiness report would have to mark each such site as unproved. |
| Runtime ownership | No new owner. The miss uses core's existing control fault. The table is module-owned, like a bounded table. |

The conflict is one policy with two instances. It is the same decision
both drafts name. One instance has since been allowed as an experiment on
#153, for a load-only cell in the adjacent-load form. That is not
production acceptance. The general policy has not been answered, and
neither older passage has been amended
([record](forge.md#the-policy-texts-the-approval-touches)).

## Ranking of what survives

Correctness first, then cost and portability, as the protocol requires.

| | Preserves a legal replacement | Refusals removed at the anchors | Cost at run time | Cost in proofs | Portable |
| --- | --- | --- | --- | --- | --- |
| K0 | Only by refusing every program that has one | None | None | Grows with the prefix: 453 positions to the PE entry at `3c88` | The rule is. The shapes are x64 and MinGW. |
| K1 | As K0 | None | None | No precision gained. Slower in #153's harness. | As K0 |
| K2 | No | Debug: the cell proof. Release: none as written. | None | Removes the prefix proof for this shape | Yes. It is a comparison. |
| K0+K3 | Yes, inside the set | The same, plus the Release reloads and shapes with no rule today | A short search and eight register checks *(estimate, not measured)* | **Not established.** The register side is read for one helper. Address facts, per-site eligibility, discovery order and code growth are open. The per-site filter is new analysis. | Yes, with a mode in the key |
| K0+K4 | Yes, inside the set, which also holds block starts | As K0+K3 | A uniform state at every listed block start. Not measured. rev.ng's 3.20× against 2.25× compares two whole configurations and does not price it. | Larger than K0+K3, by argument: a listed block start is entered in the middle of a function, so facts that hold along the fall-through path are met with each listing site's state | Yes |
| K0+K5 | Yes, by construction | As K0+K3 | 2.48× to 3.40× against native, and output 51× the size of natively compiled code, in ElevatorII *(published, on SPEC)* | All caller facts lost | Cost varies by ISA |

K1 is dominated by K0: it changes no row.

**All three combinations preserve a legally replaced pointer**, each
inside what it compiles
*([corrected, D3](corrections.md#d-forge-facts-and-framing))*. As
published, the summary called K0+K3 "the only design studied" that does.
The table above never said so. What sets K0+K3 apart is narrower, and
part of it is not measured:

- **Observed.** Neither K0+K4 nor K0+K5 changes a row that a census site
  can exercise. No site in either build has an interior target, so their
  extra coverage has no consumer here.
- **By argument, not measured.** Each would cost Forge more than K0+K3:
  K0+K4 in mid-function entries, K0+K5 in every caller-derived fact. The
  only figures are published ones for other systems on other programs.
- **Not established.** What K0+K3 itself costs
  ([above](#what-a-checked-set-costs)).

So K0+K4 and K0+K5 are ranked below K0+K3 for calls on these two builds.
That leaves K0, K2 and K0+K3, and K0+K3 is not ranked on cost
*([amended](protocol.md#amendments-after-the-follow-up))*.

**Evidence that would change the ranking:**

| Evidence | Effect |
| --- | --- |
| A call site, in these builds or another workload, whose legal target is inside a function or is not a recorded entry | K0+K4's or K0+K5's extra rows gain a consumer, and "no census site can exercise it" stops holding. |
| A demonstration that no per-site filter can be defined independently of discovery order | K0+K3 falls to V8, and K0+K4 with it, since it filters the same way. K0+K5 needs no discovery and becomes the only combination left that preserves a replacement. |
| A measurement of the reads Forge would refuse at entries with no enumerated caller, against the facts a set weakens | It replaces the two "by argument" lines above with figures, in either direction. |
| Evidence that a member other than the initial target can occur at a cell site | K0+K3 gains its first preserved execution over K2. Without it, K0+K3 and K2 preserve the same executions at those sites. |
| A workload in which a legally replaced pointer is observed, or shown not to occur | It decides whether preserving a replacement is worth any of the three. Today there is one program-written callback cell per build and no observation. |
| A guest with fixed-width instructions | K0+K5's cost in decode starts falls to a linear sweep, and its rank on that guest is a separate question. |

## Limits

* Every combination is an analysis. None exists as code.
* ElevatorII, x86recomp and N64Recomp were read as documents. Their
  behavior on a miss is as their authors describe it.
* One estimate still reuses a published ratio: block starts, from 4.22
  instructions per block. It assumes the ratio transfers to two small C
  programs built by one toolchain. It may not. The estimate that reused
  ElevatorII's size ratio is withdrawn.
* The census has no C++ virtual call and one program-written callback
  cell per build, with one call through it. The rows R2 to R4 are argued,
  not observed on `qrencode`.
* The image-closed set rests on #153's reading of the archive. 42 Debug
  and 41 Release cells have no recorded value.

[lower]: ../../../../compiler/src/lift/lift.cpp#L815-L894
[tables-code]: ../../../../compiler/src/lift/lift.cpp#L764-L813
[ctx]: ../../../../compiler/src/lift/execution_context.cpp#L54-L67
[cell]: ../../../program-architecture.md#writable-local-pointer-cells
[frame]: ../../../program-architecture.md#frame-stores-during-recovery
[calls]: ../../../program-architecture.md#calls-returns-and-saved-registers
[regproofs]: ../../../program-architecture.md#register-and-flag-proofs
[rec52]: ../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid
[rec08]: ../../architecture-integration/int1b/capability-matrix.md#rec-08
[recd4]: ../../block-oriented-code-recovery.md#d4--control-flow-representation
[recd6]: ../../block-oriented-code-recovery.md#d6--translation-eligibility
[cpu44]: ../../guest-cpu-architecture.md#44-control-flow-code-recovery-and-executable-admission
[cpu7]: ../../guest-cpu-architecture.md#7-architectural-stress-tests
[ga-dims]: ../../../guest-architecture.md#independent-dimensions
[ga-addr]: ../../../guest-architecture.md#4-guest-addresses-and-data-model-integration
[s153-sets]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sets.tsv
[s153-cells]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/cells.tsv
[s153-summary]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/summary.tsv
[s153-timing]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/timing-observed.tsv
[x86-goals]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md#L28-L32
[x86-arena]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md#L135-L141
[x86-list]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md#L200-L202
[x86-x64]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md#L974-L978
[x86-zen]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md#L226-L229
[n64]: https://github.com/N64Recomp/N64Recomp/blob/598ce2080004a5672d604dceadbda436045307b7/README.md
[rev-isexec]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L430-L439
[rev-meta]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Support/MetaAddress.h#L554-L580
