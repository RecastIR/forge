# A2.REC.2b.1a · Saved-import frame costs and native readiness

**The maintainer accepted and closed F1 on December 13, 2026.**
The [watchdog investigation](../watchdog-investigation/README.md) is
complete and accepted. F2 remains open for native qualification.

The [Release differential
timeout and producer receipts](differential/README.md) stopped local
qualification before the fresh aggregate campaign. The [focused timing
investigation](diagnosis.md) and [reproduction guide](reproduce.md)
describe the separate diagnostic observations.

This follow-up preserves the [original investigation](../README.md), including
its failed aggregate runs. It compares integrated `827e96d753a96bbbc25a75735c802431c7b38947`,
reviewed `3e6105148dd437e97d2b4304b1b361899e0b2557`
(production `b03f906a72a9ff3a88a61bc03363995ef9c6e0f7`) and corrected
`fd30bef63792dcf47bac99bc71c45b9edc634d2d` (tree
`2f30355dde05fbf598daf13397f07d9edb88ea80`). Before editing, the branch
and PR #129 matched the reviewed revision. The test merge
`8879cc2dbff69d4d0674c08116b721a3a411f6b8` had the reviewed tree on
that base.

## F1 · Defer the existing depth calculation

A full scan of the register table for RSP on every PE-entry function
and a transfer on ordinary decoded steps were unnecessary when the
direct import walk never saw a reload. The direct walk now passes the
decoder's actual RSP ID to discovery at its existing fallback. The
callback is synchronous. It cannot grant a binding. The same saved walk
restarts at the CALL with its own limits, even for a rejected narrow
load. No new addressing mode or stack transfer is recognized.

* The first demand seeds depth zero at the entry. A local bit vector
  distinguishes unseen instructions from unknown depth. An iterative
  worklist visits the admitted prefix, including ordinary sequential
  steps inside blocks, both admitted arms and resolved table entries.
  A pending or terminal call contributes no return edge. This also
  applies to the CALL being classified. An unresolved table contributes
  no targets. The bitmap disappears when this traversal returns.
* A previously unseen instruction gets the first incoming transfer.
  Unequal or unknown incoming depths revoke a known depth and propagate
  the loss. Unknown cannot become known. This applies to backedges into
  the entry as well. A queued step always reads the current value.
  Thus each reached instruction can be enqueued once for discovery and
  at most once more for loss. Subsequent demands share the result.
* Discovery adds edges. New steps still meet the current predecessors
  at leaders or inherit the preceding transfer on straight-line code.
  An edge to decoded code, including a restored branch, table entry,
  fallthrough or resumed call, still meets the new input immediately.
  Later backward walks read the updated graph, inherited-frame flag,
  resolutions and service effects. A newly seen reload cannot validate
  an earlier direct proof as the same direct identity. A prior saved
  success necessarily activated tracking. Revalidation never needs to
  activate a second authority.
* The decoded map owns the only depth for a step. No proof answer,
  memory fact or service contract is cached. Partition drops depth.
  Another attempt owns a new map even at identical RVAs. The existing
  [proof obligations](../README.md) still require grounded full-width
  provenance, the same frame and eight-byte interval on every returning
  path, disjoint writes, qualified service effects including managed
  errno separation, ordinary IAT ownership, original checked accesses
  and the live 64-bit target comparison.

### Alternatives measured

| Dev strategy | Step bytes | Debug P / A (ms) | Release P / A (ms) |
| --- | ---: | ---: | ---: |
| Integrated | 312 | 46.224 / 45.999 | 15.204 / 15.158 |
| Reviewed eager | 328 | 54.715 / 54.727 | 26.024 / 25.963 |
| Compact eager | 320 | 54.653 / 54.723 | 25.852 / 25.959 |
| Compact eager with last transfer | 320 | 54.785 / 54.687 | 25.889 / 26.004 |
| Compact on demand | 320 | 46.405 / 46.350 | 22.471 / 22.633 |

Packing the private three-value table candidate beside flow and depth
saves 8 bytes per decoded instruction without changing table decisions.
Packing alone leaves eager work almost intact. A disposable eager
variant memoized one preceding known transfer by stable map address,
checking for unknown input before reuse. This helps repeated transfers
from the same source (particularly the duplicate-edge control), adds a
pointer and optional result per discovery, and still pays for each new
step and register search. Both trials use the eager join, loss, restore
and resume rules, the same saved walk and the same inherited-frame
refusal. Both reproduced the measured diagnostic outcomes. Neither
underwent production qualification. A larger permanent result cache
would require invalidation on graph and context changes with little
evidence of benefit. Neither private variant ships in Forge.

### Observations and limits

[Raw trials](cost.json) · [Paired tables](tables.md) · [Trace and allocator samples](trace.json)

