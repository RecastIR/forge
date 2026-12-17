# From process entry to the two saved arguments

[Loop and handoff](README.md) · [Replay](replay.md) ·
[Startup checks](startup.py) · [Optional image corroboration](image.py)

These are conditional statements about the pinned Debug layout and the
managed services in the parent draft. They do not establish an executable
path to `main`. The archive supplies the decoded operands, exception ranges
and fixup positions. The read-only image check additionally confirms the
initial field values, permissions and switch bytes. Every indirect load
still needs the right **live** contents. In particular, a writable initial
value cannot stand in for a checked load.

## Which path publishes arguments?

The console entry `14d0` writes zero via `21250 → 27e40` and calls `1180`
at `14e1`. The other explicit reference, `14c1` after a write of one,
belongs to the GUI stub. Do not combine the two origins. With the
[managed entry RSP](../../../../runtime/include/forge/process.h#L25-L27)
at `0x70000fd8`, the root home area and CALL use 48 bytes. Five pushes,
`0x90` bytes and the next CALL use 192. The startup caller therefore
holds RSP at `S+8` between ordinary calls. The initial thirteen-qword
clear at `119c` covers guest VAs `[0x70000f10,0x70000f78)` with forward
direction. It does not initialize the future pair.

1. The nominal console path bypasses `GetStartupInfoA`. `11b2` and `11c2`
   read the TIB self pointer at `GS+0x30` and then its stack upper bound.
   The [managed rows](../../../../runtime/src/compat/process_state.cpp#L141-L156)
   start with that bound at `0x70001000` and are writable. Require those
   bytes intact and an uncontended exchange at `11ec` via `212a0 → 27df0`.
   The archive splits the LOCK prefix and `11ed` operation. The retained
   compiler step starts at `11ec`. The busy path can wait at `11e6` or
   recognize the same owner at `13f0`. Neither is a fresh-state witness.
2. `212b0 → 27df8` names the startup state. Initial zero takes `120e`,
   writes one at `148e` and calls `_initterm` at `1494`. That call must
   return with state one for `1223` to take the second range at `142a`.
   `142f` sets two and the ordinary owner releases the lock. State one
   on entry leads to `_amsg_exit` at `140c`. An already initialized
   state can pass `1214/1229` and reach `1231` **without either table**.
   That path would need an independent proof of what remains in `24028`,
   `24030` and `24038`.
3. The [table walker](../../../../runtime/src/compat/crt/initterm.cpp)
   reads a qword at a time, skips nulls, releases its read borrow before
   dispatch and stops on terminal results. The two ranges in `.CRT` are
   writable. Confirm the ranges, targets and matching callback returns,
   including any writes by the first callback before the second read.

| Call | Initial half-open range and entries | Relevant actions |
| --- | --- | --- |
| `1494` | `[2a018,2a028)`, null then `1010` | Writes to `27e28 27e24 27e20` and `24020`. The console call at `10b5` selects app type 1. `1077/1087` fetch `_fmode/_commode` via `21240/21230` and slots `29390/29380`. `1085/1095` target those separate cells. `c500` returns zero. The initial dword at `1c100` is −1, excluding the `10ff` math-handler path on this pin. |
| `142a` | `[2a000,2a010)`, null then `1130` | `21370 → 27e10` supplies new mode for `24018`. `21330 → 27e00` supplies wildcard mode. Both start zero. `116e` supplies count, vector, environment at `24038 24030 24028`, and the pointer to `24018` as argument five. |

The [checked service](../../../../runtime/src/compat/crt/crt_parameters.cpp#L193-L281)
validates the modes and destinations and reads the environment cell.
It publishes count, vector, environment and the imported `__argv` cell
only on successful creation of C. C holds the pointer array followed by
all CRT strings. [Zero-initialized storage](../../../../runtime/src/core/instance.h#L26-L38)
provides the null slot left between them by
[copyArguments](../../../../runtime/src/compat/crt/process_heap.cpp#L54-L84).
The count, vector and environment outputs here are distinct. The
[DLL data cell](../../../runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage)
is a fourth destination.

**Failure matters.** `1130` returns without checking the integer result.
The host fixture forced allocation failure, observed OK with −1 and errno
12, and found all four initial outputs still zero. With n = 0 the later
size calculation yields eight, the `1333 → 149e` path skips the strings
and `1375` can still write a perfectly valid zero word. A zero word and
a live allocation are insufficient to infer a successful publication.
Stale nonzero outputs are a separate unsolved case.

## The relocator probe

`124a` explicitly calls the initial `211d0 → 204e0 → c540` target with
reason 2. Both constructor bounds in that arm equal `2a058`. It can set
`1c0c0` to 2, initially already 2. There is no inner callback on this
arm. This observation covers neither pre-entry loader notifications nor
other TLS reasons or changed targets. The initial TLS entries at
`2a038/2a040` alone provide no prior-effect guarantee.

The `124c` call enters `c8d0`. On a fresh zero guard at `27e50` it writes
one. The header walk at `d230` sees DOS and PE signatures, PE32+ and 19
sections. The requested scratch size is `align16(40 × 19) = 0x300`.
Equal initial pseudo-relocation boundaries at `211a0` and `211b0` both
name `21ba0`. Their zero difference would skip record writes **after**
the probe. It does not skip `c929`.

| Question | Evidence and limit |
| --- | --- |
| Can the helper be recovered normally? | There is no covering exception record for `[d490,d4c2)`. The first instruction is `PUSH64r`. [Inferred leaves](../../../../compiler/src/lift/leaf_recovery.cpp#L54-L70) reject [stack instructions](../../../../compiler/src/lift/operands.cpp#L54-L61). The retained snapshots contain `c929`, no `d490` body. [Deferred leaf recovery](../../../../compiler/src/lift/recovery.cpp#L1538-L1548) is later than the measured failure. This is a predicted constraint. |
| Which bytes would the helper touch? | Eight pushes and `0x48` put the caller at `0x70000e60`. `d498` reconstructs that pointer. The request is below one page, so `d4bb` would OR zero into `[0x70000b60,0x70000b68)`. A nonzero old guard would take a different path. |
| Are the bytes ready? | The outer stack starts with only the [return slot](../../../../runtime/src/core/process.cpp#L236-L246) marked. The [callback frames](../../../../compiler/src/lift/memory.cpp#L269-L285) start at `0x70000eb8`, the nested argument call at `0x70000e78`. The helper pushes reach `0x70000e48`. No identified earlier ordinary stack write on this path reaches the probe. Require no independent writer. |
| What would strict checks do? | A [modify](../../../../compiler/src/lift/memory.cpp#L54-L82) requires all eight bytes concrete. Fresh stack would fault. A checked host read/write validation faulted at the first byte, then at offset four after a partial write, then succeeded only after a full seed. This last case is a test control. No initialization policy changed. See [stack probes](../../../guest-memory-architecture.md#stack-probes). |

## From the original block to the application copy

Continue **conditionally** past the earlier obligations. `1258` registers a
filter and `126c` saves its predecessor via `21290 → 27e80`. `126f` goes
to `1aa40`, which exchanges the invalid-parameter handler at `28a20`.
`1274` enters `c6e0`. `1280` stores the image base at `24010`.
`1287` uses `21220 → 29368` to obtain the command-line cell. The scan can
write the suffix pointer at `24008`. The nominal console path skips
`1308`. Require all of these services, reads, registrations and returns
to succeed with the relevant state intact. No installer is evidence that
its callback has run.

### Size and ownership

Write L for the managed command's byte length excluding NUL and h for
the nonempty executable name's byte length. The
[serializer](../../../../runtime/src/compat/win32/process_parameters.cpp#L15-L86)
requires `L ≤ 32766`. The [parser](../../../../runtime/src/compat/crt/crt_parameters.cpp#L15-L79)
consumes at least a separator and one encoded byte per extra word, even
for an empty argument. Quoting cannot shorten the raw name. Decoding
does not expand the non-separator bytes. Thus `h + 2(n−1) ≤ L`, and
the decoded payload B including all string terminators is at most
`L−(n−1)+n = L+1`. These bounds apply to canonical managed inputs.

| Name bytes | Maximum n | Maximum `8(n+1)` | Upper charge for C, V and n copies |
| ---: | ---: | ---: | ---: |
| 1 | 16,383 | 131,072 | 4,522,238 |
| 21 (fixture path) | 16,373 | 130,992 | 4,519,518 |

The [charge](../../../../runtime/src/compat/crt/process_heap.cpp#L10-L53)
is `2 × (8(n+1) + B) + 256 × (n+2)` bytes. It excludes previous heap
use, separate process storage, commitment limits and host overhead.
No allocation is guaranteed by this inequality. The [host fixture](checkpoint.cpp)
attains each n with one-letter words and one final two-letter word, observes
the original CRT block's full extent and null slot, and rejects a
32,767-byte command before retrying. It does not allocate thousands of
application strings.

* `130e` captures n in EBX. `1314–131f` compute `8 × sext32(n+1)`,
  within the bounds above without signed overflow. `1322` must return
  a non-null fresh V. Only **after** that call does `1327` reload C
  from `24030`. `132e` saves V in RBP. A changed global could therefore
  mix publications. Preserve EBX, R12, both blocks and the image fields.
* With n positive, the byte offset starts at zero and the limit is `8n`.
  At each `1340` the prefix already copied has distinct live string
  allocations. `1344` measures the selected C string. `1349` includes
  its NUL, `1350` obtains its destination and `1358` stores that pointer.
  `135d` reads the source slot **again**. Require the same source and
  length, successful `memcpy` at `1368` and nonvolatile preservation.
  The offset advances by eight at `1364`. `1370` repeats until the limit.
* `1372/1375` address and explicitly clear the final qword. `137c`
  publishes V. C remains live through the DLL cell. The copied strings
  are separate heap objects, including the program name. A null V fails
  the first attempted slot write. A null string allocation can be
  stored in an intermediate slot before the positive-length copy faults.
  These paths do not complete publication. Unpublished managed blocks
  remain with the process until release or teardown.

## What the two `__main` calls can change

At `1383` the helper `c4e0` tests `27de0`. A nonzero guard returns at
`c4ea`. A fresh zero writes one at `c4f0` and tails to `c470`. The
read-only reference at `21190` points to `1b1a0`. The initial list is
a −1 count marker, a single relocated pointer at `1b1a8` to `1b190`,
then zero at `1b1b0`. The scan and reverse walk therefore have one
constructor on this layout. `c4a0` calls it, `1b190` tails to `1510`
and that thunk requests registration of `1520`. The dispatcher then
requests `c430`. Both go through `14f0/14f4`.

[Managed `_onexit`](../../../../runtime/src/compat/crt/termination.cpp#L23-L55)
appends a target and site to the process registry. It does not dispatch
the target. On exhaustion it can return OK and null, writing LastError 8
and errno 12. The wrapper converts the result to zero or −1. Neither
registration result is a proof about later exit handlers. For this
prefix require a distinct registry and error storage, a checked target
and preserved live bytes across the helper. At `3b90` the guard should
still be one. If it is zero again, re-establish the entire constructor
and call proof. An unknown writer cannot be dismissed by assuming the
fast return.

### The mixed reload at `139f`

`1388` loads the relocated reference at `21210` to slot `29348`.
`138f` reads the environment at `24028`. `1396` loads ECX from `24038`,
`139c` follows the import slot, `139f` writes the environment qword and
`13a2` reloads RDX from `24030`. The initial `.idata` section is writable.
The [managed data binding](../../../runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage)
must protect the slot and point to the distinct writable `__initenv`
cell at CRT base + 8. `__argv` is at base + 24. The prior environment
value alone cannot prove this destination.

| If the destination is unproved | Consequence for this call |
| --- | --- |
| Overlap only the global count of the pair | ECX has already captured n. The global can be wrong for other users. |
| Overlap even one byte of `24030` | The later RDX reload may change. A qword starting at `24037` spans both fields. |
| Overlap `V[n]`, a string or the guard | The pair may still compare equal while another precondition fails. |
| Overlap a future save before `main` | The subsequent exact saves replace those bytes, provided control, source values and frame survive. |
| Change the globals after both saves | The loop reloads the stack. It does not reread either global for these two arguments. |

The [bit-vector checks](lifetime.py) use the parent's conservative count
envelope for address lemmas and tighter canonical bounds for size.
They treat partial scalar overwrites as unknown. Separate little-endian
examples distinguish overlap from changed bits. These are counterfactual
tests. They show what an unjustified alias assumption would lose, without
evidence of an actual overwrite in the application.
