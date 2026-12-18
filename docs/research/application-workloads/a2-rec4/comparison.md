# What does sharing buy?

[Decision](README.md) · [Application evidence](application.md) · [Raw work](work.tsv) ·
[Timing and allocations](timing.tsv) · [Replay](replay.md)

## Alternatives on the same inputs

The [protocol](protocol.md) predates the experiments. P/E denotes positions
and incoming edge occurrences, respectively. Compare the answers
first. Then require at least a factor of two in position plus edge visits,
including construction and revalidation, for a substantial work gain.
Keep precision separate. Finding more initial addresses or failing faster
does not discharge a missing obligation.

| Approach | What it can remove | New requirements and cost |
| --- | --- | --- |
| Current local proof, including a larger hypothetical budget | Reuses existing decoded inputs, effects and within-query frame facts. More visits can settle long known prefixes. | Per-site traversal and precise first-failure diagnostics. Even unlimited visits cannot supply an absent effect, root, register producer or lifetime. |
| Per-site saved-slot demand | A dominating full definition kills earlier contents. No parser or string-specific proof needed for the spill. | One typed reaching IAT identity, register aliases, activation, exact bytes, frame and service checks, late-edge recheck. Ordinary binder and lowering remain authoritative. |
| Shared location facts | Avoid recomputing repeated prefixes, potentially across many readers on the same graph. | Own the snapshot, proof dependencies, must-alias updates, sufficient absence facts, witnesses, limits, invalidation and replay. False positive or stale proof is a veto. Adds no precision given equal inputs. |
| Complete finite AOT set | Can admit several legal full definitions without proving one invariant value. | Establish exhaustive membership, ownership and admissibility for every alternative. Compose all returning effects and retain fault and terminal paths. More targets increase graph and revalidation work. |

[Model](model.py) and [driver](compare.py) ask the same question in every
mode. Given one location and one immutable predecessor graph, does **every**
reaching definition yield a known, nonempty set? A known disjoint store
preserves it. An exact full write with proved source replaces it. A partial
write, uncertain alias, unknown call or missing origin leaves an open
remainder. For the benchmark any open answer collapses to unknown. A richer
diagnostic could retain the known alternatives as partial evidence.

* `fresh` walks back for each demand. `shared` builds results during the
  same traversal and retains up to 256 point facts per group. On a closed
  singleton every visited point has a nonempty subset of that singleton,
  because each point must be grounded. Store the full query cost as an
  upper bound on each subquery. Cache only the witness chain for an open
  result. Never distribute a multi-target union to its inputs.
* A hit charges the cached bound against both **logical** 256 limits.
  An overestimate can double-count overlapping slices. In that case
  pay for a fresh walk before refusing. `last` stores only the preceding
  demand for a chain. Normally flush on every revision. `checked` permits
  one result across a strict extension only after comparing the entire
  old point, predecessor and definition map in the same stipulated scope.
  Charge that comparison. Always start final validation cold.
* [Grounding](controls.py) rejects a cycle without definitions, even on
  a second arm of a good join. A grounded loop is allowed to carry an
  unchanged fact. In recursive code, admit a continuation only from an
  independently supported RET and prove effects on **all** returning
  paths. A recursive assertion cannot certify its own effects. A general
  interprocedural implementation would need a bounded fixed point over
  such components, including unknown joins, or conservatively stop there.

