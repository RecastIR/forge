# PATCH.1 — Retained model validation

**Result: all bounded model expectations and historical integrity checks passed.**
The committed producer ran 18 top-level Go tests and 152 subtests, with zero
failures or skips; the separate historical verifier suite passed 19 tests. All
70 retained E1–E6 scenarios met their independently reviewed expectations.
These are research contract observations, not production or native qualification.

The [adopted-contract proposal](../../../binary-transformation.md) and
[experiment guide](README.md) define the scope and exact identity encoding.
Capture was performed on December 8, 2026, on Linux x86_64 with Go 1.27.4.

## Independent identities

| Role | Exact identity |
| --- | --- |
| Audited baseline | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` |
| Committed producer | `85657905a3389ed2dc8065b59076968edd10f7a6` |
| Independently selected reviewed capture | `77327eff401cc129d09e692cc413d66849a65e80` |
| Model contract | `PATCH.1/model-v1` |
| Identity encoding | `PATCH.1/identity-v1` |
| Qualification model | `PATCH.1/qualification-model-v1` |
| Reviewed expected inventory | `PATCH.1/case-inventory-v1` |
| Retained evidence schema | `PATCH.1/evidence-v1` |
| Historical integrity | Valid; all selected capture bytes and 14 producer source identities agree |
| Source applicability at capture revision | Unchanged; this compares identities only |

The producer was committed before capture. The capture was then committed before
historical replay. Neither the report nor receipt selects its own producer or
reviewed capture. The retained replay is a separate subsequent record and does
not overwrite the capture.

- [Validation receipt](evidence/linux-amd64-v1/validation.json): exact command
  argv, working directories, statuses, timings, environment, tool identities,
  source/artifact digests, result counts and limitations.
- [Model observations](evidence/linux-amd64-v1/report.json): complete expected and
  actual case inventory, original/derived identities, plans, stage receipts,
  failure observations and qualification state.
- [Go test transcript](evidence/linux-amd64-v1/go-test.jsonl): all started and
  completed test/subtest records, with no failures or skips.
- [History-test transcript](evidence/linux-amd64-v1/history-tests.stderr): 19
  successful mechanism tests, including negative controls.
- [Historical replay](validation/linux-amd64-v1/replay.json): valid selected
  producer/capture integrity, 170 completed Go test/subtest records, 70 modeled
  cases, and unchanged source applicability.

The capture contains 19 regular files: one validation receipt and 18 raw output
artifacts from nine commands. Empty stdout/stderr files are legitimate retained
artifacts. The Go model executable's digest is recorded, but its native binary
is not retained or executed during replay. No complete proprietary input is
included; the synthetic image is reproducible from the committed fixture source.

## Executed cases

| Group | Cases | Observed result and boundary |
| --- | --- | --- |
| E1 — Identity | 6 | Real temporary files establish equal content/different physical sources and changed content at the same pathname. Original/derived identities separate; differing plans can yield equal final bytes. Wrong input/interpretation rejects. |
| E2 — Targets | 13 | File/RVA/combined locators succeed only when exact. Contradiction, overflow, out-of-range, unbacked region, wrong bytes, invalid instruction start, invalid domain and ambiguous mapping reject. |
| E3 — Profile | 12 | Ordinary fixture data and complete five-byte MOV replacement succeed. Other encoding, changed length, control transfer, loader/unwind/header/structural edits, no-op and executable-script operation reject. |
| E4 — Transaction | 19 | Independent edits and preceding prerequisites succeed; overlap, absent prerequisites, stale stage identity, late applicability and injected final validation failure expose no completed derived input. Selection and all resource-limit controls behave as specified. |
| E5 — Reproducibility | 12 | Equivalent plans and repeated execution agree. Missing/contradictory/reordered stage records reject, including recomputed hashes. Exact changed-byte extents and full expected/observed instructions remain bound. |
| E6 — Qualification | 8 | Original 40 and modified 42 expectations remain separate. Intended 42 with RBX corruption, incorrect result, missing flags, relabeled original evidence, uncleared upper RAX and wrong continuation reject. |

Additional focused Go tests cover independently calculated complete semantic
identity vectors, defensive plan/view/derived storage, excluded-description
bounds, fixed-header checks before the standard-library PE reader, corrupted
private plan fields, private validator isolation, metadata closure and exact
changed-interval reconstruction. The reviewed inventory is independent of the
fixed experiment producer; removing a case or changing its expected disposition
requires an explicit inventory change.

### Default complete-instruction transformation

Both images are 2,048 bytes. The complete target is file offset `512`, length
five, expected `b828000000`, replacement `b82a000000`. The only actual byte
difference is offset `513`, length one. This establishes a bounded modeled byte
transformation; it does not observe guest execution returning either immediate.

| Identity | SHA-256 |
| --- | --- |
| Original content | `7d638dce4bc62cc9b1825a1731e596cde941fede42011f883005e8965eab7111` |
| Derived content | `4e9ce09048b3a080e65c9b0c067d6557140cd034f6223469c9986693ccb0f47c` |
| Resolved plan | `0384f9d367692b9458fa47e6e6cf01afd08c1230b5dd9b1920a64b35b0912fe0` |
| Transformation receipt | `afa0f7eef7577325d7ffad761592ba75f8588c49b3e90dcc735e10d2d69a5147` |

## Commands and quality gates

All Go commands used the existing explicit Go 1.27.4 toolchain, with
`GO111MODULE=off`, `GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off` and
`CGO_ENABLED=0`. No toolchain or module was downloaded. Exact absolute paths are
in the retained receipt; the portable forms below identify each selected check.

| Command / gate | Actual result |
| --- | --- |
| `go test -count=1 -json .` | Passed: 18 tests, 152 subtests, no skips/failures. |
| `go vet .` | Passed, exit 0. |
| `go build -o <private-model> .` | Passed, exit 0. |
| `gofmt -l <every package Go source>` | Passed, exit 0 and empty output. |
| `<private-model>` | Passed, exit 0; all 70 cases meet expectations. |
| `python3 -B test_history.py` | Passed: 19 tests, exit 0. |
| `make format-check` | Passed with the configured LLVM 23.1.5 formatter, exit 0. |
| `make lint` | Unavailable, exit 2: the provisioned `build/lint` preset/compilation database is absent. The retained diagnostic asks for `make provision PRESET=lint`. No C++ source changed. |
| Explicit Git comparison of all previous PATCH.0/0a sources, research reports and evidence | Passed, exit 0; all historical paths are unchanged. |
| Subsequent historical verification against the exact producer/capture | Passed, exit 0; separate retained replay above. |
| Staged whitespace and documentation relative-path checks | Passed after the final record was added. |
| Production CTest and native Windows/macOS comparisons | Not run; no production implementation or native qualification is claimed. |

The historical verification command, from repository root, was:

```sh
python3 -B docs/research/binary-modification/patch1/verify_history.py \
  --history /workspace/scratch/c887b3668e9c/forge \
  --producer 85657905a3389ed2dc8065b59076968edd10f7a6 \
  --capture 77327eff401cc129d09e692cc413d66849a65e80 \
  --evidence docs/research/binary-modification/patch1/evidence/linux-amd64-v1 \
  --applicability 77327eff401cc129d09e692cc413d66849a65e80
