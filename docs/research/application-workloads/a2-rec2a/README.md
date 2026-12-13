# A2.REC.2a · Register-guarded split-address jump tables

**Debug passes both switch guards in main.** Its second table yields 42 ordered
edges to five instruction starts. Executable recovery now reports the missing
`msvcrt.dll!atoi` binding. Release still rejects the saved-pointer CALL.
Neither image completes recovery or reaches application execution.

**[Hosted qualification accepted](hosted/README.md).** All 14 applicable
jobs passed and all 24 mandatory claims qualified (19 ordinary and five
managed). Both policy-driven skips matched preflight. The
[closure decision](hosted/closure.json) preserves both incomplete qrencode
graphs.

[Local validation and costs](validation.md) · [Hosted preflight](hosted.md) ·
[Independent inventory and trace results](evidence/tables.json) ·
[Architecture](../../../program-architecture.md#bounded-indirect-branches)

## PE-entry progress

Integrated main `02fd39b6a05bc034179c6054aa9e26334de2f6ac` includes
[A2.REC.1](../a2-rec1/README.md). The implementation measured here is
`c5e4788b575a93ec2484998903948d6db78e4578`. Both original failures reproduced
byte for byte. All four runs entered at `0x14d0` and returned status 1 with
`LIFT_UNSUPPORTED_CONTROL_FLOW`, `entry_recovered=true` and
`recovery_complete=false`. Each link retains the entire diagnostic and profile.

| Image | Integrated main | Candidate | Table reads / ordered entries | Calls / unresolved / execution imports |
|---|---|---|---|---|
| Debug | [JMP 0x3d3a](evidence/base/Debug.jsonl) | [CALL 0x3c5d](evidence/candidate/Debug.jsonl) | 1 / 119 → 8 / 228 | 1 / 11 / 12 → 2 / 14 / 13 |
| Release | [CALL 0x17901](evidence/base/Release.jsonl) | [CALL 0x17901](evidence/candidate/Release.jsonl) | 1 / 119 unchanged | 12 / 4 / 14 unchanged |

The [trace](../a2-rec1/trace.cmake) observes ordered reads before scheduling
and guard validation immediately before partitioning. Each original option
switch still has 119 entries and 20 distinct destinations. Debug also reads
the same register-guarded form at `0x3631`, `0x33cf`, `0x754d`, `0x7609`,
`0x7b16` and `0x395d`. The [independent check](verify.py) compares every
observed read against the frozen bytes at `0x140000000` and `0x143210000`.
The complete event streams agree across bases for each build and image.
The Release streams and diagnostic also agree across builds.

Only Debug main among the functions containing those new reads reached
`Discovery::validateGuards` successfully. [Group discovery](../../../../compiler/src/lift/recovery.cpp)
finishes and partitions that CFG before scanning the calls and surfacing the
saved error at `0x3c5d`. That explains why the next diagnostic has a lower RVA
than the jump. Call resolution in main and the overall group remain incomplete.
The six other reads and the Release switch have no final guard observation.
Neither application reached lowering, LLVM verification or native publication.

## Independent table inventory

The [frozen Debug image](../../../../tests/differential/workloads/qrencode/images.json)
has SHA-256 `5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5`.
GNU instruction bytes agree with this image. In main's unwind interval
`[0x3b7e, 0x453e)`, CMP EAX at `0x3d15` has immediate `0x29`. Short JA at
`0x3d18` excludes unsigned values above 41. Its fallthrough block starts with
MOV EAX, EAX at `0x3d1a`. LEAs at `0x3d24` and `0x3d30` independently give
`0x1f454`. The dword load at `0x3d2b` feeds CDQE and ADD before JMP RAX
at `0x3d3a`.

The 168 bytes occupy `[0x1f454, 0x1f4fc)` in read-only, non-executable
`.rdata` (`0x40000040`), file offsets `[0x1ce54, 0x1cefc)`. No DIR64 field
touches the span. The [loader inventory](../a2-1/inventory.md) places the IAT
and TLS index elsewhere. Each little-endian signed displacement is added to
the table RVA. GNU instruction starts and the PE exception directory establish
the same unique function owner for each target. The [ordered rows](evidence/tables.json)
include every zero-based index, displacement and target, with duplicate positions
grouped separately. The destination count follows from the bytes.

| Target RVA | Signed rel32 | Indices |
|---|---:|---|
| `0x3d60` | −112372 | 0, 32 |
| `0x3d3c` | −112408 | 4, 36 |
| `0x3d48` | −112396 | 5, 37 |
| `0x3d54` | −112384 | 9, 41 |
| `0x3d6c` | −112360 | All other 34 slots, also the guard's default |

## Why the proof holds

[Recognition](../../../../compiler/src/lift/jump_table.cpp) shares the held-base
form's exact dword comparison, unsigned guard and self-copy checks. Here the
register must be EAX. Any path may bring different bits into CMP. The adjacent
JA guards that path's low dword and the self-copy clears the high half without
changing the low dword. A memory comparison still requires the identical frame
slot and its unique reaching RBP definition. Neither proof can substitute a
reload or a copy from the other form.

The common split sequence scales RAX by four into a distinct non-stack
register before overwriting RAX with the first RIP-relative base. The unscaled
dword read has zero displacement. CDQE sign-extends it. The second LEA replaces
the consumed offset with the same base. ADD writes the actual jump register.
No source name, address, digest or ledger entry participates in recognition.

[Discovery](../../../../compiler/src/lift/cfg.cpp) rejects any explicit incoming
edge after CMP through JMP on the completed graph, including late case edges.
Only frame and held-base producers require the bounded 1,024-position reverse
walk. The reader retains its 1,024-entry site and 4,096-entry function limits,
counting duplicates, file backing and loader exclusions, checked target arithmetic,
extent and instruction checks. Lowering still performs the live read, arithmetic
and flag updates, checks the guest VA and traps an unexpected destination.

## Next demonstrated blockers

* **Debug** — In `0x3c50`, the code loads the option argument into RCX.
  CALL at `0x3c5d` targets the thunk at `0x1aff8`. Its RIP-relative jump
  resolves to IAT slot `0x293c8`, independently named `msvcrt.dll!atoi` by the
  import directory. The [service catalogue](../../../../runtime/include/forge/service_signature.h)
  lacks that binding. Scope a separate CRT admission and Windows-reference
  review for the exact numeric conversion, guest string access and error behavior.
* **Release** — The saved import pointer at `0x17901` in block `0x178eb`
  still requires [independent provenance work](../a2-rec1/README.md#next-demonstrated-blockers).
  No saved-slot or general indirect-call mechanism was added.

The [A2.1 limitations](../a2-1/readiness.md), frozen scenarios and
[redistribution hold](../../../../tests/differential/workloads/qrencode/README.md)
remain in force. The ordinary CI results establish no qrencode compatibility.
