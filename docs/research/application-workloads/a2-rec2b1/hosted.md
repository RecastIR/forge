# Hosted qualification proposal

**Pending independent review and separate maintainer authorization.** No
hosted run was requested for A2.REC.2b.1. Publish the draft with `[skip ci]`.
The proposal covers one ordinary `pull_request` attempt against `main` in
[Forge CI](../../../../.github/workflows/ci.yml). The earlier
[A2.CRT.1c campaign](../a2-crt1/hosted/README.md) qualified a different
integration. Its producer, receipts and authorization stay with that run.

## Reproduce the preflight

The reviewed base is `827e96d753a96bbbc25a75735c802431c7b38947` (tree
`1a8e011a2ca33e5c1f74166d0cd1848b9e563124`). Its implementation child
`b03f906a72a9ff3a88a61bc03363995ef9c6e0f7` (tree
`7917673a349a3efe98b76540f3105c47eb43132b`) changes seven compiler
files and five test files. The test-only follow-up
`3b7f059c8ee17b8b659736cfe2dbaedc1b993f5c` adjusts one malformed input
in that same unit suite. The draft PR records the
immutable head of `codex/a2-rec2b1-saved-import`, fetched GitHub test merge
and integration tree outside the commit they identify. Check the published
branch and PR head against that candidate. Preserve the event, base, head,
merge commit and parents, tree, workflow bytes and complete diff.

