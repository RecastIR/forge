# PATCH.1a — Provenance and bounded-work correction

This record covers the correction of F1 and F2 in PR #88. The original
[PATCH.1 validation](validation.md), inventory, observations, replay and history
bundle retain their original identities. The
[canonical contract](../../../binary-transformation.md) and
[experiment guide](README.md) describe the corrected boundaries.

**Result: all 112 fixed model expectations and historical integrity checks
passed.** The committed producer ran 30 top-level Go tests and 219 subtests,
with zero failures or skips. The complete historical verification suite passed
29 tests. Capture ran on December 8, 2026, on Linux x86_64 with Go 1.27.4.
These results establish the corrected bounded model, not production admission.

## Exact producer and capture identities

| Role | Exact identity |
| --- | --- |
| Corrected committed producer | `09bb6df109dc975fda34092dbb67e635f4282b59` |
| Producer tree | `2ebc26a7241caf6bdaffeecc74308fddd665355d` |
| Independently selected corrected capture | `de10dba32e52a81fcafedd6280b44f4b8ed5349b` |
| Capture tree | `0d036f96f72acd69d6e733f34dde1ac023431537` |
| Subsequent main reconciliation | `192dba43a347735aa2d706a488228a1c7410daca` |
| Reconciliation tree | `85fb2530ad714ee59fb1403f488b8114c5454e77` |
| Original PATCH.1 producer, preserved | `85657905a3389ed2dc8065b59076968edd10f7a6` |
| Original PATCH.1 capture, preserved | `77327eff401cc129d09e692cc413d66849a65e80` |
| Corrected source scope | 22 committed source/contract/inventory files |
| Corrected capture inventory | 62 regular files: one validation receipt and 61 artifacts; 1,725,555 bytes |
| Corrected integrity / applicability at capture | Valid / unchanged at the corrected capture |
| Corrected integrity / applicability after reconciliation | Valid / changed only for the shared `docs/research/evidence_revisions.py` helper |
| Original integrity / current applicability | Valid / changed against the corrected producer and subsequent reconciliation |

The actual source commit was created and retrieved before execution; the actual
capture commit was created and retrieved before replay. Both are retained in the
PR's ancestry. A preceding merge reconciles reviewed PR head with main at capture;
a subsequent merge incorporates main's later BUILD.0c and ARCH.3 changes. The
original producer/capture still use their unchanged retained bundle;
no successor bundle or rewritten historical receipt is needed for PATCH.1a.

The [capture receipt](evidence/linux-amd64-v2/validation.json) records all source
and artifact digests, exact command argv, working directories, tool identities,
environment, statuses and limitations. The
[fixed model report](evidence/linux-amd64-v2/report.json) retains the complete
112-case inventory and substantive observations. The
[Go transcript](evidence/linux-amd64-v2/go-test.jsonl) and
[Python transcript](evidence/linux-amd64-v2/history-tests.stderr) retain raw
outcomes. The subsequent [replay](validation/linux-amd64-v2/replay.json) and
[independent replay record](validation/linux-amd64-v2/independent-replay.json)
do not alter either capture. A fresh GitHub checkout's
[capture-object verification](validation/linux-amd64-v2/publication-verification.json)
checks the actual capture tree and parent, verifies the original bundle, and
observes incomplete original history before bundle import and valid history
after import. The subsequent
[merge-object verification](validation/linux-amd64-v2/current-main-publication-verification.json)
checks both histories against the later main reconciliation. These records name
the exact GitHub objects checked; they do not claim to check a later PR head.

## Reviewed source and historical reproductions

The reviewed source is `9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67`.
The original research baseline remains
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. The captured producer reconciled main through
`49405676941d95289b7e6fd7d3993eed2519ae0f`, including ARCH.2 and CPU.3d;
the audited production compiler/runtime implementations are unchanged by those
intervening commits.

After capture, main advanced to `7fbe6166c1f8680f4a3e404ddbaa07da5f6475bf`.
The subsequent merge preserves both existing captures and adopts the shared
historical helper changes from BUILD.0c. No Go model source, canonical PATCH
contract, case inventory or captured observation changed in that merge. The
current verifier still consumes the helper's single-file read, object and
ancestry interfaces; its source applicability comparison correctly reports the
changed shared helper while retaining valid historical integrity.

### F1 — Expected provenance was copied into the observation

A bounded test exported the exact reviewed Go sources and added one reproduction
test. It constructed two valid plans for the same complete five-byte MOV target,
one with a file locator and one with an RVA locator. Both executed successfully
and produced identical derived bytes. The original `qualificationObserve` and
`AssessQualification` accepted the second plan's bytes under the first plan's
expected contract.

