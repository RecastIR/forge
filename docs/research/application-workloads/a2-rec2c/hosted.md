# Prospective hosted scope

No launch or retry is authorized. [Forge CI](../../../../.github/workflows/ci.yml)
selects pushes and PRs targeting `main`. This draft targets the frozen
parent branch. Publish every commit with `[skip ci]`. No workflow or
qualification authority changes.

## Selection against the frozen parent

The [exact tree check](../a2-rec2a/hosted.md#exact-tree-check) compares
the candidate against `7f29434e5780cad7e36ef69deb12dcde00f3ceba`.
Use the candidate tree as the local integration tree while the base is
its ancestor. Confirm the fetched merge tree before using it. Workflow
SHA-256 `2016ef76ba7e7ecef4904debd8695eb4f9212a295d2f5e97a963812dfa2ec43a`.
The isolated diff comprises four implementation and test paths, two
documentation edits and the new research directory. It matches none of
the 24 compatibility or 30 query pathspecs. Both request flags are false.
The [shared-scalar filter](../../../../.github/actions/shared-scalar-qualification/action.yml)
also has no match. [Lint ownership](../../../../cmake/lint_scope.py)
counts 157 first-party units and zero qualified portable units. Require
Linux formatting and structure, expect Linux lint and its analysis
upload to skip and retain complete macOS lint and changed-line checks.

Under unchanged conditions a future authorized ordinary PR with this
isolated delta and successful producers would require **14 successes
and two policy skips**. The parent's larger diff has a separate decision.
Repeat the checks against the actual base, candidate and fetched merge
before allocation. Do not carry the selection over to a changed tree.

| Jobs | Required outcome |
| --- | --- |
| `runners`, `quality-linux`, `windows-fixtures`, `dynamic-tls-windows`, `critical-section-windows`, `matherr-windows` | Six successes. Verify tool and selector outputs, fixture identity and independent Windows results. |
| `dynamic-tls-wine`, `critical-section-wine` | Each requires its own Windows artifact ID and SHA-256. Match bytes and both observations. |
| `macos-dev`, `macos-sanitize`, `macos-presets` | Require selector success, complete native, fixture and differential stages, independent Release, Xcode Debug/Release and quality evidence. |
| `windows-integer-reference`, `windows-executable-reference` | The first can run on either Dev input ID or fixture success. Require all sources for complete evidence. The second needs the executable ID and the matherr producer for full Wine replay. |
| `legacy-windows-capture`, `wine-query-capture` | Both policy skips only under the computed flags. Re-evaluate the termination, abort and both query obligations on any changed selection. Missing requested artifacts block acceptance. |
| `regression-gate` | Always runs. Inspect all upstream jobs and reproduce the reports. |

## Evidence and capacity

Preserve the [parent evidence inventory](../a2-rec2b1/hosted.md#evidence-to-retain-and-verify)
for each applicable producer. Record event, base, head, merge, tree,
attempt, platform, IDs, original ZIPs, hashes, downloaded manifests,
tool identities, JUnit, timings, process retirement, memory events and
consumer receipts. Do not assume the parent's artifact count or credit
a skipped capture. Retain historical Windows and Wine results separately.

* Require the current inventories of 89 Dev, 89 Sanitize and seven
  Release tests. Verify [the added work](cost.md) in Dev and Sanitize,
  plus 4,120 exact service returns and four checked faults per preset.
  Each of three native executable streams needs all 15 saved modes,
  both bases and both variants yielding 60 exits of 42 and four separate
  live-mismatch exits of 125 with the exact control fault.
* Keep Debug/Sanitize and Release/Dev differential and negative receipts.
  Preserve the 100 references per configuration, 82 function comparisons
  in both variants, 16 reference-only rows, two termination exclusions
  and 26 negative controls. Match the tested input and observer artifacts.
  Keep independent Windows CPU, IMUL, memory and workspace observations,
  lifecycle and stream comparisons, executable references and failure
  controls under their current owners.
* The [ordered gate inventory](../../compilation-validation/ci6c3/preflight.json)
  still has 24 mandatory selections. Reproduce `coverage.json`,
  `qualification.json` (19 ordinary), `cpu3e-memory-events.json`
  (five managed with fresh receipts), `cpu3c-independent.json` and
  `cpu3c-failure-control.json` (v3, deliberate exit 2 with passing
  independent reference). CPU-D9 has no new instruction semantics here.
  Preserve all claims, controls and baseline associations.
* Retain the three macOS ARM64 roles, pinned LLVM, three build workers,
  CTest defaults 3/2/1 and four differential workers pending independent
  review of the TOOL scheduling work. Respect all job caps, 180 seconds
  for `guest_jump`, and process, managed, combined and Release watchdogs
  of 95/65/160/95 seconds with engineering targets 75/50/125/45 seconds.
  Recheck both queues, host reservation and task count before any
  authorization. Stop on drift, failure, cancellation, timeout,
  unexpected skip or incomplete evidence. A retry needs a new decision.
