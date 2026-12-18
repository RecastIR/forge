# Three ways to justify an indirect call, on the same evidence

[Decision](README.md) · [Application evidence](application.md) ·
[Criteria fixed first](protocol.md) · [Replay](replay.md)

Every figure below is *modelled* on the recorded graph unless it is
marked *measured*. No compiler ran. The model is calibrated against two
recorded figures and nothing else.

| | Per-site proof (today) | Shared static proofs | Site-local set with a checked remainder |
| --- | --- | --- | --- |
| What admits an edge | Every instruction that can run before the load leaves the cell intact | The same, with facts kept per location and reused | The storage and its initial contents are validated. The live value is compared at full width before the frame changes. |
| K1 wrong bodies in the control model | 0 | 0 | 0, by construction of the check |
| K2 pointer-store premises, Debug / Release cell family | 729 / 718 distinct | 729 / 718. Sharing discharges none. | 0 |
| K3 sites the model admits, of 37 / 36 | 0 / 0 | 0 / 0 | 37 / 36 |
| K4 visits, 16 demands, half shared, 1 late batch | 3,216 | 2,461 | 97 |
| K5 legitimate executions that would fault | None once proved | None once proved | Those where the live value is another valid target |
| K6 new machinery | None | A fact domain, summaries for every callee, alias and lifetime reasoning, invalidation | The check exists. New operand forms and fixtures. |
| Needs a maintainer decision | No | No | **Yes** |

## Current per-site proof

