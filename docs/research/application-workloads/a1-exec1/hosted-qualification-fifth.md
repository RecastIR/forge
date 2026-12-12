# A1.EXEC.1 — fifth ordinary allocation

**Failed. EXEC remains frozen.** [Run 48892092174, attempt 1](https://github.com/RecastIR/forge/actions/runs/48892092174/attempts/1)
tested merge `a66d5a486ebdea96298818480818c5423e80acfa`, tree
`e108f14258b3e83411efa51e91a5e8824607229d`. Its parents were main
`451cb43ea53a6bb6622287350cacacec411176dc` and branch head
`1ffd4bca785eafc056fe81184cc23ce4d2e42699`. The branch tree matches the
tested merge. The [fourth producer](hosted-qualification-fourth.md), this merge
and diagnostic publication `0caf52fc65e2f6529742cf5d445767f8248ce068`
share test tree `1e69360f3173d7a2f0544f10ecade2c8f49c68d7`.

## Recorded outcomes

| Owner | Observation |
| --- | --- |
| Dev | 88/88, `guest_process` 72.2965 s, producer present |
| [Sanitize](https://github.com/RecastIR/forge/actions/runs/48892092174/job/150362741868) | 87/88, `guest_process` timeout, 120.03 s console and 120.035 s JUnit |
| Presets | Successful, Release `guest_process` 21.2723 s |
| Release differential | 82/82 required executions passed |
| Debug differential | Skipped after Sanitize failed. The report's unavailable cells are not guest executions. |
| Mandatory negative suite | 26/26 passed |
| Regression gate | Failed. All 19 ordinary claims unknown. Five managed selections blocked before evaluation. |

The existing JUnit and host readers accepted Dev and rejected Sanitize, whose
sole missing mandatory oracle was `guest_process`. No Sanitize `producer.json` or
tested executable bundle exists. Replaying `validate_memory_receipt` against the
exact tested revision with the attempt's original run identity passed for Dev
with hosted checks and for Sanitize as raw evidence only. Each had 29 groups,
206 matching observations and a successful independent reference. Both
retirement manifests recorded 36 validated records across variants and trace modes
(18 raw/traced pairs). These individual results cannot establish containing
CTest success or replace the missing receipt.

The [fourth allocation's SBB cleanup failure](retirement-investigation.md)
remains unconfirmed under Disposition D. The [dedicated diagnostic](retirement-diagnostic.md)
is separate. This allocation did not reach Debug differential. No SBB comparison
or recurrence can be inferred from the timeout.

## Evidence and resources

[Run identities, owner results and job timings](evidence/fifth-hosted-run.json),
[archive inventory](evidence/fifth-hosted-archive.json),
[SHA-256](evidence/fifth-hosted-receipts.sha256) and
[retained original evidence](evidence/fifth-hosted-receipts.tar.xz) preserve
this attempt separately. All 36 downloaded ZIP sizes and GitHub SHA-256 values
matched, totaling 147,719,604 bytes. The archive contains all 16 job logs by ID,
API run, job, merge and artifact metadata, extracted owner records and `files.sha256`.
The ZIP wrappers and tested Dev tarball are identified by digest and omitted.
Reopening the archive verified all 4,722 listed files plus the manifest.

Fourteen jobs succeeded. Sanitize and the regression gate failed. From creation
to the final recorded update elapsed time was 3,075 s. Assigned job time totaled
6,170 s, including 5,254 s on macOS (Dev 1,778, Sanitize 2,190, presets 1,286).
The five ordinary EXEC allocations therefore total 20,723 macOS job-seconds,
20,759 including the separate 36-second diagnostic. Queueing, CPU, peak RSS and
billing cannot be inferred from those sums.

CI.6a investigates
qualification scalability. This historical record grants no qualification,
retry, budget change or A1.2 execution.
