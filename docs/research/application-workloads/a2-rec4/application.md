# What can be established before admitting an edge?

[Decision](README.md) · [Census](census.tsv) · [Work comparison](comparison.md) ·
[Replay](replay.md). Addresses below are hexadecimal RVAs unless marked VA.
All new observations use committed records or synthetic inputs.

## The denominator

[Inventory reader](inventory.py) checks the [A2.1 archive](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers),
both PE entry descriptors, record counts and the 74 import slots per image.
Count every `CALL64r` and `CALL64m` instruction once, including rows outside
the old static candidate set. Keep jumps and direct thunks separate.
The candidate bit comes from A2.1. Neither it nor `unknown` is a Forge verdict.

| Image | All rows | CALL r / m | Candidate r / m | Unknown CALLs all / candidate | With unknown JMPs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Debug | 28,239 | 112 / 22 | 99 / 18 | 16 / 11 | 18 / 11 |
| Release | 24,556 | 32 / 94 | 27 / 77 | 32 / 27 | 34 / 27 |

Group by operand, nearest producer when identifiable and storage. The
[ledger](census.tsv) gives each CALL, the lower-RVA control per shape,
unique source PCs and array, slot or cell RVAs. Memory CALLs are their own
read points. A zero source count means this pass supplies no such producer.
Use the recorded initial pointer-table labels first. Then match RIP operands
and adjacent full-width loads. For a held register, walk recorded predecessors
back to one RIP load, stopping at a possible register definition, entry or
volatile call. This last classification is a hint. It cannot certify all
aliases, implicit effects, entries or completed paths. All 48 originally
unknown CALL rows stay in the sample.

| Shape | Debug / Release counts | Lowest control and interpretation |
| --- | ---: | --- |
| Adjacent cell | 37 / 0 | `161d → 1624` reads `1c1e0`. Both arms in `1600` use that cell. |
| Memory cell | 0 / 33 | `1695` reads `18170` in the CALL. `1852` is a JMP, accounting for the 34th memory transfer. |
| Held cell | 0 / 2 | `2c74` loads R13 from `18170` for `2d85` and `2e8b`. One load, two consumers. Earlier instructions in file order need not reach both. |
| Stack reload | 0 / 13 | `178fc → 17901` begins the chain below. |
| IAT before save | 0 / 1 | `174dd` has a reaching RIP source across a store. Its successful binding also checks the distinction between an inventory unknown and a recovery failure. |
| Adjacent IAT | 55 / 0 | `32bd → 32c4` reads `29388` for `_errno`. The 55 split 40 there and 15 at `293b0` for `_stricmp`. |
| Held IAT | 8 / 8 | `11c8 → 11e6` holds `Sleep` in R12. Seven source PCs, six slots per build. |
| Memory IAT | 21 / 56 | `1258` uses `SetUnhandledExceptionFilter` at `292e8 / 252e8`. No implication about callback execution. |
| Initial table, register | 4 / 0 | `b151 → b165` uses an indexed R9 load, eight initial entries at `1c040`. No cursor proof follows. |
| Initial table, memory | 1 / 5 | Debug `c4a0` traverses a constructor list with one initial target `1b190`. Release `7dd0` indexes `1c320` via R9, with eight initial entries. |
| Residual register | 8 / 8 | `124a` in each is a guarded startup chain. Its two loads, null test and argument setup require a different proof. Seven more per build remain unclassified here. |

There are 17 distinct candidate IAT slots in CALL operands or their inferred
sources per build. Five pointer-table CALLs in each use 25 initial slots
counting repeated lists (8 + 8 + 4 + 4 + 1). An aligned writable cell with
one DIR64 position and an initial value from A2.1 is different from the
[bounded table contract](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables).
Debug's initial target is `1aa50`. Release's is `16cc0`. The archive records
are sufficient for this census. They do not reproduce a loader validation
from raw PE bytes.

## Where the compiler actually stopped

