# Static PE-entry observations

Both builds used the [frozen manifests](../../../../tests/differential/workloads/qrencode/images.json).
The Debug image is 578,027 bytes, SHA-256
`5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5`.
Release is 483,138 bytes, SHA-256
`3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
The [observer](probe.py) checked size and hash before inspection. For
each image and revision the event stream and failure were identical at
`0x140000000` and `0x143210000`. [proof.json](proof.json) records each
pair once, with the trace digest. The regular contract gave the same
failure at each base. The CLI emitted an incomplete recovery diagnostic
and no product. Neither image ran.

## Release

At the integrated base the [CRT admission record](../a2-crt1/native/admission.json)
reproduced exactly. The ordinary slot load at `0x174d1` supplies the
direct register CALL at `0x174dd` through the qword save at `0x174d8`.
That call binds. At `0x17901` the previous walk stops at the reload and
reports an unsupported register CALL. The subsequent twelve calls are
unreached there.

[Independent inspection](../a2-rec2b/verify.py) rechecked the complete
GNU instruction listing against mapped PE bytes, exception records and
ordinary imports. The function starts at `0x17400`. Eight pushes and
an 88-byte allocation match the unwind information. For the current
RSP S, the save is `[S+56,S+64)`, or `[-96,-88)` relative to entry RSP.
The preceding path ends in an exit thunk. Entry 116 of the 119-entry
option table reaches `0x174c0`. The other two table inventories have no
entry into either of the first two windows. The sole direct transfer
into them is the JNE at `0x174e1` to `0x178eb`. This cross-check of the
input cannot certify a completed compiler graph.

The candidate's first walk from `0x17901` saw these predecessors in order.

| RVA | Obligation |
| --- | --- |
| `0x178fc` | RAX reload selects the exact eight-byte demand. |
| `0x178f9`, `0x178f2`, `0x178eb` | Argument setup leaves the saved bytes intact. |
| `0x174e1`, `0x174df` | The nonzero result takes the JNE after TEST. The other continuation leaves this path. |
| `0x174dd` | The earlier binding returns under `ReadOnlyInputsExceptErrno`. Its two register arguments, push, home area and possible errno write are disjoint from the save. |
| `0x174d8`, `0x174d1` | Exact RAX store and full-width RIP-relative IAT producer establish the slot. |

**Each row below reached provisional binding through the same original
slot `0x253b0`, DLL `msvcrt.dll` and symbol `_stricmp`.** These are
independent invocations of the production query. The service count
includes the first direct CALL. Each invocation verified the same
producer, store and depth and saw one predecessor per demanded state.
The observer records the actual intervening service sites per query.
It records the catalogue enum as 2 for `ReadOnlyInputsExceptErrno`.

| Reload RVA | CALL RVA | Services crossed | States | Edges |
| --- | --- | ---: | ---: | ---: |
| 0x178fc | 0x17901 | 1 | 9 | 9 |
| 0x17b49 | 0x17b4e | 2 | 16 | 16 |
| 0x17bac | 0x17bb1 | 3 | 23 | 23 |
| 0x17bf8 | 0x17bfd | 4 | 30 | 30 |
| 0x17c23 | 0x17c28 | 5 | 37 | 37 |
| 0x17c4e | 0x17c53 | 6 | 44 | 44 |
| 0x17c9d | 0x17ca2 | 7 | 51 | 51 |
| 0x17e37 | 0x17e3c | 8 | 58 | 58 |
| 0x17e62 | 0x17e67 | 9 | 65 | 65 |
| 0x17e8d | 0x17e92 | 10 | 72 | 72 |
| 0x17eb8 | 0x17ebd | 11 | 79 | 79 |
| 0x17ee3 | 0x17ee8 | 12 | 86 | 86 |
| 0x17f0e | 0x17f13 | 13 | 93 | 93 |

**Remaining obligation for every row** is agreement on all predecessors
after the enclosing CFG completes. The trace has zero saved rechecks and
zero published slots in these rows. There are no final proof counts or
final import attributions to report for this caller.

The next actual diagnostic is `LIFT_UNSUPPORTED_CONTROL_FLOW` at
`0x175d2`, `JMP64r` (`ff e0`), unrecognized relative jump-table dispatch.
This earlier RVA is visited later in discovery. A byte comparison of AL
against 41 and JA at `0x175b9/0x175bb` precede LEA of `0x1b05c`, MOVZX
from AL, a signed DWORD table read, ADD and JMP RAX. The stop occurred
before that table supplied validated successors. The original jump at
`0x17478` still read 119 entries with 20 distinct targets. No extension
to the byte guard or dispatch was attempted.

## Debug

The complete preferred-base diagnostic digest and both-base traces
preserve the original failure at CALL `0x3c5d` via thunk `0x1aff8`,
slot `0x293c8`, uncatalogued `msvcrt.dll!atoi`. The same eight tables
were read, including the 119- and 42-entry switches. The same five
bodies completed guard validation, including `0x3b7e`. The trace
distinguishes table reads from completed validation. No saved walk ran.
