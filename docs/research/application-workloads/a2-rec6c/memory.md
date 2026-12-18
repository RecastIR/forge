# Storage, helper effects and the CALL boundary

[Decision](README.md) · [Caller inputs](inputs.md) · [Replay](replay.md)

Addresses and stack offsets use hex. Sizes and counts in the text use
decimal unless prefixed. P is RSP after the prologue of `3160`. The
[helper records](helpers.tsv) give instruction ranges.
All conditional results below require stable listed code, valid mapped
storage, ordinary Win64 returns, no unaccounted incoming transfer or
callback, and no hidden alias or unmodeled mutation of protected bytes.
A failed read, nonreturn or service failure earns no continuation.

## Stack and spill provenance

A call at `3b60/3c2e` follows a 56-byte frame adjustment, at
`3d2e/3ed7` an 88-byte adjustment and at `4070` a 72-byte adjustment.
Each leaves at least 32 bytes of outgoing home space. Given RSP = 8
mod 16 at each outer entry, the call site is aligned. `3bd0` inherits
the entry stack unaltered. Inside `3160` eight pushes plus `sub rsp,a8`
give P = entry RSP − 232. XMM6 is saved at P+90.
The [frame check](graph.cjs) matches prologues to unwind data. This is a shape
check. It does not establish page availability, recursion depth or
the integrity of saved bytes.

| Half-open bytes relative to P | Definition and later use |
|---|---|
| `[0,20)` | Outgoing home. Every nested call may destroy it. |
| `[28,30), [30,38), [38,40)` | D at `31d8`, E at `3271`, K at `3295`. The last replaces a dword count from `322a` after the count reload at `3269`. |
| `[40,44), [44,48)` | Data length at `3243` lies just below the version V saved at `3239`. V is the dword from `3220`. |
| `[48,50), [50,58)` | The count from `328b` is read at `32a9`. On the first block loop only, `32cc/32d1` save RBP and RDI, restored at `3324/331f`. |
| `[58,5c), [5c,60)` | Zero mode used to start the remainder counter, then parity length in the next dword. |
| `[60,74)` then selected bytes in `[60,84)` | `31ff` supplies R8 = P+60 for five dwords. The same storage later holds the filler, including width, frame, coordinates, direction, bit and mode. No read of padding is assumed. |
| `[e8,f0), [f0,f8)` | Outer guest return and the Q spill at `317e`. The latter is inside the incoming home area. |

[The backward walk](loads.cjs) follows every demanded byte independently
of the forward token transfers. For V at `338a` it crosses four calls
and twelve other pointer stores. For V at `34be` it crosses fourteen
calls and fifteen other stores. For Q at `35bb` it crosses nineteen
calls and eighteen other stores. [The byte ledger](loads.tsv) lists
each site. The conditional fixed writers are unique. The other stores
need receiver and range proofs on all loop iterations.

There is a second copy of V. The instructions at `3235/323f/324b`
pack it with the data length and `3255` writes the pair to R. This
can corroborate the spill's initial value. The later width path
actually reads P+44. An intact R alone cannot justify replacing that
read or assuming the two copies are still equal. R has already been
freed by the remainder lookup.

The most deceptive direct stores are in `6a20`. Its frame depth is 264
plus the return slot. Thus `6a39 [rsp+118]` writes P+8 and
`6cbc [rsp+110]` writes P. Both lie in outgoing home space. Neither
touches the version. This conclusion still requires an intact RSP.
The numeric offsets inside the two functions are incomparable until
converted to the same frame coordinates.

## Raw object and block partition

All allocations below are **successful, distinct live identities** for
the conditional argument. A null result at `31c5/31e4/327a/32a1/33ac`
leaves the prefix. [The raw source][raw] and the listing agree on the
following relationships.

| Identity | Creator | Borrowers and release |
|---|---|---|
| R | `31ba` allocates 56 bytes, saved in RBP | Raw fields, block setup and `2fc0`. Free at `34b9`. |
| D | `31d3 → 5580 → 625e` with intervening callees | Packed data, 9–2,956 bytes in the source domain. Free at `349d`. |
| E | `3264` | Parity, 7–2,430 bytes. Free at `34a7`. |
| K | `3290` allocates 24 bytes per block | One to 81 descriptors, 24–1,944 bytes. Free at `34b1`. |
| F | `33a1 → 65d0`, allocation at `6613` | Separate working frame. Retained at `35cd`. |

For version v and level l, `64e0` uses `1b940 + 8(4v+l)` and
`1bea0 + 28v`. Its single-group writes at `6526/6540/6545` and
two-group writes at `657c/6584` each cover exactly 20 bytes beginning
at P+60. The [block table and formula][blocks] give counts a and b,
total n = a+b, total parity E bytes and data D bytes. For each of
the [160 source rows](bounds.tsv), a ≥ 1, b ≥ 0,
`d = floor(D/n)`, `D = nd + b` and `e = E/n` is integral in 7–30.
The short group gets d data bytes per block, the long group d+1.
There are 32 single-group and 128 two-group rows.

