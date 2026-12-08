# PATCH.0a — Historical replay validation record

The strengthened historical replay is **valid**. The complete focused suite
passed **27 top-level tests and 117 subtests**, including the unchanged original
seven tests and eleven retained-evidence mutation subtests, with **zero failures
and zero skips**. Go vet, formatting, bundle verification, preservation checks,
and a fresh published-history checkout replay also passed.

This is a subsequent validation of the original PATCH.0 capture, performed on
December 8, 2026. No C/native experiment was recaptured and no retained executable
was run. The [original validation record](binary-modification-validation.md),
original producer, producer bundle, contract, source archive, receipt, artifacts
and raw observations remain unchanged. The architecture report, contract and
ecosystem assessments, proposed decisions, roadmap and MEM G10 caveat also remain
unchanged. PATCH.0a changes research validation and its documentation only.

## Record identities and results

| Role | Identity or result |
| --- | --- |
| Research baseline | `800a1d745473c676c4ab978b728bf84ac67e60b2` |
| Independently selected original producer | `b6b73f563a9b8921a256526b09217b259a3f64ba` |
| Independently selected reviewed capture | `b95fd0b1277b5ac79233b6fa5bedec29e55f7d84` |
| Branch head incorporated before the correction | `f93b0170eb2680544b63d49869ef92091a4a55ef`, the existing merge from `main`; its unrelated changes were preserved |
| Committed strengthened verifier | `3da3d8e5e1ed0fa22f9fb6995a2915391f274047` |
| Versioned replay contract | `PATCH.0a/historical-v1` |
| Historical capture tree | `42114f132bb5681dd3a708db9f48996a45188dc9` |
| Original receipt Git blob | `44fd5f4e2e799775eeee3f83c431b6ac8f783adf` |
| Original receipt identity | 10,069 bytes; SHA-256 `524e3d0f4fee9bdf9bf6098ae8f7910492630019a7802904a384d4e642db08c9` |
| Historical integrity | **Valid** |
| Current revision applicability | **Changed:** `capture.go` and `verify.go` at the strengthened verifier revision |
| Current working-tree applicability | **Changed:** the same two original producer inputs; historical integrity remains valid |

The complete, machine-readable record set is under
[`binary-modification/validation/patch0a-v1/`](binary-modification/validation/patch0a-v1/):

- [replay.json](binary-modification/validation/patch0a-v1/replay.json) records all
  18 current verifier source identities, including the shared history helper;
  historical source blobs and digests; the selected producer and capture; all
  reconstructed native properties; configuration and E1–E6 checks; both separate
  applicability results; the exact invocation; and limitations.
- [validation.json](binary-modification/validation/patch0a-v1/validation.json)
  records exact commands, working directories, environment selections, exit
  statuses, timings, output identities, test counts and preserved paths.
- [go-test.stdout](binary-modification/validation/patch0a-v1/go-test.stdout)
  retains the full successful regression transcript. The other command stdout
  and stderr files are retained alongside it.
- [publication.json](binary-modification/validation/patch0a-v1/publication.json)
  and [publication-replay.json](binary-modification/validation/patch0a-v1/publication-replay.json)
  record the fresh checkout, original-bundle import and successful replay of
  the published verifier checkpoint.

These records identify subsequent offline validation. The original
`PATCH.0/research-v1` observation schema and capture directory are untouched.

## F1–F3 resolution matrix

