# Static application evidence

## Independent inventory

[Manifest](../../../../tests/differential/workloads/qrencode/images.json) and private inputs

| Build | Bytes | SHA-256 |
| --- | ---: | --- |
| Debug | 578027 | `5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5` |
| Release | 483138 | `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca` |

[Reproduction](inventory.py) reads each `{Debug,Release}-1/bin/qrencode.exe`
and `gnu-asm.txt` as data. It reuses the prior independent checks of
mapped bytes, the exception directory, function extents, assembly and
imports. Each [CSV row](tables.csv) gives image, JMP, table, index, signed
little-endian dword at table + 4 × index and destination RVA equal to
table + displacement. The replay checks section and file bounds, IAT,
TLS index and fixup exclusions and executable instruction starts. It
also decodes the corrected F1 trace and compares the previously read
destinations in order. Neither guest nor Forge runs for this step.

| Image | JMP | Table | Entries | Distinct | Read in F1 trace |
| --- | --- | --- | ---: | ---: | --- |
| Debug | 0x3beb | 0x1f278 | 119 | 20 | yes |
| Debug | 0x3d3a | 0x1f454 | 42 | 5 | yes |
| Debug | 0x3631 | 0x1efcc | 14 | 6 | yes |
| Debug | 0x33cf | 0x1eef8 | 14 | 12 | yes |
| Debug | 0x754d | 0x1f5c0 | 9 | 9 | yes |
| Debug | 0x7609 | 0x1f5e4 | 8 | 8 | yes |
| Debug | 0x7b16 | 0x1f618 | 8 | 8 | yes |
| Debug | 0x395d | 0x1f004 | 14 | 12 | yes |
| Release | 0x17478 | 0x1ae80 | 119 | 20 | yes |
| Release | 0x175d2 | 0x1b05c | 42 | 5 | no |
| Release | 0x178e9 | 0x1b104 | 14 | 12 | no |

## Release byte guard

The full GNU listing agrees with the PE bytes over [0x17400, 0x17f5a).
The following windows use RVAs and Intel operands. LLVM 23.1.5 MC
identifies the decoded opcodes. The first two rows supply context only.

| RVA | Bytes | Opcode | Effect |
| --- | --- | --- | --- |
| 0x175b2 | 41 0f b6 00 | MOVZX32rm8 | EAX gets the byte at R8 |
| 0x175b6 | 83 e8 48 | SUB32ri8 | EAX minus 0x48 |
| 0x175b9 | 3c 29 | CMP8i8 | Compare AL with 41 |
| 0x175bb | 0f 87 d9 03 00 00 | JCC_4 | JA to 0x1799a, cc 7 |
| 0x175c1 | 48 8d 15 94 3a 00 00 | LEA64r | RDX gets the VA at 0x175c8 + 0x3a94 = 0x1b05c |
| 0x175c8 | 0f b6 c0 | MOVZX32rr8 | AL to EAX, upper RAX cleared |
| 0x175cb | 48 63 04 82 | MOVSX64rm32 | RAX gets the signed dword at RDX + 4 × RAX |
| 0x175cf | 48 01 d0 | ADD64rr | Add RDX to RAX and set flags |
| 0x175d2 | ff e0 | JMP64r | Transfer to RAX |

The 168 bytes end exactly at 0x1b104. The default RVA 0x1799a also
occurs 34 times in range. The other four destinations 0x17742, 0x17751,
0x17760 and 0x1776f each occur twice. The original option table still
has entry 116 leading to 0x174c0. Neither additional table enters the
first save or first reload window checked by [A2.REC.2b](../a2-rec2b/verify.py).
That fact alone cannot settle later predecessor or service obligations.

## Separate memory guard

| RVA | Bytes | Opcode | Effect |
| --- | --- | --- | --- |
| 0x178c8 | 83 3d d5 be 00 00 0d | CMP32mi8 | Compare dword at RIP + 0xbed5 (0x237a4) with 13 |
| 0x178cf | 0f 87 34 04 00 00 | JCC_4 | JA to 0x17d09 |
| 0x178d5 | 8b 05 c9 be 00 00 | MOV32rm | Reload EAX from RIP + 0xbec9 (0x237a4) |
| 0x178db | 48 8d 15 22 38 00 00 | LEA64r | RDX gets the VA at 0x178e2 + 0x3822 = 0x1b104 |
| 0x178e2 | 48 63 04 82 | MOVSX64rm32 | Signed dword at RDX + 4 × RAX to RAX |
| 0x178e6 | 48 01 d0 | ADD64rr | Add RDX to RAX |
| 0x178e9 | ff e0 | JMP64r | Transfer to RAX |

Matching RIP-relative addresses do not prove the identity of AL across
the guard. A memory comparison followed by a second read would require
a separate argument about the value observed by both accesses. This
change refuses it. No successor run identifies it as the next blocker.

## Last measured compiler boundary

[Corrected F1 events](../a2-rec2b1/follow-up/trace.json) belong to
`fd30bef63792dcf47bac99bc71c45b9edc634d2d` at `0x140000000` and
`0x143210000`. The [site ledger](../a2-rec2b1/application.md) lists each
of the thirteen reload and CALL pairs.

