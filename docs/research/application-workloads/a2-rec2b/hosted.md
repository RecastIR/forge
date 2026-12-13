# Hosted qualification proposal

**No hosted allocation is authorized.** This draft uses `[skip ci]`.
The [A2.REC.1](../a2-rec1/hosted/README.md) and
[A2.REC.2a](../a2-rec2a/hosted/README.md) campaigns retain their own
producers. Their results cannot qualify this tree.

## Event and integration

For independent review, propose at most one ordinary `pull_request`
attempt against main, only after separate authorization. The base is
`c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6` with tree
`9e3ba66a949f51055ca6617e0a87690d3923c338`. The draft PR records the
final candidate, ordered GitHub merge parents and integration tree so that
publishing these identities leaves the tree unchanged.

Apply the [preflight procedure](../../../testing.md#hosted-qualification-preflight)
to the fetched merge. Require its two parents to be the base and PR head
in that order. Compare its tree with `git merge-tree --write-tree "$BASE" "$HEAD_SHA"`.
Run the [exact tree check](../a2-rec2a/hosted.md#exact-tree-check) with
that base, head and merge. It pins the workflow, compares all job and
claim IDs in order and extracts the two path lists from the workflow
itself. Repeat before launch and on any change to the base, candidate,
trigger or integration. A future production change needs its own evaluation.

## Job decisions

With this delta under `docs/`, both [Dev comparisons](../../../../.github/workflows/ci.yml)
from base to integration exit 0. None of the 24 compatibility pathspecs
or 30 query pathspecs match. This gives `capture_requested=false` and
`query_requested=false`. Expect **14 passes and two policy skips** for
a non-cancelled attempt with all mandatory producers present.

| Jobs | Selection and required outcome |
|---|---|
| `runners`, `dynamic-tls-windows`, `critical-section-windows`, `matherr-windows`, `quality-linux`, `windows-fixtures` | Unconditional. Require six passes. |
| `dynamic-tls-wine`, `critical-section-wine` | Each needs its own Windows producer's nonempty SHA-256 and artifact ID. A missing value skips the consumer and prevents acceptance. |
| `macos-dev`, `macos-sanitize`, `macos-presets` | All three require successful runner selection. A failure prevents acceptance. |
| `windows-integer-reference` | Dev CPU3c input ID, Dev executable input ID or successful Windows fixtures selects the job. With none it skips and acceptance fails. Verify each required input even when another selects the job. |
| `windows-executable-reference` | Requires the Dev executable input ID. A missing ID skips the job and prevents acceptance. |
| `legacy-windows-capture` | Skip with both requests false. Either true selects it. Require the relevant termination, abort or query IDs for the requested captures. |
| `wine-query-capture` | Skip with the query request false. A true request and query ID select it. A requested capture without an ID prevents acceptance. |
| `regression-gate` | Always evaluated. Require success, both reports and reconciliation of all receipts. |

## Acceptance and limits

Require every applicable job to pass and all [24 mandatory selections](../../compilation-validation/ci6c3/preflight.json)
to qualify in order, including 19 ordinary and five managed claims. Retain
the current producer evidence for Windows and Wine probes, native Dev and
Sanitize, presets, Linux quality, reference inputs, observations and
executable products. Match artifact IDs, digests, selected inputs and
tested binaries to the actual checkout and the fresh run ID, attempt and
integration commit. Record trigger identity separately from the reviewed
head. Check the actual tree and parent order again, then reconcile request
flags, job results, both reports and producer receipts. A skip supplies
no evidence.

Keep three macOS allocations and three build workers. Preserve CTest defaults
of three for Dev, two for Sanitize and one for Release. In process, managed,
combined and Release order, watchdogs remain 95/65/160/95 seconds and
engineering targets remain 75/50/125/45 seconds. Keep the existing workflow,
CPU-D9 scope, runner policy and limits. Exclude qrencode execution and
fresh A1 native work.

On drift, failure, unexpected skip, timeout, cancellation, missing evidence
or identity mismatch, stop and retain the available record for review.
No retry, manual capture or additional allocation is included.
