# REC.1 controlled fixture contract

The [manifest](manifest.json) contains the hand-authored expectations for twelve
required scenarios and the existing production-rejected specimen. It was written
before the pilot was run. Each case supplies original instruction bytes, explicit
entry provenance, instruction extents, block membership, every instruction edge,
recovery classification and the deliberately absent CPU/execution qualification.
Expectations are not generated from pilot output.

Offsets in instruction/block/edge expectations are relative to the case's
`base_rva`, or the manifest's default RVA `0x1000`. An edge target of `4096` in R11
therefore means RVA `0x2000`. The values are image-relative guest addresses, not
host pointers. S01 overrides the case base with the real specimen RVA `0x4000`.

## Independent basis

The fixture layout and signed branch displacements establish the expected
structure. For example, `EB 06` at offset 0 reaches offset `2 + 6 = 8`; `EB 02` at
offset 4 reaches the same offset `6 + 2 = 8`. These two independent incoming
references must name one instruction and one shared block.

Every captured expected instruction is also disassembled independently with
GNU objdump (GNU Binutils for Debian) **2.44**, in x86-64 mode. The runner selects
the exact expected extent from the immutable fixture bytes and checks the
reported address, instruction bytes, size, mnemonic and direct branch target.
It retains all 47 raw disassembly observations and their exact commands. This
checks encoding interpretation independently; it does not ask a linear sweep
to prove reachability, function boundaries, CPU semantics or execution safety.
R08 deliberately selects overlapping extents in separate reference commands.

| ID | Hand-established structure | Required classification |
| --- | --- | --- |
| R01 | Six instructions in three blocks; both conditional edges retained | Valid local structure; static closure; translation not established |
| R02 | Three instructions split into two blocks by entries at 0 and 1 | Both entry origins retained |
| R03 | Two branches converge on one RET, in three blocks | Shared instruction identity; no duplicate decode |
| R04 | A direct jump crosses two conventional function labels | Labels organize evidence; they do not prove a tail-call ABI |
| R05 | MOV/RET recovered from an entry without a function extent | Function-boundary metadata is unnecessary for this structural result |
| R06 | Conditional branch reaches either JMP RAX or RET | Known structure remains valid; unresolved transfer blocks translation |
| R07 | One three-instruction block becomes two after entry 1 is added | Instruction IDs unchanged; recovery key and split block IDs change |
| R08 | MOV overlaps four alternate NOP starts; RET is shared | Four conflicts; provisional block view; translation blocked as ambiguous |
| R09 | JMP skips four data bytes and reaches RET | Only two instructions; skipped bytes remain explicitly unclaimed |
| R10 | NOP/CPUID/RET boundaries are known | CPUID marked unsupported in pilot; translation blocked |
| R11 | JMP reaches RVA `0x2000` outside the admitted five bytes | Known destination retained as outside region; translation blocked |
| R12 | MOV immediate changes, then annotation identity changes separately | Content invalidates source identity; annotation invalidates recovery identity |
| S01 | Actual existing rejected PE `.probe`: two entries sharing one RET | Same structural result as R03, bound to the original PE and addresses |

The optional conventional function labels in R04 are documentary entry
provenance. The pilot has no function-range ownership model and does not prove
that the jump satisfies guest/native tail-call requirements.

## Existing specimen binding

S01 uses
[`specimens/inputs/shared-forward.exe`](../specimens/inputs/shared-forward.exe),
SHA-256 `d6916c8c5bf9e138390ceb6bf77a7f8e73bf3dd15c9a204168244ee37a78666b`.
The runner checks the whole image hash and uses Go's independent `debug/pe`
reader to verify x86-64 PE identity, image base `0x140000000`, executable section
`.probe`, file offset `0xa00` and RVA `0x4000`. The exact nine-byte slice must equal
`eb06cccceb02ccccc3`; entry RVAs are `0x4000` and `0x4004`, and the shared RET is at
`0x4008`. Both current capture and historical verification validate this binding.
The fixture expectation remains independently authored; reading the PE does not
generate an expected graph. See the [production specimen analysis](../specimen.md)
for the existing fixture's provenance, recovered caller and exact rejection.

## Scope of a pass

`closed-static` means that the selected roots and statically described edges have
been decoded without unresolved static destinations. RET edges still require an
EXEC continuation mechanism. It does not mean whole-image discovery, global
execution completeness, semantic equivalence, valid guest stack effects, or
eligibility to execute. Every captured case has `cpu_qualification` and
`execution_eligibility` set to `not-established`.

The fixture contract also names expected negative results. R08, R10 and R11
passing the research check means the specified ambiguity/unsupported/outside
classification was preserved. It never means those inputs were accepted for
production translation.
