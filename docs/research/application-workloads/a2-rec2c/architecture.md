# One additional contiguous prefix

[JumpTableReader::recognize](../../../../compiler/src/lift/jump_table.cpp)
walks backwards over instructions already decoded at consecutive RVAs.
It checks the existing ADD and load tail first. Only a `MOVZX32rr8`
immediately before that load selects the additional path. No addresses,
symbols, compiler signatures or PE identities participate.

| In execution order | Required evidence |
| --- | --- |
| `CMP8i8 AL, imm8` | Integer metadata selects CMP, accumulator form and width 8. [InstructionOperands](../../../../compiler/src/lift/operands.h) supplies the implicit destination view. |
| `JCC_1` or `JCC_4`, condition 7 | JA consumes that exact flag result. Taken is the ordinary default edge. Fallthrough gives unsigned AL less than or equal to the masked immediate. |
| `LEA64r B, [RIP+disp32]` | Checked RIP address in RVA range. B is the load base and differs from the index and RSP. The only instruction between JA and MOVZX leaves AL intact. |
| `MOVZX32rr8 EAX, AL` | Resolve the 8-bit source and match both parent register and bit offset. AH has a different offset. The dword destination, comparison and address index must have the same register index. |
| `MOVSX64rm32 RAX, [B+RAX*4]` | Address decoding checks the actual 64-bit base and index, scale four and zero displacement. Only after addressing may the signed dword replace the index. |
| `ADD64rr` or `ADD64rr_REV`, then `JMP64r` | Both tied ADD operands, load destination, load index and jump target name the same full register. The addend must be B. |

For incoming RAX = 256h + b with b in [0,255], MOVZX writes EAX = b
and the architectural dword write clears bits 32 through 63. No part of
h enters the load. A byte write leaves h in place. A dword self-copy
can preserve bits 8 through 31. Sign extension changes high byte values.
None supplies this proof. `Prefix::checkedBound` masks to eight bits
*before* adding one in a wider type. Immediates decoded as −128 and
−1 give 129 and 256 entries respectively. The proof needs no fact about
how the guest computed AL before CMP.

## Ownership through publication

1. The ordinary `RelativeTable` records comparison, guard, load, table and
   count. [Discovery](../../../../compiler/src/lift/cfg.cpp) charges all
   entries, including repeated destinations. The existing reader checks
   stable code, one immutable non-executable section, complete file bytes,
   loader exclusions, conflicting relocations and unknown dynamic writes.
   It adds each little-endian signed dword to the table RVA in a wide
   signed type, then checks mapped executable bytes and the unwind-backed
   function extent. The existing decoder and scheduled leaders reject
   overlaps and invalid boundaries.
2. Local recognition only schedules ordered successors. `tableBypass`
   rejects every explicit leader in (CMP, JMP], including JA and the
   ordinary fallthrough leader if it also acquired an explicit edge.
   A backedge to CMP re-executes the whole proof. Later tables, loops,
   revoked branch pruning and resumed calls can all add predecessors.
   `finish` checks guards before partitioning. There is no second graph.
3. The [F1 depth analysis](../a2-rec2b1/follow-up/README.md) still starts
   on demand. It propagates lost agreement through admitted edges.
   `unprovenRegisterImport` re-runs the original queries over the current
   predecessors with their dependency order. A saved target requires
   the same exact eight bytes in the proved frame, full-width producer,
   qualified intervening service effects including errno separation,
   ordinary IAT ownership and binding. A lost proof reports the affected
   CALL and slot. [Group discovery](../../../../compiler/src/lift/recovery.cpp)
   separates provisional resolutions from scanning the partitioned blocks
   and publishing calls. Discarded attempts retain no proof authority.
4. [Group analysis](../../../../compiler/src/lift/group_analysis.cpp)
   selects the table span for the load. [Lowering](../../../../compiler/src/lift/lift.cpp)
   executes CMP, JA, LEA, MOVZX, checked memory access, sign extension
   and ADD with its flags. Dispatch compares the live 64-bit guest VA
   with rebased destinations and retains the control fault on mismatch.
   Duplicate edges may share a switch destination. A constant selection
   by slot would erase both the checked read and the mismatch test.

The held-base, register, frame and split-address recognizers keep their
own rules. No extra producer walk, generic alias inference, memory
stability proof, absolute table, interpreter or JIT is introduced.
[The second Release jump](application.md#separate-memory-guard) requires
a different proof and stays outside this change.
