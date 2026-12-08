# PATCH.1 / PATCH.1a — Bounded transformation specifications

This package specifies the [binary transformation contract](../../../binary-transformation.md)
using independently authored synthetic input and bounded Go models. It does not
execute the guest PE, import Forge production code, expose a patch command or
qualify an instruction. The fixed executable reports the original E1–E6 case
objectives plus the F1 provenance and F2 bounded-work correction inventories. It
exits unsuccessfully if any independently selected expected outcome differs.

Baseline: `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`.
The original PATCH.0 producer/evidence and PATCH.0a historical validator are
unchanged. This directory is a separate contract version and capture.

PATCH.1a corrects reviewed PR head `9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67`
and reconciles main through `49405676941d95289b7e6fd7d3993eed2519ae0f`.
The original PATCH.1 evidence, inventory, replay and producer/capture bundle remain
unchanged. The corrected source and capture have their own exact identities in
the [PATCH.1a validation record](validation-patch1a.md).

## Scope and source owners

| File | Responsibility |
| --- | --- |
| [fixture.go](fixture.go) | Exact 2,048-byte authored PE32+ AMD64 fixture; bounded standard-library PE inspection; explicit complete metadata footprint and fixture-specific instruction extent. |
| [identity.go](identity.go) | Versioned canonical image, operation, plan, stage and receipt identities. |
| [plan.go](plan.go) | Owned immutable plan and derived bytes, deterministic mapping/applicability, ordered transaction, classified failures and independently reconstructed receipt verification. |
| [bounded_work.go](bounded_work.go), [bounded_work_experiments.go](bounded_work_experiments.go) | Pre-admission bounds, versioned acquired/unavailable failure observations, per-invocation work witnesses and fixed F2 controls. |
| [experiments.go](experiments.go) | Fixed E1–E5 positive/negative case inventory with actual identities, complete receipts and failed observations. |
| [model_test.go](model_test.go) | Independent byte/identity vectors, mutation controls, ownership, parser bounds and transaction assertions. |
| [inventory-v1.json](inventory-v1.json), [inventory-v2.json](inventory-v2.json) | Original reviewed inventory and separate corrected inventory. Tests and historical verification require the applicable complete inventory; the fixed experiment runner does not select cases from it. |
| [qualification.go](qualification.go), [qualification_test.go](qualification_test.go) | Separate independently specified original/modified expectations, complete typed model observations and E6 preservation controls. |
| [provenance.go](provenance.go) | Owned validated transformation-result authority reused by the modified observer; existing plan/receipt verification and defensive views. |
| [main.go](main.go) | Fixed inventory report, explicit unexecuted integration lanes and exit status. It accepts no image/recipe arguments. |
| [verify_history.py](verify_history.py), [test_history.py](test_history.py) | Small adapter to the existing research history authority. Checks independently selected producer/capture, retained bytes and outcomes; keeps current source applicability separate. |

The Python adapter reuses `historical_history.py`'s object preflight and the shared
`evidence_revisions.py` mechanism. It does not introduce another history ledger,
run retained executables or execute commands from receipts. The model and its
orchestration remain outside production CMake and hosted qualification gates.

## Fixture and limits

| Region | File offset | RVA | Model ownership |
| --- | --- | --- | --- |
| Headers | `0x000` | Header domain | Exact fixed metadata; no target admitted. |
| `.text` | `0x200` | `0x1000` | RX; complete body `b8 28 00 00 00 c3`. Only the full five-byte MOV may be replaced with the same form and a different immediate. |
| `.pdata` | `0x400` | `0x2000` | Read-only metadata: runtime-function row and referenced unwind record at `0x420`/`0x2020`; the complete section is excluded. |
| `.data` | `0x600` | `0x3000` | RW; 512 initialized bytes, followed by an unbacked virtual tail. Exact fixture construction supplies the ordinary-data classification. |

All bytes outside the four immediate bytes and initialized `.data` are fixed by
the finite model. It rejects unknown structures and metadata before allowing an
edit. This deliberately excludes the unsolved general question of which arbitrary
PE bytes are ordinary data; section name and top-level-directory exclusion alone
would not answer it.

Default ceilings are a 1 MiB image, 32 total inventory entries, 64 bytes per
target, 1,024 total full target bytes, a conservative 64 KiB owned-plan budget and
4,096 diagnostic bytes. The stricter authored fixture is exactly 2 KiB. Limits
also apply to excluded descriptions; no-op operations and empty selection reject.
Each operation's entire target extent participates in overlap and byte budgets.

Retained transformation receipts have a separate fixed 64 KiB conservative
storage ceiling. Selection and stage counts obey the applicable operation limit;
identity/metadata strings, expected/observed/replacement hex strings and changed
extent counts are bounded before hashing, cloning or comparison. A reduced
canonical-plan limit restricts planning without changing this receipt ceiling.
Resolution and execution perform several bounded inspections and reconstruct the
plan independently; the work witnesses count those calls rather than claiming a
single validation per stage.

