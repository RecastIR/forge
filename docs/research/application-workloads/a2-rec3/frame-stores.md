# A2.REC.3b — Frame stores and the remaining Debug refusal

**Debug still refuses `CALL64r` at `0x3c88`.** Recovery now proves the
four-byte store at `0x42a8` is on the guest stack. Its only predecessor
is the direct call to `getopt_long` at `0x42a3`. That call has no proof
that it preserves the private image cell. There is no recovered guest
edge, continuation or nested service from `0x3c88`. Release still refuses
`0x17901`.

[Recovery contract](../../../program-architecture.md#frame-stores-during-recovery) ·
[Revisions, tests and replay](frame-replay.md) · [Previous result](atoi.md)

## What changed at the original entries

Both [hash-matched images](../../../../tests/differential/workloads/qrencode/images.json)
were read at entry RVA `0x14d0` and preferred base `0x140000000`. Every
observation returned 1 with `LIFT_UNSUPPORTED_CONTROL_FLOW` at `lifting`.
These are the first refusals in recovery order. No PE was executed.

| Image | Previous #148 head `e75032f8` | Tested `18918bf8` |
| --- | --- | --- |
| Debug, `main` at `0x3b7e`, block `0x3c76` | `0x3c88` refused on unknown store destination at `0x42a8` | Same site, unproved returning call effects at `0x42a3` |
| Release, `0x17400`, block `0x178eb` | `0x17901` lacks a same-block RIP-relative LEA or guarded read-only chain | Identical refusal. The reload at `0x178fc` reads `[rsp+0x38]`. |

Callbacks and ordered partial-group rows matched byte for byte across revisions.

| Image | Binding callbacks | Functions | Single-target guest records | External records |
| --- | ---: | ---: | ---: | ---: |
| Debug | 48 | 5 | 15 | 17 |
| Release | 4 | 18 | 16 | 17 |

* Debug retains `msvcrt.dll!atoi` at `0x3c5d` via thunk `0x1aff8` and
  slot `0x293c8` with `ReadOnlyInputsExceptErrno`. This direct thunk
  produces an ordered record and bypasses the callback. The EAX write at
  `0x3c62` is clear of the eight-byte cell at `0x1c1e0` loaded at `0x3c81`.
* The first worklist staged 188 bodies. `main` contributed 107 blocks
  and only five ordered calls through `0x3c5d`. Nine **other** direct sites
  staged `0x1aa50`. Its `__iob_func` at `0x1aa57` bound through `0x1af98`
  and `0x29350` in staging. Neither the body nor that service reached
  the partial group. Diagnostic fallthrough to `0x3c8a` adds no origin.
* Release retains the `_stricmp` callback at `0x174dd` through `0x253b0`
  with the same errno exception. Its enclosing function published no
  blocks or calls. There was no writable-cell proof demand in Release.

## Which stores were proved

`S` denotes RSP on entry to `main` via the direct call at `0x13a9`.
Two checked pushes establish storage down to `S - 16`. SUB moves RSP to
`S - 120`. At `0x3b84`, LEA gives RBP = RSP + 96 = `S - 24`.
SUB alone supplies no lower bound on mapped storage. The first two
stores fit the checked home area. A successful CALL from this RSP reserves
the slot at `S - 128`. On resumption the frame and any modified guest
nonvolatiles have passed their checks. Hence `[rbp-0x1c]` at `0x42a8`
covers `[S-0x34, S-0x30)`, wholly inside the stack and below the active
return slot. The [full rule](../../../program-architecture.md#frame-stores-during-recovery)
also checks wrap, pivots, every admitted incoming edge and independent
origins.

The real walk for `0x3c88` classified **one** of these stores. The last
two columns are disposable, independent queries on already decoded steps.
Each numeric pair means **proved** and gives charged frame positions / edge
visits for a fresh query. An absent instruction was never requested.
Intervals are half-open decimal byte offsets from `S`.

| Store RVA | Operand | Interval | Actual walk, old → new | At attempt | After return discovery |
| --- | --- | --- | --- | ---: | ---: |
| `0x3b89` | `[rbp+0x20]` | `[8,12)` | Unvisited | 5 / 9 | 5 / 9 |
| `0x3b8c` | `[rbp+0x28]` | `[16,24)` | Unvisited | 6 / 11 | 6 / 11 |
| `0x3b95` | `[rbp-0x2c]` | `[-68,-64)` | Unvisited | 14 / 21 | 14 / 21 |
| `0x3b9c` | `[rbp-8]` | `[-32,-24)` | Unvisited | 15 / 23 | 15 / 23 |
| `0x3ba4` | `[rbp-0x10]` | `[-40,-32)` | Unvisited | 16 / 25 | 16 / 25 |
| `0x3bac` | `[rbp-0x18]` | `[-48,-40)` | Unvisited | 17 / 27 | 17 / 27 |
| `0x3bb4` | `[rbp-0x30]` | `[-72,-68)` | Unvisited | 18 / 29 | 18 / 29 |
| `0x3c34` | `[rbp-8]` | `[-32,-24)` | Unvisited | Absent | 343 / 695 |
| `0x3c47` | `[rbp-0x10]` | `[-40,-32)` | Unvisited | Absent | 343 / 695 |
| `0x4295` | `[rsp+0x20]` | `[-88,-80)` | Unvisited | 226 / 439 | 343 / 695 |
| `0x42a8` | `[rbp-0x1c]` | `[-52,-48)` | Rejected → proved | 226 / 439 | 343 / 695 |

The previous classifier rejected every available probe as an unknown store
destination. The new one proved 9 of 9, then 11 of 11. Querying in RVA
order with one shared cache per snapshot gave identical verdicts for
226 / 439 and 343 / 695 **total**, respectively. Sharing ends with that
walk. The failed local call never entered production revalidation.

## Returns, charged work and graph growth

[Reaching LEA](../../../../compiler/src/lift/cfg.cpp#L710-L758) finds
one definition across at most 1,024 instructions. It has no separate edge
charge and establishes no absolute stack range. The [frame index check](../../../../compiler/src/lift/jump_table.cpp#L137-L163)
ties a comparison and reload to a dword. Neither proves storage for an
arbitrary store width. [FrameStores](../../../../compiler/src/lift/frame_store.cpp)
reuses decoded operands and predecessors and solves only a demanded slice.
This applies the [frame-cost lesson](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/README.md#L22-L46)
without importing that branch. Group address analysis consumes recovered
calls and cannot justify their discovery.

The return search found `__main`’s RET at `0xc4ea`. The `getopt_long`
wrapper at `0xe030` calls `getopt_internal` at `0xd9d0` from `0xe046`.
The branch at `0xd9f7` reaches `0xdd76` and RET `0xdd8d`, allowing
the wrapper to reach RET `0xe04f`. Later paths also required `color_set`
at `0x1693`, with a bound `strlen` at `0x16aa` and RET `0x17fd`.
These are decoded routes. The register conclusion is conditional on
successful checked resumption. No route predicts a return or certifies
the callee's image writes.

| Work for `0x3c88` | Positions | Edges |
| --- | ---: | ---: |
| Actual prefix at refusal, previous → tested | 23 → 24 | 22 → 23 |
| Actual frame proof at `0x42a8` | 184 + 42 = 226 | 198 + 198 + 1 + 42 = 439 |
| Disposable settled query at `0x42a8` | 279 + 64 = 343 | 315 + 315 + 1 + 64 = 695 |
| Structure only, store back to LEA, attempt → staged | 181 → 276 | 195 → 312 |
| Structure only, load back through `main`, attempt → staged | 195 → 282 | 209 → 318 |

The prefix counts the producer and rejects before enqueuing the interfering
predecessor. Frame positions count collected instructions and return-search
positions. Edges count collection, forward propagation, entry origins and
return search, including seeds and repeated visits. The separate caps of
1,024 / 4,096 cover even the later shared query. The original 256 / 256
limits and eight lost-proof replays are unchanged. Neither revision exhausted
a budget or invalidated an application proof.

Predecessors at `0x4283` grew from 16 to 31. The later load slice has 314
distinct edge pairs even before counting duplicate table edges. A complete
walk would exceed **both** original limits before entering startup.
The [independent inventory](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
matched all 318 edges and both switch tables. All 28 RIP-relative dword
stores in this slice are disjoint from the cell.

## Remaining obligations

Only `0x42a3` is the measured immediate obstacle after the store. The
larger graph contains four `atoi` and fourteen `_stricmp` calls with
declarations. The other four calls are `getopt_long`, `__main` at
`0x3b90` and `color_set` at `0x41a2` and `0x41f0`. No guest call has
a private-image preservation summary. The return worklist still retains
unsupported `strchr` calls at `0xdb59`, `0xdbba`, `0xdc6c`, `0xdcad` and
`0xd681`, plus DLL `fprintf` and `fputc` at `0xd5e5` and `0xd614`.

[Startup and TLS](atoi.md#file-and-inventory-evidence-walking-back-toward-entry)
remain independent obligations, including writes through pointers, argv
and environment publication, initialization and registrations. The TLS
vector at `0x2a038` still names `0xc540` and `0xc510`. The ordinary
origin at `0x124a` cannot account for pre-entry execution. The root TLS
veto remains. These observations establish no later refusal order.

**One next action** is a bounded write-footprint study of `getopt_long`
and its callees relative to `[0x1c1e0,0x1c1e8)`. Include argv permutations
at `0xd563/0xd566`, long-index and option-flag writes at `0xd84b/0xd85e`,
and the destination passed by `0x4295`. Keep the refusal until all
reaching writes and calls have evidence.
