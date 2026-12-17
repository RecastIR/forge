# Which vector can `permute_args` write?

**All three call sites in Debug pass the application copy of `argv` and satisfy
`1 ≤ a < b < c ≤ argc` under the handoff and return conditions below.**
Both qword stores then stay inside the live pointer array, excluding
`argv[0]` and the null terminator. They miss `[0x1c1e0,0x1c1e8)` at
every valid common rebase. The local branch tests alone do not imply
either result. Recovery cannot yet establish those conditions.

[Replay and limits](argv-replay.md) · [Instruction walk](argv_proof.py) ·
[Bit-vector definitions](argv.smt2) · [Host fixture](argv_allocation.cpp) ·
[Earlier write inventory](getopt.md)

## What reaches each call

RVAs are hexadecimal. In `getopt_internal`, `n` is `argc`, `i` is
`optind`, `a` is `nonopt_start` and `b` is `nonopt_end`. All four
are signed dwords. The incoming vector V is in RBP. ECX, EDX, R8D and R9
carry the four arguments.
The table uses the values *before* the call. The last column gives
conditional witnesses, with the program name omitted. They assume
permutation mode and the indicated option returns.

| Site | When it runs | Arguments | Result on return | Example |
| --- | --- | --- | --- | --- |
| `daf0` | New non-option after a pending pair, `i < n` | `a, b, i, V` | `a = i − (b − a)`, clear `b`, advance `i` | `item -M tail` gives `1,2,3` with `n=4` |
| `ddb5` | End of input with a pair, `i ≥ n` and hence `i = n` | `a, b, i, V` | Publish `i − (b − a)` and clear both endpoints | `item -M` gives `1,2,3` with `n=3` |
| `de32` | Consume `--` at `i < n` with a pending non-option | `a, b′, i+1, V` | Publish `i+1 − (b′ − a)` and clear both endpoints | `item --` gives `1,2,3`. `item -M --` gives `1,2,4` |

At `ddb5`, `ddab` copies EBX into R8D **before** `ddb3` subtracts the
gap from EBX. At `de32`, `df35` can set `b′ = i` or a previous option
can leave `b′ = b < i`. The increment at `de06` precedes the argument
copy. The saved ECX at `de2e` must survive until `de37`.

## Which allocation is V?