Policy, profile and length admission precede hashing, PE parsing, candidate work
and target resolution. Failure observations use the explicit
`PATCH.1a/processing-v2` contract: observed input length is available without
reading its contents; original content identity is nullable until acquired within
the validated bound. A missing identity is neither an empty-byte hash nor proof
that an original snapshot was independently verified unchanged. Later failures
retain only acquired original/private-candidate observations and no successful
receipt or derived publication.

Per-invocation internal witnesses count content hashing and bytes hashed,
structural inspections and PE parses, candidate allocation/copy and bytes copied,
target resolution and plan reconstruction. The F2 inventory asserts zero
prohibited work for default/reduced-size, unsupported-policy and contract/profile
rejections. It separately exercises bounded malformed input, acquired-identity
failure, prepared-candidate failure, late transformation and final validation.
These witnesses are model controls, not a production instrumentation API.

The default illustrative internal plan selects one instruction operation at file
offset `512`, requires the exact whole-image identity and expected instruction
`b828000000`, and replaces it with `b82a000000`. The complete target is five bytes;
the actual changed interval is file offset `513`, length `1`. A subsequent data
operation must name the actual first stage's output identity, not the original.
The report serializes owned byte arrays as JSON base64 and receipt byte
observations as hexadecimal. JSON formatting does not define semantic identity.

## Exact canonical identity representation

`identity.go` defines `PATCH.1/identity-v1`. For all semantic identities:

```text
SHA256(text(identity-version) || text(domain) || blob(payload))
```

`number` is exactly eight bytes, unsigned big endian. `blob` is `number(length)`
then raw bytes; `text` is the same representation over exact UTF-8 bytes.
`boolean` is one byte (`00` or `01`). An optional address is a boolean followed by
a number only when present. Digest references are canonical lowercase 64-character
hexadecimal strings encoded with `text`. Raw content uses SHA-256 directly over
the exact bytes and retains its length alongside the digest.

| Domain | Ordered payload fields |
| --- | --- |
| `image-interpretation` | Content SHA-256 text, length, module role, observed format, machine number, guest profile, interpretation contract. |
| `operation` | Contract, profile, guest, stage-input image ID, kind, locator domain, optional file offset, optional RVA, region, resolved file offset, resolved RVA, complete expected bytes, replacement bytes, prerequisite count and ascending prerequisite indices. |
| `resolved-plan` | Contract, profile, guest, original image ID, the six expanded resource limits in struct order, selection count and optional/selected booleans for every inventory row, selected-operation count, then inventory index and operation ID for each ordered operation. |
| `stage` | Contract, input image ID, operation ID, stage order, inventory index, output image ID, validation outcome. |
| `receipt` | Contract, profile, guest, original image ID, plan ID, selection count/booleans, stage count/IDs, final image ID, final outcome. |
| `qualification-configuration` (v2) | Qualification version, bounded scope, role, original image ID, observed/required input image ID, transformation-presence boolean; when present: transformation contract, original image ID, derived image ID, plan ID and successful receipt ID; then observer version and comparison policy. |
| `qualification-contract` | Configuration ID, initial state, expected state, required-observation count and ordered names. Each state encodes the 16 GPR numbers, seven flag booleans, memory base, memory bytes, PC, four event counts, completion and fault. |

The source label, operation name and physical path are diagnostic metadata.
Excluded rows bind their selection position/booleans; their unused payload is
bounded but has no resolved operation identity. Dependencies use canonical
inventory indices, not display names. Omitted limits expand once to the defined
defaults. Unknown versions reject. These are internal model encodings; there is
no public patch manifest or independent BUILD artifact key.

The final receipt verifier reconstructs expected operations and all observations
from an independently supplied original and plan. Complete structural comparison
rejects contradictory fields even if an attacker recomputes receipt hashes.
Digest agreement alone is never the success predicate.

### Successor qualification and processing contracts

| Domain | Applicable version and transition |
| --- | --- |
| Successful transformation | `PATCH.1/model-v1`; successful operation, plan, stage and receipt fields and meanings remain unchanged. |
| Canonical primitive/transform identity | `PATCH.1/identity-v1`; the existing fixed vectors remain unchanged. |
| Qualification contract | `PATCH.1a/qualification-model-v2`; configuration now requires original/derived image, plan, successful receipt and transformation-contract provenance. |
| Actual observer | `PATCH.1a/state-observer-model-v2`; observed provenance comes from actual input/result authority, never the expectation. |
| Failure/processing observations | `PATCH.1a/processing-v2`; explicit processing phase, acquired/unavailable identities and actual work counters. |
| Report and reviewed inventory | `PATCH.1a/observations-v2` and `PATCH.1a/case-inventory-v2`; old v1 records remain historical v1 observations. |

The owned `TransformationResult` boundary reuses the actual resolved plan and
successful `TransformationReceipt`. Validation checks the independently supplied
original, reconstructs the plan/receipt, checks final image identity against owned
derived bytes, and rejects missing, failed, unrelated or version-contradictory
receipts. It does not accept a caller-asserted plan ID as evidence or introduce
another transformation receipt authority.

