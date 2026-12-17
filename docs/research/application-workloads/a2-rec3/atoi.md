# A2.REC.3a — What survives a managed `atoi` return

**Debug still refuses the call at `0x3c88`.** The proof now crosses
`atoi` at `0x3c5d` but cannot locate the store through RBP at
`0x42a8`. No guest edge to `0x1aa50` was admitted. Release still refuses
`0x17901`. [Checks and replay](atoi-replay.md)

## Whole-call proof

The [catalogue](../../../../runtime/include/forge/service_signature.h)
keeps the nullable shape for `_stricmp`. The only new shape for
[the errno exception](../../../runtime-architecture.md#returning-service-effects)
is one **required** checked input C string bounded at exactly 1 MiB
with an I32 result. All common checks still apply. Only `atoi` gains
the declaration. `strtol` and `strtoul` can write an eight-byte guest
end pointer and stay `Unknown`.

1. [`checkedCall`](../../../../runtime/src/compat/crt/msvcrt.cpp) requires
   both native output slots and stages result and fault detail privately.
   The invocation [resolves the executing token](../../../../runtime/src/core/registration.cpp).
   `convertInteger` checks the matching pending managed execution under
   [the instance lock](../../../../runtime/src/core/process.cpp). The signed
   I32 adapter supplies only `.string`. The by-value `IntegerArguments`
   keeps `base = 10` and `endPtr = 0` throughout. Neither the invalid-base
   branch nor pointer preparation or publication is reachable.
2. `IntegerCursor::next` charges each byte through the stopping byte.
   [`GuestBuffer`](../../../../runtime/include/forge/service_memory.h) checks
   extent, null and address addition. Each [scalar read](../../../../runtime/src/core/guest_memory.cpp)
   checks token, range, view, permissions and applicable stack ownership,
   callback bounds and marks under lock. Only a private byte receives the
   transfer. With no write source the [realization](../../../../runtime/src/core/address_space.cpp)
   stage is empty. Mappings, permissions, backing and stack marks stay fixed.
3. After whitespace and an optional sign, the scanner widens before
   multiply/add, saturates the magnitude at the signed limit and keeps
   reading digits until a checked delimiter or NUL.
   Unsigned subtraction and a bit cast cover `INT32_MIN`. No helper sets
   guest LastError. These are all resuming outcomes.

| Completed scan | I32 result | Guest write |
| --- | --- | --- |
| No digits | 0 | None |
| In range, including both endpoints | Exact value | None |
| Positive or negative overflow | Corresponding endpoint | `publishInteger` sets `owner.windows->crtErrno` to 34 under lock |

All reads finish before publication. The [running occurrence](../../../runtime-architecture.md#runtime-component-boundaries)
pins the state across lock scopes. Only the active chain owns the invocation.
There is no guest allocation, synchronization, callback, registration,
pointer escape or deferred work. No fallible bridge operation follows the
errno assignment. Only success copies out the private result. Null,
inaccessible or wrapped reads publish guest fault detail. Refusal, faults
and exhaustion grant no return proof and publish neither result nor errno.

[Parameter placement](../../../../runtime/src/compat/process_state.cpp)
excludes the entire image and primary stack. At parameter base + 65,536,
the row exposed by [`_errno`](../../../../runtime/src/compat/crt/process_heap.cpp)
maps exactly the occurrence’s four-byte `int32_t`. TIB rows share its
claim word but have separate backing. Private image bytes cannot alias
that object. The input **can** overlap it. With `2147` in the cell and
`483648!` immediately following, starting one byte in returns 147483648
without a write. Starting at the cell clamps to `INT32_MAX` and writes
34 to the cell. The suffix stays intact. CALL mechanics, register results
and private bridge outputs have separate contracts.

## Measured from the original entries

Both revisions used the same hash-verified [images](../../../../tests/differential/workloads/qrencode/images.json),
entry `0x14d0` and preferred base `0x140000000`. Every stock and
supplemented observation returned 1 at `lifting` with
`LIFT_UNSUPPORTED_CONTROL_FLOW`. These are recovery-order diagnostics.
No PE was executed.

| Image | [Previous head](https://github.com/RecastIR/forge/commit/a9bb72f80d12cb50c8a89451b5daa2da6dbd51aa) | [Candidate](https://github.com/RecastIR/forge/commit/79a5ad309bd2c5e4ad8620f4989209c98cf88533) |
| --- | --- | --- |
| Debug, function `0x3b7e`, block `0x3c76`, CALL `0x3c88` | Unproved returning call effects at `0x3c5d` | Unknown store destination at `0x42a8` |
| Release, function `0x17400`, block `0x178eb`, CALL `0x17901` | The reload at `0x178fc` from `[RSP+0x38]` lacks a same-block RIP-relative LEA or guarded read-only chain | Identical refusal |

* **Debug** retained 48 callbacks, 5 functions, 15 single-target guest
  records and 17 external records. Only the ordered `msvcrt.dll!atoi` row
  at `0x3c5d` changed its effect label, from `other` (catalogue `Unknown`)
  to `ReadOnlyInputsExceptErrno`. Both bind `forge_rt_msvcrt_atoi` through
  thunk `0x1aff8` and slot `0x293c8`. Direct thunks bypass the callback.
  Neither an external nor a guest record exists at `0x3c88`.
* **Release** retained 4 callbacks, 18 functions, 16 single-target guest
  records and 17 external records. Both streams matched byte for byte.
  The `_stricmp` callback at `0x174dd` names slot `0x253b0`,
  `forge_rt_msvcrt_stricmp` and the errno exception. The failing function
  has no published blocks or calls. Internal staging sees the new effect
  on a different call, `atoi` at `0x17484`. The saved pointer remains unproved.

### What the partial group leaves out

Disposable logging observed the existing [return worklist and ordered scan](../../../../compiler/src/lift/recovery.cpp).
A failed indirect proof can leave diagnostic fallthrough. A failed body
can also unblock a caller for error ordering. Neither fallthrough nor
`mayReturn` certifies effects. In Debug the first worklist staged 188 bodies.
The partial group contains the root, startup, `main` and two initializers
(`0x1010`, `0x1130`) discovered during publication. Of `main`’s 107 blocks,
only the prefix through `0x3c5d` supplied ordered call records, five in all.

* The sole predecessor of `0x42a8` is the direct call at `0x42a3`.
  It has a decoded continuation but no ordered record or image-preserving
  effect. Proving the store alone would leave this call in the way.
  `getopt_long` at `0xe030` calls `getopt_internal` at `0xd9d0` from
  `0xe046`. Their staged RETs are `0xe04f` and `0xdd8d`. The latter body
  retains four unsupported `strchr` calls (`0xdb59`, `0xdbba`, `0xdc6c`,
  `0xdcad`). Its callees retain another at `0xd681`, plus DLL `fprintf`
  and `fputc` at `0xd5e5` and `0xd614`. These are deferred failures,
  separate from the first refusal. No guest return has a private-image
  preservation summary.
* `0x1aa50` was staged through **nine other direct sites** in `warnx`,
  `_lock_file` and `_unlock_file`. Its `0x1aa57` thunk call to `__iob_func`
  resolved via `0x1af98` and IAT `0x29350`. Neither the body nor this
  nested binding was published.
  The decoded fallthrough to `0x3c8a` supplies no guest edge, origin or
  proven continuation for `0x3c88`.

### Loop and proof limits

| Debug observation, both revisions unless split | Positions | Predecessor edges |
| --- | ---: | ---: |
| Actual walk at rejection, previous → candidate | 7 → 23 | 6 → 22 |
| Reverse slice of the graph available at the attempt | 195 | 209 |
| Reverse slice of the completed partial `main` graph | 282 | 318 |
| Additional caller slices ending at `0x13a9` and `0x14e1` | 161 + 4 | 179 + 3 |

Only the first row measures the [actual walk](../../../../compiler/src/lift/local_call.cpp).
It counts the producer and rejects an interfering predecessor before enqueue.
Neither run hit a budget or invalidated a local proof. The other rows
count decoded structure, ignoring interference, without admitting new
calls. The two interfunction edges are additional. As discovery progressed
the number of predecessors at `0x4283` grew from 16 to 31, including
`0x3bbb` on first entry and 30 loop arrivals. Of 42 entries at the second switch
(`0x3d3a`), eight edges to four destinations are in this slice. Even the 314
distinct edge pairs in the final `main` slice exceed 256. A complete walk
of that graph would exceed both 256 limits even without the callers.
The eight-invalidation ceiling is unchanged.

## File and inventory evidence, walking back toward entry

These are [static candidates](../a2-1/inventory.md#from-loader-to-process-completion)
cross-checked against the file, distinct from the measured stops above.

* **Option `-s`.** The [invalid-size path](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1254-L1274)
  loads the aligned writable `0x1c1e0` qword at `0x3c81` after setting
  ECX to 2. One DIR64 fixes up `0x14001aa50`. The EAX store at
  `0x3c62` covers `[0x1c014,0x1c018)`, clear of `[0x1c1e0,0x1c1e8)`.
  A positive size can loop via
  `0x4273–0x4274`. The nonpositive arm reaches the call. Earlier,
  `0x42af` branches on an option other than −1 to `0x3bc0`. The
  guarded 119-entry table at `0x1f278` feeds `0x3beb`. Only index
  115 (`s`) selects `0x3c50`, which loads `optarg` for `atoi`.
* **Frame stores.** With entry RSP = S, two pushes and `sub rsp,0x68`
  give RSP = S − 0x78. `0x3b84` forms RBP = RSP + 0x60. **If preserved**,
  `mov [rbp-0x1c],eax` at `0x42a8` writes `[S−0x34,S−0x30)`. The store
  at `0x4295` writes eight bytes at `[rsp+0x20]`, passing the address
  of `[rbp-0x2c]` as argument five. Nine more RBP stores save arguments,
  initialize locals or save filenames (`0x3b89–0x3bb4`, `0x3c34`, `0x3c47`).
  None of these 11 register-based stores has a stack-only proof here.
  All 28 RIP-relative stores write four-byte ranges clear of the cell.
  Checked pushes and CALL frames already have separate rules.
* **Earlier effects.** Of 22 calls on the reverse slice, four `atoi`
  and fourteen `_stricmp` returns have declarations. The others are
  `getopt_long`, `__main` at `0x3b90` and two `color_set` sites
  (`0x41a2`, `0x41f0`). Only the `__main` call has an ordered record.
  Its target `0xc4e0` and `color_set` at `0x1693` are staged but absent
  from the partial group. Account for argv permutation (`0xd563/0xd566`),
  long-index and option-flag stores (`0xd84b/0xd85e`), constructor and
  registration paths, and color writes through pointers. A second
  `__main` call cannot be assumed inert. Earlier iterations can select
  different cases.
* **Startup.** `0x14e1` calls `0x1180`, then `0x13a9` calls `main`.
  Earlier writes include the app type through RAX at `0x14db`, REP
  stores, locked compare/exchange, the argv copy and environment
  publication. Include the two `_initterm` calls (`0x1494` and `0x142a`)
  with initial targets `0x1010` and `0x1130`, the relocator at `0x124c`,
  `__main` at `0x1383` and services such as `malloc`, `strlen` and `memcpy` with
  unknown effects. Binding and reaching a RET leave these obligations open.
* **Pre-entry TLS.** The directory at `0x20500` names a vector at
  `0x2a038` with `__dyn_tls_init` (`0xc540`), `__dyn_tls_dtor`
  (`0xc510`) and a null terminator. The first can write through RAX at
  `0xc552` and call `0xcf90` for reason 1. The second can call that
  helper for reasons 0 and 3. CRT’s explicit reason-2 call at `0x124a`
  is the only staged origin of `0xc540`. `0xc510` and `0xcf90` are absent
  there. Neither loader entry was modeled as a pre-entry execution.
  Reaching the PE root with this vector independently vetoes the proof.

## One next step

This was the A2.REC.3a handoff. [A2.REC.3b](frame-stores.md) now measures
the frame-store proof and the next refusal.

Isolate **frame-store disjointness at `0x42a8`** in a bounded REC/MEM
fixture. Decide whether recovery can reuse a minimal stack-provenance
fact before the graph is sealed. Require agreement on every incoming and
resumed edge, a checked full-width interval and invalidation on a changed
edge, alias or clobber. [Checked returns](../../../../compiler/src/lift/lift.cpp#L841-L882)
validate the frame and modified nonvolatiles on resumption. A register
name alone supplies no evidence. [Group address analysis](../../../../compiler/src/lift/group_analysis.cpp)
consumes recovered calls and cannot justify the discovery that produced
them. Keep the separate callee, budget and TLS checks, IAT precedence
and the live 64-bit check before frame mutation. A stack fact alone
would still leave Debug unresolved.