The [original-source F1 reproduction](evidence/linux-amd64-v2/repro-f1/reproduction.json)
retains both complete plans and receipts, actual and required provenance, original
and derived bytes, the old observation and its actual assessment. Adjacent files
retain the exact reviewed source copies, authored probe, source identities,
selected command and raw test transcript. The corrected report includes the
matching explicitly frozen v1 observation and all corrected controls.

| Identity | Actual retained value |
| --- | --- |
| Original content | `7d638dce4bc62cc9b1825a1731e596cde941fede42011f883005e8965eab7111` |
| Equal derived content | `4e9ce09048b3a080e65c9b0c067d6557140cd034f6223469c9986693ccb0f47c` |
| Plan A, file locator | `0384f9d367692b9458fa47e6e6cf01afd08c1230b5dd9b1920a64b35b0912fe0` |
| Plan B, RVA locator | `78d0ad038607eae49aeab72465486ff2b692c0e97aa0c85a7e44fa03c1a855d1` |
| Successful receipt A | `afa0f7eef7577325d7ffad761592ba75f8588c49b3e90dcc735e10d2d69a5147` |
| Successful receipt B | `73e82960e99837e7c471efa76dc3f338c0aff65d9f7a571d05d390fc7b08c6bb` |
| Historical assessment of B under A | `accepted-model-observations` — the reproduced defect |

The corrected owned `TransformationResult` validates the actual original,
resolved plan, successful receipt and owned derived bytes through the existing
plan/receipt authorities. Original and modified observation entry points take no
expected contract. Actual observer authority survives public binding mutations;
assessment verifies that authority before comparing the independently selected
requirement. Equal content no longer permits cross-plan substitution.

### F2 — Oversized rejection still processed the rejected bytes

A separate export of the exact reviewed sources added one test-only append of
the input length at `contentIdentity` entry. The ordinary rejected path itself
was unchanged. `ResolvePlan` rejected a 1,048,577-byte input, yet the witness
recorded hash extents `[0, 1048577]`: an empty candidate hash and a full rejected
original hash. The outcome was `resource-limit-image`, with no derived output or
successful receipt. This establishes the defect without elapsed-time inference.

The [original-source F2 reproduction](evidence/linux-amd64-v2/repro-f2/reproduction.json)
retains the exact hash lengths, policy, observed extent, rejected-input digest,
empty-candidate digest and failed outcome. Adjacent source identities describe
the single permitted instrumentation line and bind every other source byte to
the reviewed Git object.

The corrected path checks policy, input extent and bounded descriptions before
content acquisition. Pre-admission failures retain observed length and explicit
unavailable identity. Their hash, parser, candidate and target-resolution counters
must all be zero. Later failures retain only acquired bounded identities and
private diagnostic state. A separate execution-stage injection fails after one
completed private stage; neither it nor final validation failure publishes a
derived image or successful receipt.

## Version and regression boundary

Successful transformation contract `PATCH.1/model-v1` and identity encoding
`PATCH.1/identity-v1` retain their fields, semantics and fixed vectors.
Qualification and observer semantics use
`PATCH.1a/qualification-model-v2` and `PATCH.1a/state-observer-model-v2`.
Processing observations use `PATCH.1a/processing-v2`; report, case inventory and
capture have explicit v2 schemas. Original v1 observations remain historical
observations of the v1 implementation, including its reproduced weaknesses.

The reviewed successor inventory retains all 62 transformation and eight
qualification objectives and adds 20 F1 and 22 F2 controls. The producer runs its
own fixed inventory; the committed expected inventory independently requires
complete IDs and dispositions. The behavioral oracle still requires original
40 and modified 42, full RAX/zero extension, preserved registers and flags,
memory address/contents, effect counts, initial state, next PC, completion,
faults and complete observation inventory.

## Executed validation

All Go commands used the explicit provisioned compiler with `GO111MODULE=off`,
`GOTOOLCHAIN=local`, `GOPROXY=off`, `GOSUMDB=off` and `CGO_ENABLED=0`. Temporary
compiler caches were separate from source and evidence. No toolchain or module
download was required. Exact paths and binary digests are in the capture receipt.