* Release had 17 validated bodies outside this caller. The option table
  had supplied successors. The caller failed before completed guard
  validation or partition at `LIFT_UNSUPPORTED_CONTROL_FLOW`, `0x175d2`,
  `JMP64r`, unrecognized relative jump-table dispatch. The RIP load at
  0x174d1 and save at 0x174d8 use depth 152 and entry interval [−96,−88).
  The direct CALL at 0x174dd and thirteen provisional saved bindings use
  ordinary slot 0x253b0, `msvcrt.dll!_stricmp`. The saved queries crossed
  qualified `ReadOnlyInputsExceptErrno` effects and used 9, 16, …, 93
  states and as many inspected edges, 663 of each in total. No saved
  rechecks or published slots for those thirteen.
* Debug read 228 entries. Five bodies completed guard validation,
  including 0x3b7e. No saved walk ran. The failure was
  `LIFT_UNSUPPORTED_CONTROL_FLOW` at CALL 0x3c5d via thunk 0x1aff8,
  uncatalogued `msvcrt.dll!atoi` slot 0x293c8.

**Successor results are deferred for all four image/base combinations.**
No new compiler table read, guard completion, decoded or partitioned
block, new body, saved proof count, lost or finalized identity, next
diagnostic or lowering milestone is claimed. The 403 rows above are
file evidence. Historical bindings never seed a new attempt.

## Deferred static procedure

Requires separate authorization and clean private Dev builds. Use the
[provisioned setup](../a2-rec2b1/follow-up/reproduce.md) with Python
3.12, pinned LLVM 23.1.5, Unix Makefiles and matching tools. Set `P` to
that interpreter, `PE` to the private root, `PARENT` to a clean frozen
checkout and `HEAD_SHA` to the reviewed published candidate. Start in
the clean candidate root. Use fresh, distinct build roots. Preserve
revision, tree, tool versions, cache, flags, link recipe, generated
sources, hashes, raw streams and status privately.

```bash
set -euo pipefail
umask 077
root=$PWD
d=$root/docs/research/application-workloads/a2-rec2c
t=$root/build/tmp/rec2c-observation
test "$(git -C "$PARENT" rev-parse HEAD)" = 7f29434e5780cad7e36ef69deb12dcde00f3ceba
test "$(git rev-parse HEAD)" = "$HEAD_SHA"
"$P" -B "$d/inventory.py" "$PE" | cmp - "$d/tables.csv"
mkdir -p "$root/build/tmp"
mkdir "$t"
for arm in parent candidate; do
  src=$root
  if test "$arm" = parent; then src=$PARENT; fi
  test -z "$(git -C "$src" status --porcelain)"
  export BUILD_ROOT=$src/build/tmp/rec2c-static
  test ! -e "$BUILD_ROOT"
  export CMAKE_ARGS="-DPython3_EXECUTABLE=$P"
  (cd "$src"
   make provision PRESET=dev CACHE_ONLY=1
   make configure PRESET=dev
   cmake --build "$BUILD_ROOT/dev" -j1 --target executable_contract)
  "$P" -B "$d/observe.py" "$BUILD_ROOT/dev" "$PE" "$t/$arm" > "$t/$arm.log"
done
```

[The private observer](observe.py) reuses [F1 events](../a2-rec2b1/probe.py)
and [the PE-entry driver](../a2-rec1/trace.cpp). It compiles disposable
copies, never changes production files and runs only the observer and
`tests/executable_contract --guest-base BASE PE` in IR mode. Both must
have the same outcome and error, allowing only the separator after
the code. Keep any IR private. Do not use CLI native publication or run
a guest.

1. Compare both bases within each arm. Require equal recovery events and
   failure attribution. Compare F1 event types in parent order with the
   retained corrected streams. Stop on unexplained drift. Split on
   `attempt` and exclude discarded attempts from conclusions.
2. Diff `decoded` and `incoming` pairs by function, ordered `table` and
   `dest` rows against the CSV, `validated` guards, `partition` and
   `block` records, and `body` and `retained` pairs in the settled group
   or failure snapshot. An empty body shell proves no partition. Require
   both original option sequences unchanged. Attribute and independently
   review any Debug change.
3. For every prior CALL and each new one, compare `direct`, `proof`
   (recheck bit, states, edges, storage, slot, depth, offset, verdict),
   `edge`, `reload`, `store`, `producer`, `service` and `bound`. Require
   complete predecessor agreement and the matching `validated`,
   `partition` and `published` events in the same settled attempt before
   reporting a finalized identity. Keep partial caller publication and
   group success separate. Record the first lost proof and stop on its
   diagnostic. Never relax effects, limits or ordering to recover a site.
4. Report the last completed `stage` (group, startup, analysis, emission,
   verified), failure category, stage, code, message, available location,
   opcode, bytes, target and slot. Distinguish a missing stage from a
   successful one. Stop on an independent defect, differing observation
   or need for a new proof. Preserve the evidence for review.