P is `0x140000000` and A is `0x143210000`. Each input and base has one
separate warm-up per arm and 30 measured blocks of five fresh processes.
The order reverses in each pair of blocks and rotates between pairs.
The original [observer](../measure.cpp) measures group construction
including unwinding on refusal. Parsing, base validation, trace probes,
lowering and native execution are outside the timed interval. CPU is
parent process time. RSS is the process lifetime high-water reading at
the end of recovery. The tables give medians and paired deltas in
microseconds and bytes. Ordered differences 10 through 21 give a nominal
95.7% median interval under independent continuous sampling. These are
descriptive single-host comparisons with possible time correlation and
multiple endpoints. A pair of medians can differ from a median of pairs.

* **Equivalent Debug work** costs an extra 219 / 251 µs paired over
  integrated (about 0.5%, below the proposed 5%). The correction saves
  8.46 / 8.22 ms paired against reviewed, close to the entire earlier
  [8.56 ms attribution](../cost.md). Activations fall from 194 to zero,
  reached steps from 12,395 to zero, evaluated transfers from 13,218 to
  zero and losses from one to zero. CPU follows wall time. Direct-only
  synthetic recovery also activates zero times and costs 13 / 15 µs less
  paired against reviewed. Its intervals against integrated include zero.
* **Release** saves 3.50 / 3.37 ms paired against reviewed. Integrated
  stops earlier. Its elapsed time cannot price the extra discovery.
  The reviewed 86 activations, 5,195 reached steps, 5,711 evaluated
  transfers and one loss become one activation at entry `0x17400`
  with 208 decoded steps, 426 reached steps, 557 transfers and no loss.
  Counts measure actual transfer evaluations, including repeats, rather
  than unique graph edges.
* Simple saved recovery changes by −7 / −5 µs paired, repeated qualified
  recovery by +11 / +3 µs (four saved walks including two rechecks,
  one activation). Compatible and conflicting joins retain the same
  verdicts. The resumed conflicting case loses four depths. The
  duplicate-table-edge refusal saves 46 / 36 µs. **Trade-off** on the
  long state-exhaustion refusal is +55 / +52 µs paired (about 5%,
  intervals above zero). This deliberately decodes 264 steps before
  activation, requiring an extra prefix traversal. Retain the bounded
  traversal for review. Avoiding that cost with permanent eager state
  would penalize the much larger no-demand case.
* On this build the visited bitmap has at most 65,536 logical bits
  (8 KiB) per active traversal, indexed only after a successful decoded
  lookup inside the checked function window. The Release queue reached
  13 pointers with capacity 17. The largest Release saved walk retained
  4,720 bytes of recorded payload and 144 bytes of grounding storage.
  These logical measures exclude allocator overhead. The disposable
  [trace probe](trace.py) samples Darwin all-zone blocks and bytes in
  use immediately around bitmap resize and around each saved walk
  before its owner dies. Release resize showed +2 blocks / +464 bytes.
  The state-limit walk showed +256 blocks / +20,480 bytes. These are
  **net allocator observations**, including incidental activity, and
  cannot establish peak scratch usage, gross allocations or leaks.
  Process RSS also includes unrelated allocations and page rounding.
  Debug median RSS at P was 11,698,176 / 11,845,632 / 11,812,864 bytes
  for integrated / reviewed / corrected. No general RSS gain is claimed.

## Static equivalence and fault sensitivity

The [replay](trace.py) checks historical integrated and reviewed records
against [proof.json](../proof.json), then compares reviewed and corrected
event streams with only the recorded Step size masked. Diagnostics must
match separately. The streams include predecessor order, slot and store
identity, proof state and edge charges, rechecks and publication events.
The original observer and ordinary executable contract check both guest
bases. The preferred-base CLI and independent listing checks are retained.

* Debug has 119 direct walks including 31 rechecks, 157 positions,
  159 inspected edges, eight table observations and five validated guards.
  It stops at `0x3c5d` on `msvcrt.dll!atoi`, IAT `0x293c8`.
* Release provisionally resolves all 13 saved CALLs through
  `msvcrt.dll!_stricmp` at `0x253b0`. The RIP load at `0x174d1` and
  store at `0x174d8` establish the same interval [−96, −88) from entry
  RSP at depth 152. The walks consume 663 states and 663 inspected edges
  in total. The byte-indexed jump at `0x175d2` still fails. No saved
  site reaches final validation or publication. Both application images
  remained private static inputs.
* [52 controls](controls.json) preserve the 31 historical inputs, three
  CRT successors and 18 additions. [13 independent omissions](omissions.json)
  include the eight reviewed substitutions and five new ones. Disabling
  entry propagation loses the good prefix, skipping prior agreement
  accepts the bad prefix, and suppressing resume, branch restoration or
  loss propagation leaves an invalid proof live.
* The unit fixture drives real decoded discovery through a 384-NOP
  prefix, pre-existing agreeing and conflicting joins, a late inherited
  context, suspended and resumed calls with both depths, and a restored
  branch bypass. It queries again after graph changes, checks exact
  refusal attribution, checks partition and repeats at the same RVAs.
  Separate refusals still exhaust 256 states and 256 edges independently.
  The duplicate-edge case reaches only four states at its edge limit.
