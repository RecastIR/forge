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

## Recorded REC.1a qualification

The reviewed source tree was committed before either accepted record was
produced. Its actual producer revision is
`5ad89c63714025b054042e09585ee26e2800fd91`, with parent
`7d9b69b9151e49a35d1147e0a02dde5041ce28a9` and tree
`b069b434e9f1b240c144158dba00b9c2df1b2033`. The published branch retains this
producer as an ancestor; the original producer bundle remains unchanged.

| Accepted record | Identity |
| --- | --- |
| [Fresh pilot receipt](evidence/linux-amd64-v2/receipt.json) | SHA-256 `f206a86ed86fbf4bb1e143677c06942633d836fda313ac6ed67689a330932665` |
| Pilot source-set digest, 21 inputs | `7fa6532595359cdedfd10dacc93d6352e09eaaee47858eafcec013de51a716d2` |
| Executed pilot binary | SHA-256 `060654617d9841338ff3a3ee8c5311219f554bc024cb35887ccbe20dd962f436` |
| [Production-observation verification event](specimens/rec1a-observation-verification.json) | SHA-256 `eb7264bc646b0479fed77f3977f91a0275237eb084e1929f0cc05981a637e66b` |
| Validator source-set digest, 4 inputs | `a571338da97ce64a8f28daf30395c97108773d3e5351abd21a1a7ab37fb2f92c` |
| Executed Go validator binary | SHA-256 `85b683a65304994db8f8e435c9bdd36d896bb7bdb593171ea83ad05bef3b3c62` |

### Fresh pilot outcomes

All **20 scenarios, 26 phases and 74 independently disassembled instruction
observations** matched the authored v2 contract. The capture retains exactly
**127 files / 170,555 bytes**: 26 input fragments, 26 reports, 74 reference texts
and one receipt. Source identities match all 21 committed inputs. The actual
prepared executable matched its recorded identity before capture.

The new phases contain 11 explicit inventories and 12 candidate edges. Every
inventory retains its originating indirect instruction, its unresolved edge,
`unknown_remainder=true` and `completeness=unestablished`.

| Case / phase | Instructions / blocks / edges | Observed local result | Translation result |
| --- | --- | --- | --- |
| Original R06 | 3 / 3 / 4 | Valid; completely unresolved | Blocked by unresolved control flow |
| R06a empty inventory | 1 / 1 / 1 | Valid; explicit unknown remainder | Blocked by unresolved control flow |
| R06b partial inventory | 5 / 4 / 7 | Two recovered candidates; separate second indirect origin stays unresolved | Blocked by unresolved control flow |
| R06c merged provenance | 2 / 2 / 3 | One candidate retains both independent origins | Blocked by unresolved control flow |
| R06d outside candidate | 1 / 1 / 2 | Candidate `0x2000` is outside-region | Blocked by unresolved control flow |
| R06e unavailable candidate | 1 / 1 / 2 | Partial; one failure at `0x1004` | Blocked as incomplete |
| R06e conflicting candidates | 7 / 4 / 9 | Ambiguous; four interpretation conflicts | Blocked as ambiguous |
| R06f exhaustive assertion | 2 / 2 / 3 | Claim and provenance retained; completeness unestablished | Blocked by unresolved control flow |
| R06g initial inventory | 2 / 2 / 3 | Valid; initial recovery identity | Blocked by unresolved control flow |
| R06g added candidate | 4 / 3 / 6 | Valid; changed recovery identity | Blocked by unresolved control flow |
| R06g added provenance | 2 / 2 / 3 | Valid; another changed recovery identity | Blocked by unresolved control flow |

All these graphs remain open. Every phase retains unestablished CPU qualification
and execution eligibility. The three R06g phases have distinct recovery keys,
one unchanged source/fragment identity and stable identities for unchanged
instructions. The fresh original R06 report is byte-for-byte equal to the old
v1 R06 report.

Ten rehashed verification controls passed: removed candidate, removed candidate
provenance, wrong origin, removed unknown remainder, fabricated completeness,
wrong destination classification, stale inventory, wrong origin instruction ID,
removed assertion provenance and removed decode-failure provenance. Separate
parser controls require explicit source and target fields and nonempty, complete
provenance; a valid address of zero remains distinguishable from an absent field.

