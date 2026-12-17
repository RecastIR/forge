# Does `getopt_long` preserve the writable call target?

**Recovery still cannot prove that `getopt_long` preserves the cell.**
In qrencode Debug,
all 54 fixed image writes in the seven guest functions miss `[0x1c1e0,0x1c1e8)`.
The two stores that permute `argv` lie on structural routes to RET.
Their addresses still depend on a live allocation and signed indices.
The long-index and flag destinations have identifiable origins, but
reaching them requires more call and pointer evidence. This study found
no definite overwrite and establishes no preservation summary.

[Site ledger](getopt-writes.tsv) · [Checks and replay](getopt-replay.md) ·
[Measured refusal](frame-stores.md) · [Recovery contract](../../../program-architecture.md#writable-local-pointer-cells)

## The size option has a separate dependency

At [`8c9c2022`](https://github.com/RecastIR/forge/commit/8c9c202279f2721e79c776cdedcea6f5f1f5b8cc),
the real entry walk still stops at `CALL64r` `0x3c88`. The load at
`0x3c81` names a writable qword initially pointing to `0x1aa50`. The
proof places the store at `0x42a8` on the stack. Its sole predecessor, the call to
`getopt_long`, has unknown returning effects. No edge, continuation or
nested binding was published for `0x3c88`.

A second question is how the [size arm](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1246-L1277)
could be selected. Keep both branch arms but stop each path at an
unsupported import. Resume a direct guest call only if the callee still
has a route to RET. This deliberately ignores input feasibility, other
unsupported instructions and possible faults.

* `getopt_internal` copies EBX to EAX at `0xdd7b`. Walking back in that
  graph finds only `0xdd76` (−1), `0xdda0` (1) and `0xde8a` (63, `?`).
  No call intervenes after those definitions. The epilogue, wrapper and
  store at `0x42a8` preserve that dword.
* Only index 115 (`s`) in the 119-entry relative table at `0x1f278`
  selects `0x3c50` from `0x3beb`. That arm reaches `atoi` at `0x3c5d`
  and branches to the failure message for a nonpositive result.
  A short `-s` needs `strchr` at
  `0xdbba`. A long `--size` needs it at `0xd681` inside the parser.
  With those calls unsupported, no route in this graph returns 115.
  Granting only the two warning imports a hypothetical continuation
  leaves the same three definitions.

This explains why finding a RET somewhere in the wrapper says so little
about a successful parse. It cannot justify pruning the switch, treating
a diagnostic continuation as a return or proving a call vacuously safe.

## Scope of the inventory

RVAs are hexadecimal. Columns count distinct instruction sites, including
code beyond missing imports. A CALL contributes one return-slot write.
Its callee's instructions are counted once even if called repeatedly.

| Body | Steps | RIP stores | RSP stores | Indirect stores | PUSH | Guest CALL | Import CALL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e030` getopt_long | 7 | 0 | 2 | 0 | 0 | 1 | 0 |
| `d9d0` getopt_internal | 344 | 45 | 3 | 0 | 8 | 8 | 5 |
| `d4d0` permute_args | 72 | 0 | 0 | 2 | 6 | 0 | 0 |
| `d630` parse_long_options | 214 | 9 | 11 | 2 | 8 | 4 | 4 |
| `d5a0` warnx | 36 | 0 | 4 | 0 | 3 | 4 | 3 |
| `1a950` `__p___argv` | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| `1aa50` `__acrt_iob_func` | 11 | 0 | 0 | 0 | 1 | 0 | 1 |
| **Total** | **687** | **54** | **20** | **4** | **26** | **17** | **13** |

The private cell is in `.data`. All 54 RIP destinations fit the following
eight intervals using the decoded width. Common rebasing preserves the
separation. The two read-modify-writes at `dbf2` and `de6c` are included.

| Destination | Half-open RVA interval | Sites |
| --- | --- | ---: |
| `posixly_correct` | `[1c0d0,1c0d4)` | 1 |
| `nonopt_end` | `[1c0d4,1c0d8)` | 5 |
| `nonopt_start` | `[1c0d8,1c0dc)` | 4 |
| `place` | `[1c0e0,1c0e8)` | 13 |
| `optopt` | `[1c0e8,1c0ec)` | 6 |
| `optind` | `[1c0ec,1c0f0)` | 16 |
| `optarg` | `[27f30,27f38)` | 7 |
| `__mingw_optreset` | `[27f38,27f3c)` | 2 |

Let `C` be the guest base plus `0x1c1e0`. For a nonwrapping write of
width `w`, overlap occurs precisely for starts in `[C-w+1,C+8)`.
Even a one-byte intersection matters. An unresolved pointer stays unknown.

## The two qword writes to `argv`

[Startup](../a2-1/inventory.md) obtains arguments via `__getmainargs`
at `116e`, then reads the writable count at `130e`. It requests
`8 * sext32(argc + 1)` bytes at `1322` after a 32-bit increment,
stores allocated string pointers at `1358`, terminates the vector at
`1375` and publishes it to writable `24030` at `137c`. The call to
`__main` at `1383` and an indirect environment store at `139f` precede
the reload at `13a2`. A successful [managed allocation](../../../../runtime/src/core/heap.cpp)
has separate storage. To use it, establish that the count is nonnegative,
the increment fits signed 32 bits, allocation succeeded, and every later
reload still designates the same live block with the matching count.

With main entry RSP = S, `3b89/3b8c` save the count and vector in
`[S+8,S+12)` and `[S+16,S+24)`. After another `__main` and on every
iteration, `428a/428e` reload them. The wrapper forwards RDX unchanged.
At `d9eb` the internal routine puts the vector **V** in RBP. It passes V
in R9. The first three arguments in ECX, EDX and R8D are signed
**a** (`nonopt_start`), **b** (`nonopt_end`) and **c**.

| Site | Value passed as c | Missing fact |
| --- | --- | --- |
| `daf0` | Current `optind` below signed `argc` | Both sentinels were tested, but neither the order nor the lower bound follows. |
| `ddb5` | Current `optind` before subtracting `b-a` | Entered with `optind >= argc`. Equality is needed for the usual end case. |
| `de32` | `optind + 1` after consuming `--` | Need a valid pending range and a nonwrapping increment. |

In `permute_args`, RDI receives V. Under **`0 <= a < b < c <= argc`**
and a valid signed count, let `g = gcd(b-a, c-b)`. The signed divisions
at `d4e9/d4fc/d50c` give positive cycle count `g` and length `(c-a)/g`.
Each cycle starts at `j` in `[b,b+g)`. With `i` initially `j` the next
index is `i + (c-b)` if `i < b`, otherwise `i - (b-a)`. Both selected
results are in `[a,c)`, and `b+g <= c`.

* `d563` writes eight bytes at `V + 8 * sext32(next)` via R8.
* `d566` writes eight bytes at the cycle anchor `V + 8*j` via R9.
  The anchor advances by eight after a cycle. Both stores use slot
  addresses. Neither dereferences the string pointer held in the slot.

Thus `[V+8a,V+8c)` suffices **if** address arithmetic is nonwrapping
and the whole range belongs to that live vector and is separate from
the image and saved stack slots. The preceding reads at `d530/d560`
cannot establish ownership. A readable and writable image cell would
also admit a load and store. For a boundary check, `a=1,b=2,c=3` gives
cycle indices 1 then 2 and anchor 2 twice. That argument pattern is
consistent with a non-option followed by `--` before any `strchr` call
in permutation mode. It is a static example.

The writable globals initially hold `a=b=-1` and `optind=1`.
A reset clears the pending range at `da62/da6c`. A non-option can
set `a` at `dd10` and an option can set `b` at `df35`. A proof must
cover all updates, including repeated calls and the end-of-options path.
The nonvolatile checks and DLL `__argv` cell leave V's identity and
these bounds unresolved.

## The two parser dword writes

**Long index at `d84b`.** Main's RBP is `S-24`. The LEA at `4291`
takes the address of `lindex` initialized at `3b95`, so the intended
destination is `[S-68,S-64)`. The store at `4295` writes the eight-byte
**pointer** into `[S-88,S-80)`. The index itself is four bytes wide.

| Handoff | Address or register |
| --- | --- |
| Wrapper entry W = S−128 | `e034` loads the fifth argument at `W+40`. `e041` saves it at `W-24`. `e039` sets mode 1 at `W-16`. |
| Internal entry I = W−64 | `db74/df5f` load R9 at `I+40 = W-24` before `db7c/df67`. |
| Parser entry P = I−144 | `d66f` saves R9 at `P+32`. `d838/d843` test and reload the qword. `d84b` stores R15D through RAX when non-null. |

Under the stack conditions in the [replay](getopt-replay.md#stack-stores),
no fixed or stack-relative write replaces a live saved copy. To conclude
that the final store hits `lindex`, exclude aliasing permutations before
the R9 reload and require preservation across the intervening calls,
including `d681`.

**Option flag at `d85e`.** At `429a` main directly forms `options` in
R9. This differs from the short-option string pointer loaded at `4283`
from writable `1c030`. The table flows through R14 (`d9f1`), R8
(`db6b/df56`) and R12 (`d658`). With the original table and those
registers preserved, the scan from `d69c` stops on a null name. R15D
starts at zero and advances once per record. An exact match uses that
index. An accepted prefix uses the previously matched index in EBP
(`d72d/d771`) after rejecting −1 and ambiguity. Thus `d7c5–d7cc`
forms `RBX = table + 32 * index` for an index in 0…22.

The [source array](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L76-L103)
matches 23 records followed by a zero record in read-only, non-executable
`.rdata` at `[1d0c0,1d3c0)`. Each name and each non-null flag has one
exact DIR64. The other 18 flags are null. `d84e` loads the flag pointer
at +16, `d852` the value at +24. `d858` skips null flags. All five
remaining values are 1.

| Index | Option | Flag field | Destination in `.bss` |
| ---: | --- | --- | --- |
| 15 | `rle` | `1d2b0` | `[2404c,24050)` |
| 16 | `svg-path` | `1d2d0` | `[24050,24054)` |
| 17 | `inline` | `1d2f0` | `[24058,2405c)` |
| 18 | `strict-version` | `1d310` | `[2405c,24060)` |
| 22 | `verbose` | `1d390` | `[24064,24068)` |

These five intervals miss the cell for a common valid image base. A
proof still needs the relocated, immutable table, valid selected index
and preserved base along every path. The file facts alone confer no
permission to summarize arbitrary guest calls.

## Effects at the import boundary

The six bound sites below all report `hasImportReturn=1` and
`preservesImage=0`. The [catalogue](../../../../runtime/include/forge/service_signature.h)
defaults to `Unknown`. Only `atoi` and `_stricmp` currently opt into
the errno exception. Implementation observations below are narrower
than a [returning-effect declaration](../../../../compiler/src/lift/call_inputs.h).
The other seven sites are unsupported.

| Site(s) | Import and slot | Evidence and limit |
| --- | --- | --- |
| `dc20` | KERNEL32 `GetEnvironmentVariableW` at `292b0` | `dc14/dc16` clear EDX and R8D. The name at `20828` is `POSIXLY_CORRECT`. A present value needs at least one UTF-16 unit including NUL, so capacity zero skips the buffer write. Absence can set thread LastError to 203. Other call sites can supply writable output. [Adapter](../../../../runtime/src/compat/win32/environment.cpp) |
| `db59/dbba/dc6c/dcad/d681` | MSVCRT `strchr` at `29490` | Unsupported. The parser increments `optind` at `d67b` before `d681`. Both pointer writes require a return from `d681`. |
| `d703`, `d70f/d878` | `strncmp` at `294b0`, `strlen` at `294a0` | The [managed implementations](../../../../runtime/src/compat/crt/msvcrt.cpp) read their guest inputs and return scalars. All three sites follow `d681`. |
| `1aa57` | `__iob_func` at `29350` | Returns the managed stream array base. `__acrt_iob_func(2)` adds 96. The three calls at `d5d3/d5ef/d607` go **directly** to `1aa50`, independently of the cell. |
| `d5e5/d614` | DLL `fprintf` at `293f8`, `fputc` at `29400` | Both unsupported. The first blocks every return through `warnx`. |
| `d5fd` | DLL `vfprintf` at `294e0` | Beyond `d5e5`. The [stream adapter](../../../../runtime/src/compat/crt/standard_streams.cpp) checks inputs and aliases. It may change stream storage, output, errno and LastError. |

Two examples show why the ledger retains more sites than a particular
invocation may use. With mode 1 intact at `d9e0`, none of the reaching
updates at `dc47/dd20/ddc2` sets bit `0x4`. The test at `db41/db45`
then bypasses `db59`. The route to `df67` requires finding `W` followed
by byte `0x3b` at `dbd1/dbd6`. The initial short-option string has no
`W`. The inventory assumes neither an immutable `optstring` pointer
nor a successful `strchr` binding.

`warnx` calls `__p___argv` at `d5c3`. The reference at `21200`
points to slot `29338` for the [data binding](../../../runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage).
The helper returns the DLL cell address. `d5cd/d5d0` read its vector
and program name. These reads do not use main's later vector copy.
If `fprintf` and `fputc` were supplied, the [format parser](../../../../runtime/src/compat/crt/format.cpp)
would still need to handle `%c` (`dea4/df06/dfd5`) and `%.*s`
(`d8e5/d997`). Only `d8ab/d94a` pass a plain `%s` format. The
managed parser admits no `%n` destination. Neither the application nor
its warning code ran.

## Decision

The [stack probes](getopt-replay.md#stack-stores) establish six home
stores. Fourteen more have conditional bounds. Even granting those
bounds would leave the vector and call effects open. The current proof
must continue rejecting the candidate at `0x3c88`. Keep IAT priority, the checked live
load, full-width guard before frame changes, all predecessor and origin
checks, revalidation and the existing budgets. The [other obligations](frame-stores.md#remaining-obligations)
include `__main`, two `color_set` calls, the larger loop, startup writes,
TLS and Release recovery at `0x17901`.

**Next action** — Test the vector invariant at all three permutation
sites in a bounded fixture. Carry a live allocation identity and count
through publication, reload, reset and loop re-entry. Include a replaced
pointer, unordered indices, an out-of-range end and a one-byte alias.
Keep each unknown or conflicting case refused.
