# Why both latches matter

[Verdict](README.md) · [Fixture](fixture.js) · [Effect checks](effects.js) ·
[Discovery](proof.js) · [Independent calculation](reference.js) · [Replay](replay.md)

## What is given and what must follow

The [recorded Release sequence][loop] is the shape of this question.
Its [earlier calculation][assume] explicitly assumed preservation.
The fixture keeps the two different loop tests, with the helper
between the second increment and its comparison. The addresses,
bodies, input requirements and writes below are synthetic. No
application image or listing enters the replay.

| Recorded Release operation | Synthetic operation |
|---|---|
| `7e66` clears ESI, `7e6e` forms R15, `7e75` enters without testing | Seed the sole independent entry with full RSI zero and R15 equal to the guest base plus `0x6000`. |
| `7e8e–7e94` prepare arguments, `7e96` reads and calls | Establish ECX low 32 and full RDX and R8. The CALL at `0x2400` reads one aligned qword at R15 + 8 × RSI. |
| Return at `7e9a`, consume the result, score at `7ef6` | Consume a fully defined EAX tag at `0x2404`. Allow either score outcome independently on each trip. |
| `7e80` adds one, `7e84/7e88` exit on equality | Increment modulo 2⁶⁴. If RSI equals eight, exit. Otherwise prepare the next call. |
| `7f08` adds one, `7f0c` calls `memcpy`, `7f11/7f15` loop on inequality | Increment, call the fixture helper at `0x3400` from `0x2440`, resume at `0x2445`, then return to setup if RSI differs from eight. |

Each conditional test uses its own comparison. No incoming arithmetic
flag is required. The score abstraction supplies both branch outcomes
and no additional effects. In particular this omits the real format
and evaluation functions. The helper is a small returning function
with a store. It does not stand for a verified `memcpy` contract.

**Givens.** One loaded image, stable instruction boundaries and code,
one closed inventory of blocks and successors, single-threaded execution,
a sealed table, a private aligned stack and the listed operations exhaust
the effects. Every synthetic body has an ordinary return. Address
arguments are defined inputs only. No leaf dereferences a pixel buffer.
No exception, asynchronous callback, independent entry, alias outside
the declared ranges or concurrent remapping is included.

**Deductions.** The observer must establish the base at each read,
the complete reachable index set or a reason to stop, the association
of each slot with a compatible body, the provenance of each restore
and the continuation facts that survive a graph revision. The graph
inventory is a separate input. No local success establishes that it
is complete.

## Ordered identity and the read

For guest base B the fixed array is `[B+0x6000,B+0x6040)`. The check
requires stable read-only backing, no writable aliases or later writes,
one exact DIR64 per qword and stable RX code. The eight required
fixup starts exhaust the eight records. A missing start, extra partial
fixup or duplicate cannot pass. For a stored VA W, load-time relocation
gives `W + (B − 0x140000000)`. The entry lookup uses the whole value.

| Index | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Slot offset in bytes | 0 | 8 | 16 | 24 | 32 | 40 | 48 | 56 |
| Target RVA in hex | 3140 | 3080 | 31c0 | 3000 | 3100 | 3040 | 3180 | 30c0 |
| EAX tag | 105 | 102 | 107 | 100 | 104 | 101 | 106 | 103 |
| Bytes below S, including return | 16 | 16 | 8 | 8 | 24 | 16 | 16 | 24 |

Index zero selects the sixth entry in address order. Sorting and
indexing the target set would produce tag 100 instead of 105.
[The replay output](expected.txt) includes every slot and guest VA
at both bases. Inspecting initialization records does not count as
a dynamic guest read.

Each arrival is recorded **before** checking the bound. A value
outside the interval blocks that path and invalidates the whole
candidate. No masking, truncation or fallback is allowed. A second
check uses the actual base, alignment and end of the eight-byte
access before selecting the recorded value. The 64-bit extent is
nonwrapping at both bases. Only indices already established to lie
in the object reach the lookup. The model requires one selection per
safe arrival in a revision. It cannot test native fault delivery or
read counts in generated code.

