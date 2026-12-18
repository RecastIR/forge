# Who reaches the caller, and with which version?

[Decision](README.md) · [Storage and arguments](memory.md) · [Replay](replay.md)

Addresses below are hexadecimal Release RVAs. Line numbers in the
[entry ledger](entries.tsv) and [helper index](helpers.tsv) include the
header in `analysis/Release/inventory.tsv`. The names aid navigation.
The operands, edges and conditional effects do the work.

## Six alternatives

The valid exception-directory record for `QRcode_encodeMask.constprop.0`
covers `[3160,363a)`, lines 2199–2507. Scanning every recorded target
finds six incoming transfers at the start and none to the interior.
All five direct CALLs have the survey candidate bit. The JMP does
not. The [survey][survey] follows initial target projections and
possible fallthroughs. It leaves 34 transfers unresolved in the image.
No candidate bit, absent incoming reference or unwind record closes
the set of dynamic arrivals.

Let Q denote the object in RCX **for this invocation**.
[The input layout][layout] and loads agree on version at +0, level +4, head +8,
tail +10, Micro QR mode +18, FNC1 +1c and application identifier +20.
The caller uses a different dynamic Q on a new allocation even if a
previous object occupied the same address. A repeated pointer
to the same object requires reasoning about its prior mutations.

| Site and outer return | Reaching definition and condition | Entry-specific premise that remains open |
|---|---|---|
| `3b60 → 3b65` | `3aed → 4500` or `3b40 → 4550`. RBX holds the result across `3b08 → 4a80`. `3b0d` copies it to RCX. `3b19` takes the zero arm. | `fresh+append` needs a live successful result, readable byte payload, separate list storage and preservation through append. Only the ordinary constructor survives if mode is preserved. |
| `3bd0 → inherited` | `3bc0` reads the incoming RCX. `3bc5` takes the zero arm. No listed producer for this entry. | `borrow+inherited-return` requires a well-formed borrowed object and original return, home and alignment. The JMP pushes nothing. There is no return to `3bd5`. |
| `3c2e → 3c33` | `3c00 → 4500`. Q goes to the splitter in RDX at `3c1b` and returns to RCX from RBX at `3c20`. `3c2c` falls through on zero. | `fresh+split` needs readable terminated input, a preserved Q and valid appends. The case-conversion arm also needs separate temporary storage and its release. |
| `3d2e → 3d33` | `3d02 → 4550`, splitter `3d1b`, RCX restored at `3d20`, zero fallthrough at `3d2c`. | `micro+split+retry` requires a fresh object on every retry and the same splitter facts. Preserved mode 1 contradicts this edge. |
| `3ed7 → 3edc` | `3ea9 → 4550`, append `3ec4`, RCX restored at `3ec9`, zero fallthrough at `3ed5`. | `micro+append+retry` requires a fresh retry and the append facts. The same contradiction applies. |
| `4070 → 4075` | First `3ffc → 4029 → 4035` or later `4044 → 405f → 406e`. Each loads RCX from the current node, then tests its mode. | `list+first+later` needs every node and Q live, including across earlier encodes, list growth and `4062`, a store through the output tail between reload and test. |

[The caller slice](entries.cjs) checks the receiver against each
tested pointer and the appropriate helper argument. It allows
successful previous calls to resume on the retry and structured
cycles. The ordinary paths [release Q after use][wrappers] at `3b26`
and `3c39`. The retry paths release the current Q at `3ceb` or `3e93`
after the attempted encode, or separately on helper failure. A
successful earlier iteration supplies no proof for the next one.

### How far construction helps

* [Ordinary creation][construct] at `4500` rejects unsigned version
  above 40 or level above 3, allocates 40 decimal bytes at `4519` and
  writes version and level at `4523/4529`. The qword at `452c` clears
  **both** mode and FNC1. The 16-byte store at `4534` clears head and
  tail. No initialized application identifier follows just from these
  stores. Micro creation calls this constructor at `456f` and writes
  one at `4579` after success. The fifth argument read at `3ae3` is
  at the outer pre-call RSP plus `0x20`, just beyond the home area.
  `3db4/3df2` pass zero to `3dc3/3dfc`. `3f39` passes one to `3f43`.
* [Append][append] creates an entry at `4a90 → 49e0` with fresh
  node and copy allocations at `4a00/4a3b`, and uses `memcpy` at
  `4a52` for a positive size. With an intact empty tail, `4aa1`
  selects `4ac0`. Only Q+8 and Q+10 change. On later appends `4aa3`
  writes the **old node's** next pointer at +18 and `4aab` clears
  the new node's next pointer. Offset equality with Q's mode is
  harmless only with established separation. [Splitting][split]
  either tail-jumps at `74ef` or duplicates at `73f8`, edits the
  duplicate, calls `7230` at `74c9` and frees the temporary at `74d3`.
  Append sites include `6f81/719c/72a6/731f`.
