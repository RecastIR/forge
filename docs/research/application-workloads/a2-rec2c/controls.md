# Synthetic controls awaiting execution

The existing [SDK-free fixture](../../../../tests/fixtures/jump.s),
[recovery contract](../../../../tests/unit/recovery.cpp) and
[guest_jump](../../../../tests/integration/test_jump.py) own the checks.
The expected results below are assertions, not observations from Forge.

## Linked positive

`byte_switch` takes the source in RCX and selects a path with EDX.
Paths 0, 1 and 2 copy the full source into RAX. Path 3 arrives with
zero upper bits through MOVZX from CL. The first guard uses near JA,
the other two use short JA. Each in-range arm has its own MOVZX after
LEA. The three dispatches share a 256-word table with negative offsets.
Repeated group recovery must have ordered counts 42, 129 and 256,
the matching guard and load RVAs, linked successors at instruction
starts, a duplicate at each inclusive bound and no invented calls.

| Path | Bound | 0x29 | 0x2a | 0x7f | 0x80 | 0x81 | 0xff |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 or 3 | 41 | 27 | 81 | 81 | 81 | 81 | 81 |
| 1 | 128 | 27 | 63 | 63 | 27 | 81 | 81 |
| 2 | 255 | 27 | 63 | 63 | 27 | 63 | 27 |

Use both `0x140000000` and `0x143210000`, baseline and verified O2.
At each variant, cross the four paths with upper 56 bits all clear or
all set and low bytes 0, 1, 2, 3, 40, 41, 42, 126, 127, 128, 129,
254, 255. Compute expectations separately from the table. Out of
range returns 81. In range, 1 returns the actual rebased VA of the
RET at root + 106. Slot 2 sets EAX to 41 and loops to CMP. Slots
0, 41, 128 and 255 share a destination returning 26 plus carry.
The negative displacement added to the table VA sets carry, while CMP
at the inclusive bound cleared it. Other admitted bytes return 63.

Verify every linked entry and one merged 1,024-byte initialized span.
After lifting, corrupt only the first displacement to zero. The live VA
now points to the table. A fresh process must die with SIGTRAP for
index 0. An unaffected duplicate (41) and the default (42) must still
return 27 and 81 on path 0.

## Refusals

Each CLI control requires exit 1, empty stdout, unchanged prior output
and the edited JMP's exact entry, RVA, file offset, opcode and bytes.
Check the message fragment and branch target where applicable.
Unsupported control flow is the default failure class.

| Cases | Mutation and discriminator |
| ---: | --- |
| 21 | Fixed-size substitutions for JG, clobbered or inconsistent LEA, AH or CL as source, ECX as destination including a coherent role change, sign extension, byte copy or replacement, dword copies, absent extension, absolute or unsigned load, scale, index, alias, ADD, JMP and split target. Require unrecognized dispatch. |
| 1 | Even a consistent LEA, load and ADD using RSP as base must fail. |
| 6 | Short-JA windows allow CMP AH, CMP CL, intervening TEST, AL write after JA, extension only into AX and nonzero displacement. Recompute branch and LEA offsets. |
| 1 | RIP-relative memory CMP and reload with the second Release tail must leave bounds unproven. |
| 12 | Enter JA, LEA, MOVZX, MOVSXD, ADD or JMP directly or through entry 42 first seen at a later table. Identify the first guard bypass and target. |
| 5 | Writable or executable data, loader write at entry 1, DIR64 at entry 0, truncated entry 41 after 41 adjusted valid destinations. |
| 4 | Invalid opcode, interior of MOVSXD and data as destination require invalid branch target. Another function requires an extent refusal. |
| 1 | Four 1,024-entry tables exhaust the function allowance even with repeated targets. The byte dispatch at stage five must fail the cumulative budget. |

Keep all preceding width, split-register, held-base, frame, direct,
qword, dynamic relocation, fixup, inferred-leaf, overlap, loader,
budget and live-fault checks. In particular the old `80 f8 03` AL
comparison followed by a dword self-copy still fails.

## Graph completion and saved calls

`byte_edges` exercises the real discovery and frame code. Only the
classifier supplies CALL flow. The two RIP loads stand for slot
identities in a synthetic body. This isolates predecessor agreement
from actual DLL ownership and service admission.

* An initial constant proof prunes JLE. The default path saves a qword
  at entry offset −16, then reloads and provisionally classifies a CALL.
  The byte table introduces a second save, a backedge that restores JLE,
  and a suspended direct call. Its continuation appears only on resume.
* A restored or resumed edge to CMP is valid. Retarget each independently
  to MOVZX and require rejection at the JMP naming that alternate entry.
  Alter only the late producer by eight bytes and require loss at the
  provisional CALL with its original slot and conflicting-slot reason.
* Repeat the compatible case after the failures. Check partition, three
  successors, preserved identity and absence of temporary depth in the
  published steps. The existing 52 controls and 13 omissions remain
  independent requirements for full binding and revalidation.