These are models of the proof question at a load. [Production Prefix](../../../../compiler/src/lift/local_call.cpp#L63-L206)
checks the incoming instruction before enqueueing it. The paired model
visits an explicit barrier point instead. A separate [calibrated replay](application.md#how-16-predecessors-became-31)
uses the production charging order. For Release, supply the *same* extra
domain to every mode after independently grounding the effect sequence.
The current recognizer cannot ask this question at the reload.

## How much work is actually shared?

First take full recorded intrabody prefixes, regardless of effects and
limits. Follow both branch arms, count duplicate table edges, allow calls
to resume except a known exit thunk and stop at the recorded boundary.
[Grouping](application.py) unions points only within one body.

| Family | Sites / bodies | Summed positions / edges | Union positions / edges | Over either cap | Contains another cell use or a prior iteration |
| --- | ---: | ---: | ---: | ---: | ---: |
| Debug cell | 37 / 10 | 6,070 / 6,920 | 882 / 1,091 | 18 | 9 |
| of which `main` | 16 / 1 | 4,826 / 5,567 | 393 / 572 | 16 | 5 |
| Release cell | 35 / 7 | 6,801 / 7,899 | 726 / 937 | 22 | 13 |
| of which `main` | 22 / 1 | 6,039 / 7,028 | 413 / 596 | 22 | 11 |

Four Release bodies have an escaping or unresolved frontier. The full
prefixes include diagnostic continuations and even `3910` on its own
Debug loop. They show the attraction of sharing and the danger of using
a continuation to establish its own edge. For a memory CALL split its
read point from the effects of the call. Two R13 consumers ask about the
same earlier load. Never substitute a fresh cell read at the consumer.

Now stop at actual gaps in the **model**. Grant the eleven separate
[frame probes](../a2-rec3/frame-stores.md#which-stores-were-proved) at
this pin, checked pushes, disjoint fixed dword MOVs and qualified
`atoi` / `_stricmp` effects where identified. Leave other writes and
services opaque. Keep body entry open pending caller and TLS evidence.
Each saved-chain case assumes a fresh activation and the corresponding
effects from [the induction](application.md#release--where-the-value-comes-from).
A gap withholds them all. An ask beyond a refusal is a comparison input.

| Case | Asks / closed | Fresh P/E | Repeated P/E in fresh | Shared P/E | Peak facts / invalidated | Last-only P/E |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Debug cell | 37 / 0 | 568/695 | 153/149 | 427/546 | 254/0 | 568/695 |
| Release cell | 35 / 0 | 286/388 | 51/48 | 243/340 | 130/0 | 281/382 |
| Saved, gap | 13 / 0 | 91/78 | 0/0 | 91/78 | 91/0 | 91/78 |
| Saved, fixed graph twice | 26 / 26 | 1,326/1,300 | 1,233/1,208 | 210/184 | 93/93 | 210/184 |
| Saved, growing then rechecked | 26 / 26 | 1,326/1,300 | 1,233/1,208 | 768/742 | 93/663 | 768/742 |
| Saved, growing discovery only | 13 / 13 | 663/650 | 570/558 | 663/650 | 93/570 | 663/650 |

All modes agreed. Repeated counts include revisits across revisions in
one group, so even they overstate usable redundancy. Shared visits fall
from 1,263 to 973 and 674 to 583 on the two cell families. The optimistic
fixed Release graph yields 2,626 → 394 (6.66×), even with cold validation.
One retained answer suffices. Inserting each demand's new prefix as a
separate revision gives 2,626 → 1,510 (1.74×). Discovery alone gives **no**
savings. Checking all old inputs saves recomputation but costs 1,325 visits
for discovery and 1,522 including validation. The 12 validated prior
results do not pay for themselves in visits.

### What changed during the study?

1. **Repeated frame work looked promising.** The [earlier observer](../a2-rec3/frame-replay.md#inspect-the-work-without-changing-discovery)
   recorded 37 failed local proofs per pass. Thirty requested frame work,
   35 store checks had five hits, and 13 classified `42a8`. Frame work
   totaled 2,575 positions / 4,376 edges per pass. A same-snapshot batch
   of eleven settled store probes really did cost only 343/695 total.
   However, the replay restricted to those eleven known store addresses
   reaches `42a3` only eight times among the sixteen `main` queries.
   In the recorded predecessor order, additionally granting `4350` the
   same dword interval as `3bb4` (`[E−72,E−68)`) gives 13. This is a
   sensitivity test. The earlier observer remains authoritative for the
   actual verdicts.
   Those exposures split into five `42a8` collection graphs with multiplicities
   8, 2, 1, 1, 1. Even free reuse of an identical local slice gives
   2,423 → 1,740 collection visits, or 1,755 → 897 in reverse enqueue
   order. This excludes propagation, return search and context validation.
2. **A settled graph favored sharing.** We added `last`, growing revisions,
   checked extension and a discovery-only cut because failing callers
   may never reach validation. The simple nested synthetic chain below
   distinguishes a single preceding answer from common ancestors on
   separate branches. No sampling or threshold was changed.
3. **Check the real phase boundaries.** [Historical replay](historical.py)
   matched the order and all 663 edge events of the [corrected #129 trace][trace],
   including the extra CALL-to-load edge per demand, stores, producers,
   91 service crossings and 13 provisional bindings. The 93 distinct PC
   pairs become **105** distinct phase-sensitive transitions (13 register,
   91 memory, one source). The trace has 663 states and 663 edges, no saved
   rechecks, and up to 4,864 bytes of [payload plus scratch][payload].
   F1 activated depth tracking once at 208 decoded steps, with 426 states
   and 557 evaluated edges, zero losses. Holding this shared cost fixed,
   charging each distinct phase transition only one state and one edge
   gives `(1,326 + 983) / (210 + 983) = 1.94×`.
   This is an optimistic sensitivity for reusing **that** walk, with
   unit weights and free invalidation. A different transfer algorithm
   could change both terms. The two costs come from the historical arm.
   No timing or publication on #150 follows.

## Construction, memory and elapsed time

[Work ledger](work.tsv) counts every graph lookup and inspected incoming
occurrence, including duplicate edges, cache hits, unsuccessful attempts,
old-map checks and rechecks. A repeated edge uses destination, input ordinal
and source. `visits` is P + E. `charged` adds each parent link retraced to
cache a negative witness and two record operations per result built (install
and retirement, including replacement, invalidation or final release).
These extra debits test sensitivity, with no assumption of equal CPU cost.
`peak` counts live memo entries. `invalidated` counts discarded entries at
revision boundaries, `replaced` counts within-snapshot replacements.
`rechecks` counts demands seen in an earlier epoch. No application benchmark
needed a budget fallback. The overlap control did.

| Case | Charged fresh / shared / last | Common input P+E per schedule | Median µs with rebuild, same order | Query-only peak Python bytes, same order |
| --- | ---: | ---: | ---: | ---: |
| Debug cell | 1,263 / 2,124 / 1,337 | 1,973 | 456.0 / 519.2 / 494.9 | 13,648 / 33,688 / 14,048 |
| Release cell | 674 / 1,238 / 733 | 1,729 | 360.3 / 382.4 / 367.6 | 5,568 / 12,408 / 5,968 |
| Saved gap | 169 / 429 / 195 | 187 | 56.6 / 76.9 / 62.6 | 2,592 / 11,144 / 2,992 |
| Saved fixed | 2,626 / 766 / 446 | 374 | 442.6 / 154.3 / 140.0 | 13,152 / 14,872 / 4,032 |
| Saved growing | 2,626 / 3,022 / 1,562 | 1,500 | 589.1 / 535.3 / 459.3 | 13,152 / 23,800 / 13,240 |
| Saved discovery | 1,313 / 2,639 / 1,339 | 1,313 | 377.4 / 455.5 / 381.4 | 13,152 / 23,800 / 13,240 |

Adding a common scan of each graph to charged work leaves the same
qualitative result. Fixed fresh / last becomes 3,000 / 820. Growing becomes
4,126 / 3,062. `checked` spends 1,574 charged units on growing and 1,351
on discovery, with rebuild medians 412.9 and 318.8 µs. Scanning contiguous
prior inputs can be faster in Python than rediscovering them through a
worklist even with more visits. A faster model run cannot justify assuming
that production changes are append-only.

[Timings](timing.tsv) give min, median and max over eight trials, reversing
mode order on alternate trials. Each saved-chain sample averages five runs,
others one. `query` includes walker setup, misses, memo creation and disposal,
invalidation and any revalidation. `rebuild` also reconstructs and checks
the immutable graph at every epoch. Both exclude parsing, deriving common
inputs and effects, independent oracle checks, repetition instrumentation
and output retention. `tracemalloc` measures one separate run after collection.
It excludes pre-existing input storage, native allocator overhead outside
Python tracking, compiler scratch and process RSS. Compare medians only
within a row. This is no end-to-end compiler benchmark.

### Independent variations

Each of 1, 4, 13 and 37 loads has 64 predecessor positions, with 0, 32 or
64 common. At each of 0, 1, 8 or 9 late batches add one equal-definition
arm to the first demand, flush, then recheck all demands. These are harmless
changes, **zero lost proofs**. All 48 factorial cases are retained.

| Demands / common / batches | Fresh visits | Shared visits | Shared charged | Peak / invalidated | Rechecks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 / 64 / 0 | 129 | 129 | 259 | 65 / 0 | 0 |
| 13 / 0 / 0 | 1,677 | 1,677 | 2,189 | 256 / 0 | 0 |
| 13 / 32 / 0 | 1,677 | 933 | 1,445 | 256 / 0 | 0 |
| 13 / 64 / 0 | 1,677 | 165 | 319 | 77 / 0 | 0 |
| 13 / 64 / 1 | 3,356 | 332 | 642 | 78 / 77 | 13 |
| 13 / 64 / 8 | 15,165 | 1,557 | 3,015 | 85 / 644 | 104 |
| 13 / 64 / 9 | 16,860 | 1,740 | 3,370 | 86 / 729 | 117 |
| 37 / 64 / 9 | 47,820 | 2,460 | 4,570 | 110 / 945 | 333 |

Shared work meets 2× in 12/48 cases on visits, 8/48 with record charges,
also 8/48 with a common input scan. The 13-demand rebuild medians without
sharing rise from 405.9 to 473.5 µs for a full cache. With all 64 common
they fall from 238.1 to 62.8 µs. One remembered sibling never helps here.
On a separate 65-point chain with 13 nested demands spaced five apart,
visits go from 897 to 141 for either cache. One answer costs 167 charged
units versus 271 for all points. This supports reusing a stable chain,
without evidence that the real caller reaches that stage.

### When a longer chain runs out of proof budget

The observed spacing gives a useful extrapolation. Demand i, starting
at 1, requires `7i + 2` positions. For n successful demands in one fixed
graph, fresh work totals `7n² + 10n` visits. Remembering the preceding
answer reduces that to `15n + 2`. Across separately checked revisions
this reduction can disappear. Unrelated prefixes with a fixed budget
instead cost at most a bounded walk each, repeated on each retry.

The [37-demand synthetic extension](replay.md#longer-chain) stops after
36 successes. The last success needs 254 positions. Demand 37 would need
261. All three modes refuse it, including a fresh fallback on both cache
hits. Visits are 9,946 fresh and 1,071 with either cache, counting the
failed attempt. This is a concrete limit on scaling by memoization alone.
Treating a hit as a new one-step proof would silently relax the evidence
budget. The real application has only thirteen reloads here.

## What may be published?

Keep [D1–D11](../../block-oriented-code-recovery.md#10-decision-recommendations-d1d11).
Bind a fact to the image and instruction versions, view and root set,
entry and return evidence, direction and phase, register or exact byte
interval, activation or live allocation, backing and offset, loader,
binding and service versions. Include absence of other aliases, entries,
writers and incoming edges. A same-sized replacement predecessor, new
caller, independent callback, recursion, returned continuation, restored
branch, permission change or same-VA reuse can invalidate evidence without
changing the load. Distinct guest addresses alone need not imply distinct
backing. The model stipulates those inputs. A production owner must prove
them and bound storage. No cache is shared with BUILD or later group analysis.

Stage only an independently justified target. [Return discovery and recheck](../../../../compiler/src/lift/recovery.cpp#L1458-L1479)
run before partition. [Attempt validation](../../../../compiler/src/lift/recovery.cpp#L1040-L1068)
also checks callback origins on partial results. Drop provisional targets
and derived returns and caller inputs on loss, block that site, and rerun.
After eight lost local proofs refuse further candidates. Keep the separate
caller-input retry policy. Only a settled attempt may notify binding
observers. Diagnostic continuations confer no authority. The offline model
compares decisions, without reproducing the compiler's full error ordering.

## Would finite dispatch remove the need for preservation?

**Sometimes.** If two disjoint paths store A and B under proved full-width
definitions and every other reaching writer is excluded or confined to
that set, the value need not be constant. Each target needs independent
code, entry, return, effect and eligibility evidence. Mixed guest and IAT
values cannot use a guest switch. Any unknown remainder keeps the site open.
Enumerating all 321 / 250 recorded function starts still lacks an argument
that every guest value must be one of them. Inferred leaves, other entry
origins, imports and unresolved or partial writes all matter.

The [bounded table forms](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables)
already own precise cursor and range proofs, validated slot initialization
and targets, late-input checks, 1,024 entries per list and 4,096 per caller,
including duplicates. Respect their specific empty, NULL, terminator and
range rules. A live slot may change. The existing table policy can fault
on a live value outside the admitted set. A writable scalar has no such
table contract. Only the full-width checked **loaded** value is relevant.
A write after a register load cannot replace it retroactively.

[Counterexample](controls.py) uses two legal synthetic callees A and B.
An initial A followed by a permitted replacement with B should call B.
A singleton guard produces a new `FORGE_RT_FAULT_CONTROL` instead. A switch
over A and B handles this example but still fails closure with an unknown
writer. Adopting the table fault policy for an unproved scalar or treating
unlisted values as impossible requires maintainer approval. The initial
Debug pointer and Release IAT contents provide no such permission.

Preserve [call lowering](../../../../compiler/src/lift/lift.cpp#L813-L886)
and [return protection](../../../../compiler/src/lift/memory.cpp#L236-L270).
Keep original checked loads and stores in order, including initialization,
permissions, alignment and earlier faults. For a register import, also read
the expected slot through checked memory. Compare all 64 live bits against
that value or the selected guest base plus eligible RVA before reserving
the frame, writing the return slot or changing RSP. Validate shadow space,
push one protected continuation and invoke only the proved target. On a
normal return check RSP, mark and return VA, pop and check nonvolatiles
before resuming. Faults and terminal outcomes have no normal continuation.

[trace]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/trace.json
[payload]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/cost.md