* The listed producer for [structured encoding][structured] is
  `4120 → 59c0` followed by `4130 → 3ff0` and release at `413b`.
  The three external sites `41cc/421c/427f` enter `40c0`, which
  can construct an ordinary input at `40f3` and split at `4114`
  or construct at `4158` and append at `4173`. [The split][list]
  rejects Micro mode at `59d8`. An intact QR input follows the
  [duplication][dup] at `5a0e` through `473a → 4838 → 4500`.
  It can create further inputs at `5c18/5dc0` and link at
  `5ccd/5e65`. Include
  `5baa → 17f60 → 17f69 → 5bf0`. That cold fragment rejoins the
  interior with live frame state. Treating every function record as
  a fresh invocation would lose it. No complete list invariant or
  freshness proof follows from this shape.

Thus two sites and one arm of a third are *conditionally excluded*.
Without the producer effects they stay open. To test the shared body
without a vacuous success, each trial begins with the actual RCX
provenance at the named transfer and asks what a checked arrival there
would need. It does not combine an assumption of preserved mode 1
with an assumption that the same mode is zero.

## Can an initially zero version reach the width read?

At `317b` read Q+18. Save Q at `317e`. `318c` retains zero mode,
`319a/319d` retain unsigned version 0–40, and `31ab/31af` retain
unsigned level 0–3. This includes automatic version selection. The
caller allocates the raw object at `31ba` and passes Q again at
`31cb/31d3`. A null stream leaves at `31e4`.

[The range check](version.cjs) works from the Release instructions
of `QRinput_getByteStream`, lines 4606–4920, and
`QRspec_getMinimumVersion`, lines 5841–5859.

1. Assume the same live Q, intact mode, bounded level and no other
   writes to its version. `5307` then selects ordinary QR. For each
   [minimum lookup][minimum], R9D starts at one and R8 at `1bec0`.
   Each failed comparison increases the count by one and advances
   28 bytes. At 41 the routine returns 40 without a 41st read.
   Success at any earlier step returns the count. **Even without the
   capacity contents** every ordinary return lies in 1–40. This
   establishes neither safe reads nor sufficient capacity by itself.
2. The reaching EAX sources at `53e0` are `53a1/53c2`. Later tests at
   `5456/548a` get EAX from `5451/5485`. Each targets `63a0`. Signed
   comparisons accept the current version or request a strictly larger
   one. With mode zero and these bounds the error edges to `5684`
   cannot fire. `5472` installs the new value. An old zero must take
   an update. A positive version stays positive across retries.
3. [Conversion][convert] can therefore change the guarded value.
   In the QR success slice the seven explicit stores are the version
   store, Q's head at `535b`, list links at `5357/5674/5678` and
   bitstream resets at `53e8/5474`. The latter stores need disjoint
   receivers. Assuming no other clobber, `548e → 549b → 55a0` uses a
   positive version for padding. `5580` obtains a byte buffer and
   `558b` releases the temporary stream. `559f` returns the saved
   result. The alternative exit `5442` clears it.
4. The first downstream demand is already `31fa/31fd → 31ff`.
   The version and level index the block table. At version zero the
   source row has both block counts zero. `652e` would divide by
   zero. A check only at `65e8` is too late. The input must then
   survive another load at `3220` and the level must survive until
   `35c9`.

The positivity walk covers 195 of 288 success-slice rows under these
conditions, including 15 joins and 291 instruction/class visits per
order. Allowing Micro QR routing again admits a zero class in the
abstraction. No guest execution was observed.
The walk establishes no bound on arbitrary input traversal or recursion.

## Why the stream is still a premise

The [FNC1 path][fnc] may dereference a head at `5349` and splice a
node. The three integer guards at entry say nothing about such a head.
The [encoder][recursive] may split data and recurse at `4b74/4b8d`.
Mode switches at `4321/490d/4b27` and the structured switch at `5bc1`
have initial table projections. They need their own read and stability
arguments. The observers inventory these boundaries without asserting
that every callee access, frame depth and returning effect is justified.

For an intact stream whose bit count fits the signed comparison, let
D be the required data bytes. [Padding][padding] rejects excess,
fills gaps of at most four bits directly, otherwise rounds `bits + 4`
up to a byte then fills the remaining whole bytes. The count at
`5496` is loaded as a qword, while `55af` compares only EBP. A bound
on those low 32 bits cannot establish the full length.
[Allocation and growth][growth] start at 128 **bits of capacity**, one byte per bit.
Under the successful padding contract, 156 of 160 final size pairs
need growth, through `6103` or `61b3`. The four smaller final pairs
`(1,1), (1,2), (1,3), (2,3)` do not rule out earlier growth on a
retry. [Conversion to bytes][bytes] requests `(length + 7) >> 3` at
`625e` and writes the full-byte results at `62b2`. With exactly `8D`
live initialized bits, this produces D bytes. No such guarantee is
inferred from a non-null pointer.

[survey]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-1/inventory.md#L128-L149
[layout]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.h#L33-L66
[wrappers]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L607-L741
[construct]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L116-L155
[append]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L211-L235
[split]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/split.c#L254-L322
[structured]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrencode.c#L810-L854
[dup]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L328-L352
[list]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L1485-L1588
[minimum]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrspec.c#L108-L119
[convert]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L1112-L1135
[fnc]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L1247-L1289
[recursive]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L1013-L1083
[padding]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/qrinput.c#L1147-L1184
[growth]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/bitstream.c#L33-L88
[bytes]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/tests/differential/workloads/qrencode/upstream/bitstream.c#L184-L225
