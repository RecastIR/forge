# A2.REC.2b · What can change the saved import pointer?

**Prerequisite demonstrated. Production recovery remains unchanged.**
The first CALL at `0x174dd` already uses `msvcrt.dll!_stricmp`. Its
unresolved service binding leaves the effects on the saved eight bytes
unknown. Recovery therefore cannot establish the identity of the reloaded
target at `0x17901`. This is a missing proof, with no observation that
`_stricmp` actually overwrites the slot.

[Static inventory and probe](evidence/application.json) · [Synthetic controls](controls/README.md) · [Validation and costs](validation.md) · [Hosted proposal](hosted.md)

## What the two calls establish

The [original workload](../a2-1/README.md), [handoff](../a2-1/handoff.md),
[A2.REC.1 observation](../a2-rec1/README.md#next-demonstrated-blockers)
and [A2.REC.2a results](../a2-rec2a/README.md) led to this investigation.
The starting point is integrated main
`c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6` after merges
[#119](https://github.com/RecastIR/forge/pull/119) and
[#121](https://github.com/RecastIR/forge/pull/121).

The [independent check](verify.py) pins the Release PE to SHA-256
`3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca`.
The exception directory gives main as `[0x17400, 0x17f5a)`. GNU instruction
bytes cover that interval contiguously, with 624 starts. LLVM disassembly
and the unwind information at `0x1f180` agree on the prologue. All addresses
below are RVAs unless marked otherwise. Fixture constants live exclusively
in the research replay.

| Site | Evidence and implication |
|---|---|
| `0x17400–0x1740f` | Eight pushes and SUB RSP, 88. For entry RSP E, current RSP S is E − 152. |
| `0x17448–0x17478` | The option loop calls getopt_long at `0x17458`, before this save. Index 116 of the 119 signed offsets selects `0x174c0`. |
| `0x174c0–0x174ce` | A reference cell at `0x1d3e0` leads to a load into RCX. RDX receives the address at `0x1ac60`. These instructions alone establish no argument direction. |
| `0x174d1` | MOV RAX from RIP + `0xded8`. Next RVA `0x174d8` plus that displacement is `0x253b0`. The ordinary msvcrt.dll descriptor has lookup RVA `0x250c8`, first thunk `0x25328`, and name `_stricmp` at zero-based index 17. |
| `0x174d8` | MOV stores all of RAX to `[S+56, S+64)`, or `[E−96, E−88)`. It leaves RAX intact. |
| `0x174dd` | CALL RAX. This is the only intervening call on the candidate path. The existing register proof finds the slot. The binder rejects the missing service. |
| `0x174df–0x174e1` | On a possible return, TEST EAX and JNE select `0x178eb` on a nonzero result. The zero path updates image state and jumps back to `0x17448`. |
| `0x178eb–0x178f9` | Read the reference cell again, form RDX from `0x1ac66` and load RCX. There is no intervening caller store or RSP change on this edge. |
| `0x178fc–0x17901` | MOV RAX reads the same nominal eight bytes. CALL RAX lacks an established target. No second import binding has been proved. |

**Incoming paths.** Direct transfers into the two windows
`[0x174c0,0x174e7)` and `[0x178eb,0x17903)` consist of the JNE above.
The immediately preceding CALL at `0x174bb` reaches a thunk at `0x17278`
for the terminating exit service (IAT `0x253d8`). The instruction at
`0x178e9` is an unconditional indirect jump and has no fallthrough.
The other two relative-table inventories, 42 entries at `0x1b05c` and
14 at `0x1b104`, supply no additional entry into either window. Only the
option table at `0x1ae80` was actually read by Forge in Release.

The same displacement is reused by dword stores at `0x17498`, `0x17518`,
`0x17580` and `0x17678`, and a qword store at `0x1799a`. None lies between
this save and the reload on the observed edge. A new trip through the
option case executes a new full save. Twelve further CALL RAX sites after
`0x17901` immediately follow the same reload encoding. Their individual
provenance remains open. The static census cannot certify a complete CFG.

**Call footprint.** For a normal CALL the push occupies `[S−8,S)` and the
four home slots occupy `[S,S+32)`. The save is disjoint from both. It
coincides with argument eight if present under the
[shared positional rule](../../../../compiler/src/lift/service_location.h).
Even when a callee has fewer arguments it could write through an alias or
invoke code that changes guest storage. The guest stack protects live
return addresses and enforces byte validity. It does not freeze ordinary
locals across calls.

## Why the visible failure is later

[Register discovery](../../../../compiler/src/lift/guarded_call.cpp) visits
two positions at the first CALL, traversing the store to the RIP load.
[Group recovery](../../../../compiler/src/lift/recovery.cpp) validates
ordinary slot ownership, checks the import identity against loader writes
and relocations, then looks up the normalized DLL and exact export name.
The [probe](probe.cmake) observes the retained error
`unsupported import msvcrt.dll!_stricmp at IAT slot 0x253b0`.

Only a proven terminating import suppresses the continuation.
`importFlow` retains the failure for the ordered call scan and allows
discovery to explore fallthrough. It records no successful returning
binding here. The second walk visits one position. Its defining MOV
addresses RSP, so there is no RIP slot for that walk. The fallback
register recognizer rejects the call while discovering main, before
partition and ordered publication can surface the earlier error.
The [synthetic controls](controls/README.md) separate the isolated binding
failure, a saved target with no intervening call and a deferred binding
failure before a reload. They use no qrencode bytes.

| PE-entry route at `0x14d0` | Baseline and research build | Partial calls / unresolved / execution imports |
|---|---|---|
| [Release](evidence/candidate/Release.jsonl) | Option table read, 119 entries, 20 distinct destinations. No completed main guard validation. First reported failure remains CALL `0x17901`, block `0x178eb`. | 12 / 4 / 14 |
| [Debug](evidence/candidate/Debug.jsonl) | Main guards for `0x3beb` and `0x3d3a` validated. CALL `0x3c5d` via thunk `0x1aff8` still lacks `msvcrt.dll!atoi` at `0x293c8`. | 2 / 14 / 13 |

Both diagnostics report `LIFT_UNSUPPORTED_CONTROL_FLOW` with `entry_recovered=true` and `recovery_complete=false`.
Release lists the uncatalogued slot in `load_imports`. Neither a successful
execution binding for it nor an IAT attribution for the second CALL appears
in the public report. Neither application reached lowering, LLVM verification,
native publication or execution.

## Ownership and proposed proof contract

These are design constraints for resumption. The current authorities remain
the [REC decisions](../../block-oriented-code-recovery.md#5-control-flow-and-incomplete-knowledge),
[MEM](../../../guest-memory-architecture.md), [EXEC](../../managed-fault-retirement-qualification.md)
and [INT2-D01, D03–D06 and D09–D12](../../architecture-integration/int2/decision-register.md).

| Existing owner | Reuse and boundary |
|---|---|
| [Discovery](../../../../compiler/src/lift/cfg.cpp) and [guarded calls](../../../../compiler/src/lift/guarded_call.h) | Keep the decoded instruction map, implicit fallthrough and explicit branch/table predecessors, register overlap checks, bounded reverse walk, late proof checks and `resume`. A nonvolatile GPR does not protect memory. |
| [AddressFact and StackSpills](../../../../compiler/src/lift/address_fact.h) | Relative offsets belong to the current activation. Absolute stack addresses may alias them. Width-aware snapshots invalidate overlapping bytes and unknown aliases. The address lattice represents possible values, including symbolic continuations. It has no ordinary import identity, and a partial alternative cannot justify dispatch. |
| [GuestMemory and StoredValue](../../../../compiler/src/lift/memory.h) | Stack bytes and validity marks belong to the active invocation. Marks distinguish uninitialized, concrete and incoming nonvolatile bytes. They enforce access at execution time. A concrete byte carries no IAT provenance. |
| [Group analysis](../../../../compiler/src/lift/group_analysis.cpp) | Tracks RSP, saved values, output extents and callback effects. Guest returns discard spill facts. External calls invalidate possible outputs and the return slot. This analysis consumes an already recovered group. |
| [Service catalogue](../../../../runtime/include/forge/service_signature.h) and [binder](../../../../compiler/src/lift/recovery.cpp) | Keep one source for signature, direction, extent, control and callback policy. Borrow a successfully resolved service's facts from the current attempt. A returning edge alone supplies none of those facts. |
| [Image planner](../../../../compiler/src/lift/image_memory.cpp) and [process registration](../../../runtime-architecture.md#imported-function-addresses) | Full-width observations of admitted function slots receive stable opaque guest VAs. Process registration checks overlaps and writable aliases. Loading an address and requiring resources to execute a service are separate obligations. |
| [Lowering](../../../../compiler/src/lift/lift.cpp) and [stack checks](../../../program-architecture.md#stack-layout-and-access) | Preserve each guest instruction, memory event, fault and flag effect. Compare the live 64-bit target with the checked IAT value before pushing the continuation and invoking the bound service. Keep the normal return and terminal paths. |

**Preferred design.** Extend the existing PE-entry reaching-definition query
only for a full-width, unindexed RSP reload from the current activation.
Extract the minimum shared frame, overlap and effect operations from their
existing owners where necessary. Carry the original IAT RVA as typed
evidence, separate from any numeric address. The public call representation
remains the ordinary external target.

1. Walk from the target register through the exact reload to a matching
   full-width store and its full-width RIP-relative definition. Require
   an initialized eight-byte save and agreement on frame coordinate and IAT
   slot on every returning path. Reject uncovered entry, unsupported stack
   changes, frame escape, partial initialization, aliasing or overlapping
   writes. Key the walk by program point, proof phase and required register
   or byte range. An RVA alone cannot distinguish conflicting demands.
   A cycle supplies no definition by itself.
2. Only cross a resolved, returning, callback-free service whose complete
   effects exclude writes to the save. Start with services having no guest
   writes. Exclude the push, home and declared outgoing argument ranges.
   Reject ordinary guest calls, ambiguous effects and unproved aliases.
   Terminating transfers contribute no successor. Leave unresolved
   continuations discoverable without carrying a preservation fact.
3. Reuse the ordinary binder after determining the target slot. Preserve
   structured missing-service errors even when a saved target is proved.
   Revalidate provisional results after new predecessors, table edges,
   restored edges and resumed calls, before CFG publication. Any changed
   or exhausted proof rejects. Keep both the original memory operations
   and the full-width runtime guard.

**Alternatives rejected.** A local opcode window misses late edges and
aliases. Running the whole address planner during discovery would depend on
the very call graph it is meant to recover. A second spill map or effects
registry would split authority. Treating a candidate as admitted solely
because a mismatch would fault can turn a legitimate changed target into
a new control fault. The guard enforces an already admitted identity.
Neither symbol spelling nor the contract of strcmp supplies `_stricmp` effects.

## Memory and resource safety

The probe borrows decoded steps and exception text synchronously, emits
values and retains no object references. Its source copies live only in the
build directory. The existing image outlives recovery. Discovery owns the
instruction map, pending edges and attempt-local resolutions through
validation. Partition moves steps, and a retry clears the prior group.
There is no new global state, host-pointer conversion or guest mapping.
The control runner uses temporary files and bounded child waits. Cleanup
runs on normal exit and exceptions.

The current per-query limit is 256 distinct positions. An attempted 257th
position fails. A reverse walk uses storage proportional to visited states
and pending edges, including duplicate edges, and ordered predecessor lookups
add logarithmic map cost. The table caps remain 1,024 per site and 4,096 per
function. For a future saved query, charge register, slot and producer
states together against 256, with an explicit 256 inspected-edge cap and
deduplicated queued states. Refuse unsupported coordinate changes instead
of widening to unconstrained offsets. Recompute per attempt, retain only
detached scalar evidence for revalidation, and discard scratch on every
exit. These proposed bounds have no measured saved-proof consumption yet.

## Smallest corrective dependency

The CRT owner must establish the exact `_stricmp` ABI and service contract,
including argument count and widths, readable string extents, all possible
guest writes and aliases, callback behavior, normal return, faults and error
effects. Review these against independent Windows observations before
relying on them. Keep service execution authority in the shared catalogue.
Once qualified, resume the bounded proof and promote the applicable controls.
A contract alone will not implement saved-pointer recovery. Other application
requirements, including the [redistribution hold](../../../../tests/differential/workloads/qrencode/README.md#distribution-hold),
remain open.