| Finding | Correction and implementation | Regression evidence | Remaining boundary |
| --- | --- | --- | --- |
| **F1: mutable native identities** | [native_artifact.go](binary-modification/native_artifact.go) inspects bounded ELF structure before fixed specimen size/SHA checks. [historical_verification.go](binary-modification/historical_verification.go) independently reads the native Git blob at the reviewed capture, binds the historical C archive, and combines configuration validation with the exact native oracle. | 28 structural mutation subtests; four independent identity/substitution controls; three complete-verifier substitutions that rehash both artifact and execution-command identities. All pass after establishing the positive historical baseline. | Historical identity, structural inspection and recorded build/execution relationships do not prove C/machine-code equivalence, reproducible native compilation or execution attestation. |
| **F2: incomplete configuration and inventory** | [historical_configuration.go](binary-modification/historical_configuration.go) binds tool identities, applicable versions, argv relationships, all 33 regular files, command outcomes, prerequisites and exact unavailable-lane dispositions. [historical_json.go](binary-modification/historical_json.go) rejects ambiguous duplicate JSON members. | 36 configuration mutations; complete-file inventory, path, symlink and missing-record controls; five unsafe report destinations plus separate-record overwrite preservation. All pass. | Historical tool paths need not exist. Executable hashes do not establish all compiler subprocess, shared-library or OS provenance. Static-directory validation is not concurrent hostile-filesystem publication. |
| **F3: current-source-dependent history** | The [current replay contract](binary-modification/historical_verification.go) fixes producer/baseline/capture independently. [historical_history.py](binary-modification/historical_history.py) uses the shared `History` and `compare` authority. [Frozen fixture](binary-modification/historical_v1_fixture.go) and [model](binary-modification/historical_v1_models.go) semantics isolate E1–E6 from current producer helpers. | Alternate identical-source producer rejected; missing commits/trees/blobs classified incomplete; archive substitutions rejected; changed/unknown applicability stays separate; source/evidence/history relocation and bundle import pass. A rebuilt verifier with current producer helpers replaced by panics still passes. Its actual CLI exits 0/1/2 as required. | Applicability compares only the seven original producer inputs. Source identity is not semantic equivalence or current execution qualification; unavailable optional comparison objects produce unknown applicability. |

## Independently reconstructed native specimen

Before establishing the replay profile, retained native bytes were compared with
the object at the independently selected reviewed capture. The resulting native
Git blob is `f34f628637be8d7ba754588b1d5b8c5884e1316e`, **16,128 bytes**, SHA-256
`ab66e96ded1992d46392958cfaaf172b3132f7c4fc28a9d813a1060bcfe6c7e1`.

The inspector reconstructs ELF64, little endian, `EM_X86_64`, `ET_DYN`,
`EV_CURRENT`, System V ABI version zero, a 64-byte ELF header, fourteen 56-byte
program headers at offset 64, and thirty-one 64-byte section headers at offset
14,144. It bounds metadata before `debug/elf` reads names or sections. It checks
file-backed ranges, virtual-address overflow, load alignment and overlap,
permissions, the nonexecutable stack, interpreter and the fixed header inventory.

Entry **`0x10c0`** maps uniquely to file offset **`0x10c0`** in program header 3,
the readable/executable load segment. The `.text` section starts at address and
file offset `0x1050`, size `0x24f`, and independently agrees with that mapping.
The recorded interpreter string is `/lib64/ld-linux-x86-64.so.2`; replay does not
open or invoke it.

| Load segment | File offset | Virtual address | File extent | Memory extent | Permissions |
| --- | --- | --- | --- | --- | --- |
| 2 | `0` | `0` | `0x628` | `0x628` | R |
| 3 | `0x1000` | `0x1000` | `0x2a9` | `0x2a9` | RX |
| 4 | `0x2000` | `0x2000` | `0x2c4` | `0x2c4` | R |
| 5 | `0x2dd0` | `0x3dd0` | `0x248` | `0x250` | RW |

The checked recorded chain is: selected historical C source → exact GCC tool
identity and flags → historical build input/output arguments → independently
selected native specimen → execution-command identity → retained raw observations
→ independent changed-behavior oracle. Structural and identity rejection occurs
before later configuration equality can mask a coordinated substitution.

The exact original observations remain argument 7 producing **9**, correct
replacement **12**, defective replacement **12 with modeled RBX corruption**,
and incompatible arity rejected with `invoked=0`. The exact modeled flags, RSP,
RBX, memory result and memory guard assertions remain intact. These are C struct
fields, not physical registers, Forge's context layout or a qualified guest ABI.

## Configuration, inventory and failure policy

The applicable historical profile remains Linux x86_64, Go 1.27.4, GCC 14.2.0 and
GNU binutils 2.44. The validator checks the applicable first version line and exact
platform/Go observation; a matching substring elsewhere cannot satisfy it.
Copyright/license text is informational for interpretation while its original
raw artifact identity remains preserved. Tool digests must be canonical SHA-256
hexadecimal with positive executable sizes. GCC version/build identities must
agree, as must all three objdump command identities. Go provenance must match
the capture's executable selection. The native execution tool must match the
independently selected retained specimen.

