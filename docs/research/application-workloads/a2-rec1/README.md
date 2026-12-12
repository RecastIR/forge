# A2.REC.1 · Bounded relative jump-table recovery

**Both original option switches now yield 119 ordered edges to 20 distinct
instruction starts.** Neither PE completes recovery. Debug reaches a second
switch at `0x3d3a`. Release reaches a register call at `0x17901`. No
qrencode product was emitted or executed.

**[Hosted qualification accepted](hosted/README.md).** All 14 applicable
jobs succeeded, two jobs were skipped under the workflow policy and zero
jobs failed. Acceptance covers all 24 mandatory claims (19 ordinary and
five managed). Both qrencode graphs remain incomplete.

[Validation, costs and replay](validation.md) · [Preserved A2.1 findings](../a2-1/README.md) · [Original handoff](../a2-1/handoff.md) · [Architecture](../../../program-architecture.md#bounded-indirect-branches)

## Progress from the PE header entry

The starting revision was integrated main `137e807786a8c94cd017415fd80c4fbf3cadbdb3`
after [#117](https://github.com/RecastIR/forge/pull/117). Both original
diagnostics reproduced byte for byte. The Debug change was checked in isolation
before implementing Release. The final review kept the same dispositions.

| Compiler source | Debug first rejection | Release first rejection |
|---|---|---|
| [Integrated main](evidence/base/) | [JMP 0x3beb](evidence/base/Debug.jsonl) | [JMP 0x17478](evidence/base/Release.jsonl) |
| [1a](evidence/debug/) `897b00acec3dfb04ec2c4891067c0c1aa32d1ca5` | [JMP 0x3d3a](evidence/debug/Debug.jsonl) | [JMP 0x17478](evidence/debug/Release.jsonl) |
| [1a + 1b](evidence/both/) `b91a58e60660f4b96214dce1aea1ca5af5e86b62` | [JMP 0x3d3a](evidence/both/Debug.jsonl) | [CALL 0x17901](evidence/both/Release.jsonl) |

The Release implementation is `1041489f1537755fb0a8b1c4de8d2873f03e2ce1`.
The following review commit binds helper diagnostics to the dispatch, simplifies
producer agreement and names test expectations. The measured combined build
includes that review.

Every run returned status 1 with `LIFT_UNSUPPORTED_CONTROL_FLOW` at PE entry
`0x14d0`'s reachable main. The entry itself recovered. The reports retain
`entry_recovered=true` and `recovery_complete=false`. Each JSONL contains the
complete structured diagnostic followed by the command profile. Site lists
reflect the partial traversal at rejection.

| Image and stage | Ordered switch edges / distinct | Calls | Unresolved calls | Tail transfers | Execution imports | Initializer tables |
|---|---:|---:|---:|---:|---:|---:|
| Debug, main | — | 1 | 11 | 0 | 12 | 2 |
| Debug, 1a and combined | 119 / 20 | 1 | 11 | 0 | 12 | 2 |
| Release, main and 1a | — | 12 | 3 | 3 | 14 | 2 |
| Release, combined | 119 / 20 | 12 | 4 | 3 | 14 | 2 |

A dash marks rejection at the original switch. The unresolved call from
`0x13a9` to main remains in both images. The fourth Release unresolved call is
the newly encountered site at `0x17901`, with no proved target. Counts of
call edges exclude jump-table entries.

## Independent inspection and confidence

| Input | Main unwind interval | CMP / JA | Signed displacement read | JMP | Table | Ordered and distinct RVAs |
|---|---|---|---|---|---|---|
| Debug | [0x3b7e, 0x453e) | 0x3bc0 / 0x3bc4 | 0x3bdc | 0x3beb | 0x1f278 | [1a](evidence/debug/Debug-table.json) · [combined](evidence/both/Debug-table.json) |
| Release | [0x17400, 0x17f5a) | 0x17466 / 0x17469 | 0x17471 | 0x17478 | 0x1ae80 | [combined](evidence/both/Release-table.json) |

[Independent inspection](verify.py) checks the frozen hashes and GNU
disassembly against the PE bytes. From the reviewed instruction locations it
reads the immediate `0x76`, derives each RIP-relative base, reads 119 signed
little-endian dwords and adds each to the table RVA. It checks the 476-byte
section span, permissions, DIR64 overlap, exception directory bounds and GNU
instruction starts. It uses the test PE layout reader independently of Forge.
No A2.1 target list feeds either implementation.

An opt-in [build probe](trace.cmake) observes the ordered output of
`JumpTableReader::targets` before scheduling, and records whether the function
passes final guard validation. The [probe driver](trace.cpp) compares recovery
at guest bases `0x140000000` and `0x143210000`. The entire event streams agree.
Each matching read equals the independent sequence, including duplicate slots.
The probe reproduces the unmodified command's error code and message. All
measurements and admission records come from the uninstrumented command.

**The two original jumps passed recognition and target reading.** Discovery
scheduled their destinations and continued. Both mains fail later, before
`Discovery::finish` validates their full predecessor sets. The retained
`guard_validation_observed` is therefore false. A future path could still
invalidate a producer or guard. Complete function recovery, lowering and local
execution were exercised on synthetic examples only. The qrencode runs establish
no application semantics, native equivalence or CPU qualification.

## Why each proof is sufficient within its bounds

[Recognition](../../../../compiler/src/lift/jump_table.cpp) works on contiguous
decoded operands. [Discovery](../../../../compiler/src/lift/cfg.cpp) owns
instruction extents, explicit predecessors, call resumption, budgets and final
validation. The original contiguous relative-table pattern remains available.

**1a · Frame dword and split address.** Debug establishes RBP from
`RSP + 0x60` at `0x3b84`. The comparison and EAX reload access exactly
`[RBP - 0x1c]`. The admitted form requires a negative offset with the entire
dword between the defining RSP and RBP. Only unsigned JA intervenes. A path
entering after CMP would invalidate the proof. The dword write zero-extends
EAX, the separate LEA forms four times that index, and only then can RAX be
reused for the table. The unscaled dword read uses exactly those two values.
CDQE sign-extends it. The LEAs at `0x3bd5` and `0x3be1` must compute the same
RVA. The latter replaces the consumed offset. ADD writes the jump register.
This proves reload equality without reasoning about earlier stores. Ordinary
stack and access checks still apply.

**1b · Preserved register base.** Release sets RDI at `0x17424`, calls
`getopt_long` at `0x17458` and tests the sentinel. The bound comes from the
subsequent unsigned range check. The dword self-copy on its fallthrough
removes any high bits before MOVSXD uses that register as index and destination.
The scale is four, displacement zero, and the distinct nonvolatile base is
the same register added to the loaded displacement. A volatile base, a narrow
definition or a different reaching LEA fails. The proof uses the existing
returning-call convention and nonvolatile checks. The synthetic corrupt
callee test traps on the return path.

**Whole-graph checks.** Both forms request exactly one full-width LEA through
a synchronous callback. The existing predecessor visitor and register clobber
checks cover sequential paths, explicit branches, table edges, aliases,
implicit writes and return behavior. A cycle can carry a definition. It cannot
create one. Entry without a definition, two different producers even with equal
addresses, or more than 1,024 distinct reverse-walk positions rejects the
proof. This additional conservative bound limits work per lookup. The reader's
1,024 entries per site and discovery's 4,096 entries per function still charge
duplicates. Each proof retains its producer RVA until the complete graph
is checked again. An explicit edge into the suffix after CMP, even from a
later table or resumed call, prevents publication. An edge to CMP must satisfy
the producer check again. This follows [INT2](../../architecture-integration/int2/README.md)
on incoming state and changing graph knowledge.

The shared reader still requires stable file-backed, read-only, non-executable
data, excludes loader writes and relocations, and checks signed target arithmetic
and the unwind-backed extent. Decode ownership catches interior targets.
Ordered successors survive partitioning. Only the existing emitted switch
coalesces equal destinations. The live read, arithmetic flags, guest-VA check
and mismatch trap remain intact.

## Next demonstrated blockers

1. **Debug, block `0x3d1a`.** GNU disassembly shows CMP EAX, 0x29 at
   `0x3d15`, JA at `0x3d18`, a dword self-copy, separate scale, two RIP-relative
   bases at `0x3d24` and `0x3d30`, CDQE, ADD and JMP RAX at `0x3d3a`.
   The candidate table is `0x1f454` with 42 candidate slots. This combines
   a register guard with the split-address sequence. A separately authorized
   REC task should test that exact composition, including upper bits, bypasses,
   duplicate targets and both bases.
2. **Release, block `0x178eb`.** At `0x174d1` a load names IAT slot
   `0x253b0`, independently identified as `msvcrt.dll!_stricmp`. The path
   spills RAX to `[RSP+0x38]` at `0x174d8`, calls at `0x174dd`, branches at
   `0x174e1`, reloads at `0x178fc` and calls RAX at `0x17901`. This one path
   suggests a saved import pointer. A future REC/MEM investigation must prove
   the same spill address and IAT identity on every path, excluding overlapping
   stores, aliases and call effects. Service availability is a separate check.

Neither follow-up is implemented. The [A2.1 limits](../a2-1/readiness.md)
on static TLS, exception handling and service coverage still apply. The
[workload](../../../../tests/differential/workloads/qrencode/README.md), nine
scenarios, original observations and redistribution hold are unchanged.