`32ae → 356d → 332e` skips the first loop and leaves the original
RBP/RDI in place. The source counts exclude that arm, but the
instruction analysis retains it. On the normal arm RBP temporarily
walks E while R and the pointer to P+60 are saved. The two paths agree
again at `332e`. The second group may be empty. `338a` receives the
first group's exit without a second group, the structural nonpositive
shortcut, or the second group's exit. All retain R and the version
under the stated effects.

In both loops each descriptor gets lengths at +0/+4 and D/E cursors
at +8/+10. `330d` writes `[rbx−14]` **after** a stride of 18 hex, so
it still writes +4 of the previous descriptor. Cursor advances partition
D, E and K exactly. The [interleaving formula][interleave] in `2fc0`
uses quotient and remainder by n. Only the last b data positions need
the short-group adjustment at `3038`. The independent index check
covers every data and parity offset once per pair, 220,728 positions
in all, without examining payloads.

### Required effects before width is even known

Both `3310` and `337e` call `6a20`. In the [RS source][rs] the parity
range is cleared before processing nonempty data. Each data byte then
requires an overlapping move of e−1 bytes from offset one to zero.
The two move sites serve different feedback cases. With d positive,
exclude the zero-data edge `6aa9 → 6bd0`. Deleting `6a7c` cuts every
route to the successful exit at `6bd0`. Deleting both `6b06` and `6b9b`
does too. Neither individual move site is necessary. Restoring the
zero-data edge defeats the second cut. Parity lengths over 30 can
bypass this logic through `6dbb`, which the source domain excludes.
The caller does not test this helper's status.

The [import ledger](services.tsv) resolves the thunks to IAT slots
`25470` and `25468`. `memset` and `memmove` lack entries in the
[shared catalogue][services]. The same holds for `realloc` and
`_strdup`. Their use depends on the input and route. Even correct
allocation and release services leave these effects unresolved.
Generator scratch, mutable lookup state, initialization, ordering and
interference still need justification. The static service comparison
does not predict the compiler's first diagnostic.

## Width, frame construction and filling

1. `338a` loads V into ESI. `3395/3397` pass it to `63f0`. `6405`
   reads the width at `1bea0 + 28 × sign_extend(V)`. `339c` passes V
   again and `339e` saves the returned dword in R13D. The six rows
   of `63f0` write neither ESI nor memory.
2. `65e0/65e5/65e8` check unsigned `V−1 ≤ 39`. `6603` uses the
   same stride. The normal allocation is `calloc(w²,1)` after a
   32-bit multiply and sign extension. The only writes to R10 are
   the result at `6618` and zero at `69b9`. `692b` returns it.
   `33a6` saves RAX in R14. `33ac` discards zero. Even with the
   spill evidence removed, a non-null result constrains the version
   **used there**, assuming correct execution. It establishes neither
   equality to the converted version nor safety of the previous read.
3. The [capacity values][capacity] give 21, 25, …, 177 and squares
   of 441–31,329. No overflow occurs in that domain. The declared
   read-only section, map, symbol and absence of intersecting DIR64
   fixups support the access locations. [The audit](audit.cjs)
   also checks the two finder arrays, alignment table, version bits
   and `1b528`. The receipts project no complete byte values for
   these data. Source hashes and strides alone cannot prove deployed
   contents, stable mapping or the range of every optimized store.
4. [The constructor][frame] zeroes the frame then marks reserved
   areas. [The geometry check](bounds.cjs) independently counts the
   finder, separator, format, timing, alignment, fixed dark cell and
   version areas, accounting for overlaps. The [marker spacing][markers]
   has a nonzero divisor when used. All source rectangles fit.
   This checks source geometry. It assumes the corresponding machine
   stores have those effects.
5. `33b2–33e7` install F at P+68, width at P+60, x = y = w−1 at
   P+70, a pair from `1b528` at P+78 and zero mode at P+80. Under
   [the filler initialization][filler], direction and bit start at
   −1. `3040` first returns the bottom right, then scans alternating
   column pairs. Starting with right column w−1, descend by two to
   8. The next pair skips timing column 6 and begins at (5,9)
   heading down. For these widths there are an odd number of pairs
   through 8. The opposite corner adjustment at `3130` is outside
   this source recurrence. Continue with pairs starting at 3 and 1.
   The bounds check counts 472,640 positions over 40 widths, without
   repeats, and exactly `8(D+E) + remainder` unreserved cells per width.
6. `33ff/3458` get data and parity. `3413/3463/34f1` obtain cell
   pointers. The byte stores are `3424` (after the test at `3421`),
   `3484` and `34e3`. Zero results take failure cleanup. The source
   lifetime argument needs every returned address in F, preserved
   filler state and no clobber of earlier objects. A null check alone
   cannot supply that range.

## Final reload and return

[All 19 free sites](frees.tsv) in the caller are classified separately.
Only `349d/34a7/34b1/34b9` can precede the call on a path to it.
Each is necessary. Immediate operands come from P+28, P+30, P+38 and
the restored RBP. The direct free of F through R14 at `3500` is shared
by failure cleanup and the post-call suffix. Neither route from that
free can reach the goal in the activation. The returned mask buffer
can be freed at `3630` only after the call. The suffix classification
uses the caller's fallthrough edges without analyzing the callee.