`ObserveOriginal` identifies actual original bytes without modified provenance.
`ObserveModified` consumes a validated transformation result. Neither function
takes the expected qualification contract. Assessment checks the observation's
underlying authority as well as its public binding, so coordinated edits to
visible identifiers cannot manufacture the missing result evidence.

The independently authored original result remains **40** and modified result
**42**. Complete RAX/zero extension, preserved GPRs/flags, memory address/bytes,
memory/API/resource events, initial state, next PC, completion, faults and required
observation inventory remain separate checks. Provenance validation adds to that
behavioral oracle; successful result bytes do not choose the expectation.

F1 includes two actual valid plans using file and RVA locators. Their final bytes
are equal, but their plan/receipt identities differ. Each corrected observation
passes its own required provenance and rejects the other's. A separately retained
run against the exact reviewed v1 sources reproduces the old cross-plan acceptance.
F2 likewise retains an instrumented original-source rejection that still performs
complete-input hashing. These are bounded research reproductions of the reviewed
defects; they make no native execution or production qualification claim.

## Run the specifications

Use an installed Go compiler, not an unrelated executable named `go`. The retained
capture identifies the actual tool version and binary digest. This package uses
only the standard library, requires no download, and is not in `tools/go.mod`.

From this directory:

```sh
export GO111MODULE=off GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
export CGO_ENABLED=0 PYTHONDONTWRITEBYTECODE=1
go test -count=1 -v .
go vet .
gofmt -l ./*.go
go run . > /tmp/patch1-observations.json
python3 -B test_history.py
```

The fixed runner creates temporary files only for the physical-identity controls,
with independently authored synthetic bytes, and removes them. It never opens
user application files. No record is silently updated by these commands.

## Retained evidence and historical replay

The [original validation record](validation.md) identifies the original producer,
independently selected capture revision, commands, results and retained artifact
inventory. `evidence/linux-amd64-v1/validation.json` records source and artifact
identities; `report.json` retains every expected/actual model outcome and full
stage/qualification records. Raw test and command transcripts remain alongside
them. The source checkpoint precedes the evidence commit, avoiding a circular
“producer contains its own future receipt” identity.

The separate [corrected validation record](validation-patch1a.md) identifies the
PATCH.1a producer and `evidence/linux-amd64-v2` capture. Its fixed report preserves
all original objectives, adds substantive provenance and processing witnesses,
and retains exact historical-source reproductions. The original inventory,
observations, raw outcomes, replay, bundle and publication-verification record are
unchanged. Current source applicability for that old producer is correctly
reported as changed while its historical integrity remains valid.

Verification requires the reviewer to choose the expected producer and capture
explicitly; a receipt cannot choose its own authority:

For a GitHub checkout, first import the
[retained exact history bundle](history/README.md). The publication commit is
separate from the original producer/capture, which retain their unchanged IDs.

```sh
python3 -B verify_history.py \
  --history /path/to/forge \
  --producer PRODUCER_FULL_COMMIT \
  --capture CAPTURE_FULL_COMMIT \
  --evidence docs/research/binary-modification/patch1/evidence/linux-amd64-v1 \
  --applicability HEAD
```

Use the exact revisions in the validation record. Historical integrity checks
captured bytes and producer Git objects, never current source replacements. Source
applicability is reported separately as unchanged, changed or unknown. Missing
required history/evidence exits `2`; contradictory evidence exits `1`; valid
historical evidence exits `0`, even when optional current applicability changes.
The script does not execute historical toolchains or claim execution attestation.
Its expected case inventory comes from the independently selected producer Git
object, so coordinated deletion of a report case and its test events cannot make
an incomplete run pass. Missing current source files do not replace that authority.

For v2, the verifier also checks the retained transformation chain, actual versus
required original/derived/plan/receipt/version provenance and equal-content
cross-plan assessments. It checks resource policies, lengths, processing phases,
identity availability, work counters and absence of publication on failure.
Evidence mutation controls reject contradictions even after artifact digests and
the capture commit are recomputed. V1 verification retains its original schema;
the selected producer's committed inventory determines the applicable version.

Later recapture must use a new directory and preserve the old record. Comparing
source identities is not requalification. The [shared policy](../../evidence-revisions.md)
defines these distinctions; this wrapper keeps only the bounded PATCH.1 bindings.

## Boundaries and PATCH.2 handoff

Every state observation is a Go value. The fixed MOV evaluator does not execute
x86 instructions, and its flags/registers are not Forge or physical CPU state.
The transaction publishes an immutable in-memory result; no filesystem output
replacement, multi-file transaction or crash durability is established. The
explicit seven unexecuted lanes remain visible in every report.

Production input handoff, complete owner-certified target classification,
ordinary parse/recovery/instruction admission, native Windows/macOS comparisons,
output alias/failure controls and qualified MEM sealing remain the concrete
[PATCH.2 implementation gates](../../../binary-transformation.md#15-patch2-implementation-and-admission-handoff).
MEM.G10 is still open. No research-model result enables function/embedded patch
artifacts, runtime code mutation, plugins, new hosts or commercial workloads.
