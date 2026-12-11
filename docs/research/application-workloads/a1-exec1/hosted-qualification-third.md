# A1.EXEC.1 — authorized correction and third ordinary allocation

**Disposition: blocked; stop after this failed allocation.** The exact authorized
shared test file was imported, locally validated and published. The sole additional
ordinary run failed because GitHub could not assign macOS ARM64 runners to Dev or
Sanitize. Neither native job executed. Presets/quality and independent Windows
fixture references passed, but cannot replace the missing mandatory native stages.
No retry, runner-policy change, further allocation, merge or A1.2 work followed.

The [first failed allocation](hosted-qualification.md) and
[second failed allocation](hosted-qualification-second.md), including their complete
archives, remain byte-identical. This report uses only the third run's observations
for its qualification disposition. Prior successes do not fill its missing cells.

## Exact source and publication boundaries

| Boundary | Identity |
| --- | --- |
| Originally inspected baseline | `d180526b10b5eab2ec470d9bc9688802b03aa2af` |
| Integrated and rechecked main | `699f6fab47661722377cbd0d5a6c012d49cde258` |
| Prior published EXEC head | `97d11f0012085d359ac131cfdf52aefe0fe8f21b` |
| Authorized source CPU2 commit | `617634ed6cfe74433b3f05ec23661dcac71be663` |
| Imported file | `tests/differential/reference/test_entry_lifecycle.py` |
| Exact imported Git blob | `2edb7d5a838e1f22af4ef0337f7a49328ac05360` |
| EXEC import commit | `5448a0c40384aba8c7f6322d0a6afdbb343efdb3` |
| Published locally validated candidate | `e63455745315cb6211de898e6e7d8f78f79464ed` |
| Content-identical CI trigger head | `2d7b497c6855c6593c03584df2385f7980206531` |
| Actual tested merge producer | `1da74f031d48a856d1e0f5870c08b13732402725` |
| Candidate and tested tree | `e6955a05e2157210a773108e4435f9169f9d896d` |
| Fixture artifact | `16544533422` |

The maintainer explicitly excepted this one-file import and one ordinary allocation
from task sections 21–22. The source commit's path and downloaded blob were verified;
the resulting SHA-256 is
`39274cc4695e55fa8b91b8268d972ec2a0206aff522713980e727c4786c03d15`.
No other CPU2 change or competing correction was imported. The change fixes only
synthetic ZIP metadata and adds its clock-boundary regression; the production
producer-identity validator remains strict.

The actual corrected candidate passed all three affected lifecycle CTest entries,
including the separate observer harness and complete archive suite. Structural
validation, historical replay and formatting passed. Exact commands and outcomes
are in the [local receipt](evidence/authorized-correction-validation.json) and
[provenance record](authorized-correction.md). All 19 approved observation contracts
match their 90 bound source files. Approved transition documents and historical
evidence are unchanged; this unbound test-helper import needs no new successor.
The remaining CPU2 implementation and its proposals stay independent.

## Exclusive allocation and actual failure