`34be` reloads V from P+44 for `6410`. Either `34d1` goes directly to
`35bb` or `34e8` gets there after remainder writes.
[The mask call in source][mask] corresponds to lines 2479–2483 of the listing.

| Instruction | Required fact at this point |
|---|---|
| `35bb  mov rax,[rsp+f0]` | RAX recovers this Q. Pointer, allocation and initialized fields are still valid. |
| `35c3  mov rdx,r14` | F is live, readable, initialized and separate from the stack, image and other live objects. |
| `35c6  mov ecx,r13d` | The same QR width w that sized F. |
| `35c9  mov r8d,[rax+4]` | A fresh dword access. Even if Q is unchanged as a pointer, its level needs its own 0–3 guarantee and semantic identity. |
| `35cd  call 7e10` | P is aligned with home `[P,P+20)`. The push needs writable `[P−8,P)` for `base+35d2`. Preserve the outer return separately. |

[Forge's return checks][returns] cover alignment, shadow room, stack
position, the VA and a protected marker. Successful nonvolatile checks
support carrying R13/R14. Neither validates an allocation generation
or Q's pointee. A foreign return, failure or exception must never
produce the ordinary continuation.

## Which facts the existing analysis can carry

[The guest-call address trace][guest] joins returning targets and
clears spill knowledge on return. Even granting favorable handling
of allocation thunks, `31d3` separates `317e` from `31ea`, and the
mandatory first group on the source path separates `3239` from
`338a` by the guest call at `3310`. [Memory tracing][trace] can
record a dword store while the shown address reload rule requires
64-bit moves. [Service results][service] can represent bounded process
storage for singleton sizes. [Definition effects][definitions] meet
information from returning targets. None of these observations
establishes the complete object, range and preservation relation
above. A missing analysis fact does not mean the guest overwrites
the bytes.

## Counterexamples to shorter arguments

These are altered assumptions or arithmetic witnesses. No claim is
made that the pinned executable realizes any of them.

* **Interval without identity.** Suppose the stream selected v = 1
  and a lost spill supplied 2. Both versions pass the later range
  check. Both width uses may agree on 25 even though the data were
  partitioned for width 21. Thus retaining just the range is weaker
  than the required version link.
* **Successful allocation without bounded writes.** Keep w = 21 and
  bit = −1 but take direction = +2 at `1b528`. After the first
  position (20,20) and its left neighbor, the next vertical move
  takes y to 22. `3071` checks equality to 21. The candidate read
  offset is `22 × 21 + 20 = 482` in a 441-byte frame. The actual
  source supplies −1. The point is that the missing initial value
  matters even when allocation size and non-nullness are granted.
* **Address without lifetime.** Substitute R14 for RBP at `34b6`.
  The RDX bits still match F after the free. The allocation has
  ended. A later allocation reusing that address would be a new
  owner. [The controls](challenges.tsv) reject the old proof.
* **Valid pointer without a valid level.** Let the last remainder
  helper preserve Q's address but lose its level guarantee. A possible
  value 4 at Q+4 reaches R8D with no new test. A change from 1 to 2
  would pass a range check while changing the encoded level.
  The direct predecessor cannot vouch for the returning one.

## Memory and Resource Safety

The [CRT adapter][allocation] checks the managed invocation and
multiplication, then delegates to [the heap owner][heap]. The owner
looks for vacant storage and publishes a distinct registered block
or rolls back. [Value-initialized backing][storage] supplies zero
bytes on successful calloc. Release looks up an exact base and
withdraws the mapping before destroying storage. This supports the
model under correct bindings, valid arguments and successful calls.
The pre-call guest borrowers are Q and its list, the conversion
temporaries, D/E cursors in K, R's reads and the filler borrowing F.
The forward cursor checks separate base identities from interior
and one-past positions. The table and byte checks exercise the
relationships above. They do not verify arbitrary pointer aliases,
global interference, stack exhaustion or the native runtime.

[raw]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L44-L149
[blocks]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrspec.c#L190-L256
[interleave]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L157-L188
[rs]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/rsecc.c#L83-L149
[services]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/runtime/include/forge/service_signature.h#L639-L689
[capacity]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrspec.c#L43-L96
[frame]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrspec.c#L426-L514
[markers]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrspec.c#L269-L346
[filler]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L278-L351
[mask]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L431-L513
[returns]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/compiler/src/lift/memory.cpp#L211-L260
[guest]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/compiler/src/lift/group_analysis.cpp#L780-L812
[trace]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/compiler/src/lift/group_analysis.cpp#L424-L447
[service]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/compiler/src/lift/group_analysis.cpp#L720-L778
[definitions]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/compiler/src/lift/call_flow.cpp#L56-L82
[allocation]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/runtime/src/compat/crt/process_heap.cpp#L83-L129
[heap]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/runtime/src/core/heap.cpp#L6-L77
[storage]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/runtime/src/core/instance.h#L26-L36