The capture action, output option, source selection, explicit Go path, compiler
input/flags/output, inspections and execution argv are checked as one configuration.
Historical absolute paths are data; replay does not require their existence.

The filesystem inventory contains the receipt, seven archived producer files,
nine artifacts and sixteen stdout/stderr records: **33 regular files**, with only
their declared parent directories. Expected members come from the selected
historical contract, not from whatever remains on disk. Extra files/directories,
nonregular files, unsafe identities, duplicate JSON members and symlink leaf or
parent substitutions reject. Missing required records remain incomplete. Empty
stdout/stderr files are legitimate retained zero-byte artifacts.

The eight successful historical commands must remain completed, exit zero,
with the retained clean stderr and expected observations. Failed execution,
timeout, launch failure, interrupted retention or fabricated output cannot be
promoted into success. A zero exit alone never replaces the semantic checks.

The five lanes retain their exact original reasons and
`unavailable-not-executed` classification:

| Lane | Historical disposition |
| --- | --- |
| `forge-original` | Forge executable and LLVM development/build tools absent; original PE integration not executed |
| `forge-derived` | Same unavailable prerequisite set; derived PE integration not executed |
| `windows-reference` | No Windows reference environment; Wine launch tools absent |
| `darwin-translated-original` | Linux x86_64 capture cannot execute macOS ARM64 output; native output/runner unavailable |
| `darwin-translated-modified` | Same unavailable platform/output/runner conditions |

The six prerequisite keys remain exactly `clang`, `forge`, `llvm-config`, `wine`,
`wine64` and `xcrun`, each `not-found-in-PATH`. Their states, lane inventories,
classifications and reasons must agree. These unavailable lanes are distinct from
intentionally out-of-scope profiles, attempted executions that failed, or successful
observations. No lane was promoted or newly attempted in PATCH.0a.

## Historical integrity, applicability and relocation

The receipt cannot choose its producer. The exact baseline and producer ancestry
must be available, and the archived seven-file inventory must match that producer's
Git objects and receipt identities. A different descendant with identical source
bytes still rejects. The reviewed capture is a separate fixed authority; the
original bundle does not contain that later revision.

The Python adapter uses the repository's existing
[historical-evidence mechanism](evidence_revisions.py) and
[policy](evidence-revisions.md), following the fixed-authority/current-validator
approach reviewed in HOST.0a and the explicit object-availability handling reviewed
in COMP.2a. It adds a bounded adapter, not a competing provenance ledger. Lazy
fetching and Git replacement objects are disabled. Missing required commit/tree/blob
objects are incomplete, while contradictions in available objects are invalid.

The built CLI preserves **0 valid / 1 invalid / 2 incomplete**. Regression tests
exercise actual process exit statuses and verify that unsuccessful runs produce no
success report. `go run` is useful for a positive replay but its launcher does not
propagate the child's numeric failure exit status unchanged.

Current source comparison does not gate historical integrity. At the committed
validator revision, `capture.go` and `verify.go` differ from the original producer,
so both current-revision and working-tree applicability report changed. A missing
optional comparison revision or blob reports unknown. A current source path that
becomes a symlink or directory reports changed, without invalidating the selected
historical authority. These distinctions were added after an independent review
found an overly strict optional-comparison path.

The regression suite also compiles a relocated verifier after replacing all current
fixture/model helpers and `loadContract` with panics and changing current
`contract.json`. Historical replay still succeeds using frozen v1 semantics. At
runtime only Git and Python are on its PATH; GCC, objdump and the original native
environment are unnecessary. The unchanged producer bundle is imported into an
independent bare store without object alternates.

A further fresh `--no-local --single-branch` checkout of the published source
checkpoint initially lacked the exact producer (`git cat-file -e` returned the
expected 128). Importing the unchanged bundle by absolute path supplied it.
Building and replaying from that checkout succeeded. That expected pre-import
absence is retained in `publication.json`; it is not a failed historical capture.

## Commands, local gates and hosted CI

The recorded validation ran from `docs/research/binary-modification` with:

