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

## REC.1a: independently specified partial inventories (v2)

The current [v2 manifest](manifest-v2.json) preserves all thirteen original
fixtures and their expectations unchanged, including the original **R06** with
no candidate evidence. Its integration baseline is
`7d9b69b9151e49a35d1147e0a02dde5041ce28a9`. The original manifest, capture, producer
identity and reference observations remain historical v1 evidence.

Seven additional scenarios supply bounded external evidence explicitly. Their
bytes, destination assertions, instruction extents, block membership, edge
classifications and inventory expectations were authored before the extended
pilot was executed. The assertions are fixture inputs; the pilot does not
perform indirect-target discovery. All offsets below are relative to RVA
`0x1000`.

| Scenario | Independent layout and evidence | Required retained observation |
| --- | --- | --- |
| R06a | `FF E0` at 0; an explicitly empty candidate inventory | Unknown destination edge and unknown remainder; completeness unestablished |
| R06b | `JMP RAX` at 0 and 2; only origin 0 names RET at 4 and NOP/RET at 5/6 | Two recovered candidates associated with origin 0; separate unknown remainders for both origins |
| R06c | `JMP RAX` at 0, RET at 4; two providers independently assert 0→4 | One destination edge and one RET identity with both evidence origins preserved |
| R06d | `JMP RAX` at 0; candidate offset 4096 | Candidate RVA `0x2000` remains explicitly outside the fragment; no instruction is invented there |
| R06e, unavailable | `JMP RAX` at 0; candidate 4 contains only byte `0F` | A retained decode failure at 4 with candidate provenance; candidate classification `decode-unavailable` |
| R06e, overlap | Candidates 4 and 5: MOV at 4 spans 4..8; four NOPs start at 5..8; RET at 9 | Four pairwise conflicts; both candidate destinations ambiguous; unknown remainder retained |
| R06f | A decoded RET candidate at 4 plus a separately evidenced exhaustive-list assertion | Assertion and its provenance retained; completeness unestablished; no static closure |
| R06g | Fixed bytes; first candidate 4, then candidate 5 is added; a third phase instead adds a second evidence origin for 4 | Changed inventory/provenance invalidates the recovery key while previously recovered instruction identities stay stable |

The expanded manifest contains **20 scenarios and 26 phases**, with **74**
independently specified instruction observations. Existing GNU objdump comparison
checks those instruction extents and direct destinations. It cannot establish
that the externally supplied indirect list is complete. The unavailable R06e
candidate has no asserted instruction extent and receives no invented successful
disassembly observation; its explicit failed-candidate offset is independently
required by the fixture contract.

### Evidence associations and completeness

An evidence origin consists of an ID, kind and source. The ID binds one originating
indirect instruction to one destination assertion (or to one completeness claim).
Two distinct providers may support the same destination; their evidence is merged
onto one candidate edge. Reusing an ID for contradictory content or another
association is invalid. Candidate instruction and failure provenance retains each
independent origin separately from byte-decoded direct-edge provenance.

Every supplied inventory retains an unknown remainder. The `claimed_exhaustive`
field records an assertion, and its separate provenance records who supplied it;
neither establishes completeness. Recovering every supplied candidate also does
not establish completeness. The bounded pilot has no mechanism that can qualify
an exhaustive inventory, so its completeness remains `unestablished` and CPU and
execution qualification remain `not-established`.

### Versioned verification

Current captures use `rec1-capture-v2`, `rec1-build-v2` and
`rec1-fixtures-v2`. Their producer input inventory binds the new manifest, all
pilot and observer Go files, the shared research helpers and the retained PE.
The v1 reader selects the original `manifest.json` from the original producer's
Git objects and applies the frozen v1 identity contract. It does not execute an
old producer. Original v1 history remains verifiable; attempting to reuse it as
a current v2 capture fails explicitly before current-engine reproduction.

The verifier checks known candidates against the supplied fixture assertions,
not merely against other fields in the same receipt. Rehashed negative controls
remove a candidate, remove one evidence origin and its corresponding instruction
provenance, reassign a candidate to another real indirect origin, remove unknown
remainder, fabricate completeness, misclassify an outside destination, reuse a
stale inventory report, substitute the source instruction ID, remove claim
provenance, and remove failed-candidate provenance. Every mutation must reject.
The offline history test supplies the original baseline object store and imports
the unchanged incremental producer bundle; it performs no historical producer
compilation or execution.
