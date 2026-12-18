# Conditional proof for the listed Release call

[Decision](README.md) · [Inputs and reachability](closure.md) · [Replay](replay.md)

All instruction addresses are hexadecimal RVAs in the Release listing.
The [frame ledger](frames.tsv) gives the one-based inventory lines,
including the header. `B` below is the loaded image base. `S` is RSP
in the body of `Mask_mask` immediately before an ordinary call.

## The statement that survives

For an activation entering at `7e10`, suppose control follows the listed
instructions, with no entry into the middle, replacement of the code,
unmodeled asynchronous transfer or return to another point. For now
require only that successful returns carry the index and base, stack
and relevant input state, and that the loader-visible table and code
satisfy the seal described below. The input and memory argument is
separate. A nonreturning or faulting edge supplies **no** continuation.

| Step | What the listing supplies |
|---|---|
| `7e10–7e60` | Eight pushes, subtract 56. Save width in EBP, its low 32-bit square in R12D, source in R14 and level at `S+0x90`. The sign-extended size is at `S+0x28`. Two successful allocations give scratch A in RDI and best D at `S+0x20`. Neither failure enters the loop. |
| `7e66–7e75` | Writing ESI clears all of RSI. RIP after the LEA is `7e75`. Adding `144ab` gives `1c320` in RVA coordinates. R15 gets `B+1c320`. Jump to `7e8e` without testing the index. |
| `7e8e–7e96` | R8 = A, RDX = source, ECX = width. Read the qword at `R15 + 8*RSI`. The four-byte CALL returns to `B+7e9a`. |
| `7e9a–7ef6` | R8D takes ESI, RDX takes A, ECX takes EBP, R9D takes level. EBX captures EAX before the format call. Score the result, call the evaluator, add its result. Signed `cmp r13d, ebx` immediately supplies `jle`. No flag from the indexed target is used. |
| No improvement | At `7e80` increment full RSI. `7e84/7e88` compare with eight and leave on equality. Fallthrough enters setup. |
| Improvement | Load R8, RCX and RDX with size, D and A. Update the best score. **Increment at `7f08` before the call at `7f0c`.** At `7f11/7f15` compare the returned RSI with eight and jump to setup on inequality. |
| `7f1b–7f38` | Both exits free A, return D in RAX and unwind. The allocation-failure paths share part of the epilogue and return zero. |

At the first read the index is zero. If a justified visit has index
i in 0–7, both increments produce i+1 in 1–8, with no wrap. Both
comparisons use that value **if the copy returns it unchanged**.
Each uses fresh flags. Only 1–7 loop. R15 has no caller write between
its LEA and loop exit. This establishes containment by induction.
Completing eight trips forces equality with eight on the last trip.
The proof needs neither a constant score nor a guessed call outcome.

This argument starts at the seed. Leaf checks are implications for
supplied inputs, built independently of the candidate's return.
The [worklist](settle.cjs) consumes a summary only after the current
read and destination have been justified in its model. The caller
definition audit checks that the conditional continuations compose.
It does not seed reachability with their fallthroughs.

## What the initial table tells us

[Two reviewed uses][table] supply shape. The [inventory producer][projection]
reads each little-endian VA and subtracts the preferred base. It checks
the [frozen executable digest][identity] during capture. The two use
rows are **correlated**, since they read the same eight fields. The
[source order][makers], symbols, link ownership, instruction rows and
unwind reports give additional cross-checks. Matching a name alone is
ambiguous because the Micro QR object also contains `Mask_mask0`.

* The mask object's entire linked read-only contribution is
  `[1c320,1c360)`, file offsets `[1ab20,1ab60)`. The next object
  starts with `finder.0`. The only fixed references into this span
  are `7dc4` and `7e6e`. These do not exclude computed aliases.
* The [16 projections](slots.tsv) check file and virtual backing,
  alignment, one exact DIR64 per slot against all three reports,
  and exclusion of directory spans, TLS index and function intervals.
  In order the target RVAs are `7550, 75b0, 7630, 76a0, 7710, 7790,
  7820, 78b0`. The [record checks][records] also cover each executable
  interval, function record and unwind extent. The observer assumes
  the committed listing's decoding.
* For each recorded initial VA V, use `V + (B − 0x140000000)`.
  At `B = 0x143210000`, the last qword begins at `0x14322c358`,
  selects `0x1432178b0` and returns to `0x143217e9a`. No host
  addresses participate.

**The seal is a premise.** Distinguish content, mapping, present
readability and execution permission [as the memory contract does][stable].
The supported [page-change path][protect] requires writable source
sections and views. The sealed profile excludes writable aliases,
subsequent loader writes and remapping that would change trusted facts.
It would protect this array after correct materialization. Neither the
section bit nor a digest of a PE establishes that a particular live
mapping meets the [contract][seal]. Include relocation, initialization,
IAT binding, TLS, callbacks and code/unwind stability in that obligation.