The [entry measurements](../a2-crt4/README.md#measured-recovery) compare
`7338bcf6` to `5cce8b13` at VA base `0x140000000`. The latter's compiler,
runtime and tests match `31ee52a3`. Adding `strchr` staged five direct
thunk calls per build. Each gained a returning import, none gained
`preservesImage`. Thunks bypass the ordinary binding callback.

| Snapshot | Bodies / steps | Staged bindings | Deferred errors |
| --- | ---: | ---: | ---: |
| Debug at `3c88` | 24 / 1,303 | 32 → 37 | 16 → 11 |
| Debug after return discovery | 188 / 12,306 | 228 → 233 | 119 → 114 |
| Release after return discovery | 71 / 3,710 | 61 → 66 | 33 → 28 |

Binding callbacks stayed at 48 / 4 for Debug / Release. Ordered partial
groups stayed at 5 bodies, 15 single-target guest and 17 external records /
18 bodies, 16 guest and 17 external. No extra steps, published edges or
executions. Both failures were `LIFT_UNSUPPORTED_CONTROL_FLOW`. Debug
published `atoi` at `3c5d`, declined `3c88` in `3c76` and published neither
its continuation `3c8a` nor a nested binding at `1aa57`. Later staging and
an independent warning path to `1aa50` cannot supply that proof. Release
observed `174dd` and stopped at `17901` in `178eb`.

## Debug · Which bytes matter?

[Local discovery](../../../../compiler/src/lift/recovery.cpp#L975-L1039)
requires the original PE entry. Validate the ordinary and delay IAT index
first, including terminators and aggregate overlap. A failed binding cannot
authorize a local target. Require one adjacent, unavoidable full-width
RIP load into the CALL register, excluding RSP. Validate aligned, private,
file-backed readable/writable non-executable bytes, section flags, directory,
function and loader exclusions, fixups, preferred-base value and a stable
immutable recorded target. Keep the [writable-cell rules](../../../program-architecture.md#writable-local-pointer-cells).

[Prefix](../../../../compiler/src/lift/local_call.cpp#L63-L206) starts at
`3c81`. Every byte of `[1c1e0,1c1e8)` must still carry its proven initial
value there. A nonwrapping store of width w starting in `[C−w+1,C+8)`
overlaps the cell at C. Proving successful checked stack storage or a
disjoint image range clears just that write. Inspect each earlier
returning call for a validated effect. At function entry follow **all**
admitted callers to the root, without assuming a return from the activation
being entered. Reject missing or independent origins and pre-entry TLS.
Check interference **before** charging the predecessor. Count the load,
distinct function/instruction pairs and every predecessor occurrence.

The [measured walk](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth)
cleared the dword store `42a8` at entry RSP minus 52 through minus 48,
then stopped **before** charging `42a3` at 24 positions / 23 edges. The
wrapper `e030` can resume after `e046 → d9d0` via `dd76 → dd8d` and
`e04f`. A route to RET says nothing about preservation. Of 22 calls in
the later parser slice, 14 `_stricmp` and four `atoi` have qualified
effects. `__main` at `3b90`, the parser and `color_set` at `41a2/41f0`
do not. All 28 fixed RIP dword stores there miss the field.

### How 16 predecessors became 31

[Reconstruction](application.py) projects `main` only. Model
[leader scheduling](../../../../compiler/src/lift/cfg.cpp#L605-L651)
with a LIFO worklist, distinct leaders, branch target then fallthrough,
pending indirect jumps in increasing RVA order and table targets in slot
order. Defer a new direct guest continuation until a return event, allow
diagnostic continuations, cut the known exit thunk. Use both branch arms.
The [predecessor visitor](../../../../compiler/src/lift/guarded_call.cpp#L14-L40)
checks sequential input before explicit edges. This reproduces both
[observed snapshots](../qrencode-argv/README.md#what-recovery-actually-saw).
The middle row and reversed order are model tests. No global event order
or branch feasibility is inferred.

| Point | Main steps | Present in eventual parser slice | Connected to parser P/E | Parents of `4283` | Calls present | From load P/E |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First attempt | 359 | 192 | 184/198 | 16 | 18 | 195/209 |
| Pending paths and tables drained | 487 | 272 | 260/294 | 29 | 22 | 263/297 |
| After return discovery | 552 | 279 | 279/315 | 31 | 22 | 282/318 |
| Reversed first table enqueue order, attempt | 302 | 111 | 76/86 | 12 | 7 | 87/97 |

The initial edge `3bbb`, `4277` and fourteen format exits `3e85…40f5`
(stride `30` hex) already reach the join by the size arm, index 115 of
`3beb`. The preceding work includes the version and format arms. Eight
instructions `3c50…3c70` exist but their successful path via `4273` is
still queued while the failure path reaches `3c88`. Thus 192 present and
184 connected are consistent. Sixteen of the 18 calls already have both
effect bits. Remaining direct paths and the secondary table bring
`3c38 3c4b 3da3 413b 414a 4159 4168 4177 4186 4271 4274 427a 427d`.
Only resuming the two color calls supplies `4280` and `4282`. See the
[31 arrivals and path variants](../qrencode-argv/arrivals.py). A delayed
edge is neither a new call target nor proof of an execution.

The **separate** frame query charged 184 + 42 = 226 positions and
198 + 198 + 1 + 42 = 439 edges (collect, propagate, origin, return search).
The disposable later query charged 279 + 64 = 343 and
315 + 315 + 1 + 64 = 695. Both fit the 1,024/4,096 frame caps.
Neither is the 256/256 prefix budget. The failed local proof never reached
a production recheck.

| Settled model from `3c81` | Result inside `main` |
| --- | --- |
| Keep the actual barriers, either order, even at 1,024/1,024 | 24/23, unproved call effects at `42a3` |
| Hypothetically clear the parser only, larger budget | 66/65, color effects at `41a2` |
| Clear parser and both color effects, larger budget | 267/302, `3b90` |
| Ignore all four effects at 256/256 | 236 positions, 257th edge |
| Also raise just the edge cap to 1,024 | 257th position, 291 edges |
| Ignore effects at 1,024/1,024 | 282/318, still needs the caller |

These projected first stops depend on traversal order. Even counting just
314 distinct pairs exceeds the edge budget. The projection grants verified
frame intervals from the later probes. It cannot assume the candidate's
continuation or later group analysis to obtain a proof. Startup, including
`13a9` and earlier publication and registrations, remains outstanding.
The TLS vector `2a038` identifies `c540` and `c510`. The explicit reason-2
call at `124a` cannot account for pre-entry writes. A cheap early TLS veto
would predict rejection here while replacing a more local diagnostic. It
would admit zero sites.

### Can recovery ignore the parser?

Ask only for absence of writes to the queried bytes on **returning** paths.
[Effects replay](effects.py) overlays the five staged `strchr` sites on the
[134-site ledger](../a2-rec3/getopt-writes.tsv). These seven bodies have
687 instructions and 779 local edges. Count each instruction once across
callers, propagate the loss of all returns to each caller, and keep warning
imports cut in the middle row. A CALL counts once, including its return push.

| Assumed continuations | Reachable / on return routes | Fixed / stack stores | PUSH | Guest / external calls | Indirect stores |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before `strchr` | 369 / 287 | 28 / 3 | 14 | 4 / 1 | 2 |
| With `strchr` | 663 / 607 | 54 / 15 | 22 | 6 / 9 | 4 |
| Also grant `fprintf` and `fputc` | 687 / 687 | 54 / 20 | 26 | 17 / 13 | 4 |

On the middle projection, interval comparison removes all 54 fixed stores
(eight ranges). Stack isolation could account for 15 direct stores, 22 pushes
and 15 call slots given valid frames. Six guest calls still need composition.
Five `strchr`, two `strlen`, one `strncmp` and one `GetEnvironmentVariableW`
lack the needed declared effect. The [catalogue](../../../../runtime/include/forge/service_signature.h)
does not grant preservation from a name or a binding. Account for every
possible write, including outputs, error state, aliases and re-entry.
A later binding can expose additional routes. An unsupported call is no
evidence for excluding a writer on a guest path.

The four indirect stores show what a more general mechanism could buy.

* At `d563/d566` ask only about one successful qword write at `V + 8k`.
  Suppose a separate aligned vector reservation `[V,V+8(n+1))` survives,
  `1 ≤ n ≤ 32767`, and the address calculation and end do not wrap.
  For this image, a signed slot index **−56,259 ≤ k ≤ n + 14,396**
  suffices to miss the cell. Below the image the closest vector ends at
  its base. The cell begins 14,396 slots into it. Above the image it is
  56,260 slots back from the end at `8a000`. Both one-step extensions
  admit overlap in the layout model. Even `1 ≤ k ≤ 16383` alone admits
  a hit for small n. These are abstract placements, without claims about
  a particular allocator run. For the advancing R9 anchor the indexed
  address equation itself needs proof.
* This weaker range does **not** compose across calls. It allows both a
  sentinel overwrite and a write to the saved V. Then the next reload may
  yield an unrelated pointer. Interior slots `1 ≤ k < n` protect both.
  The nine solver results include satisfiable premises, both tight boundary
  witnesses and two unsatisfiable negations. They reuse the [bit-vector
  definitions](../a2-rec3/argv.smt2). Excluding one byte range need not
  prove the permutation or inspect strings. Proving the next address
  can still require the [scan invariant](../a2-rec3/argv.md), a successful
  CRT publication, the separate live copy, intact inputs and sentinel.
  A reused VA does not identify an allocation.
* Under the [earlier pointer and selection premises](../a2-crt4/stores.md#avoiding-circular-preservation),
  `d84b` writes at main entry RSP minus 68 and `d85e` at one of
  `2404c 24050 24058 2405c 24064`. Checking these intervals is cheap.
  Establishing the reaching spills and selector before either write is
  the difficult part. The [warning and color paths](../qrencode-argv/README.md#warnings-and-colors)
  require their own control and effect evidence. No path is pruned here.

### Independent startup boundary

The [recorded handoff](../qrencode-argv/README.md#handoff) and
[startup trace](../qrencode-argv/startup.md#the-relocator-probe) separate
two questions. No subsequent probe PR was found when checking the parent,
branches and PR search on December 18 UTC before publication.

* **MEM.4, recovery.** On the fresh zero guard at `27e50`, `124c` enters
  `c8d0` and `c929` calls `d490` with `align16(40 × 19) = 0x300`.
  Equal pseudo-relocation boundaries skip record writes later. A set guard
  changes the path. No unwind record covers `[d490,d4c2)`. An initial PUSH
  fails the [inferred leaf rule](../../../../compiler/src/lift/leaf_recovery.cpp#L54-L70).
  `c929` was present without a `d490` body. Deferred leaf recovery lies
  beyond the measured failure.
* **MEM.3, strict initialization.** If reached, `d4bb` would read and
  modify the qword at VA `0x70000b60` with OR zero. The traced ordinary
  writes do not establish eight concrete bytes. Prior synthetic validation
  failed at that VA, then at `+4` with four initialized bytes, and passed
  only with a full seed. Keep permissions, marks, flags and faults intact.
  A seed is a control. Neither question explains the current refusal.
  The [probe study](../../../guest-memory-architecture.md#stack-probes)
  remains separate.

## Release · Where the value comes from

[Register discovery](../../../../compiler/src/lift/cfg.cpp#L416-L464)
considers guarded pointers, reaching slots, bounded loop shapes and a
same-block LEA. [Reaching a slot](../../../../compiler/src/lift/guarded_call.cpp#L135-L176)
requires a full-width RIP load on each path to the register within 256
positions, excluding clobbers. At `174dd` the store leaves RAX intact.
At `17901` its immediate producer `178fc` reads RSP-relative memory and
supplies no RIP slot. More search under that rule cannot identify the
value. An initialized qword or the ABI's nonvolatile guarantee alone
cannot do it either.

[Application replay](application.py) checks all 624 recorded instructions
in `[17400,17f5a)` against the [prior inventory](../a2-rec2b/evidence/application.json).
It considers every listed edge, including inputs from outside the reachable
subset. The only explicit external transfer into this interval is
`13a9 → 17400`. An unlisted indirect or independent origin remains a veto.
Assume a fresh checked entry E. Eight pushes and `sub rsp,0x58` give
`S = E−152`. Successful resumption from `17458` establishes a checked slot
at S−8. A subtraction alone cannot. Depth agrees on the first trip to the
producer with its outgoing edge cut (113 positions / 135 edges, no register
CALL) and on the larger projection (237/273). The latter assumes every
included returning edge restores RSP. It cannot supply the first return.

1. Index 116 of `17478` reaches `174c0`. The neighboring `174bb` calls an
   exit thunk. `174d1` loads RAX from ordinary `253b0`. `174d8` replaces
   `[S+56,S+64) = [E−96,E−88)` completely. No prior contents are needed.
   Other uses of `rsp+38h` on different arms cannot reach a reload around
   this store in the listed graph.
2. The independently observed `174dd` binding is `msvcrt.dll!_stricmp`.
   On a successful return its two input arguments, the push `[S−8,S)` and
   home area `[S,S+32)` cannot write the save. Require the [reviewed returning
   effect](../../../runtime-architecture.md#returning-service-effects),
   no callback and a disjoint four-byte managed errno cell. A larger argument
   area, unproved pointer writer, conflicting depth or inherited frame breaks
   the argument. Preserve the ordinary binder and checked service return.
3. The TEST and taken JNE at `174df/174e1` lead to `178eb`. The argument
   load, LEA and dereference through `178f9` leave the bytes intact on
   success. `178e9` is a jump with **no fallthrough**. `178fc` reloads the
   qword for `17901`. Each later load has a similar unique route from the
   previous call. The extractor uses operand widths, predecessors and one
   constant frame interval. No seven-step stride is assumed.
4. Start all later calls opaque. Only after the current load has a proof
   can the next demand use the corresponding hypothetical checked binding
   and successful return. Withhold the first effect and get **0/13**.
   Withhold the effect at `17901` and get **1/13**. With all necessary
   premises get **13/13**, also when querying in reverse order and retrying
   dependencies. The [census](census.tsv) lists all sites. The first
   prefix has 9 positions / 8 edges from the load and the last 93/92.

The historical [#129 observations][calls] crossed exactly these services
at VA bases `0x140000000` and `0x143210000`. They stopped at `175d2`
before final validation, partition and publication of this caller.
[Generic byte guard work on #133][guard] covers the 42-entry, five-destination
switch in development only. Its [table record][tables] separates the
14-entry, twelve-destination memory guard at `178e9` from both that switch
and the 119-entry, twenty-destination option dispatch. Listed destinations
give no new bypass on the thirteen paths. They cannot establish guard
validity, complete discovery or the next observed stop. No findings here
supersede the open qualification or the frozen branches.

[calls]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/application.md
[guard]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/README.md
[tables]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/application.md#independent-inventory