```sh
export GO111MODULE=off GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export PYTHONDONTWRITEBYTECODE=1 CGO_ENABLED=0
PATCH0_GO=/workspace/scratch/70f382e54468/toolchains/go/bin/go

"$PATCH0_GO" test -count=1 -v .
"$PATCH0_GO" vet .
"$PATCH0_GO" build -o /workspace/scratch/2a961974d331/patch0a-work/patch0-replay .
/workspace/scratch/2a961974d331/patch0a-work/patch0-replay verify \
  -source "$PWD" -out "$PWD/evidence/linux-x86_64-v1" \
  -history /workspace/scratch/2a961974d331/forge \
  -applicability 3da3d8e5e1ed0fa22f9fb6995a2915391f274047 \
  -report "$PWD/validation/patch0a-v1/replay.json"
```

The record contains the fully expanded arguments, exact runtime paths and
environment selections. Another checkout supplies its own Go executable and fresh
report path as described in the [experiment guide](binary-modification/README.md).
The report writer rejects the historical capture as an output location, symlink
redirects into it and existing report files. Separate validation never overwrites
or contaminates original observations.

| Gate | Actual result |
| --- | --- |
| Complete focused regression suite | **Passed:** 27 top-level tests, 117 subtests, no skips or failures |
| Go vet; Go build; retained historical replay | **Passed**, exit 0 |
| Go formatting | **Passed:** `gofmt -l` returned no files |
| Original producer bundle verification | **Passed**; original SHA-256 `80c551a0a1d3341b810f98cdf3ead56ca1fc9f5aea76e65ed0acde4475829f39` unchanged |
| Historical preservation and architecture-report comparison | **Passed:** explicit `git diff --exit-code` against the reviewed capture for all preserved paths |
| Fresh published-history checkout, bundle import, build and replay | **Passed** |
| Documentation references and staged whitespace checks | **Passed**; original raw outputs retain their exact bytes |
| `make format-check` | **Unavailable**, exit 2: `make: cmake: No such file or directory`, Makefile line 15 / error 127 |
| `make lint` | **Unavailable**, exit 2: requested the absent provisioned lint preset/build directory |
| Production CTest, Forge integration, Windows reference and native macOS qualification | **Not run**; no new production/native qualification is claimed |

Hosted Forge CI run [428](https://github.com/RecastIR/forge/actions/runs/48128034022)
for source checkpoint `3da3d8e` was **in progress**, with no overall conclusion,
when this validation record was prepared. Earlier runs 426 and 423 were cancelled.
Eight observed jobs had succeeded, including `quality-linux`; `macos-presets`,
`macos-sanitize` and `macos-dev` remained queued. This is not an overall hosted pass.
Publication may start a later run for the documentation/record commit; the PR
description reports the last observed status. Unrelated hosted failures or runner
availability are not a gate on this research-only correction, and no workflow,
timeout, production test or acceptance expectation was changed to obtain a pass.

Git's raw bundle-verification stdout includes a literal trailing space after its
prerequisite revision. One narrowly scoped whitespace attribute preserves that
exact output; neither it nor the original capture was rewritten for formatting.

## Remaining limits and handoff

All original PATCH conclusions remain proposals: deterministic pre-lifting derived
images, immutable originals, failure on selected missing/ambiguous/wrong-byte
targets, ordinary executable/recovery/instruction admission, initially immutable
guest executable storage, explicit substitution contracts, and separate original
versus modified qualification. BUILD remains the dependency/artifact authority.

The ELF check covers one reviewed specimen. It is not a loader, dynamic linker,
machine-code proof or attestation mechanism. Recorded executable hashes do not
make the historical toolchain hermetic. Native modeled-state observations remain
separate from PE execution and architectural models. All five integration/reference
lanes remain unavailable. Production modification support, runtime executable
mutation, general function substitution and MEM gap G10 remain downstream work.

Independent agent reviews checked native bounds, configuration, inventory, history
selection, versioned replay, report preservation and applicability. The report-path
symlink and current-source representation findings were corrected and covered by
passing regressions before the committed verifier checkpoint. This is internal
independent review, not external maintainer approval. PR #77 remains unmerged.
