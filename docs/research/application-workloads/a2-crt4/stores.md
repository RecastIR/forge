# Where can the two Debug parser stores land?

On the ordinary checked chain, **`d84b` can write one local dword and
`d85e` can write one of five image dwords** under the conditions below.
Either store may be skipped. Neither interval intersects the writable
target cell, the saved count or vector, or the vector sentinel. These
bounds apply to this Debug image. They depend on input identity, live
storage and successful checked returns, all of which recovery would need
to establish at every incoming edge.

[Recovery measurement](README.md) · [Replay](replay.md) ·
[Operand and path checks](handoff.py) · [Selection model](options.py) ·
[Alias controls](overlap.py)

## Fifth argument and `d84b`

RVAs are hexadecimal, frame offsets decimal and intervals half-open.
Use the [ordinary entry chain](../a2-rec3/getopt-replay.md#conditional-bounds-on-returning-paths)
with `S = 0x70000ee8`, RSP on entry to `main`. Each CALL accounts for
a separate eight-byte return slot. Require checked stack reservations,
no pivots or overlapping backing, preservation of live caller slots,
and checked restoration of RSP and the relevant nonvolatile registers on
resumption. A SUB alone proves no storage. Other origins require their
own reasoning.

| Decoded handoff | Result |
| --- | --- |
| `3b7e–3b84` push RBP and RBX, subtract 104, form RBP at RSP+96 | RSP = S−120 and RBP = S−24. `3b89/3b8c` save count at S+8 and vector at S+16. |
| `3b95` initializes `lindex` to −1. `4291` forms RCX = RBP−44. `4295` stores RCX at RSP+32. | Destination L = S−68 (`0x70000ea4`). The **pointer** occupies [S−88,S−80). `42a1` can now overwrite ECX with the count. |
| `42a3` enters `getopt_long` at W = S−128. `e030` subtracts 56. `e034` reads RAX at RSP+96. | W+40 = S−88. `e039` sets mode 1 at W−16. `e041` copies RAX to W−24. `e046` calls the internal routine. |
| I = W−64 = S−192. Eight pushes and SUB 72 put RSP at I−136. | `db74` or `df5f` reads R9 at RSP+176 = I+40 = W−24 = S−152. Each is immediately followed by `db7c` or `df67`. |
| P = I−144 = S−336. Eight pushes and SUB 72 put RSP at P−136. | `d66f` spills R9 at RSP+168 = P+32 = S−304. The parser's own fifth argument at P+40 is a different dword, set by `db67` or `df4e`. |
| `d838/d841` compare the spilled qword with zero and skip to `d84e` if null. `d843` reloads it otherwise. | `d84b` writes **four** bytes of R15D via RAX to [S−68,S−64). No intervening write or call separates the test and reload. |

The [main loop walk](../a2-rec3/argv_proof.py) checks 31 predecessors of
`4283` and a single straight sequence to `42a3`. On this chain L is
non-null. A null fifth argument is a skip control and would still allow
the flag store. Of 60 direct stack writes in the wrapper, internal routine,
permutation and parser (including PUSH and CALL), only `e041` and `d66f`
touch the respective copied pointer slots. All 54 fixed image writes in
the [seven bodies](../a2-rec3/getopt-writes.tsv) miss the critical cell,
option metadata, five flags, saved global pair and `optarg` reference.
This does not account for callee effects or indirect writes.

All six push/pop pairs in `permute_args` and all eight in each of
the parser and internal routine name the same registers at matching
offsets. Each pair is on every structural route to its RET. The
permutation never defines R14 or R15. The checks still need the actual
saved bytes to survive. A matching POP alone cannot prove their values.

## Calls between copies

Both branch arms and every CALL fallthrough are included when walking
backwards to find possible interference. The sets below contain direct
call sites in each caller. They overestimate what a given input can do.

| Endpoint | Calls on paths to it |
| --- | --- |
| `e034` through `e041` and `e046` | None between the pointer load, copy and call |
| `db74` in `getopt_internal` | `dc20`, `dc6c`, `daf0` and `db59` |
| `df5f` in `getopt_internal` | The same set plus `db7c` and `dbba` |
| `d84b` or `d85e` in the parser | `d681`, `d878`, `d703` and `d70f` |
| `d84b` through `d85e` | None |

* The wrapper mode reaches `d9e0` as 1. `dc47` can set bit 1,
  `dd20/ddc2` clear bit 0 and none sets bit 2. With the mode intact,
  `db41/db45` bypass `db59`. The double-dash path sets the parser mode
  to zero at `deb6/db67`. `df4e` also stores zero. `df67` requires `W`
  followed by a semicolon (`dbd1/dbd6`). The initial short string has
  no `W`. Its pointer at `1c030` is writable.
* Structurally the first parser call can fall back via `db83/db86`
  and lead to the other handoff. With the original records a return of
  −1 comes from `d9b3` after no selected option and a nonzero mode.
  `d9ad` restores the old index. Neither parser dword store leads to
  that result. A null flag returns its record's positive value and a
  written flag returns zero. This fallback still needs preserved caller
  slots and restored nonvolatiles.
* `dc20` calls [`GetEnvironmentVariableW`](../../../../runtime/src/compat/win32/environment.cpp)
  with EDX and R8D zero. The adapter can read the name, allocate temporary
  host storage and set LastError to 203 on absence. Capacity zero rules
  out a guest buffer write here. At the [CRT imports](../../../../runtime/src/compat/crt/msvcrt.cpp)
  `strchr` reads through the first match or NUL, `strncmp` compares up
  to the count, and `strlen` reads through NUL. All can fault. None
  writes input, errno or LastError in these implementations. The borrowed
  search result may alias input. These observations supply no catalogue
  preservation guarantee.
* No warning call is on a path to either parser write within that parser
  invocation. `warnx` can still occur elsewhere. The stream helper at
  `1aa57` returns process storage, `fprintf/fputc` (`d5e5/d614`)
  remain unsupported and `vfprintf` (`d5fd`) can change streams, error
  state and output. Keep the [remaining call restrictions](../a2-rec3/getopt.md#effects-at-the-import-boundary).

## Selection and `d85e`

[Source and symbols](options.py) agree with the [private byte check](table_image.py).
The 23 names are in read-only, non-executable `.rdata`. The table at
`[1d0c0,1d3c0)` has 24 records of 32 bytes. The fields are name qword at
+0, `has_arg` dword at +8, flag qword at +16 and value dword at +24.
Record 23 is all zero. Among the 99 DIR64 entries, precisely 23 cover
name fields and five cover flags. There are no other intersections,
including partial or duplicate fixups. No null field is relocated. The
private check applied the relocation delta at `0x140000000` and
`0x240000000`. For any common valid base B and target RVA r, rebasing
`preferred + r` yields `B + r`. Require the correct relocation exactly
once, no range wrap, immutable metadata and live disjoint mappings.

1. `429a` computes the table directly in R9. `d9f1` saves it in R14.
   `db6b/df56` copy R14 to R8, then `d658` sets R12. This chain is
   independent of the short-string pointer. Require unchanged R14 in the
   caller, R12 in the parser and the live selection registers and slots
   across imports.
2. `d681` follows the `optind` increment at `d67b`. Split on the first
   `=`, or use `strlen` at `d878`. At `d6fa` the invariant is R15D = j,
   R14 = the non-null name of record j, RBX = table + 32(j+1).
   `d69c/d6a3` guard record zero. `d6ea–d6f8` fetch the next name,
   advance once and stop at the null sentinel before comparing it.
   The final advance can form a one-past address. No name is read there.
3. `d703` compares the token prefix of the computed length. Equality and
   equal length at `d70f/d714/d717` give an exact match at j, overriding
   any earlier prefix ambiguity. Otherwise `d721/d726` discard a
   one-byte prefix when the low mode bit is set. `d72d` saves the first
   accepted prefix in EBP, initially −1. Later candidates compare
   `has_arg`, flag pointer and value against that first record
   (`d6d0–d6e2` and `d738–d752`). An unequal component makes ambiguity
   sticky. Equivalent candidates keep the first index.
4. At the sentinel, `d760/d76b` reject ambiguity. `d771/d774/d777`
   accept only a saved index other than −1. A graph ignoring conditions
   can bypass `d70f` and still reach a store. That leaves EBP = −1.
   Both setting EBP and taking the exact exit require `d70f`.
   Thus the two predecessors of `d7c5` supply indices in 0…22 even if
   the comparisons are treated as arbitrary outcomes. Sign extension,
   shift by five and addition at `d7c5–d7cc` select exactly one record.
5. The table contains only argument kinds 0 and 1. A no-argument option
   with `=` exits before the stores. A required argument accepts even an
   empty attached suffix. Without `=` it needs a non-null next element
   (`d923`). For these records the unsigned `ja` at `d826` cannot select
   an unexpected argument kind. The miss, ambiguity and missing argument
   paths bypass both stores.
6. After the index gate, `d84e` reads the selected flag into RDX and
   `d852` loads its value into EAX. `d855/d858` skip all 18 null flags.
   Otherwise `d85e` writes EAX = 1 to one of five writable, non-executable
   `.bss` intervals and `d860` clears EAX.

| Index | Option | Pointer field RVA | Four-byte target RVA |
| ---: | --- | --- | --- |
| 15 | `rle` | `1d2b0` | `[2404c,24050)` |
| 16 | `svg-path` | `1d2d0` | `[24050,24054)` |
| 17 | `inline` | `1d2f0` | `[24058,2405c)` |
| 18 | `strict-version` | `1d310` | `[2405c,24060)` |
| 22 | `verbose` | `1d390` | `[24064,24068)` |

For example, `s` is ambiguous in mode zero and suppressed in mode one,
`si` is a unique prefix of `size` and `size` is exact. The single-letter
short option uses a separate search. The [selection check](options.py)
compares the loop model with independent set-based expectations and
covers later exact matches, equivalent prefixes and each differing field.

## Avoiding circular preservation

The [local proof](overlap.py) uses this order. No step takes preservation
by the two stores as a premise.

1. At a scan boundary require `1 ≤ n ≤ 32767`, the [scan invariant](../a2-rec3/argv.md#signed-bounds-across-calls),
   a matching saved pair and the same live private allocation V of
   `8(n+1)` bytes in this address space. Require a zero slot n, valid
   strings, separate backing, a disjoint nonwrapping image and stack,
   and intact parser globals. These are incoming assumptions. The DLL
   `__argv` cell names a different vector. A reused VA proves no identity.
2. Apply only the [decoded scan and rotation steps](../a2-rec3/argv_proof.py).
   `daf0` can intervene before either R9 reload. `ddb5/de32` exit the
   scan without reaching a parser call in that invocation. Account for
   them before any re-entry. With `1 ≤ a < b < c ≤ n`, the selected
   next index and anchor stay in `[a,c)`. `d563/d566` write qwords at
   `V+8k` with `1 ≤ k < n`. Those writes miss the sentinel, saved pair,
   live spills, image and stack. This step needs no future parser result.
3. The copied pointer now survives those permutations. Given the other
   checked returns, `d84b` misses V, the saved pair, the image and every
   spill. It cannot change the selected flag or value. Even a redirected
   dword intersecting protected `.rdata` must [fault before publication](../../../../tests/unit/runtime_memory.cpp)
   on a checked write, precluding the later loads on that path. A successful
   redirect elsewhere could still damage the saved pair, sentinel,
   nonvolatile saves, return state or target cell.
4. With RBX and the selected record still valid, the five `d85e`
   destinations miss V, its sentinel, stack, parser cursor state, global
   count and vector, option metadata and `[1c1e0,1c1e8)`. A successful
   ordinary return therefore preserves those locations **against these
   two writes**. On re-entry re-establish the scan state, pointer lifetime,
   call effects and frame facts. Any earlier uncontrolled effect can break
   the premises, including a separate callback or an unknown startup write.

### What fails if a premise is removed

* At `daf0` a stale base that puts slot 1 at I+40 permits a rotation
  write to replace the next R9 reload. This can happen in the model even
  with a different valid live allocation elsewhere. Without disjointness
  even an asserted live base can overlap the slot. A cursor one past n
  can include the sentinel at `ddb5`. The [original guard counterexamples](../a2-rec3/argv.md#why-recovery-must-still-refuse)
  still apply. These are counterexamples to weakened premises.
* Redirect either dword to the start of any saved component, sentinel or
  writable cell and it can change the reload. Testing every overlapping
  start from −3 to width−1 gives 40 intersections per store and eight
  disjoint touching controls at −4 and width. With n = 7, V = `0x100030000`,
  a zero sentinel and the preferred initial cell, index 4 changes 35
  reloads and value 1 changes 33. Coincidentally equal bytes never prove
  disjointness. The qword controls also cover all 45 intersecting starts
  across the three spills and six adjacent starts, irrespective of when a
  slot is live.
* Drop both pointer provenance and table protection. For record 15, an
  index write starting three bytes before its flag changes the low byte
  from `4c` to zero, redirecting `d85e` from `B+2404c` to `B+24000` at
  the preferred base. Hitting +24 instead changes the value from 1 to
  15. Hitting record 4's null flag at +16 makes it 4, which removes the
  null skip but does not establish a writable target. A shifted table
  base, missing sentinel or −1 surviving sign extension independently
  breaks the range argument. No such overwrite was observed in qrencode.

**What recovery proves today.** The [actual prefix](../a2-rec3/frame-stores.md#which-stores-were-proved)
proves the stack store at `42a8` and refuses `42a3`. In fresh disposable
frame queries at both Debug snapshots, `d66f` fits the home area,
`e041` falls outside the proven stack interval, and `d84b/d85e` both
report unknown destinations. The conditional arithmetic supplies no
permission to bypass a fault, infer alias freedom or grant a returning
summary.