From a clean checkout with the reviewed objects available, set `HEAD_SHA`
and `MERGE` to the full PR head and fetched merge SHAs. Follow the
[preflight contract](../../../testing.md#hosted-qualification-preflight)
and run these checks before the [exact tree check](../a2-rec2a/hosted.md#exact-tree-check)
in the same shell. That script checks the workflow SHA-256, job and claim
order, extracts the workflow pathspecs and prints both decisions.

```bash
set -euo pipefail
BASE=827e96d753a96bbbc25a75735c802431c7b38947
test "$(git show -s --format=%P "$MERGE")" = "$BASE $HEAD_SHA"
git merge-base --is-ancestor "$BASE" "$HEAD_SHA"
test "$(git rev-parse "$MERGE^{tree}")" = "$(git rev-parse "$HEAD_SHA^{tree}")"
git diff --name-status "$BASE" "$MERGE"
git diff --quiet "$BASE" "$MERGE" -- tools/shared-scalar tools/internal/research \
  tools/go.mod docs/research/shared-scalar-memory cmake/ci_host.py \
  .github/actions/llvm .github/actions/presets-quality .github/actions/shared-scalar-qualification
```

The local fast-forward result must equal the merge tree. Stop on drift and
re-evaluate any changed base, candidate, trigger, workflow or integration.
If authorized via an empty trigger child, verify its sole parent is the
reviewed head, require the same tree, and check the new merge against the
base and trigger. Reconcile the checkout SHA in every job with that tested
merge. The event head and the producer's merge SHA have distinct roles.

## Selection from this diff

Against the base, both Dev comparisons exit 1. The **only** matches in
each are `compiler/src/lift/recovery.cpp` and `compiler/src/lift/recovery.h`
via `compiler/src/lift/recovery.*`. The other lift changes, integration
and unit tests, new assembly fixture and documentation add no matches.
The 24 compatibility pathspecs set `capture_requested=true`. The 30
query pathspecs set `query_requested=true`. With successful producers
expect **16 passing jobs and zero skipped jobs**.

| Jobs | Selection and required inputs on a non-cancelled attempt |
| --- | --- |
| `runners`, `quality-linux`, `windows-fixtures`, `dynamic-tls-windows`, `critical-section-windows`, `matherr-windows` | All six run independently. Require selector outputs, quality results, validated fixture publication and each Windows oracle. |
| `dynamic-tls-wine`, `critical-section-wine` | Each runs only with its own Windows producer's `sha256` and `artifact_id`. Match downloaded probe bytes and both observations. |
| `macos-dev`, `macos-sanitize`, `macos-presets` | All require successful runner selection. Dev and Sanitize wait for fixtures. Presets waits for Linux quality. The waiting jobs can still run after the respective producer fails. Require successful native tests and a successful fixture download for the differential stages. |
| `windows-integer-reference` | Any of Dev's `cpu3c_inputs_artifact_id`, `executable_inputs_artifact_id` or successful Windows fixtures selects the job. Require all three sources and `executable_reference_ready=true` to satisfy every stage. |
| `windows-executable-reference` | Dev's executable input ID selects this Wine job. Require the same manifest digest and a successful matherr Windows job with its artifact ID and `probe_sha256` for replay. |
| `legacy-windows-capture` | Either flag selects it. Compatibility requires termination and abort IDs. Query requires its ID and the x64 SDK layout check. Require all four stages to succeed here. |
| `wine-query-capture` | Requires the query flag and nonempty query ID. Require success against the same query inputs and the Wine-specific contract. |
| `regression-gate` | Always scheduled. Require success and independently reconcile all upstream outputs and accepted claims. |

Two step-level decisions are separate from job selection. The
[shared-scalar filter](../../../../.github/actions/shared-scalar-qualification/action.yml)
matches no paths. The [lint inventory](../../../../cmake/lint_scope.py)
has 157 translation units and zero qualified portable units on this diff.
Expect Linux formatting and structural checks, skipped Linux lint and no
`quality-analysis-linux` upload. Verify full macOS analysis, including
changed-line coverage for the header changes, against both job records.

## Evidence to retain and verify

Record `FORGE_TEST_RUN_ID=<run_id>-<attempt>-<tested_merge_sha>`, job IDs,
logs, labels, observed toolchains, raw stage outputs and gate `needs`.
For every upload retain the original ZIP, name, ID, length, SHA-256 and
uploading job. Verify GitHub's archive digest and each consumer's downloaded
identity and inner hashes. Capture before expiry or replacement. The
[previous artifact index](../a2-crt1/hosted/artifact-producers.json)
gives the expected 37 names for attempt 1. Record each new ID and digest.

* Bind `windows-x64-inputs` and `amsg-observer` to the fixture job and
  observer digest. Reconcile the Debug differential receipt with Sanitize
  and the Release and negative receipts with Dev. Require matching fixture
  artifact IDs, tested tool hashes, all case results and negative controls.
  Preserve the independent CPU3c inputs, target and failure-control
  receipts, Windows reference, and Windows IMUL, memory and workspace
  references. Retain Windows and Wine lifecycle and stream evidence.
* Rehash all members of `executable-reference-inputs`, `termination-inputs`,
  `abort-inputs` and `query-inputs` against their exact lists and
  `SHA256SUMS`. Match each manifest hash and ID to Dev's outputs. Require
  21 Windows termination cases, 13 abort cases and 89 VirtualQuery rows
  on each host against the respective reviewed references.
* In each `native-timings-{dev,sanitize}-a1`, verify `producer.json`,
  `inventory.json`, `required-tests.xml`, `stages.tsv`, process and
  retirement evidence, `memory-events.json` and its artifacts. Match
  `forge`, `recovery_contract` and `lift_contract` in the corresponding
  `tested-macos-arm64-*-a1` to `native_tools` and the producer. Verify
  runtime and startup archive digests, host and build identities with the
  [owner](../../../../tools/host_evidence.py). Require the independent
  Release and Xcode Debug/Release stages and lint in `quality-presets-a1`,
  plus Release inventory and JUnit in `diagnostics-presets-a1`.

Require the [native inventories](../../../../tools/native_oracles.py)
of 89 Dev, 89 Sanitize and seven Release CTests. Inspect `recovery_contract`
and `guest_imports` in Dev and Sanitize, including the saved-proof limits,
service controls and decoded refusal test. Run
`python3 -B docs/research/application-workloads/a2-crt1/receipts.py "$DEV_XML" "$SANITIZE_XML"`
on the original JUnits. Match each `guest_service_abi` receipt to its
runtime and require 4,120 exact returns and four checked faults.

In **each** of the three `native_executable` streams require one successful
`test_saved_import_dispatch`. Check the 15 [positive modes](../../../../tests/integration/saved_import.py)
at `0x140000000` and `0x143210000`, baseline and O2, for exactly 60
`saved-import` rows exiting 42. Require four additional `saved` mismatch
rows exiting 125 with the asserted guest control fault. Reject missing,
duplicated, skipped or truncated observations. These are synthetic checks.
The campaign includes no qrencode execution or new Windows CRT experiment.

Preserve all [24 ordered mandatory selections](../../compilation-validation/ci6c3/preflight.json)
in `mandatory_selections`. This extends recovery for existing instructions.
No instruction form, observation contract or service declaration changes.
Reproduce all five `regression-coverage` reports from the tested checkout
and original inputs. Require `coverage.json`, `qualification.json` with
19 ordinary claims, `cpu3e-memory-events.json` with all five managed
claims and fresh receipts from both producers, and the v3
`cpu3c-independent.json` and `cpu3c-failure-control.json`. The deliberate
control must still fail qualification with exit 2 and retain its passing
independent Windows reference.

## Capacity and stop conditions

Keep the two-task limit with BUILD.1-V.2. Serialize expensive campaigns.
Check Forge and Forge Compat queues before allocation and retain monitoring
evidence. Keep the three existing `macos-26` ARM64 roles, Xcode 26.6 and
pinned LLVM 23.1.5. Preserve three build workers, Dev/Sanitize/Release
CTest defaults of 3/2/1 and four differential workers. Job caps in minutes
are 55 Dev, 65 Sanitize, 40 Presets, 35 Linux quality and 10 legacy capture.
Keep the 90-second `guest_imports` and 180-second `native_executable`
limits. For process, managed, combined and Release retain the 95/65/160/95
second watchdogs and 75/50/125/45 second engineering targets.

Missing inputs can skip consumers even if the gate runs. Any unexplained
skip, drift, timeout, failure, cancellation or incomplete evidence blocks
acceptance. Preserve diagnostics and stop for review. No retry, additional
allocation, manual workflow, merge or next application task is authorized.
