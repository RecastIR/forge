# Replaying the Debug getopt_long write study

[Findings](getopt.md) · [Site ledger](getopt-writes.tsv) · [Frame method](frame-replay.md)

## Offline replay

From the repository root, using Python 3.12 and the committed A2.1
[receipts](../a2-1/evidence/SHA256SUMS), run the following in Bash.
No private executable, LLVM, network access or build is needed for this part.

```bash
set -euo pipefail
A=docs/research/application-workloads
D="$A/a2-rec3"
(cd "$A/a2-1/evidence" && shasum -a 256 -c SHA256SUMS)
python3.12 -B -Werror "$D/getopt_footprint.py" | cmp - "$D/getopt-writes.tsv"
python3.12 -B -O -Werror "$D/getopt_footprint.py" | cmp - "$D/getopt-writes.tsv"
```

Both outputs were identical to [the ledger](getopt-writes.tsv), 8,170
bytes, SHA-256 `13895e138b8cf8d1104fae3ad6170710f443d3b449b3ddd4cc53d79dfa405ec3`.
The [script](getopt_footprint.py) checks the 425,528-byte archive against
its SHA-256 before decompressing it in memory. It reads three Debug
members without extracting files. `inspect.out` supplies recorded extents
and ordered import names, `llvm-image.txt` supplies IAT bases, and
`inventory.tsv` supplies the 28,239 instruction rows. The seven counts
and observed import classifications are pinned research inputs. This
script neither invokes Forge nor infers current bindings from A2.1.

1. Start at each of the seven entries. Follow direct branches and both
   conditional arms. For inventory only, continue past every CALL. Require
   exact agreement with the static candidates in each recorded range.
   The total is 687 instructions and 779 local edges counting 30
   continuations. A direct call to a single IAT jump counts once. The
   thunk adds no stack slot. There are no further guest targets.
2. Count MC store effects, including PUSH. Add CALL explicitly. Check RSP
   deltas at joins and a zero delta before RET. The ledger gives decimal
   byte offsets from each function's own entry RSP. CALL rows describe
   the return slot **if** a checked call takes place. They say nothing
   about what the target can write.
3. Remove continuations of unsupported imports. Work from leaves to callers,
   removing a guest continuation when no RET remains reachable in its
   callee. At each level intersect forward reachability with the reverse
   closure of RET. Descend from the wrapper only through sites in the
   corresponding set. These are structural upper bounds with no execution
   claim. An import classified `bound` may still fail.
4. Walk back from `dd7b` to the EBX definitions on those returning routes.
   Reject an intervening call or unexpected definition. Compare the
   constants with the ordered switch entries. No branch condition,
   argument or registration was forced in recovery.

| Ledger reach | Instructions | Sites | Meaning |
| --- | ---: | ---: | --- |
| `return-route` | 287 | 52 | Retains a route from wrapper entry back to its RET. Includes both vector writes, three RSP stores, 28 image writes, 14 pushes, four guest calls and `dc20`. |
| `prefix` | 82 | 35 | Reachable up to a stop but outside every such return route. Includes `d681` and `d5e5`. |
| `beyond-stop` | 318 | 47 | Requires continuing past a missing return, including both parser pointer writes. |

The prefix including return routes has 369 steps. As a sensitivity
check, changing only the offline CALL continuation sets gave 387 / 341
reachable / returning steps if `fprintf` and `fputc` could continue,
663 / 607 for `strchr` alone, and 687 / 687 for all three. No service
was added. A path through `d9f7 → dd76 → dd8d` already suffices to
reach the wrapper RET at `e04f` without any of those assumptions.
That branch tests for a null R8. The file's initial string pointer is
non-null. This is an example of a structural route, with no claim that
the initialized application takes it.

## Stack stores

The disposable [FrameStores](../../../../compiler/src/lift/frame_store.cpp)
queries used a fresh instance per available store, then one shared
instance per snapshot in increasing site order. Verdicts agreed.
Offsets below are decimal. The lower bound is the deepest storage
established by successful checks along all predecessors.

| Explicit RSP stores | Offsets and measured result |
| --- | --- |
| `d5ac/d5b4/d5b9`, `d64d/d65b/d66f` | Qwords at +32/+16/+24 and +8/+16/+32. All six proved in the incoming home area. |
| `e039/e041` | Dword at −16 and qword at −24. Both below the wrapper's bound of 0. |
| `d5be`, `d668/d677` | Qword at −32 below −24. Dwords at −76 and −80 below −64. |
| `db67/de2e/df4e` | Dwords at −104/−76/−104. Frame transfer first fails at `daa1` (`CMP8mi`). |
| `d6ab/d6c1/d6e2/d752/d873/d958` | Qword at −88, three dwords at −96, qword at −96, dword at −80. Transfer first fails at `d681`, an unavailable call. `d958` was absent at the attempt. |

The four indirect stores returned `unknown store destination` with zero
frame work. The application prefix did **not** issue any of these
queries at `42a3`. It refused the call itself.

