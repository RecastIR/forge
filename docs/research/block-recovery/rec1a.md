# REC.1a — Indirect inventories and structured specimen validation

## Scope and baseline

This corrects the two qualification findings on REC.1 in PR #89. The accepted
D1–D11 direction and its decision text are preserved. No production recovery,
instruction admission, LLVM lowering, execution mechanism, BUILD identity
amendment or CI configuration is changed. REC.2 has not started.

| Identity | Revision |
| --- | --- |
| Reviewed REC.1 head | `155d2eb1788212bff6c6d52e79fd224985de29c2` |
| Integration revision already present on PR #89 | `7d9b69b9151e49a35d1147e0a02dde5041ce28a9` |
| Integrated `main` | `bcf919aa1ada8b0bf2d7a351b4733ba2110ad061` |
| Original production specimen baseline | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` |

The branch already contained the merge of current `main` when REC.1a began.
Integration preserves accepted ARCH, CPU, BUILD, PATCH and HOST work. This does
not reattribute the historical production observation to the integrated compiler.
The new pilot and validator producer identities are recorded with their separate
evidence, after their consumed inputs have been committed.

## F1 — Candidate knowledge with an unknown remainder

### Corrected representation

Original R06 remains identifiable in the unchanged
[v1 manifest](fixtures/manifest.json) and [capture](evidence/linux-amd64/receipt.json).
It demonstrates a completely unresolved indirect transfer. Calling that a
partially resolved target inventory overstated the original experiment.

REC.1a accepts bounded, externally supplied candidate evidence associated with
a particular recovered indirect instruction. This is an experimental input,
not a target-discovery algorithm. Each canonical candidate edge retains its
source transfer, destination and independent evidence origins. Several evidence
sources may support one destination without changing its instruction identity
or replacing another origin's provenance.

The inventory and its candidates answer separate questions:

| Question | Recorded fact |
| --- | --- |
| Which instruction made the indirect transfer? | Origin RVA and recovered instruction identity |
| Which destinations have supplied evidence? | Canonical candidate edges and their evidence origins |
| What is known about each destination? | Individual recovery classification, including outside-region, decode-unavailable and ambiguous |
| Are all possible destinations known? | Completeness remains unestablished and the unknown remainder remains explicit |
| Can the transfer execute? | CPU qualification and execution eligibility remain unestablished |

The original unresolved indirect edge remains alongside the candidate edges.
Successful recovery of every supplied candidate cannot establish target-set
completeness. An unsupported exhaustive assertion is recorded as a claim with
its own provenance; it supplies no completeness proof and cannot close the graph.
Malformed evidence, an origin that is not a reached indirect instruction, or
contradictory evidence identities cause explicit rejection.

The recovery identity includes the canonical candidate and assertion evidence.
Inventory additions/removals and provenance changes invalidate dependent graph
evidence. They leave the source identity and unchanged instruction identities
stable. The pilot still rebuilds its graph; identity stability is not evidence
of incremental work reuse.

### Independent scenarios

The [v2 fixture manifest](fixtures/manifest-v2.json) and
[fixture derivations](fixtures/README.md) specify expected bytes, instruction
boundaries, edges, classifications and provenance without using pilot output as
the expected result. The new variants cover:

| Variant | Required observation |
| --- | --- |
| R06a | No candidate evidence: explicit unresolved transfer |
| R06b | Multiple known candidates, each retained alongside the unknown remainder |
| R06c | One canonical destination with all independently supplied provenance |
| R06d | Outside-fragment candidate retained with outside-region classification |
| R06e | Unavailable or conflicting candidate interpretation retained explicitly |
| R06f | Exhaustive assertion remains unsupported; static closure is not established |
| R06g | Changed inventory or provenance makes old recovery evidence inapplicable while unchanged instruction identities remain stable |

### Verification boundary

Historical validation checks candidate observations against the original
committed input contract, not merely a self-consistent receipt hash. Negative
controls remove candidates or provenance, change the originating transfer,
remove the unknown remainder, fabricate completeness, change destination status
and reuse stale inventory evidence while recomputing the declared report hash.
Those contradictions must still fail verification.

This experiment does not discover targets, evaluate runtime register values,
recover jump tables, resolve arbitrary indirect branches or qualify any new
instruction or execution path. Independently disassembled instruction bytes do
not prove the supplied target inventory exhaustive.

## F2 — One structured production observation contract

The original C++ driver and native capture remain unchanged. The corrected
Go validator is shared by fresh capture acceptance and retained-observation
verification. The expected contract is derived from the existing integration
fixture, immutable PE bytes and pinned production recovery/diagnostic sources.
Captured output is the observation under test, not the source of expectations.
The [production validation derivation](specimens/production-validation.md)
records the exact field provenance, independent count arithmetic and replay path.

| Specimen | Independently required outcome |
| --- | --- |
| Shared forward | Unsupported-control-flow overlap rejection; outer CALL at `0x100c`, target `0x4004`; nested shared RET at `0x4008`, owner `0x4000`, prior owner call at `0x1007` |
| Shared reverse | Same overlap rejection; outer CALL at `0x1007`, target `0x4004`; nested shared RET at `0x4008`, owner `0x4000`, prior owner call at `0x100c` |
| Disjoint forward | 3 functions, 4 blocks, 9 instructions, 1 intraprocedural CFG edge |
| Disjoint reverse | The same four structural counts |

All variants also bind the caller entry `0x1001`, `.probe` RVA `0x4000`,
file offset `0xa00`, fixture identity and outcome-specific payload requirements.
Each shared rejection must retain the exact exposed CALL opcode, bytes and
five-byte extent; the nested RET is `RET64 [c3]`, extent one byte.

The retained schema needs careful interpretation. Its structured
`instruction_rva` names the wrapping CALL, not the rejected RET. The RET and
overlap-owner context occur in the nested diagnostic message, so their bounded
exact grammar is validated too. These records expose neither a separate
diagnostic category nor optional `caller_rva`/`call_site_rva` fields. Category
comes from the pinned diagnostic-code mapping; `entry_rva` and the wrapping CALL
provide caller/call-site evidence for this fixture. Contradictory optional fields
are rejected if present. No absent production field is invented or made a
prerequisite for accepting the preserved record.

Success requires all four unique specimen results and all required structured
fields. Missing/duplicate/unexpected specimens, wrong diagnostic contexts,
wrong structural counts, missing fields, duplicate JSON members and mixed
success/failure payloads are rejected. A zero producer process exit is insufficient.

Revalidation is recorded as a separate verification event with the validator,
expected contract and historical input identities. It does not rewrite the old
receipt, change its producer revision, claim that the original observer performed
the stronger checks, or qualify the current integrated production compiler.

## Evidence lifecycle

The original REC.1 files, fixture contract and producer bundle remain unchanged.
The reader explicitly supports the v1 historical contract and the new v2
contract. Current reuse of superseded v1 producer inputs must fail while
historical verification remains valid. Fresh v2 evidence is produced only after
the corrected pilot and independently specified inputs are committed.

Historical integrity, current-source applicability and fresh experimental
qualification are reported separately. The strengthened production validation
reuses the existing native observation; it is not a fresh native execution.
No extra hosted macOS jobs, matrices or manual native workflows are introduced.
The normal repository-required PR CI remains enabled.

## Remaining limits

The candidate inventory is supplied, not inferred. Completeness is never
qualified by this experiment. All candidate destinations remain subject to CPU,
MEM and EXEC obligations outside structural recovery. The decoder remains the
same bounded `x86_64/long64` subset over one immutable fragment. Native shared-tail
semantics, protected returns, general target discovery and the BUILD amendment
remain outside REC.1a. The original production evidence remains scoped to its
recorded baseline, not later production changes from other tracks.