### Production revalidation outcomes

The actual prepared Go validator child passed all four observation contracts,
verified 79 historical sources and bound nine retained capture-input identities.
Both disjoint controls have 3 functions, 4 blocks, 9 instructions and 1
intraprocedural edge. Both shared controls preserve the exact rejection context
specified above, including the distinction between outer CALL and nested RET.
The event explicitly labels missing structured fields and their derivations.

The original qualified native receipt remains SHA-256
`752306ca51cbcb28c161e2d06e37b2099a3e8cd55b91b519cf674d3ccf9a9909`.
The new event records both `production_executed=false` and
`native_probe_rebuilt=false`. Existing evidence was sufficient; no fresh native
build, production execution or hosted native qualification was needed.

### Verification and resource use

The [check record](checks/rec1a-verification.json) retains exact commands,
environment overrides, outputs or linked output hashes, and their scope.

| Check | Outcome |
| --- | --- |
| Go pilot tests, `-count=1 -v` | Passed: 46 top-level tests; [full output](checks/rec1a-go-test.log) |
| Structured production-observation tests, `-count=1 -v` | Passed: 18 top-level tests; [full output](checks/rec1a-production-observation-tests.log) |
| Both focused `go vet` invocations | Passed |
| Fresh source-bound v2 preparation and capture | Passed; actual GNU objdump Debian 2.44 executed for the 74 references |
| Original v1 historical `-verify` | Passed |
| Original v1 current `-reproduce` | Expected rejection: superseded capture cannot satisfy current applicability |
| New v2 historical `-verify` and current `-reproduce` | Both passed; current reproduction reruns the engine and consumes retained disassembly |
| Actual prepared production-observation validator | Passed; Go-only build and retained-input validation |
| Go formatting and `git diff --check` | Passed |
| `make format-check`, using LLVM 23.1.5 | Passed |
| `make lint` | Blocked before analysis: the ordinary lint preset is not provisioned in this Linux workspace |
| [Preservation check](checks/rec1a-preservation.json) | 108 historical files / 1,206,273 bytes unchanged; exact D1–D11 decision text unchanged |

An [independent Git-store replay](checks/rec1a-independent-replay.json) then
checked evidence commit `37a023cb125303d5da3657292b359afc7efd1a94`, fetched from
GitHub into a new clone with no shared object store or alternates. The new
producer was already available through its ancestry, and v2 historical
verification passed before importing any old producer history. Both original
producer objects were initially absent, and original verification correctly
reported incomplete evidence. Importing the unchanged local bundle enabled
original historical verification. Original current reuse still failed as
expected; new current reproduction and the Go-only production-observation
replay passed. The replay record embeds that additional validation event and
retains all 14 acquisition/check command outcomes. No source or capture input
changed after this replay; the final commit adds only its record and links.

The run used Linux amd64, Go 1.27.4 and offline Go settings. F1 and F2 received
independent source review and independent inspection of their actual accepted
records. Review fixed omitted-address defaults, omitted-command defaults and
producer-consistency checks before the source producer was frozen.

The only hosted work requested is the normal repository-required CI triggered by
updating the existing PR branch. No CI configuration, job, matrix, manual native
workflow, production toolchain assignment or runner allocation was added.
Full macOS ARM64 tests, Windows reference execution, translated execution and
sanitizers were not run locally for REC.1a. No new instruction form or CPU-D9
gate selection is claimed.

Candidate input and report slices own independent copies; tests cover input
immutability and report ownership. Validation reads bounded immutable inputs,
checks source/target arithmetic and creates new output records exclusively.
The unchanged C++ observer's historical lifetime analysis remains scoped to its
original capture; this correction adds no native ownership or guest execution.

## Remaining limits

The candidate inventory is supplied, not inferred. Completeness is never
qualified by this experiment. All candidate destinations remain subject to CPU,
MEM and EXEC obligations outside structural recovery. The decoder remains the
same bounded `x86_64/long64` subset over one immutable fragment. Native shared-tail
semantics, protected returns, general target discovery and the BUILD amendment
remain outside REC.1a. The original production evidence remains scoped to its
recorded baseline, not later production changes from other tracks.
