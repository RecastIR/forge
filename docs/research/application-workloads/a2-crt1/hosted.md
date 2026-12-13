# Qualification stages

**Stage 1 completed.** The [evidence and replay](stage1/README.md)
cover the first attempt of one Windows Server 2022 AMD64 job. The
[isolated workflow](stage1/stage1.yml) is archived for inspection.
Do not repeat it. Keep the draft unmerged and use `[skip ci]` on
publication commits. No automatic retry, fresh A1 workload, qrencode
execution or extra macOS job is included.

## Stage 1 · Completed Windows capture

The approved [protocol](reference.md) used a ten-minute job cap,
the digest-bound local cross-build, clean source bytes from the
reviewed revision, Python 3.12 x64 and the unchanged Job owner.
The original bounds below govern assessment of the completed run.

Budget 11 children or 13 if the optional setter exists. Each has a
20-second observation deadline and the existing five-second cleanup
bound. Archive raw evidence even on failure. Record run, attempt, source
tree, approved producer, artifact ID and digest. Recheck the declared
identities, lifecycle, completeness and all raw-to-decoded rows before
adopting any expected behavior. Stop on drift, timeout, inconsistent
locale, unexpected outcome or missing evidence. No automatic fallback to
Wine, UCRT, reconstructed values or a second attempt.

## Stage 2 · Authorized ordinary PR attempt

A2.CRT.1c authorized **one** ordinary `pull_request` attempt after
implementation review. The [campaign record](hosted/README.md) gives its
disposition and replay instructions. The reviewed
[workflow](../../../../.github/workflows/ci.yml) defines the launch.
Evidence publication uses `[skip ci]`. This authorization covers the
ordinary PR attempt. Stage 1, the mixed-input supplement, fresh A1
execution, and qrencode execution remain outside its scope.

Require the [native comparisons](implementation.md) **in addition to**
all existing claims. The [ordinary action](../../../../.github/actions/native-test/action.yml)
already saves Dev and Sanitize `required-tests.xml`, inventory, producer
and stage records in the respective native timings artifacts. Retain
each original archive, ID, digest, job, run, attempt, host and checkout
identity, tested compiler and helpers, and the native receipt with its
driver, runtime, temporary executable and observation hashes. The
temporary comparison executable is identified by hash in the test
stream. It is outside the packaged compiler archive.

1. Require exactly one successful, untruncated `guest_service_abi`
   receipt in each report. Run `python3 -B docs/research/application-workloads/a2-crt1/receipts.py DEV_XML SANITIZE_XML`
   on the downloaded originals at the tested revision. Preserve its
   output. Reconcile the preset and build identities against each
   producer independently. The checker compares the pinned Stage 1
   replay and local byte stream to both observation digests. Fresh
   binaries may differ from local binaries.
2. Require all runtime state and refusal checks, both zero-allocation
   sweep rows and the four generated exit-42 variants in each
   `native_executable` stream. Check the import and memory suites and
   the selected Release suite. Match independent inputs, fixture and
   tool hashes with the producer and exact tested products. Reject
   skips, duplicate or missing rows, truncated output or stale evidence.
3. Reconcile both gate reports with the [24 ordered selections](../../compilation-validation/ci6c3/preflight.json),
   including all five managed selections and fresh memory-event
   evidence. No selection or observation contract is replaced.

## Integration and job selection

Use the [preflight procedure](../../../testing.md#hosted-qualification-preflight)
and the [exact tree check](../a2-rec2a/hosted.md#exact-tree-check).
Check ordered base/head merge parents and compare the fetched merge tree
to the local merge result. Record final SHAs and tree in the PR so recording
them leaves the tree fixed. Re-evaluate after every base, candidate,
workflow, trigger or integration change.

| Current workflow decision | With all required producers successful |
| --- | --- |
| Exact path filters | `runtime/include/forge/service_signature.h` matches both the 24 compatibility and 30 query pathspecs. `runtime/include/forge/runtime.h` also matches the query filter. Both comparisons exit 1. Expect both flags true and **16 successful jobs**, zero policy skips. |
| Windows and Wine | Require `runners`, `dynamic-tls-windows`, `critical-section-windows`, `matherr-windows`, `quality-linux` and `windows-fixtures`. Each of `dynamic-tls-wine` and `critical-section-wine` needs the matching Windows probe SHA and artifact ID. |
| Native | Successful runner selection must lead to `macos-dev`, `macos-sanitize` and `macos-presets`. Keep three allocations, three build workers and Dev/Sanitize/Release CTest defaults of 3/2/1. |
| Reference consumers | `windows-integer-reference` can be selected by either Dev input ID or successful Windows fixtures. `windows-executable-reference` needs the Dev executable input ID. Require every applicable input even if another selected the job. |
| Conditional captures | Either request selects `legacy-windows-capture`. Require termination and abort IDs for compatibility, query ID and SDK evidence for queries. `wine-query-capture` requires the query flag and query ID. Match producer SHA-256 values to all downloads. |
| Gate | Require `regression-gate` success, 19 ordinary and five managed claims and complete producer evidence. A missing producer or unexpected skip blocks acceptance. |

Keep process, managed, combined and Release watchdogs at 95/65/160/95
seconds and engineering targets at 75/50/125/45 seconds. Reconcile the
actual event, checkout, job outcomes, tested binaries and fresh receipts.
Stop and retain evidence on failure, cancellation, drift or incompleteness.
Success does not authorize merging or resuming recovery.