## The helper proof

Let S be the 16-byte-aligned pre-CALL RSP. The declared stack window is
`[S−64,S+32)`. Both callees and caller share the same coordinate system.
Their activations do not nest in this graph. Return locations come
from the call length and are checked against distinct successor records.

| Relative range | Helper content | Effect of the known eight-byte store |
|---|---|---|
| `[−8,0)` | Return VA | Unchanged |
| `[−16,−8)` | Saved table base T | Unchanged |
| `[−24,−16)` | Saved index I | Unchanged |
| `[−32,−24)` | Reserved scratch | Overwritten |

The forward pass assigns incoming value tokens I and T without
knowing the index. It follows explicit saves, scratches **both**
registers, checks the store, releases the local slot and traces the
two restores. Half-open ranges meet at `−24` without overlap. The
last live slot must still contain the original return token. The
reverse check starts at RET, matches required restores to their saves
and examines every possible written byte.

The control withholds only the exact displacement. It retains an
eight-byte store inside `[−32,−16)`. There are nine possible byte
starts, `−32` through `−24` inclusive. Only `−32` is disjoint from
the saved index. A store starting at `−24` could cover all of it.
The remaining evidence guarantees T and the return slot, while I is
unknown. Neither the ABI designation “nonvolatile” nor a balanced
stack proves the data came back. The analyzer stops that branch at
the missing fact. No bad value or failure to return is asserted.

Every indexed body is independently checked for its needed arguments,
opaque saves, stack depth, restoration, ordinary RET and a complete
32-bit result. The tag distinguishes combinations of body and
continuation. It does not model the arithmetic of a mask.

## Why the reasoning is independent

The finite search uses a worklist of block, index, table base,
argument readiness and pending return identity. The only seed is the
declared entry. A newly reached call can use a body only after its
slot is safe and that body’s local contract is checked. A checked
return may then extend **that path**. The search never starts by
declaring that the whole site is admissible.

1. The first read has index zero and the separately recorded base.
2. Given a justified read with index i, the selected leaf returns
   both tokens and the result. Each score arm increments once, so
   `1 ≤ i+1 ≤ 8`. No wrap is possible for these arrivals.
3. The direct arm exits on eight. The helper arm derives the same
   post-increment value after the helper. Its inequality therefore
   returns only 1 through 7 to the read. Both preserve the base.
4. Every index has a witness by repeating the direct arm. The helper
   arm by itself also reaches each index with complete evidence.
   Induction gives containment, and these paths give equality.
5. The extra path invalidates step 3. It overwrites RSI in the
   **caller after** a valid helper return. Nine differs from eight.
   The new predecessor enters an already reachable comparison.
   The failing address would be `B+0x6048`. No value is read there.
   The separate missing-footprint control leaves step 3 unproved.

This proof would fail if the score operation could change either
token, if a leaf assumed a stronger entry state, or if a different
entry could jump into the loop. A sealed table only solves the
content part of the problem.

## Invalidation and work

[The discovery harness](proof.js) first exposes one complete arm,
then both. It supplies a third graph only for the late path. The new
block and the edge into the helper comparison arrive together.
The solver sees the exposed subgraph. The full successor inventory
is used separately at settlement.

A successful local return issues a provisional record for its site
and index, tagged with the current revision. The consumer must find
that exact record and the independently expected resume address.
A mask return supplies the result to the score path. A helper return
supplies either the saved index or an unresolved obligation. On each
revision all dependent facts are discarded before retiring the return
records. The worklist starts over at the seed. A rejected final graph
also releases every current record. Only a successful seal can retain
any. Historical traces cannot feed the next worklist.

An indexed return `Mi` belongs to the body selected by i. A helper
return `Hn` belongs to the single direct helper entered with n.
Eight M and eight H records represent **two continuation PCs**, eight
indexed destination edges and one direct helper edge. They do not
represent sixteen distinct bodies.

