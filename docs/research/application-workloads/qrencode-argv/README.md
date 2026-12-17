# qrencode Debug argv lifetime at `0x42a3`

**The saved pair survives the local loop writes under a specific ownership
contract. Recovery still has to refuse the call.** `main` reads the same
two stack slots on the first trip and on all 30 later incoming edges.
That fixes **where** the arguments come from. It leaves open who owns the
pointed-to bytes, what callbacks and callees did, and whether the sentinel
is still zero. A successful checked read can even land in a neighboring
allocation.

[Startup trace](startup.md) · [Reproduction and checks](replay.md) ·
[Parent measurement](../a2-crt4/README.md#measured-recovery) ·
[Handoff](#handoff)

This is a static study of the pinned Debug image and a synthetic host test
on [draft #149](https://github.com/RecastIR/forge/pull/149). Bare addresses
are hexadecimal RVAs unless marked as guest VAs. No PE, guest instruction,
application or Windows comparison ran. No compiler, runtime, catalogue,
test expectation, budget or admission rule changed.

## What must arrive

Let `S = 0x70000ee8` be the guest stack pointer on entry to `main`, `n` the
positive 32-bit count, `C` the original CRT block and `V` the base of the
application's vector copy. The [initialization trace](startup.md) follows
both initializer ranges, TLS, relocation, the copy loop, both `__main`
calls and the environment write. Its successful path is conditional.

| Point | Value that must still be true |
| --- | --- |
| `116e → 130e/1327` | `__getmainargs` returned status OK **and result zero**. `24038` and `24030` still describe the same publication. The DLL `__argv` cell also names C. |
| `1375 → 137c` | V is a fresh private allocation of `8(n+1)` bytes. Its first n slots refer to n separately allocated, terminated copies. The qword at `V+8n` is zero before V replaces C in `24030`. |
| `1383 → 13a9` | The constructor and environment effects are bounded. ECX takes n at `1396` **before** the store at `139f`. RDX takes V at `13a2` **after** it. |
| `3b89/3b8c` | The dword at `[S+8,S+12)` is n. The qword at `[S+16,S+24)` is V. Four bytes of padding separate them. The second `__main` at `3b90` must preserve both. |
| `4283 → 42a3` | `428a` reloads RDX, `428e` reloads EAX and `42a1` copies it to ECX. R8 comes from `1c030`, R9 addresses `1d0c0`. The fifth argument at `S−88` points to the live index dword at `S−68`. |

At every call require the **same address space, allocation ID, base and
extent**, continuing private ownership, readable and writable slots and
disjoint backing for V. Keep `V[0]`, the zero sentinel and the multiset of
interior string pointers. Each string needs its own live identity, extent
and bytes through the last use of any suffix. Require valid frame,
nonvolatile saves, parser state and option metadata on each resumption.
These facts travel together. Drop the conclusion on disagreement, an
independent entry, an unknown write or free, or an unproved call effect.
The guest pointer carries no allocation ID.

## Every incoming edge

The [graph check](arrivals.py) walks from the recorded function entry
and back from `42a3`. It follows both conditional arms, treats a successful
call as returning to its next instruction and cuts the terminal `exit`
thunk. It retains all **119 + 42** signed relative switch entries, including
duplicates. No enumerated external reference enters the reverse slice
except `13a9 → 3b7e`. Unknown transfers supply no proof of exclusivity.

There are **279 positions, 315 edges and 31 predecessors of `4283`**.
The only successor chain from that join to `42a3` reloads both saves.
The 38 paths below include eight level labels that share one predecessor.
These are structural possibilities. The graph does not establish their
feasibility from process entry.

| Incoming predecessor(s) | Count | Work before reaching `4283` |
| --- | ---: | --- |
| `3bbb` | 1 | First trip. `3b90` calls `__main`, then locals receive their initial values. |
| `3c38 3c4b 3da3` | 3 | `o r l`. Save an output or input name, or decode one of `HLMQhlmq`. |
| `413b 414a 4159 4168 4177 4186 4271` | 7 | `S k c i 8 M` and zero from a flag option. No additional call. |
| `4274 4277 427a 427d` | 4 | `s v m d`. `atoi` at `3c5d 3cb6 3db5 3e0e` respectively. Size must be positive, the others nonnegative. |
| `3e85` through `40f5`, stride `0x30` | 14 | `t`. One to fourteen `_stricmp` calls through `293b0`, stopping at the first match. The [TSV generator](arrivals.py) lists each chain. |
| `4280 4282` | 2 | `f b`. Both need `color_set` to return zero. These remain unresolved. |

The [source](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1246-L1406)
agrees with the decoding. The 28 later predecessors outside the color
paths have a bounded **main-side** effect given successful parser returns.
There are 28 fixed dword stores in the reverse slice and 11 explicit
stack stores, including the two saves. The remaining nine stay below S.
The two prologue pushes and the normal CALL return slots also stay below S.
For the [integer and comparison services](../../../../runtime/include/forge/service_signature.h#L446-L455)
preserve a distinct mapped errno cell and respect checked reads and possible
faults. Their declared exception for errno matters. These service contracts
do not summarize the parser.

`o` and `r` copy `optarg` through `21380 → 27f30` into `S−32` and `S−40`.
Later code still loads those values at `4507/451f` and `4371/43a0`.
Clearing `optarg` or exchanging slots leaves the saved pointer bits intact.
Freeing or replacing the referenced allocation invalidates the borrow.
The cluster cursor and a suffix after `=` require the same care.

## How a successful iteration can preserve the pair

Start with the contract above. Do not use a future successful return to
justify an earlier store.

1. **Establish the scan.** `e046` forwards n and V. `d9e8/d9eb` save them
   in R12D and RBP. The initial index is 1, the two pending endpoints
   are −1, reset is clear and the cursor at `1c0e0` points to the empty
   string at `20848`. Apply the [scan conditions](../a2-rec3/argv.md#signed-bounds-across-calls)
   again after each option. At a fresh scan the next index i satisfies
   `1 ≤ i ≤ n`. A pending pair needs `1 ≤ a < b < i`. An active short
   cluster needs `i < n` and allows `b = i`, as in `item -MM`.
   Resetting a cursor cannot establish an allocation identity.
2. **Bound permutations before relying on stack copies.** With
   `1 ≤ a < b < c ≤ n`, the [rotation bounds](../a2-rec3/argv.md#the-whole-interior-can-be-written)
   restrict each qword to `V[a..c)`. `daf0` may intervene on a path to
   parsing. `ddb5/de32` both go through `dd62/dd76` and return −1, leaving
   the loop. A marker can rotate the whole interior on that last call.
3. **Track the value through the stores.** At `d530` R11 holds the anchor.
   `d560` loads the other slot into R10. `d563` temporarily duplicates the
   anchor for distinct indices. `d566` writes the displaced value into the
   anchor. `d540` carries that value into the next step. A same-slot pair
   writes back its own value. Thus each **completed** pair is an exchange.
   A stop between writes carries no permutation guarantee. There is no
   intermediate call. No statement about the string contents follows from
   moving the pointers alone.
4. **Check the next-word read.** At both `db7c` and `df67` the parser
   receives V via RCX. Its entry RSP is `P = S−336`. `d64d` stores V at
   `P+8`, `d668` stores i at `P−76` and `d677` stores i+1 at `P−80`.
   [All 110 positions](sentinel.py) on paths to `d90a` have just those
   direct writers for those intervals. The four possible earlier calls
   `d681 d703 d70f d878` still require preserved storage. Neither indirect
   parser store reaches this read in the same invocation.
5. **Use the sentinel once the read is justified.** For a separate required
   argument, `d8f8/d8fd/d905` recover i+1, V and i. `d90a` may read
   `V[n]`. The code publishes i+2 at `d912` **before** testing the word.
   At the last option this is briefly n+1. A non-null word can imply
   `i+1 < n` only with the sentinel intact. A null takes the rollback at
   `d96f` and skips both parser stores. The `d94a` warning variant decrements
   a fresh global reload, so its state also needs protection. A damaged
   sentinel could pass the non-null test with i+2 out of range. That is
   a counterexample to the test alone.
6. **Check the two dword stores, then re-establish the contract.** With the
   [pointer and selector prerequisites](../a2-crt4/stores.md#avoiding-circular-preservation),
   `d84b` writes at `S−68` and `d85e` can reach only `2404c`, `24050`,
   `24058`, `2405c` or `24064`. The targets miss the saved pair, V, its sentinel and
   `1c1e0`. The earlier slot and cursor arguments are essential. Keep the
   [other call restrictions](../a2-crt4/stores.md#calls-between-copies),
   including `GetEnvironmentVariableW` and `strchr`. Unknown effects,
   redirected spills and independent origins invalidate this reasoning.

### Warnings and colors

The seven warning calls cannot be ordinary successful loop backs under
matching returns and intact control. Cutting the error-result assignments
separates all seven from their function returns. The checked epilogues
propagate 58 or 63. Neither triggers the −1 parser retry. Both dispatch to
`4246` and the terminal `exit` path. `warnx` still reads **C** through
`d5c3 → 1a950 → 21200 → 29338`, the DLL cell and `d5cd/d5d0`.
It needs the original program string even when V is intact. The
[stream and formatting effects](../a2-rec3/getopt.md#effects-at-the-import-boundary)
remain unresolved, including `fprintf` and `fputc`. No effect was removed
based on the eventual error code.

The [color logic](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L212-L237)
passes `1c024` or `1c028` and an argument borrow to `1693`. Six or eight
input bytes select `16f4` or `17a0`. The intended conversions target three
or four local dwords starting at the helper's `RBP−32` and a `%n` count at
`RBP−12`. Given correct scanner effects, `1735/1749` or `17de` write only
the four selected color bytes. Success at `17f3` requires a scanner call.
The narrowed destination alone gives no guarantee about that callee.

Both paths reach `1530 → 1562 → 120a0`. Under the current
[CALL checks](../../../../compiler/src/lift/memory.cpp#L236-L248), at
`120a6` RSP would be `0x70000db0`, only 8 bytes below scanner entry.
The required 32-byte caller space is missing. Even setting aside that
check, the `0x1040` probe would touch `0x6ffffdb0` and `0x6ffffd70`,
below the managed stack. Both faulted as unmapped in the **synthetic**
mapping. Other mappings could differ. The eventual `120d3` call would
require a return slot at `0x6ffffd68`, outside the checked stack.
These are conditional calculations. Keep both incoming edges unresolved.

## What recovery actually saw

The [cross-check](snapshot.py) reads two snapshots per retained #149 Debug
candidate trace. The ordinary and instrumented observations agree.
It compares instruction RVAs in the reconstructed loop to staged **steps**.
The same compiler, tests and runtime were used for those observations.
There was no new application recovery run.

| Evidence | All `main` steps | In reverse slice | Join predecessors present | Call sites in slice |
| --- | ---: | ---: | ---: | ---: |
| At the `3c88` proof | 359 | 192 / 279 | 16 / 31 | 18 / 22 |
| After return discovery | 552 | 279 / 279 | 31 / 31 | 22 / 22 |

The first set has `3bbb`, the fourteen format exits and `4277`. At that
point 16 of the 18 calls have both import-return and image-preservation
bits. At later staging 18 of 22 do. `42a3` has neither bit at either
point. A discovered instruction establishes no path feasibility or heap
identity. Only **`3b90` and `3c5d`** of the 22 sites occur in the ordered
partial group. `116e` appears in that group despite the two initializer
bodies being absent from the earlier snapshots.

The [measured Debug refusal](../a2-crt4/README.md#measured-recovery)
is still `3c88`, where `3c81` loads the writable cell at `1c1e0`.
Recovery lacks returning effects for `42a3`. No edge to `1aa50` follows.
Release `17901` remains a separate stack reload issue. The larger offline
walk confers no exception to the [256-position, 256-edge and eight-replay
limits](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth).

## Handoff

* **Reuse** the [replay](replay.md) from this branch. The archive,
  proof scripts and synthetic process checks work without private images
  or logs. The optional corroborations require previously cleared inputs.
* **Keep refused** any path without the first successful publication,
  protected saves and sentinel, live owners, or complete intervening
  effects. No returning summary for `getopt_long`, exception for a named
  helper, support claim or new application admission follows.
* **Next action** — isolate the `c929 → d490` stack probe in a separate
  static recovery and memory study. Distinguish missing unwind coverage
  and the leaf rule from strict initialization of the probed bytes.
  Retain both guards. The [startup trace](startup.md#the-relocator-probe)
  gives the exact addresses and the counterfactual test.

Keep [#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) frozen,
[#132](https://github.com/RecastIR/forge/pull/132) failed, every PR
unmerged and all holds, quarantines, resource claims and redistribution
restrictions unchanged. No hosted run, provisioning, full build, native
product, qualification or private artifact is part of this study.
