# PATCH.1 — Bounded transformation specifications

This package specifies the [binary transformation contract](../../../binary-transformation.md)
using independently authored synthetic input and bounded Go models. It does not
execute the guest PE, import Forge production code, expose a patch command or
qualify an instruction. The fixed executable reports its complete E1–E6 case
inventory and exits unsuccessfully if any expected outcome differs.

Baseline: `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`.
The original PATCH.0 producer/evidence and PATCH.0a historical validator are
unchanged. This directory is a separate contract version and capture.

## Scope and source owners

| File | Responsibility |
| --- | --- |
| [fixture.go](fixture.go) | Exact 2,048-byte authored PE32+ AMD64 fixture; bounded standard-library PE inspection; explicit complete metadata footprint and fixture-specific instruction extent. |
| [identity.go](identity.go) | Versioned canonical image, operation, plan, stage and receipt identities. |
| [plan.go](plan.go) | Owned immutable plan and derived bytes, deterministic mapping/applicability, ordered transaction, classified failures and independently reconstructed receipt verification. |
| [experiments.go](experiments.go) | Fixed E1–E5 positive/negative case inventory with actual identities, complete receipts and failed observations. |
| [model_test.go](model_test.go) | Independent byte/identity vectors, mutation controls, ownership, parser bounds and transaction assertions. |
| [inventory-v1.json](inventory-v1.json) | Reviewed exact case IDs and expected classifications. Go tests and historical verification require this complete inventory; the fixed experiment runner does not select cases from it. |
| [qualification.go](qualification.go), [qualification_test.go](qualification_test.go) | Separate independently specified original/modified expectations, complete typed model observations and E6 preservation controls. |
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
| `qualification-configuration` | Qualification version, bounded scope, original/modified role, input image ID, plan ID, observer version, comparison policy. |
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

The [validation record](validation.md) identifies the committed producer,
independently selected capture revision, commands, results and retained artifact
inventory. `evidence/linux-amd64-v1/validation.json` records source and artifact
identities; `report.json` retains every expected/actual model outcome and full
stage/qualification records. Raw test and command transcripts remain alongside
them. The source checkpoint precedes the evidence commit, avoiding a circular
“producer contains its own future receipt” identity.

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