```

Change only the local history path for another complete checkout. Missing required
objects are incomplete; no current file substitutes for a missing producer blob.
The connected GitHub publication retains the exact producer and capture through
the [bounded history bundle](history/README.md); import it before replay in a
fresh published checkout. The publication commit does not replace either
historical identity. Original source, capture and replay records remain unchanged.
An independent checkout of the actual GitHub publication passed bundle import,
historical replay and unchanged source-applicability checks; the separate
[publication verification record](history/publication-verification.json) retains
the complete command outcomes and raw outputs.
Current source applicability can change without invalidating historical integrity.
The tests also establish invalid/incomplete CLI return classifications and reject
skipped/incomplete transcripts, alternate producer claims, inconsistent or omitted
inventory, duplicate JSON members, path/symlink substitutions and promoted native
lanes. Historical validation never runs commands from a receipt.

## Review, ownership and limitations

Independent agents audited production ownership and reviewed the contract/model,
then reviewed the historical adapter. Review corrections included bounds before
PE library traversal, resource limits for excluded descriptions, defensive derived
storage, actual same-path file replacement, complete semantic identity vectors,
rehashed multi-stage reordering, an independent reviewed case inventory, and
complete Go/Python test-selection checks. The final sources were committed and
captured only after the affected suites passed. This is internal independent
review, not maintainer acceptance.

**Memory and Resource Safety:** the original byte slice is read-only to the model;
the plan and returned derived image own their bytes, and views/accessors copy
mutable arrays. Candidate state remains private and is discarded on failure.
Tests mutate caller-owned descriptions, returned views and validator copies to
ensure those mutations cannot change original, plan or successful derived state.
The finite fixture bounds parser work before `debug/pe` follows metadata. No
compiler/runtime native lifetime changed, and no sanitizer/native enforcement is
claimed by the Go tests.

The seven unexecuted lanes are original Forge admission, derived Forge admission,
Windows reference, original macOS execution, modified macOS execution, real output
publication failure and sealed-code qualification. The report retains each
disposition and reason. MEM.G10 is still open; function/embedded artifact modes
are excluded from the recommended PATCH.2 starting profile until owner fixes and
qualification exist. Even PE-entry requires the complete owner access-path gate.

The initial data profile still needs complete parser-owned metadata exclusion,
and the immutable derived-input API with original physical/path protections is
not implemented. BUILD identity/invalidation remains its owner's responsibility;
no cache, public manifest, native extension or runtime code-mutation support was
introduced. The [PATCH.2 handoff](../../../binary-transformation.md#15-patch2-implementation-and-admission-handoff)
lists the specific implementation and native evidence obligations.