| Command / gate | Actual result |
| --- | --- |
| `go test -count=1 -json .` | Passed: 30 top-level tests, 219 subtests; no skips/failures. |
| Focused `TestProvenanceFiniteInventory` | Passed: all 20 F1 controls. |
| Focused `TestBoundedWorkFiniteInventory` | Passed: all 22 F2 controls. |
| Fixed model executable | Passed: 62 original transformation, 8 original qualification, 20 F1 and 22 F2 cases. |
| `go vet .` | Passed, no diagnostics. |
| `go build -o <private-model> .` | Passed. The binary is identified, not retained as execution authority. |
| `gofmt -l <every package Go source>` | Passed, empty output. |
| `python3 -B test_history.py` | Passed: 29 tests, including rehashed-capture mutations. |
| `make format-check` | Passed with LLVM 23.1.5. |
| `make lint` | Unavailable, exit 2: the provisioned `build/lint` preset/compilation database is absent. No production C++ source is authored by this correction. |
| Original capture replay against corrected producer | Valid, exit 0; 170 recorded Go tests and 70 cases. Source applicability is changed, as required. |
| Corrected capture replay at capture | Valid, exit 0; 249 recorded Go tests, 112 cases and two historical reproductions. Source applicability is unchanged at `de10dba...`. |
| Both capture replays after main reconciliation | Valid, exit 0; original and corrected counts are unchanged. Corrected applicability changes only for the shared historical helper. |
| Original producer/capture bundle verification | Passed; original bundle bytes and prerequisite remain unchanged. |
| Original PATCH.1 and preceding PATCH.0/0a preservation | Passed explicit Git comparisons. |
| Documentation files and heading anchors | Passed: 316 relative links at capture. Later report additions are checked separately. |
| Authored-diff whitespace | Passed. Subsequent full-diff observation retains one generated-output exception described below. |
| Production CTest, Windows/macOS execution, filesystem publication and sealing | Not run; explicitly outside this correction and still required for applicable PATCH.2 admission. |

After main reconciliation, the complete
[current historical test run](validation/linux-amd64-v2/current-main-tests/summary.json)
again passed all 29 tests. Its command record binds all four executed source files
to their actual `192dba43...` Git blobs and retains exact tool identities,
environment and raw streams. The
[current repository quality record](validation/linux-amd64-v2/current-main-quality/quality.json)
again records a passing `make format-check` and the same unavailable lint preset.
The [final documentation and whitespace checks](validation/linux-amd64-v2/final-checks.json)
cover the subsequent report and replay records.

The full diff contains one trailing space printed by `git bundle verify` on its
prerequisite-commit line. The raw stdout is retained byte-for-byte. The subsequent
[checks record](validation/linux-amd64-v2/checks.json) retains the full-diff exit 2
and the passing authored check excluding only that exact generated stdout file.
The full-diff diagnostic's exact stdout is retained as a lossless JSON string.
No authored source, expectation, quality workflow or raw evidence was changed to
hide the observation.

Historical mutation controls alter and rehash capture contents before replay.
They reject inconsistent successful receipts, same-content provenance collapse,
expected facts substituted for actual authority, changed independent expectations,
lost preservation observations, fabricated early identities, nonzero rejected-path
work, lost late-stage progress, published failures and changed historical source
or instrumentation. Metadata controls also reject altered reviewed/main identities
and a reconciled-main claim outside the selected producer's ancestry. The verifier
does not execute a retained producer or commands named by a receipt.

From repository root, replay the corrected capture with explicitly selected
identities:

```sh
python3 -B docs/research/binary-modification/patch1/verify_history.py \
  --history . \
  --producer 09bb6df109dc975fda34092dbb67e635f4282b59 \
  --capture de10dba32e52a81fcafedd6280b44f4b8ed5349b \
  --evidence docs/research/binary-modification/patch1/evidence/linux-amd64-v2 \
  --applicability HEAD
```

The original capture uses its original command in [validation.md](validation.md),
after the unchanged [bundle import](history/README.md) in a fresh checkout. Select
the new producer or final PR head only for the optional applicability comparison;
do not replace the original producer/capture selections.

## Memory and resource safety

The original and derived byte owners remain separate. Validated transformation
results own their original snapshot, reconstructed plan, existing receipt and
derived snapshot; observations own their authority independently. Caller-input,
result and returned-view mutations cannot change previously established evidence.
The constructor checks bounded plan, input and receipt storage before cloning or
identity encoding. Qualification requirements also bound identity metadata before
configuration encoding.

Per-invocation processing witnesses observe the guarded entry paths. Early
rejections allocate no private candidate and acquire no complete-input identity.
Later failure observations require actual bounded before/after acquisition before
claiming the original is unchanged. Private candidates and partial stages remain
diagnostic, with no successful receipt or derived output on failure. The harness
labels its independently identified known fixture separately from path counters.
No native lifetime changed, and no sanitizer or production memory-enforcement
claim follows from these Go model controls.

## Evidence and remaining production gates

The corrected capture is separate from `evidence/linux-amd64-v1`. Historical
verification selects producer and capture commits independently, reads their
source/inventory Git objects, validates raw outcomes, reconstructs substantive
provenance relationships and checks exact finite processing witnesses. Current
source applicability is separate from historical integrity. The original bundle
and publication-verification record are preserved unchanged.

All observations are bounded Go research models. No Windows reference, macOS
native run, production Forge admission, real filesystem publication or MEM
sealing qualification is established. MEM.G10 remains open, and PATCH.2 must
implement the owner boundaries and native evidence listed in the
[implementation handoff](../../../binary-transformation.md#15-patch2-implementation-and-admission-handoff).