[Run 48826002312](https://github.com/RecastIR/forge/actions/runs/48826002312),
attempt 1, began at **16:31:54 UTC** and completed with **failure at 16:54:24 UTC**
on 2026-12-11. Its owner run ID is
`48826002312-1-1da74f031d48a856d1e0f5870c08b13732402725`.
Local, remote and PR trigger heads matched; main and the shared dependencies were
rechecked before launch. No workflow was active at allocation.

The exclusive EXEC priority was recorded in
[CPU2's hold comment](https://github.com/RecastIR/forge/pull/107#issuecomment-7627172295)
and its [active-run notice](https://github.com/RecastIR/forge/pull/107#issuecomment-7627318283).
The settled run inventory contains no other workflow started during this allocation.
The [settlement notice](https://github.com/RecastIR/forge/pull/107#issuecomment-7627918218)
ended the EXEC-specific hold only after the whole run completed. It did not authorize
a CPU2 allocation or another EXEC run.

| Job | Actual disposition |
| --- | --- |
| `macos-dev`, job `150129396600` | Queued 16:35:08–16:50:09; cancelled, runner ID 0, no steps executed |
| `macos-sanitize`, job `150129396751` | Queued 16:35:08–16:50:09; cancelled, runner ID 0, no steps executed |
| `macos-presets`, job `150128387286` | Assigned and passed |
| `regression-gate`, job `150142140340` | Executed and failed closed for missing mandatory evidence |

GitHub's annotations for both cancelled jobs state:

```text
The job was not acquired by Runner of type hosted even after multiple attempts
Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times.
```

These are GitHub runner-acquisition attempts within **one workflow attempt**; no
additional workflow was dispatched or retried. The failed run did not exercise Dev
or Sanitize, produce their tested-product receipts, or enter their guest observation
lifecycles. Their unavailable execution logs are recorded as unavailable, with the
actual cancelled-job metadata and annotations retained. Three dependent capture jobs
were skipped. Ten jobs passed, two were cancelled, three skipped and the aggregate
gate failed.

## Observed checks and missing qualification

Linux quality passed. The assigned macOS presets/quality job passed the Release and
Xcode checks, layout checks and complete analysis of **156 translation units**.
The Release preset's explicitly selected CTest subset passed **7/7** without skips;
this is not an 86-test Dev or Sanitize result. Whole and changed-source analysis
phases returned zero. The native host was Darwin/arm64, macOS 26.7.3, image
`20261207.0551.1`, Xcode 26.6 and the existing three-CPU profile. Its full host and
toolchain receipt is retained.

Both ordinary fixture PEs and their Wine observations passed. Actual independent
Windows AMD64 fixture captures passed for both configurations under the existing
process owner, with zero exit status, empty stderr and confirmed process termination.
The existing reference validators reopened their producer, PE, stream and lifecycle
bindings successfully. The exact fixture PE hashes are:

| Configuration | SHA-256 |
| --- | --- |
| Debug | `d0b6a4b03640eb652622cef11c7b1b0b54f681deee2ae04886798772ddf4f4f7` |
| Release | `5b96e534e4add490284c2f2b7902d586b11453968c87d8e4dfc657131712dadf` |

Each Windows WSV1 stream retains all four fixture cases and complete before/after
bytes: 179,048 bytes, SHA-256
`42d45c8deb226fb429f849cf8a010a61842de61e7d1acc6d8c9c4ef537173ccc`.
These are real fixture references, not zlib executions or native ARM64 observations.

Both Debug and Release native differential configurations executed **zero** cases;
each owner summary reports 95 missing-evidence errors. The workspace baseline/O2
products, full native initialization/readback observations and mandatory native
negative-test stage are missing. No native-versus-Windows workspace comparison is
possible for this allocation. Preset checks and earlier runs cannot supply those
missing observations.

The aggregate owner reports all fourteen required ordinary claims, including IMUL,
as **unavailable** for this attempt. The five mandatory managed claims derive
**unqualified** without the required current observations. Historical qualified
claims remain unchanged. The failed reports are retained directly; no replacement
acceptance result is synthesized.

## Memory and Resource Safety

The exact shared correction changes synthetic test-archive metadata, not runtime or
guest storage. Existing archive and temporary-directory owners retain cleanup, and
the actual local lifecycle/observer/archive tests pass. Guest backing ownership,
checked-copy semantics, generated activation ownership and process retirement are
unchanged by the import.

No Dev or Sanitize guest workspace activation or process existed in this allocation.
No native readback, cleanup, sanitizer execution or environment-integrity success is
claimed for those unexecuted jobs. The independent Windows reference process owners
did report successful terminal settlement. Generated guest objects and prebuilt LLVM
are not described as sanitizer-instrumented. Earlier native lifecycle and explicit
local instrumentation observations remain separate historical evidence.

## Actual resource consumption and retained evidence

The authorized allocation was **one ordinary run, attempt 1**, with three macOS job
requests and **one assigned macOS runner**. Workflow elapsed time was **22 min 30 s**.
Summed assigned-job elapsed time was **30 min 24 s**, including **20 min 25 s** on
macOS. Each unassigned native job queued for **15 min 1 s**; their aggregate
**30 min 2 s** is recorded separately and excluded from execution totals.

Across all three separately authorized EXEC runs: three workflow attempts, nine
macOS job requests, seven assigned macOS jobs and two cancelled without assignment.
Summed assigned-job elapsed time is **230 min 6 s**, including **183 min 9 s** on
macOS. This is resource accounting only, not a combination of qualification evidence.
Overlapping job intervals are not CPU time or billed minutes. Whole-job CPU, peak RSS
and monetary cost were not measured. No dedicated campaign or automatic workflow
retry was launched.

All **13** artifact ZIPs, totaling **20,356,297 bytes**, match GitHub's recorded
digests. The [third receipt archive](evidence/third-hosted-receipts.tar.xz) retains all
13 artifacts in full, all 11 executed-job logs, five unexecuted-job records, both
cancellation annotation sets, raw reference streams, failed owner reports, source
provenance and local validation. Its [inventory](evidence/third-hosted-archive.json)
and [checksum](evidence/third-hosted-receipts.sha256) bind the contents. The
[source-bound summary](evidence/third-hosted-run.json) records exact identities and
dispositions. Local artifact-replay/report-helper errors are retained as such and
do not alter the raw observations or hosted outcome.

## Remaining blocker and A1.2 boundary

The immediate blocker is available macOS ARM64 capacity for the unchanged ordinary
Dev/Sanitize route, followed by complete fresh qualification of all mandatory
observations in one applicable run. This task has **no authorization for another
allocation**. Work stopped at retaining and publishing this failure; PR #106 remains
draft and unmerged.

Both frozen zlib PEs, original corpus and Windows driver remain unchanged. The
existing static Release applicability assessment remains valid for the unchanged
compiler/runtime sources; it is not zlib execution evidence. A1.2 still requires
completed workspace qualification, independently qualified CPU2 Debug forms and
exact same-PE/corpus native-versus-Windows application execution. None was substituted
or begun here.