At an executed memory CALL, prove the full aligned qword lies inside
the extent **before** reading, preserve the actual read and its faults,
then compare the full loaded guest VA with the allowed entries before
changing the frame. The [existing lowering][guard] illustrates that
ordering. Replacing the guest load with a call by ordinal could hide
a fault or a different in-set choice. With R15 shifted by eight and
RSI zero the read would be in bounds and would select slot one.
Membership alone cannot recover the index-to-entry relation.

## Two independent ways to reason about returns

**Successful managed continuation.** The [ordinary call path][calls]
captures the union of modified nonvolatile registers over returning
table alternatives. Direct calls capture the callee's set. [Writes][mods]
and [tail successors][tails] contribute to those sets. The return
checks compare [both bits and marks][nv] against the caller's saved
values. The [guest return check][ret] validates stack position, guest
VA and protected identity. Status propagation precedes continuation.
The [definition join][effects] takes the intersection over returning
bodies. It grants no general memory preservation.

If this call and its bodies were admitted with complete write sets,
a successful checked return could not supply a different RSI or R15.
That suffices for the register part of the induction even without a
numeric width bound. The same reasoning covers format and evaluation.
For the external copy use the adapter argument below. This conditional
statement cannot turn a hypothetical clobber into a faithful guest
fault, prove that a service succeeds, supply mappings or certify a
caller spill. [The address analysis][spills] explicitly drops saved
stack facts across ordinary guest calls.

**Ordinary guest return.** Here is a separate sufficient argument
without using a trap as evidence. Grant an aligned, live private stack
with enough space and ordinary nested returns. Grant the QR width
w in `21,25,…,177`, level in 0–3, a live readable source F of
n = w² bytes, two successful, fresh n-byte allocations A and D, and
the stated bindings and sealed image. Buffers are disjoint from
one another, live frames and image metadata. Preserve these lifetimes
with no external interference. All accessed guest ranges and computed
addresses must be representable. The [incoming evidence](closure.md)
explains which parts remain conditional.

* With `S` aligned to 16, the entry RSP of `Mask_mask` is
  `S+0x78`. Its own return occupies eight bytes there. The level
  spill at `S+0x90` is in its caller-provided home area. Each inner
  call has a return at `[S−8,S)` and home at `[S,S+32)`.
  Size and D start outside that home. The deepest listed nested call
  is 856 bytes below S, 976 below entry RSP. This is a relative
  extent for this slice, independent of the earlier startup stack.
* [The definition and save audit](bodies.cjs) needs ECX low 32, full
  RDX and R8 and a usable RSP for each leaf. Opaque nonvolatiles may
  be saved and restored. Branches need no caller flags. Every listed
  RET restores the matching saves and supplies EAX. Slot 1 has a
  second exit for nonpositive width. Do not drop it from the audit.
* Each inner loop starts its column at zero, reads F and writes A
  at row start plus column, masks the result bit for the count and
  advances one. Both row pointers advance by w. Slot 1 subtracts one
  from a counter starting at −1 until it reaches `~w`. The other
  seven count upward from zero to w. The branch and writer checks in
  [the second pass](bodies.cjs) establish those recurrences. Thus
  the pixel offsets are precisely 0 through n−1. Only A is written
  apart from saves. The count is in 0–n. This checks footprints and
  a result bound, without claiming equivalence of the eight mask
  formulas or qualification of their opcodes.
* At `7eac`, `Mask_writeFormatInformation` reserves through
  `S−0x50`, saves RSI at `S−0x20` and leaves R15 alone. Its sole
  call at `7c93` pushes another eight bytes and resumes at `7c98`.
  `QRspec_getFormatInfo` checks mask ≤ 7 unsigned. For an admitted
  mask it reads a dword at `1b6c0 + 4*(8*level + mask)` in RVA
  coordinates. The upper bound on level is essential. Level 4
  would start beyond the 128-byte source array even for mask zero.
  The descendant has no stores and returns at `65ca`.
* The seven static byte-store sites in the writer implement
  [two strips][format]. For j = 0–7, offsets are `9w−1−j` and
  `8+w*[0,1,2,3,4,5,7,8][j]`. For j = 0–6, they are
  `8+w*(w−7+j)` and `8w+[7,5,4,3,2,1,0][j]`.
  [All 40 widths](widths.tsv) give 30 distinct in-range bytes of A.
  The result is between zero and 30. The caller resumes at `7eb1`.

### The scoring frame is the critical store proof

`7eea` enters `Mask_evaluateSymbol`. Eight pushes and `sub rsp,0x308`
give L = S−0x350 including the CALL. The two calls to
`Mask_calcN1N3` at `7b4c` and `7c2d` use L as pre-call RSP and
return to `7b51` and `7c32`. The descendant writes no data.
The evaluator returns to `7eef`.

| Relative to L | Occupant and constraint |
|---|---|
| `[0,0x20)` | Home for the descendant. Its return lies immediately below L. |
| `[0x20,0x30)` | Two fixed qword spills. |
| `[0x30,0x2f8)` | Maximum run array for 177 pixels, including a possible sentinel. |
| `0x308,0x310,…,0x340` | Saved RBX, RSI, RDI, RBP, R12–R15 in order. |
| `[0x348,0x350)` | Caller return. |
| `[0x358,0x360)` | The spill at `7a06` is in the caller-provided home at S+8. |