The [walk](../../../../compiler/src/lift/local_call.cpp#L63-L206) starts
at the load. For each predecessor it tests interference, then charges an
edge and a position. A function entry continues at every recorded caller
and rejects an unknown one. The PE entry rejects when TLS callbacks exist.
A call passes only with a declared read-only effect.
[Staging and publication](../../../../compiler/src/lift/recovery.cpp#L971-L1068)
test import ownership first, then the adjacent load, the replay limit,
loader writes and the relocated target, and only then run the walk. After
the graph settles, a changed origin discards the proof, records a refusal
for the site and counts one of eight replays.

[`obligations.py`](obligations.py) follows that order on the recorded
graph. It asserts the measured refusal, 24 positions and 23 edges at
`42a3`, and the recorded 282 positions and 318 edge visits through `main`.
It does not model three things the compiler also checks: a callee body
with deferred failures, the frame analysis budgets of 1,024 and 4,096,
and callback origins. Its refusal labels are its own. Alignment padding
that no recorded edge enters is left out, as a decoder that follows
control flow would leave it out.
[Per-site table](obligations.tsv) · [Totals](summary.tsv)

| Cell family | Debug | Release |
| --- | ---: | ---: |
| Sites, including the Release tail jump | 37 | 36 |
| A rule applies today | 37 | 0 |
| Model admits as written | 0 | 0 |
| Model's first refusal: unproved returning call effects | 28 | 31 |
| Model's first refusal: frame store through `MOV RBP, RSP` | 9 | 0 |
| Model's first refusal: unknown store destination | 0 | 5 |
| Prefix over 256 positions with the budget lifted | 37 | 36 |
| Prefix positions, smallest to largest | 452 – 1,016 | 410 – 892 |
| Pointer-store premises per site, smallest to largest | 317 – 729 | 319 – 718 |
| Rank correlation, prefix size against those premises | 0.94 | 0.95 |

Only the Debug `3c88` refusal is measured. Release rows apply the Debug
rule hypothetically. Correlations include the one `stUserMathErr` site per
build. The premise counts take six or seven distinct values, set by which
callee cones lie in each site's loop.

**A larger budget buys nothing here.** Lifting it exposes the premises
below, counted as distinct positions over the family.

| Tag | Meaning | Debug | Release |
| --- | --- | ---: | ---: |
| G0 | Decided by a structural rule the walk has | 1,071 | 1,044 |
| G1 | Structural, outside the forms the walk accepts | 1,325 | 89 |
| S0 | Service with a declared read-only effect | 19 | 6 |
| S1 | Catalogued service without that declaration, 28 names | 266 | 292 |
| S2 | Service outside the catalogue, 30 names | 158 | 153 |
| C | Guest call: its whole cone must be clean | 804 | 688 |
| R | Indirect call that is another site's proof | 16 | 25 |
| U | Indirect call whose candidate the census does not derive | 1 | 1 |
| A | Store through a computed pointer or of unknown extent | 729 | 718 |
| W | Store that overlaps the cell | 0 | 0 |

S1 and S2 include calls to `exit` that never return. Nothing writes the
cell. The proof still has to show that 729 stores through pointers never
do. That is a memory-safety theorem about the program and its C runtime.
Every application would need its own.

## Shared static proofs

Sharing keeps one fact per location and position: *the cell is intact on
every path to here*. Sites then look up the fact at their load. As the
protocol defines it, the facts rest on the same premises as the per-site
proof. So identical verdicts are a consequence of the definition, not a
finding.

**What sharing could save.** The family overlaps heavily.

| | Debug | Release |
| --- | ---: | ---: |
| Prefix positions summed over sites | 21,872 | 18,575 |
| Distinct prefix positions | 1,218 | 1,037 |
| Tagged premises summed over sites | 96,624 | 69,144 |
| Distinct tagged premises | 4,389 | 3,016 |

The ratio of 18 is an upper bound on reuse. No shared strategy ran on the
application graph, and the ratio charges no construction or
invalidation. The [synthetic sweep](#repeated-work) charges both and
reaches 2× only when nearly the whole prefix is shared.

**What it cannot save.** Every distinct premise is still owed once.

**What it would add over today's walk.** Today's walk refuses every guest
call. A summary that proved a callee's cone clean would let it cross one.
That is new precision, and any sound version of the per-site proof needs
it too. It was not modelled. The premises it must discharge are the same
729.

**What a sound version must handle.**

| Hazard | Requirement | In the control model |
| --- | --- | --- |
| Aliasing | A pointer store must be shown disjoint, or the fact dies. | Pointer stores refuse |
| Allocation lifetime | A fact about an address must not outlive the object there. | A fact that survives reuse of the address is wrong in 630 cases |
| Recursion and loops | A loop's fact depends on itself: assume, then confirm. | The sweep graph has one loop. Not in the control machine. |
| Late callers | A new origin invalidates facts downstream. Publish after the graph settles. | A verdict kept from the first path is wrong in 8,164 cases |
| Circular reasoning | A site's continuation must not prove its own edge. 16 Debug and 25 Release premises are other indirect sites. | Not modelled |

## Site-local sets with a checked remainder

### Forge already ships three

Each quotation is from the
[architecture document](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables).

* **Counted and sentinel tables.** The call "reads the current slot
  through checked guest memory and dispatches on its full guest VA". The
  live header selects the traversal, so the contract expects the table to
  change.
* **Persistent-cursor walk.** The cursor is a writable cell with one
  exact relocation. "Its relocated initial value selects the array that
  recovery inspects". "A callee can therefore change the cursor or any
  slot through an alias. Later loads see those writes". "An unadmitted
  value, including one that matches only after truncation, raises a
  control fault". "The array can live in non-shared writable data or in an
  immutable section."
* **[CRT initializer table](../../../program-architecture.md#crt-initializer-table-reachability).**
  "The table can be writable. Its initial contents establish the set of
  guest entry RVAs admitted at that site."

None proves that the storage keeps its values. Each lets the program run
and faults if the live value falls outside what recovery inspected. Every
execution that continues past the check took an admitted target, so
facts derived from the edge hold wherever execution continues.

### Where the analogy is weaker

* The table rules recognise a multi-instruction loop and recheck its
  incoming edges. A cell call is the generic function-pointer global.
* The cursor cell is rewritten by the recognised loop itself, and every
  slot address is range-checked. Nothing in the image rewrites the cell.
* The reverse table walk requires an immutable base.
* The guarded pointer chain at startup is admitted only when "both
  pointer fields occupy read-only, non-executable image data".
* A constructor or destructor fault lands at startup or exit. A cell
  fault would land mid-run.
* The [cell contract](../../../program-architecture.md#writable-local-pointer-cells)
  says of the same check: "This check cannot supply missing recovery
  evidence." It sits beside the table contracts. The difference was
  chosen, not overlooked.

### What accepted policy says

The [recovery architecture](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)
reads: "Existing bounded indirect proofs and terminal outcomes can satisfy
their own contracts. This investigation adds no dispatcher, interpreter,
JIT, speculation or trap-based substitute for a missing destination."

Its [failure policy](../../block-oriented-code-recovery.md#83-failure-scope)
blocks execution past a non-exhaustive set "unless an already-qualified
policy covers the remainder".
[REC-08](../../architecture-integration/int1b/capability-matrix.md#rec-08)
lists "Finite sound target set" as a prerequisite and "computed
function-pointer targets" as an exclusion.

Two readings are open. On one, a validated cell with a checked target is
a new bounded proof with a terminal outcome, like the tables. On the
other, the fault is a trap standing in for a destination recovery could
not exclude. The same sentence covers the dispatcher an image-wide set
would need. This study does not choose between the readings.

### What establishes a complete set

| Source | Complete? |
| --- | --- |
| Immutable storage with exact relocations: an import slot the loader publishes read-only, a table in `.rdata` | Yes |
| A preservation proof over the whole prefix | Yes, at the cost above |
| The initial contents of writable storage | No |
| A live check | No. It detects the remainder. It does not shrink it. |
| No store, no address formation and no pointer to the cell anywhere in the image | No. It narrows the remainder to stores through pointers computed from something else. |

Neither an initializer nor a live check closes an unknown remainder. The
last row is what makes the initial value a well-founded candidate. Both
uses of the cell family meet it. `stUserMathErr` does not.
[Cell table](cells.tsv)

### Two sizes of set

| | Site-closed | Image-closed |
| --- | --- | --- |
| Members | The validated initial contents of the storage the site reads | Every code address the image names: relocated cells, RIP-relative address formation, the PE entry, TLS callbacks. Import addresses in addition. |
| Size here | 1 for the cell. 8 and 4 for the two tables. | 32 guest addresses per build named by this evidence, at most 74 and 73, plus 69 imports. The archive records no value for 42 and 41 relocated cells. |
| Known candidates outside it | None, by construction | None among the 37 and 35 cell uses. Table rows are built from the slots they test. |
| Sites without any derived candidate | 8 and 8 | 8 and 8 |
| Emission | The existing per-site comparison | A general guest-address dispatcher |

[Per-shape membership](targets.tsv) · [Set composition](sets.tsv)

An image-closed set also makes every member a possible callee of every
site, which breaks proofs that enumerate callers, such as
[frame analysis](../../../program-architecture.md#frame-stores-during-recovery).
No site in either build needs it. **Insufficient evidence** to pursue it.

### Controls

[`controls.py`](controls.py) runs one call through an eight-byte cell with
up to two incoming paths of up to two operations each, plus an
independent origin with any value. Recovery sees only each operation's
static class. [Named controls](named-controls.tsv) · [Tallies](controls.tsv)

**Read these as a specification check.** A strategy that compares the
live value before the frame changes cannot continue elsewhere. A verdict
taken on the settled graph cannot depend on discovery order. The shared
proof caches a pure function of the per-site proof. So the zeros for the
studied strategies follow from their definitions. The 296,037 cases
reduce to 17 live values at the call. What the machine does show is which
single defect removes each property, and which executions fault.

| Variant | Refused | Exact | Faults | Wrong body | Order-dependent |
| --- | ---: | ---: | ---: | ---: | ---: |
| Per-site, shared | 295,686 | 351 | 0 | 0 | 0 |
| Site-closed | 0 | 54,281 | 241,756 | 0 | 0 |
| Image-closed | 0 | 172,853 | 123,184 | 0 | 0 |
| Early verdict, check kept | 295,686 | 11,505 | 8,164 | 0 | 19,318 |
| Early verdict, no check | 295,686 | 11,505 | 0 | 8,164 | 19,318 |
| Address-keyed fact, no check | 294,084 | 1,323 | 0 | 630 | 0 |
| Site-closed, no check | 0 | 54,281 | 0 | 241,756 | 0 |
| Site-closed, 32-bit check | 0 | 54,281 | 230,595 | 11,161 | 0 |
| Site-closed, frame change first | 0 | 54,281 | 0 | 241,756 | 0 |

The fourth and fifth rows carry the point. With the check, an unsound
proof costs faults. Without it, the same proof runs wrong bodies. The
check decides safety. The proof decides whether the check can fire.

*Exact* means the same body the guest reaches. *Faithful fault* means the
guest faults too. *Spurious fault* means the guest would have reached a
real function and the translation raises a control fault instead, before
the frame changes. *Unsupported transfer* is the same for a target inside
a body. *Refused* means no program is produced.

| Control | Guest does | Per-site and shared | Site-closed | Image-closed |
| --- | --- | --- | --- | --- |
| Provable positive | Calls the entry | Exact | Exact | Exact |
| Partial overwrite, low byte | Jumps mid-body | Refused | Unsupported transfer | Unsupported transfer |
| Partial overwrite, low dword | Calls another entry | Refused | Spurious fault | Exact |
| High 32 bits differ only | Faults | Refused | Faithful fault | Faithful fault |
| Null cell | Faults | Refused | Faithful fault | Faithful fault |
| Unknown callee, cell untouched | Calls the entry | Refused | Exact | Exact |
| Unknown callee writes another entry | Calls it | Refused | Spurious fault | Exact |
| Pointer store of a mid-body address | Jumps mid-body | Refused | Unsupported transfer | Unsupported transfer |
| Same-address allocation reuse | Calls the new value | Refused | Spurious fault | Exact |
| Independent origin, same value | Calls the entry | Refused | Exact | Exact |
| Independent origin, another entry | Calls it | Refused | Spurious fault | Exact |
| Late conflicting path | Calls the other entry | Refused | Spurious fault | Exact |
| **Valid alternate target** | Calls it | Refused | **Spurious fault** | Exact |
| Alternate target is an import | Calls the service | Refused | Spurious fault | Exact |
| **Incomplete target set**: an entry whose address the image never names | Calls it | Refused | **Spurious fault** | **Spurious fault** |
| Exhausted budget | Calls the entry | Refused | Exact | Exact |
| Ten late edges against the eight-replay limit | Calls the entry | Refused | Exact | Exact |

Six of these rows end with the same live value and so give the finite
sets the same outcome. They differ in what the proof sees. Import
precedence, protected returns and facts that depend on the edge under
review are not in the machine. Production tests ownership before the
local rule runs, and nothing proposed here touches that order.

**What changes for the guest.** Under a site-closed set, a program that
legitimately stores another function in the cell runs until that call and
then takes a control fault. Today it does not compile. A program that
never changes the cell runs the same body Windows would. Discovery order
cannot matter: nothing is walked.

## Repeated work

[`scale.py`](scale.py) varies one dimension at a time on a graph where
every position is clean, so all strategies answer alike. Path length is
48. Position plus edge visits, charging construction, the walk that finds
what a late edge invalidates, and revalidation: [counts](scale.tsv)

| Varied | Value | Per-site | Shared | Finite set | Per-site ÷ shared |
| --- | --- | ---: | ---: | ---: | ---: |
| Demands | 1 | 201 | 301 | 7 | 0.7 |
| | 4 | 804 | 733 | 25 | 1.1 |
| | 16 | 3,216 | 2,461 | 97 | 1.3 |
| | 64 | 12,864 | 9,373 | 385 | 1.4 |
| Shared positions of 48 | 1 | 1,624 | 1,609 | 97 | 1.0 |
| | 24 | 3,216 | 2,461 | 97 | 1.3 |
| | 47 | 3,216 | 395 | 97 | 8.1 |
| Late-edge batches | 0 | 1,536 | 841 | 49 | 1.8 |
| | 1 | 3,216 | 2,461 | 97 | 1.3 |
| | 8 | 19,008 | 13,857 | 433 | 1.4 |

Sharing reaches the 2× threshold only at near-complete overlap. With one
demand it costs more. Late edges erode it, because finding what to
invalidate is a walk of its own.

Three caveats. At one shared position the late edge lands in a single
private chain, so the per-site strategy rechecks one site and not 16.
Both proof strategies re-walk after every batch. Production proves at
staging and once more at settle. The graph is clean by design, so the
sweep compares cost and cannot compare answers.

A [timing observation](timing-observed.tsv) on one machine: at half
overlap the shared model took two to three times as long as the per-site
walk, because each fact costs bookkeeping. It was faster only at 47 of 48
shared. Peak traced memory was 12 to 213 KiB per-site, 14 to 281 KiB
shared and under 10 KiB for the finite set. These are timings of a Python
model. They say nothing about compiler speed.

## Application progress

| Stage | Per-site, today | Site-closed, if approved |
| --- | --- | --- |
| Structural candidates, cell family | 37 / 36 | 37 / 36 |
| Rule applies | 37 / 0 | 37 / 0 until the Release forms exist |
| Staged bindings, *measured* | `3c88` refused before staging. `strchr`: five per build. | Not measured |
| Model admits | 0 / 0 | 37 / 36 |
| Published edges | 0 | 0 |
| Guest executions | 0 | 0 |

**Next frontier, inferred.** `__acrt_iob_func` is one function that calls
the catalogued `__iob_func`. After 32 of 37 Debug and 30 of 35 Release
cell calls, the next call is the guest's own `fprintf`. Behind it lie 49
functions and 31 call sites of services outside the catalogue, led by
`fputc`. The first refusal would probably move there. At `3c88` that path
prints an error and exits.

**Transfer.** The same reasoning covers `2d85` in Release, a held-register
use selected by lowest RVA, because nothing depends on the operand form.
It does not transfer to `stUserMathErr`, which fails validation.

## Cost

| Existing piece at the study base | Lines |
| --- | ---: |
| [`local_call.cpp`](../../../../compiler/src/lift/local_call.cpp), the walk | 219 |
| [`frame_store.cpp`](../../../../compiler/src/lift/frame_store.cpp), frame stores for the walk | 445 |
| [`guarded_call.cpp`](../../../../compiler/src/lift/guarded_call.cpp) | 241 |
| [`initializer_table.cpp`](../../../../compiler/src/lift/initializer_table.cpp) | 303 |
| [`test_local_call.py`](../../../../tests/integration/test_local_call.py) | 629 |

* **Site-closed cell.** Reuses candidate validation, staging and the live
  check. Adds an image scan for stores and address formation. The walk
  and its frame analysis stop gating this shape. New work for Release:
  the memory-call, held-register and tail-jump forms. New fixtures for a
  changed cell.
* **Shared proofs.** A fact store with an owner and a revision, effect
  summaries for 28 + 30 services and every guest callee, alias and
  lifetime reasoning, and invalidation by component. Larger than anything
  in the table, with the 729 premises still to discharge.
* **Image-closed set.** A dispatcher and a revalidation of every proof
  that depends on callers.

## Predictions and departures

| Prediction | Outcome |
| --- | --- |
| P1. Program-specific premises rise with prefix size | Held. Rank correlation 0.94 and 0.95. |
| P2. Sharing lowers visits and discharges nothing new | Lower visits held at heavy overlap only. "Nothing new" follows from the definition. |
| P3. An image-closed set needs no program-specific premise | Held, and so does the smaller site-closed set. |
| P4. Other blockers remain with identity granted | Held. [List](application.md#what-still-blocks-the-application). |

[Departures from the protocol](protocol.md#departures-recorded-after-measurement)
are recorded there. The largest: the strategy this study favours was added
after the criteria were fixed.

## Agreement with the other drafts

[#151](https://github.com/RecastIR/forge/pull/151) answers the same brief.
I read its models only after the first tables here were committed.

| Point | #151 | This study |
| --- | --- | --- |
| Census partition | 134 and 126 | The same. Its "other register" class is split in three here. |
| Debug intra-function prefixes | 6,070 positions, 6,920 edges, 18 of 37 over a cap | Identical when the walk stops at the function boundary |
| Release intra-function prefixes | 6,801 and 7,899, 22 of 35 over a cap | Identical. An earlier version here read 21 higher: it counted padding rows that no edge enters as predecessors. |
| Scope of the prefix | Within one function | Through every caller to the PE entry, as production walks |
| Sharing | Adds no precision | Agreed, as defined |
| Release reloads | Revise the evidence accepted, per site | Agreed on the reasoning. Labelled as retaining the strategy here. |
| Debug cells | Retain the per-site decision | **Disagree.** The requirement, not the mechanism, is what fails to scale. |
| Fault as policy | Needs an explicit decision | Agreed. Evaluated here and recommended conditionally. |

[#152](https://github.com/RecastIR/forge/pull/152) opened at 01:52 UTC on
2026-12-18. The first [reload table](reloads.tsv) was committed 38 minutes
later without knowledge of it. I have read only its description. It
reports 13 of 13 saved `_stricmp` identities surviving in its caller
model. The reload table reaches the same count from reaching definitions
on the recorded graph. Its description counts 175 entries across the
three switches of Release `main` and 12 destinations at `178e9`. The
[switch table](switches.tsv) here agrees: 119 + 42 + 14 entries, 12
destinations.