| Snapshot | Staged bodies overall | Steps here | Present ledger sites | Independent positions / edges, sum | Shared positions / edges |
| --- | ---: | ---: | ---: | ---: | ---: |
| Attempt for `3c88` | 24 | 641 | 125 | 865 / 1,351 | 676 / 959 |
| After return discovery | 188 | 687 | 134 | 992 / 1,509 | 783 / 1,077 |

The largest fresh query cost 188 / 265 at `df4e`. All shared costs fit
the separate 1,024 / 4,096 limits. At the attempt `warnx` had 11
steps, `__p___argv` had none, `1aa50` was absent, and the parser and
internal function had 208 and 343. Only `d958` was missing among the
24 queried stores. The [original prefix cost](frame-stores.md#returns-charged-work-and-graph-growth)
remains 24 / 23 against 256 / 256, with the eight-replay ceiling intact.

### Conditional bounds on returning paths

Six home stores fit `[entry RSP+8,entry RSP+40)`. Eight more go straight
to a CALL. The following table gives the return slot's start relative to
the same function's entry RSP.

| Earlier stores | CALL | Slot |
| --- | --- | ---: |
| `e039/e041` | `e046` | −64 |
| `d5be` | `d5c3` | −80 |
| `d668/d677` | `d681` | −144 |
| `db67`, `de2e`, `df4e` | `db7c`, `de32`, `df67` respectively | −144 |

Each full interval lies above the indicated slot and below the incoming
return slot. The final six parser stores are downstream of `d681` on
every path and above its slot. **If** the calls execute with successful
[reservation and checked resumption](../../../../compiler/src/lift/memory.cpp#L236-L266),
the fixed contiguous stack must cover these intervals. This is a necessary
condition on a successful return. SUB supplies no storage guarantee.
One cannot use a future check to authorize an earlier write, remove a
fault or assume any missing call returns.

As a separate arithmetic check, follow only the ordinary direct chain
from [entry RSP](../../../../runtime/include/forge/process.h#L25-L27)
`0x70000fd8`. The frame adjustments and return slots subtract 48 at
`14e1`, 192 at `13a9`, 128 at `42a3` and 64 at `e046`. That gives
main S = `0x70000ee8`, wrapper W = `0x70000e68` and internal I =
`0x70000e28`. Main's pointer slot starts at `0x70000e90`, its index
at `0x70000ea4` and the parser spill at `0x70000db8`.
For this chain the 76 PUSH, CALL and explicit RSP sites across all
direct call contexts fit `[0x70000c88,0x70000e5c)`. The lower end
includes the hypothetical nested service slot through parser → warning
→ stream helper. This computation assumes unchanged frame coordinates
on resumption and never promotes an unobserved continuation or excludes
an independent origin.

## Private corroboration

The measured [#148](https://github.com/RecastIR/forge/pull/148) head
was `8c9c202279f2721e79c776cdedcea6f5f1f5b8cc`, tree
`86781f409de0eba2e7454e506ea9338ef2833a8e`. Its compiler, runtime and
tests matched `18918bf8`. The base [#146](https://github.com/RecastIR/forge/pull/146)
was `fab92031d5f4a6d3765a818e89fe86d8411b059b`. The inventory is in
[`9b214e6e`](https://github.com/RecastIR/forge/commit/9b214e6e98ce5701dfb031a0ab065f72f698619e).

Use only an existing [hash-matched Debug input](../../../../tests/differential/workloads/qrencode/images.json)
outside managed or unsettled test roots. Check the regular, single-link
file without following symlinks, including its ancestors, before and
after observation. The image had 578,027 bytes and SHA-256
`5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5`.
Use the original PE entry `0x14d0` and preferred base `0x140000000`.
All private access was read-only.

* Using [Layout](../../../../tests/integration/pe_layout.py), read the
  exception directory as little-endian `<III` records. Verify the seven
  recorded ends `d591/d622/d9c2/dff8/e050/1a95b/1aa6f` in increasing
  entry order. All 99 DIR64 sites were unique and matched the archived
  inspection. None intersects those bodies. Check section permissions
  and every relocation overlapping a field, including one starting
  before it. At `1c1e0` the sole DIR64 covers `0x14001aa50`.
* Read 24 consecutive `<Qi4xQi4x` records at `1d0c0`. Subtract the
  preferred base from nonzero pointer values. Compare names, argument
  policies, flags and values to the source, and flag targets to
  `symbols.txt`. Check 23 name and five flag fixups, zero sentinel
  and absence of any additional overlapping fixups. Independently check all 119
  signed switch entries by adding their displacements to `1f278`.
  The writable optstring pointer initially designates `1d3c0`.
* With LLVM 23.1.5 use `llvm-objdump -d --x86-asm-syntax=intel --no-show-raw-insn`
  with `--start-address` and `--stop-address` at base plus the RVA bounds.
  Compare instruction addresses and whitespace-normalized operand text
  with the archive. All 687 steps, seven import jumps and 613 rows in
  `[1180,14ed)` and `[3b7e,42b5)` matched. Check direct rel32 targets
  from the instruction end and resolve slots with `Layout.imported_slots()`.

### Host observer

Reuse the [report build](replay.md#rebuild-both-pe-entry-observers)
for `head` and `report` only, with the measured revision above and
`core+=(lift/local_call lift/frame_store)`. The archive matched all 87
Git blobs. The ordinary dependency files identified 44 first-party
inputs under `src/`. Preserve the unmodified observer. In disposable
copies of `recovery.cpp` and `frame_store.cpp` use the
[two snapshot points and graph lookup](frame-replay.md#inspect-the-work-without-changing-discovery).
At each, log the existing steps in the seven entries, including opcode,
next RVA, MC store, unmodeled and call bits, direct callee,
`hasImportReturn` and `preservesImage`. For non-PUSH stores record
`operands.ripRva(s, 0)` and the integer width in bytes. No scheduling,
new admission or mutation of the borrowed graphs is needed.

For the probe use the `stack` and `indirect` rows from the ledger
in ascending order. For each available `(fn, pc)` use this inner loop
with the same includes as the frame replay. Construct `shared` once
per snapshot. Skip missing bodies and steps.

```cpp
const auto &s = staging.at(fn).cfg.steps().at(pc);
const auto op = integerInstruction(s.opcode);
if (!op || op->form != Form::Store || op->op != Op::Mov) {
    std::abort();
}

FrameStores fresh{inputs, graph, instructions, operands};
for (auto *query : {&fresh, &shared}) {
    const auto why = query->check(fn, s, op->width / 8);
    llvm::errs() << "@verdict " << fn << ' ' << pc << ' '
                 << why.value_or("proved") << '\n';
}
```

Log `positions` and `edges` before and after each check, including
early exits. At containment record RSP, floor, start and end. At the
first failed `proof.transfer` record its PC, opcode and whether
`proof.graph({function, pc})` is available. This distinguished
`daa1` (available, no recognized register transfer) from `d681`
(unavailable). Recompile these two units and relink the same report.

A second diagnostic pass also compared ordinary fallthrough forms
against the [lowering dispatch](../../../../compiler/src/lift/lift.cpp#L526-L563).
It found 29 unmatched sites in both snapshots. They comprise 20
`CMP8mi`, two `CMP64mr`, one `CMOV32rm`, and three `CDQ` / `IDIV32r`
pairs. MC reports unmodeled effects at those three divisions and the
seven staged returns. A zero MC store bit alone is insufficient for
a preservation proof. These are additional static limitations. No
instruction was qualified and no later diagnostic order is implied.

Run the ordinary report, the frame queries and the additional diagnostics
twice each, both ordinarily and with [host ASan/UBSan](frame-replay.md#quality-and-resource-safety).
Use one serial slot and a 30-second timeout per observation. All 12
returned 1 at `lifting` with `LIFT_UNSUPPORTED_CONTROL_FLOW`. After
removing only the extra log rows, each stdout and stderr exactly matched
the earlier report, including 48 callbacks, five partial functions,
15 single-target guest and 17 external records. The SHA-256 values were
`35c6e7dc1301c8e10a2bc3600c4f8bad9e580802eebbbf11212d8bbde85f9afb`
and `2b53062d20afa96cce258a27902e2d605b18548a438f43a976d198d945a9330a`
respectively. Each diagnostic variant also repeated byte for byte
with and without sanitizers. Maximum observed wall time was 0.771 s.

## Controls and limits

* For `0 <= a < b < c <= 64`, enumerate each anchor and apply the
  [index recurrence](getopt.md#the-two-qword-writes-to-argv) exactly
  `(c-a)/g` times. Check return to each anchor, one visit per cycle
  destination across `[a,c)`, and the anchor multiplicities. All 43,680
  triples and 1,441,440 steps passed. For `M = INT_MAX`, also check
  `a,b-1,b,c-1` in `(0,1,M)`, `(0,M-1,M)` and `(M-2,M-1,M)`.
  Finite checks supplement the interval argument.
* Exercise both touching boundaries and every overlapping start for
  widths four and eight. In disposable Python inputs the checker rejected
  a different archive, two one-byte intersections, a POP pivot, differing
  join offsets, a shortened extent, an unbalanced return, an unknown
  import, a changed import cut, a store crossing the return slot and
  a changed return constant. No PE bytes or checked expectations changed.
* The host compiler subset and observer were instrumented and exercised.
  Prebuilt LLVM, runtime and guest code were outside sanitizer coverage.
  The [existing signedness warning](replay.md#check-formatting-ownership-and-targeted-lint)
  at `operands.cpp:179` remains. The original report link also warned
  about passing a path to `-fuse-ld`. The probe links used `--ld-path`.
  Formatting, Python indentation, 161/161 ownership checks and local
  link checks passed. CPU-D9 selections and qualifications are unchanged.
  No provisioning, full build, broad lint, native product, hosted run, guest execution
  or qualification. The holds, quarantines, failed #132, #129 and #133
  freezes and redistribution restrictions remain.