* After both ordinary arms there are 82 states and 89 transitions.
  There is one seed, eight states at each of setup, read, post and
  score, sixteen direct-arm states, thirty-two helper-arm states
  and one exit. Each score has two successors. Each other non-exit
  state has one.
* The late input adds eight states entering the assignment, a single
  merged compare with nine, and setup and read with nine. That yields
  93 states. The eight new branch edges, eight transfers from the
  assignment and two more edges to the bad arrival yield 107.
* With unknown preservation the solver cannot proceed from the eight
  helper calls. The direct-only graph has 50 states. The extra
  increment and helper call at each index give 66 states and 65
  transitions. This is the justified prefix, with eight explicit
  unknown returns.

The reference path tree keeps both choices at each of eight depths.
It has `2⁸ = 256` ordinary histories. Its 255 safe read prefixes
are shared by the branches. Adding a failing branch at each helper
return yields `1 + 2 + … + 128 = 255` failed histories. The missing
case has one complete all-direct history and eight ways to encounter
the first unknown result.

**Cost interpretation.** The eight immutable, caller-independent
summaries can be reused within a trial. Every use still checks the
actual slot, input and result requirements. The two inspections of
the direct helper are separate from the 16 indexed-body inspections.
Counting both kinds together gives 18. No body analysis is hidden in
a cache hit.

Recomputing the entire reachable graph is simple and expensive.
For example, the late input visits 66 or 50 states, then 82 and
then 93, totaling 241 or 225. If a complete inventory were available
up front, the final graph alone would require 93 visits with this
worklist. Waiting for it could block discovery when later predecessors
depend on provisional returns. More selective invalidation would need
its own dependency evidence. A cache keyed solely by VA across
changing modules, input assumptions or body versions would be unsafe.

The tree check grows exponentially with loop length. The finite
analysis instead pays for distinct states and transfers at each
revision, plus key sorting, path copies and evidence retention. This
is a work count for one fixture. It measures neither native call
speed, code size, compiler memory use nor end-to-end build cost.

## What applies to Forge

At the [pinned recognition step][recognize], an ordinary non-cursor
memory CALL goes to reverse-loop recovery. [Its prefix][reverse]
requires a count or sentinel walk. The two-latch sequence lacks that
shape. Existing [completed-graph checks][validate] protect other
walks. [Staging][stage] and [ordered call-map resolution][publish]
are distinct. [Returning facts][returns] meet across returning
targets and [address analysis][restart] can restart previously
resumed callers. These are relevant mechanisms. The synthetic
worklist does not test their composition.

If independently established, the mapping could support a checked
selection by index. An existing [two-switch live selection][lower]
also separates checking from body dispatch. Neither choice excuses
removing the guest read or changing a fault. A checked miss cannot
replace a valid guest transfer. No speed ranking, translated execution
or production support follows.

## Guest boundary

[Guest identity and control state][cpu] matter independently of
native packaging. The reachability argument, dependence on a sealed
value relation, separate return proof and revocation rule generalize
to another ISA. The concrete entry, address calculation and return
checks do not transfer unchanged.

For [AArch64 LDR followed by BLR][arm], the load samples the pointer
at the LDR. The call consumes the sampled register and writes a link
in X30. A nested call needs evidence for any live link it overwrites.
The guest ABI and profile determine preservation, alignment, allowed
targets and return semantics. Synthesizing the x64 return push and
home area would change the guest. This is a design comparison only.

[recognize]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/bounded_table.cpp#L631-L662
[reverse]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/bounded_table.cpp#L111-L145
[validate]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/bounded_table.cpp#L676-L735
[stage]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/recovery.cpp#L548-L604
[publish]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/recovery.cpp#L1121-L1148
[returns]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/call_flow.cpp#L56-L74
[restart]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/group_analysis.cpp#L115-L166
[lower]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/compiler/src/lift/lift.cpp#L764-L855
[cpu]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/guest-cpu-architecture.md#L312-L324
[arm]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/alternatives.md#L226-L237
[loop]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/evidence.md#L90-L106
[assume]: https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/trace.cjs#L22-L60
