# Authorization and qualification proposal

**No workflow or allocation requested by this publication.** Keep the
draft unmerged and use `[skip ci]` on each publication commit. No automatic
retry, fresh A1 workload, qrencode execution or extra macOS job is included.

## Stage 1 · One separately authorized Windows capture

Review the [protocol](reference.md), exact producer and
[effect proposal](contract.md) first. Propose one Windows Server 2022
AMD64 job, attempt 1 only, with a ten-minute job cap. Use the approved
probe bytes from the reproducible local cross-build as a digest-bound
input. A future authorization must cover the delivery of that small
fixture and the exact launch mechanism. There is no runnable hosted
trigger or artifact upload in this revision.

Pin the input digest, checkout and runner identity. Use a clean checkout
with LF source bytes, Python 3.12 x64 and the unchanged Job owner. The
Windows command **after authorization**, from the root with a fresh
output path, is

```powershell
python -B tests/differential/reference/stricmp/capture.py .\input\probe.exe .\output
```

Budget 11 children or 13 if the optional setter exists. Each has a
20-second observation deadline and the existing five-second cleanup
bound. Archive raw evidence even on failure. Record run, attempt, source
tree, approved producer, artifact ID and digest. Recheck the declared
identities, lifecycle, completeness and all raw-to-decoded rows before
adopting any expected behavior. Stop on drift, timeout, inconsistent
locale, unexpected outcome or missing evidence. No automatic fallback to
Wine, UCRT, reconstructed values or a second attempt.

## Implementation and comparison prerequisites

After Windows evidence and architecture review, implement the
[checked adapter](contract.md) and update the existing runtime and
service-guide owners. Extend the production runtime memory, guest
string/ABI and PE-entry executable suites. Use the same captured case
identities for direct native comparisons. Exercise real ordinary IAT
and register calls using the existing fixture generator, string harness
and verified baseline/O2 ARM64 variants at both guest bases. Keep the
observer-only runtime loading outside the translated fixtures.

Require exact signed I32, termination, affected error cells, bytes and
sentinels for the admitted rows. Test image, stack, heap, shared inputs,
uninitialized, protected, freed and inaccessible bytes, invocation
rejection, first-fault identity and unmodified results on failure.
Retain refusal controls and repeat the save-as-data experiment. Reopen
the private admission route. Require a positive trace of the resolved
`0x174dd` binding and its effect, continued rejection at `0x17901`,
both Debug guards and `atoi`. Document any new prerequisite before
changing scope.

Measure warmed repeated direct calls on 4, 16, 64, 256 and 4,096 byte
inputs with early mismatch, late mismatch and equality. Use identical
checked mappings and a `strcmp` control. Record wall and CPU samples,
dispersion and input sizes. Optimize only on a demonstrated material cost.
Review all changed observation dependencies before activating successors.

## Stage 2 · One separately authorized ordinary PR attempt

Integrate comparison against the reviewed reference into existing Dev
and Sanitize owners. Keep the underlying reviewed capture and source
identities alongside their comparison receipts. Revalidate the same
producer in an applicable existing Windows job if required by the
reviewed integration. No duplicate native build or new macOS allocation.
Require the new semantic, negative and memory-effect evidence in addition
to the ordinary regression gate.

Use the [preflight procedure](../../../testing.md#hosted-qualification-preflight)
and the [exact tree check](../a2-rec2a/hosted.md#exact-tree-check).
Check ordered base/head merge parents and compare the fetched merge tree
to the local merge result. Record final SHAs and tree in the PR so recording
them leaves the tree fixed. Re-evaluate after every base, candidate,
workflow, trigger or integration change.

| Current workflow decision | With all required producers successful |
| --- | --- |
| This preparatory delta | No path matches either filter. An ordinary run would select 14 jobs and skip the two conditional captures. Publication itself must trigger zero runs. |
| Future service catalogue delta | `runtime/include/forge/service_signature.h` occurs in both the 24 compatibility and 30 query paths. Expect both flags true and all 16 jobs. Check the actual integration before launch. |
| Windows and Wine | Require runners, dynamic TLS Windows, critical section Windows, matherr Windows, Linux quality and Windows fixtures. Each TLS/critical section Wine consumer needs its Windows probe SHA and artifact ID. |
| Native | Successful runner selection must lead to Dev, Sanitize and presets. Keep three build workers and existing CTest defaults of 3/2/1. |
| Integer and executable Windows | The integer job can be selected by either Dev input ID or successful Windows fixtures. The executable job needs its Dev input ID. Require every applicable input even if another selected the job. |
| Conditional captures | Either request selects legacy Windows. Require termination and abort IDs for compatibility, query ID and SDK evidence for queries. A requested Wine query also requires the query ID. |
| Gate | Reconcile both reports, producer outputs, artifact identities and all 24 mandatory claims in order, 19 ordinary and five managed. A missing producer or unexpected skip blocks acceptance. |

Keep process, managed, combined and Release watchdogs at 95/65/160/95
seconds and engineering targets at 75/50/125/45 seconds. Reconcile the
actual event, checkout, job outcomes, tested binaries and fresh receipts.
Stop and retain evidence on failure, cancellation, drift or incompleteness.
Success does not authorize merging or resuming recovery.
