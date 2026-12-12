# A1.EXEC.1 — conditional failed-job rerun preflight

**Disposition: blocked before allocation.** The maintainer accepted the third
allocation's failure as an external macOS ARM64 capacity blocker and authorized
one controlled failed-job rerun of workflow
[48826002312](https://github.com/RecastIR/forge/actions/runs/48826002312), conditional
on runner, producer, evidence-reuse, job-selection and exclusive-allocation checks.
No rerun request was submitted. The workflow remains at failed attempt 1.

Two prerequisites remain unresolved: inclusion of both capacity-cancelled native
jobs in the failed-job operation was not verified, and a new CPU2 allocation was
observed queued during the final scheduling check. No full-workflow or individual
job rerun was substituted. No fresh ordinary allocation is requested by this record.

## Source and evidence applicability

| Boundary | Inspected identity |
| --- | --- |
| Publication head before this evidence-only update | `a4039ccc4bdd6e50d0088b877962d35b47e3110e` |
| Corrected candidate | `e63455745315cb6211de898e6e7d8f78f79464ed` |
| Original run trigger | `2d7b497c6855c6593c03584df2385f7980206531` |
| Actual tested merge producer | `1da74f031d48a856d1e0f5870c08b13732402725` |
| Candidate and producer tree | `e6955a05e2157210a773108e4435f9169f9d896d` |
| Current main and PR base | `699f6fab47661722377cbd0d5a6c012d49cde258` |
| CPU2 PR #107 head at final preflight | `7c41d58fc68def643dc1d8d7888fa26411bcb1db` |

The tested merge and corrected candidate have identical trees. The seven changes
between that producer and the inspected EXEC publication are documentation and
retained evidence only. All 19 approved observation contracts, 90 bound source
hashes and the approved transition/baseline digests still match. The sole admitted
CPU2 import remains `tests/differential/reference/test_entry_lifecycle.py`, blob
`2edb7d5a838e1f22af4ef0337f7a49328ac05360`, with its recorded provenance unchanged.
No implementation, workflow, validator, corpus or qualification contract changed.
No additional successor identities are proposed.

The existing [runner/evidence policy](../../../testing.md#hosted-macos-runners)
permits successful siblings' original artifacts in a targeted rerun of the same
workflow and SHA. `coverage_report.py` verifies the workflow ID, revision and actual
producer attempt, rejects future attempts, and binds differential evidence to the
actual native product and fixture artifact. Successful attempt-1 receipts must
retain their original identities; they cannot be relabeled as attempt 2.

These three existing regression tests passed together on the unchanged candidate:

```sh
python3 -B tests/differential/test_coverage.py \
  CoverageTests.test_partial_rerun_requires_the_differential_jobs_actual_evidence \
  CoverageTests.test_qualification_selects_actual_attempt_and_inspects_published_macho \
  CoverageTests.test_combined_job_requires_both_outcomes_from_its_producing_attempt -v
```

Result: **3 passed**, 0.156 seconds. This establishes the existing reuse policy and
its negative controls, not a successful native qualification result. The three
historical allocation reports and their evidence files were compared byte-for-byte
with the prior publication; all 15 retained files match. No unrelated run supplies
missing observations.

Structural validation and historical evidence replay also passed with
`python3 -B tests/differential/qualification.py --base-ref
699f6fab47661722377cbd0d5a6c012d49cde258 --format json`, first with
`--structural-only` and then without it. `make format-check` passed using the
previously recorded LLVM/Python toolchain paths; `git diff --check` passed.
These checks preserve historical applicability without native re-execution.

## Capacity and required job selection

GitHub's public status endpoint reported Actions operational and no unresolved
incidents. Its status-page update predates the failed runner acquisition; this does
not establish that macOS ARM64 capacity recovered. No live availability/reservation
interface for the standard hosted pool was available. No probe job was allocated.

The unchanged workflow requires fresh execution of these seven jobs if the rerun
includes the two cancelled roots:

- `macos-dev` and `macos-sanitize`;
- `legacy-windows-capture`, `wine-query-capture`, `windows-integer-reference` and
  `windows-executable-reference`;
- `regression-gate`.

`windows-integer-reference` must rerun despite its previous success: its managed
reference stages depend on the newly produced Dev artifacts. The nine other
successful siblings are eligible for reuse subject to the unchanged validators.
The existing `regression-coverage` upload uses `overwrite: true`; the complete
attempt-1 aggregate is already retained independently in the historical archive.

[GitHub's rerun documentation](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/re-running-workflows-and-jobs)
states that dependent jobs rerun and other jobs retain their outputs. The inspected
REST endpoint and documentation do not explicitly establish that the failed-job
selection includes these **cancelled**, unassigned jobs:

| Job | Attempt-1 job ID |
| --- | ---: |
| `macos-dev` | 150129396600 |
| `macos-sanitize` | 150129396751 |

No API job-selection preview was available. The Cloud browser was signed out and
exposed no rerun confirmation controls. No sign-in or rerun action was attempted.
This is a verification limitation, not a finding that GitHub necessarily excludes
cancelled jobs. A gate-only rerun would leave both mandatory native configurations
absent and cannot establish qualification.

## Scheduling and stop disposition

The final inventory found CPU2 workflow
[48836006383](https://github.com/RecastIR/forge/actions/runs/48836006383), created
2026-12-11 17:25:05 UTC, queued at CPU2 head `7c41d58fc68def643dc1d8d7888fa26411bcb1db`.
Consequently the required exclusive EXEC window could not be confirmed.
The [allocation hold was restated on PR #107](https://github.com/RecastIR/forge/pull/107#issuecomment-7629067796).
This task did not cancel, modify or import that run or its implementation. The
requested priority remains pending maintainer coordination; it is not reported as
successfully enforced or silently released.

Resume only after the cancelled-job selection and scheduling prerequisites are
resolved and current identities are rechecked. The single conditional authorization
has not been consumed. This record neither requests nor authorizes a fresh ordinary
run, another retry, merging PR #106, or A1.2 execution.

## Memory and Resource Safety

This preflight made read-only GitHub/status checks and ran three existing synthetic
validator regressions. It created no guest backing, activation or native guest
process, and makes no sanitizer claim. **Zero new workflow attempts and zero new
macOS allocations** were requested. The historical totals remain three attempts,
230 min 6 s summed assigned-job elapsed time, including 183 min 9 s on macOS, plus
30 min 2 s unassigned queue time reported separately. CPU time and billing were not
measured. The observed CPU2 request is not charged to EXEC's historical totals.

The [machine-readable preflight](evidence/failed-job-rerun-preflight.json),
[receipt archive](evidence/failed-job-rerun-preflight.tar.xz) and
[archive inventory](evidence/failed-job-rerun-preflight-archive.json) retain the
inspected API snapshots, public status, documentation excerpt, exact test output
and source/history checks. All three original qualification records remain intact;
the overall A1.EXEC.1 qualification disposition remains blocked.