The window loop reads two adjacent columns in two adjacent rows
of A. Its bottom-right coordinate ranges from (1,1) to (w−1,w−1).
Row scans then read at unit stride, column scans at stride w.
For either [scan][runs], a first dark pixel creates a sentinel
at index zero and a run at one. Otherwise the first run starts
at zero. Each further pixel either increments the current initialized
dword or starts exactly one new run. After k pixels all elements
0 through the head are initialized and the head is at most k.
The row and column loops reuse the same array.

The largest write ends at `0x30 + 4*(177+1) = 0x2f8` exclusive.
There are 16 bytes before RBX. The first indices striking RBX, RSI,
R15 and the return are **182, 184, 196 and 198** respectively.
For example, a dark-first alternating line of 184 pixels could reach
the saved RSI in this layout. That is a counterexample to a proof
without a bound. It is outside the documented QR dimensions.

The descendant reads the current element and, only for odd j greater
than two and less than length−2, may read j±1 and j±2. It reads
j−3 only past j=3 and j+3 only if j+4 is below length. The
[bound check](bounds.cjs) covers 15,931 pairs of length 1–178 and
position. No assumption about the image's pixel pattern is needed.

### First copy and the real import boundary

The signed division at `7ec2` has positive divisor n. The [numerator][score]
is at most `200*(n+30)+n`, hence at most 6,303,129, and the quotient
is at most 214. CDQ sign-extends a nonnegative 32-bit value. The
truncated half lies in 0–107 and its distance from 50 is at most 57.
The reciprocal multiply in the listing yields floor(distance/5) on
all 58 such inputs. Doubling the fivefold product gives N4 ≤ 110.

There are (w−1)² windows worth at most three each. Positive run
lengths on a line sum to w, so [N1][n13] adds at most w. At most
w+1 positions per line can add 40 each for N3. With 2w lines, use
the per-width N4 bound plus `3*(w−1)² + 2w*(w+40*(w+1))`.
The maximum is 2,676,166. These sums fit signed 32 bits. On the
first trip the signed best-score comparison therefore **must fall
through** to copy. Later either outcome is conservatively allowed.
This reduces the abstract complete histories from 256 to 128.
It does not prove that each of those 128 is feasible.

The [import walk](listing.cjs) derives thunk and IAT pairs for
`calloc 17270→253d0`, `malloc 172f8→25458`, `free 172b8→25418`
and `memcpy 17300→25460`. Each thunk is an IAT JMP on the
existing frame. The [bindings][heapbind], [allocation path][alloc]
and [heap owner][heap] give vacant, private allocations on non-null
success under the managed contract. Failure and exhaustion cannot
supply a successful allocation fact.

At `7f0c` RSI is already i+1. The [copy binding][copy] consumes
D, A and n by value, issues no guest callback, and returns an address.
[Service lowering][service] passes guest argument values, updates
caller-clobbered marks when tracking origins and writes the result
to RAX. There is no guest RSI or R15 result. This is a reason for
preservation independent of the helper in the synthetic fixture.
The [adapter][adapter] validates both ranges, stages the source,
and writes D through [checked guest access][buffers]. The nonzero
n-byte write is disjoint from the frame by the allocation and
lifetime premises. No branch here needs the returned pointer.
A failed status supplies no normal `7f11`. A successful status
does not declare the service read-only or prove disjointness for
arbitrary destinations. A foreign implementation would need its own
contract.

[table]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-1/tables.tsv
[projection]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tools/qr-inventory/main.go#L203-L217
[identity]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tools/qr-inventory/main.go#L265-L271
[makers]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/mask.c#L86-L148
[records]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6/records.cjs
[stable]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/guest-memory-architecture.md#L694-L705
[protect]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/src/core/page_protection.cpp#L116-L161
[seal]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/guest-memory-architecture.md#L735-L741
[guard]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/lift.cpp#L748-L785
[calls]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/lift.cpp#L817-L888
[mods]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/group_analysis.cpp#L232-L236
[tails]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/group_analysis.cpp#L1058-L1083
[nv]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/execution_context.cpp#L234-L258
[ret]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/memory.cpp#L226-L267
[effects]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/call_flow.cpp#L56-L82
[spills]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/group_analysis.cpp#L794-L812
[format]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/mask.c#L34-L75
[runs]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/mask.c#L244-L318
[score]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/mask.c#L322-L357
[n13]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/mask.c#L188-L218
[heapbind]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/include/forge/service_signature.h#L558-L567
[alloc]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/src/compat/crt/process_heap.cpp#L21-L128
[heap]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/src/core/heap.cpp#L6-L77
[copy]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/include/forge/service_signature.h#L469-L472
[service]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/lift.cpp#L659-L746
[adapter]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/src/compat/crt/msvcrt.cpp#L417-L454
[buffers]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/include/forge/service_memory.h#L38-L77