1. **Get the inputs.** On the initial path the `_initterm` table at
   `2a000` contains the callback `1130` at `2a008`. Its call at `116e`
   passes the count, vector and environment destinations `24038`,
   `24030` and `24028`. Require a successful [managed call](../../../../runtime/src/compat/crt/crt_parameters.cpp#L193-L281)
   with result zero. The CRT publishes one [block](../../../../runtime/src/compat/crt/process_heap.cpp#L54-L85)
   containing the vector **and** strings. The DLL `__argv` cell also
   receives the block address. The callback does not check
   the result. The table is writable and the initializers, TLS and other
   startup operations must leave the matching inputs intact through
   `130e/1327`.
2. **Allocate the copy.** The [managed command line](../../../../runtime/src/compat/win32/process_parameters.cpp)
   has at most 32,766 bytes before NUL. [Parsing](../../../../runtime/src/compat/crt/crt_parameters.cpp#L53-L79)
   includes the program and consumes at least one byte for each further
   argument. Use the conservative range `1 ≤ n ≤ 32767`. At `1314–131f`,
   `8 × sext32(n+1)` is 16…262,144 bytes. Require a non-null successful
   `malloc` at `1322`. This new, private block is **V**. A service status
   of `FORGE_RT_OK` alone permits a null result.
3. **Copy and publish.** `132e` saves V in RBP. Starting with offset
   zero, `1340–1370` reads a CRT string, allocates `strlen+1` distinct
   bytes, stores the new pointer at `V+8k` and copies the string into
   the new string block. Require valid terminated inputs and successful
   services preserving the other live blocks and registers. The loop
   advances eight bytes for `0 ≤ k < n`. `1375` writes zero at `V+8n`,
   `137c` writes V to `24030`. The DLL cell continues to name the original
   vector.
4. **Reload.** `1383` calls `__main`. `1396` loads the count before
   `139f` stores the environment pointer. With the relocated `21210`
   reference, protected `29348` import slot and managed `__initenv`
   binding intact, that write reaches a distinct process-owned cell.
   `13a2` reloads V, `13a9` calls `main`. An unknown destination at
   `139f` can invalidate the vector reload even with ECX preserved.
5. **Keep the pair.** From [entry RSP](../../../../runtime/include/forge/process.h#L25-L27)
   `0x70000fd8`, the `14d0` and `1180` frames including their CALL
   pushes consume 48 and 192 bytes. At main entry `S = 0x70000ee8`,
   `3b89/3b8c` save `n` and V in `[S+8,S+12)` and `[S+16,S+24)`. After `__main`
   at `3b90` and on every re-entry, `428a/428e` reload the same pair
   under the frame and effect conditions. `42a1/42a3` supply ECX and
   RDX, `e046` forwards them, `d9e8/d9eb` save them in R12D and RBP.
   No intervening instruction in the scan redefines that vector register.

Identity means the same [address space and allocation ID](../../../../runtime/src/core/address_space.h#L39-L48),
base and extent for a live private heap block. Require the matching
count, readable and writable slots, intact terminator, valid strings
and disjoint image, stack and backing storage. The [allocator](../../../../runtime/src/core/heap.cpp)
can reuse a freed address with a new ID. The host fixture observed this
in all nine processes. No guest pointer encodes that ID. A missing
owner, possible free, redirected store, unknown alias or disagreement
at a join loses the proof. A later equal pointer cannot restore it.

## Signed bounds across calls

Consider only successful, checked resumptions. Between the updates
below require preserved nonvolatiles, live spills and no other changes
to the vector, parser globals, cursor bytes or option metadata. Include
indirect writes and callbacks in that requirement. The proof needs
these facts at each re-entry, even after a previously good iteration.
For example, `-M` returns 77, selects `417c` and jumps back to `4283`
at `4186`. It cannot bypass the reloads.

At `da8a`, require `1 ≤ i ≤ n` and one of these states.

* Idle has `a = b = −1`.
* A pending non-option run has `1 ≤ a < i` and `b = −1`.
* A pair has `1 ≤ a < b < i`.

At `db26` the option is active, including when a short cluster has
characters left. Then `1 ≤ i < n` and the state is idle or `1 ≤ a < b ≤ i`.
**Equality matters.** With `item -MM` the first `M` can return with
`b = i = 2`. Requiring strict inequality here loses a good path.
Allowing equality at the fresh scan admits a zero divisor at `d4e9`.

The initial values are `i=1`, idle and an empty `place`. A zero index
sets the reset flag and restores 1 at `dc00/dc0a`. A requested reset
with an already valid index retains it. Both clear the pair at
`da62/da6c` and resume a fresh scan. This requires the reset flag to
survive `dc20`. Neither mode repairs an arbitrary replacement count or
vector. Without reset, `db14/db20` tests the live `place` byte.

* A non-option starts a run at `dd10`, extends one or rotates an
  existing pair at `daf0`. The new start after rotation is
  `a + (i − b)`, strictly below the advanced index. `dab1` supplies
  the empty cursor. An option following a gap marks `b = i`.
* An unconsumed short-option suffix keeps the active index. Consuming
  the token, including an attached argument, gives a fresh scan. A separate
  short argument advances twice only when `df94/df97` establishes `i+1 < n`. Missing arguments and
  terminal returns confer no new loop edge.
* In the long parser `d67b` advances once. `d90a` can read slot
  `i+1 = n`. `d912` temporarily sets `i+2`, possibly **`n+1`**.
  A non-null value implies `i+1 < n` because the sentinel is intact.
  On null, `d96f` restores `i+1` from the saved value or from the
  decremented reload after `warnx` at `d94a`. Require that call to
  preserve the relevant state. No scan can use the transient value.
* This slice starts at `42a3` with the original option string and table.
  With mode 1 the `0x4` mask stays clear. The fifth parser argument is zero,
  excluding the `d9ad` retry. The 23 original option values exclude
  −1. Neither a special single dash nor `W;` occurs in the short
  option string. The [write ledger](getopt.md#effects-at-the-import-boundary)
  still counts those other paths.

For every ordered triple, `L = b−a` and `R = c−b` are positive.
The signed Euclidean divisions use positive divisors. Each nonzero
remainder strictly decreases the divisor, so `1 ≤ g ≤ R` for the
final divisor. Then `1 ≤ (c−a)/g ≤ c−a`. The cycle anchor `j` begins
at `b` and stays below `b+g ≤ c`. From `k` in `[a,c)` the selected
next index is `k+R` if `k<b`, otherwise `k−L`. Both arithmetic candidates
fit signed 32 bits and the selected one stays in `[a,c)`.
After `d4df` copies R9 into RDI, `d51d` forms the anchor address
`V+8j` and `d559/d55c` form `V+8×sext32(next)`. The qword reads at
`d530/d560` and stores at `d563/d566` thus fit `[V+8a,V+8c)` with
no address wrap. Even the final unused anchor
increment can reach at most the sentinel address.

## The whole interior can be written

For `n ≥ 3`, take `n−2` ordinary words and a final `--` in permutation
mode. The first word sets `a=1`. Every subsequent word extends the
gap with `b=−1`. At `i=n−1` the marker sets `b=i`, then `de32` passes
`(1,n−1,n,V)`. This path needs no earlier successful option and no
`strchr` call. The right run has length one, so the single cycle
starts at `n−1`. The first `d563` destination is slot 1 and each
subsequent destination increments to the next slot through `n−1`.
`d566` repeatedly writes the anchor. This makes the interior bound
tight, even without an earlier option-loop return.

The [host fixture](argv_allocation.cpp) checks `x x x x --`. With its
21-byte executable path, one space before each token and unquoted
one-byte words, the [serialized length](../../../../runtime/src/compat/win32/process_parameters.cpp#L127-L155)
is `21 + 2(n−2) + 3 = 2n + 20` bytes before NUL. This family fits
through `n=16373`. The arithmetic proof covers a larger range than
these concrete command lines.

## Why recovery must still refuse

The checker can satisfy the local guards with all three bad inputs
below after removing the scan invariant. These are counterexamples to
the *guards*, without evidence of an application overwrite.

| Site | `(a,b,i,n)` | Failure |
| --- | --- | --- |
| `daf0` | `(1,3,3,4)` | `b=c` gives a zero right run. |
| `ddb5` | `(1,2,4,3)` | The end test accepts `i>n`. The rotation includes the sentinel. |
| `de32` | `(2,−1,1,3)` | Marking `b′=1` leaves `a>b′`. |

A valid count and frame cannot rule out a changed heap lifetime.
Conversely a live vector cannot repair stale globals. Preserving both
requires accounting for both `__main` calls, the environment store,
all earlier loop effects including `color_set`, and every nested return.
For example, `d84b/d85e` must designate the intended [index and flag
destinations](getopt.md#the-two-parser-dword-writes). An unproved
destination cannot be assumed to preserve the vector merely because
the vector would preserve the destination.

The `item --` path can reach `de32` before a `strchr` call. The `-M`
examples require the unsupported `dbba` return. The [import cut](getopt.md#the-size-option-has-a-separate-dependency)
leaves only −1, 1 and 63. None loops through a successful option.
Unsupported services and [instruction forms](getopt-replay.md#host-observer)
remain separate constraints. No example ran as guest code.

The [measured stop](frame-stores.md#remaining-obligations) is still
`0x3c88` because recovery cannot prove that `getopt_long` at `0x42a3`
preserves the cell when it returns. No new
edge, continuation, effect or qualification follows. Larger loop
coverage, pre-entry TLS and Release `0x17901` remain open.

**Next action** — Bound the two remaining indirect parser stores,
`d84b/d85e`, including their saved pointer and table origins on each
returning path. Test redirection into the saved pair and sentinel.
Keep unknown effects refused, including the unsupported `d681` call.
