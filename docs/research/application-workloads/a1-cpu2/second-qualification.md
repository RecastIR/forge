# A1.CPU.2 — second authorized ordinary qualification

**Result: failed; A1.CPU.2 remains unqualified.** Sanitize `guest_process` hit its
existing 120-second watchdog. The required Debug differential stage did not run,
and the missing Sanitize producer receipt prevents both qualification owners from
evaluating the required claims. The five instruction claims remain `unknown`.

## Approval and exact producer

The maintainer replied **Approve** to the request for the ten managed successors
and one additional ordinary run on published candidate
`b33d60b0d4b8eeb531532f805c2e519a9c79ab75`, using a content-identical trigger
after A1.EXEC.1 finished and provided main remained unchanged.

Immediate pre-push checks on 2026-12-11 at 17:24:56 UTC found no active workflow.
A1.EXEC.1 run `48811671507`, attempt 1, was completed. Its subsequent run
`48826002312` also completed before this trigger, at 16:54:24 UTC. Main remained
`699f6fab47661722377cbd0d5a6c012d49cde258`; neither PR #106 nor #107 was merged.

Trigger `7c41d58fc68def643dc1d8d7888fa26411bcb1db` has exactly the approved
candidate's tree, `594c5e2b8fb1a801cfa3a70142d2d86c56964f16`. It triggered
[ordinary run 48836006383](https://github.com/RecastIR/forge/actions/runs/48836006383),
attempt 1. The actual checked-out producer is merge
`1c52b9ce3efd6f0f3d2df3743833ad25a6b64076`, tree
`17e7d713c6434deda8b2763be0a4e5795de1cf8f`, with parents main and the trigger.
Its only differences from the approved candidate are fifteen TOOL.2a research
files already present on main, with zero observation source-binding intersections.

The first implementation remains `5e3f94165321bb267db0ddc40a7d5255fa4d47a5`.
The corrected source is `617634ed6cfe74433b3f05ec23661dcac71be663`. No production,
fixture, observer, workflow or contract changes accompanied this trigger. The
[first failed run](hosted-qualification.md) and all original local records remain
unchanged; this run does not rewrite or relabel those observations.

## Approved immutable transitions

The original nineteen successors and ten new objects remain as approved in the
[first inventory](contract-transitions.json). The additionally approved
[follow-up inventory](followup-transitions.json) has SHA-256
`307616c0bb2769d25f8bee40c7bdea4d9ed33d9f08622a114e0f8937d838ea24`.
Its historical pre-approval wording is retained; this approval record establishes
the subsequent decision.

The ten managed `.a1cpu2.v2` objects change only the two regression-test source
hashes identified in that inventory. They preserve semantic inputs, configuration
matrices, reference roles, obligations, comparison policies and source scopes.
All 343 previously approved objects remain immutable, for 353 total objects.
Direct observer and form-digest mappings cover both the earlier approved head
and actual main. The analysis-owner manifest and synthetic ZIP fixture correction
have no instruction-observation source binding.

The five exact instruction claims each retain six ordinary and four managed
required obligations. All nineteen ordinary selections, including these five,
IMUL and the thirteen prior ordinary claims, plus the five original managed
selections remain explicitly required by the existing regression gate.

## Scope and ownership

This task adds only AND32mi, CMP32mr, CMP32mi, CMP64mi32 and OR32rm through the
existing arithmetic, flag, register/proof and checked-memory owners. Comparisons
perform no stores; AND uses the existing checked RMW; OR consumes its previous
dword destination and clears its parent upper half. Logical AF remains unavailable.
Exact bytes, malformed layouts, admission restrictions and per-form obligations
are specified in the [implementation record](README.md) and five acceptance records.

Both frozen workload PE hashes, roots at RVA `0x1530`, all 724 original sites and
their graph relationships remain unchanged. Debug has zero unrecognized sites
after resolving the original nine, and Release retains zero. Production checked
IR construction, LLVM/O2 verification and ARM64 object generation remain the
original locally recorded observations; those are not application execution.

A1.EXEC.1 retains workspace initialization, backing identity, invocation and
readback. No working changes from that task were copied or merged. A1.2 was not
started, and application qualification is outside these instruction claims.

## Completed native owner observations

The preset/quality producer reports Release, Xcode Debug, Xcode Release build/CTest
and layout success, with complete Darwin lint over all 156 first-party units
(including the new memory test) and six changed-unit diagnostic passes.

Dev CTest passed 86/86 tests with no skipped or disabled CTests. Its configured
build took 540.5 seconds and CTest 837.5 seconds. The archive-identity regression,
new memory operand/observation tests, integer/IMUL and checked-memory tests passed.
All 257 compilation-summary controls passed in 25.3347 seconds under the unchanged
30-second watchdog. The Dev managed owner matched all 206 baseline/O2 observations,
including all 130 new-form observations, and reported its independent reference
passed. These facts are distinct from the final CPU-D9 gate outcome.

The shared native Windows owner matched all **5,720** new-form scalar projections
across Debug and Release; Wine independently matched the same 5,720 projections.
All ten linked fixture PE hashes match the approved encoding inventory. Native
macOS Release baseline/O2 matched **5,720** projections. Full stdout, stderr,
exit outcomes, fixture identities and cleanup records were checked separately.
No macOS Debug projection is claimed by this run.

Sanitize built and ran all 86 configured CTests: **85 passed; `guest_process`
timed out at 120.02 seconds**. No CTest was disabled or skipped. The new operand,
observation, integer, proof and checked-memory CTests passed. All 257 compilation
summary controls passed in **23.7159 seconds**, within the unchanged 30-second
watchdog. The raw managed capture is complete and matches all **206** baseline/O2
observations, including the 130 new-form observations; its independent reference
reports passed. Its 36-record retirement manifest is also retained. Neither raw
capture substitutes for the failed containing CTest or a missing producer receipt.

The mandatory 26-test differential negative suite passed, and the original CPU
failure-control claim is `failed` as intended, with no validator failures. The
ordinary gate nonetheless fails. Its nineteen required selections, including the
five new forms, IMUL and thirteen prior ordinary claims, report `unknown`. The
managed gate cannot produce form results because `sanitize/producer.json` is
missing. Prior qualified historical evidence remains preserved; this candidate
does not inherit its success.

## Process-owner blocker and next action

The Sanitize JUnit failure is exactly `guest_process`, `Timeout`. Its log reports
successful subtests but contains no final unittest summary. The corresponding Dev
suite finished 28 methods in 71.543 seconds (CTest 71.7294 seconds). Retained managed
capture wall times are 35.17 seconds in Dev and 46.79 seconds in Sanitize. Within
those captures, recorded commands for the five new families total approximately
8.18 and 18.84 seconds respectively. These measurements do not establish which
part of the containing suite crossed the deadline or whether process retirement
contributed. The timeout log also contains `/bin/ps: Operation not permitted`;
there is insufficient evidence to identify it as the cause.

The next owner action is a bounded diagnosis of `guest_process` method timing and
retirement under the existing native sandbox, including the expanded memory
capture. It must establish a correction that preserves the full case inventory,
fault outcomes, cleanup obligations and 120-second limit before another allocation
is proposed. No runner-policy, timeout, observation-owner or production change is
made here. No recovery from generated guard traps is introduced. A complete raw
capture or successful cleanup does not erase the primary timeout.

This is an execution/qualification blocker, not evidence of an instruction result
mismatch. Its cause remains unestablished. This task does not modify the parallel
A1.EXEC.1 workspace-observation design or start A1.2.

## Memory and resource safety

The implementation still borrows addresses through the existing stack/image
resolution and checked-memory owners. It introduces no host allocation, backing
ownership, lifetime transfer or independent resolver. Exact-width and permission
controls, protected slots, initialized bytes, adjacent sentinels and source
preservation have matching raw observations in both native configurations.
Admission and CPU-D9 acceptance remain subject to the missing valid Sanitize
producer and Debug execution.

Sanitize exercised the instrumented compiler, native harness/adapters and runtime;
generated instruction objects are explicitly recorded as **not sanitizer
instrumented**. The failed containing process suite cannot establish successful
retirement of the entire run. Dev's completed native suite and the separate raw
fault/retirement records retain their narrower observations.

This second ordinary run took **46m03s** elapsed. All three requested macOS jobs
acquired runners, totaling **89m35s** of overlapping job intervals. Across assigned
jobs on all platforms the sum is **107m28s**. Across both separately authorized
ordinary runs, five of six requested macOS jobs acquired runners, with cumulative
macOS job intervals of **136m43s** and assigned intervals across all platforms of
**170m30s**. The two workflow elapsed intervals sum to **79m16s**. These are not CPU
time or billed minutes; whole-job CPU, peak RSS and monetary cost were not measured.
There were no dedicated experiments or automatic retries. The first-run overlap
with A1.EXEC.1 remains disclosed in its original record. The second run followed
that task's completed runs; the final workflow check found no active run.

Final inspection found main still `699f6fab47661722377cbd0d5a6c012d49cde258`.
PR #106 remained open and unmerged at `a0d7607411b1f438874011faa9c2bb638a9f17e7`;
its working changes were not copied. PR #107 remains draft and unmerged.

## Retained evidence and publication

[Derived owner facts](evidence/hosted-second-run.json) identify all 16 jobs, all
35 artifact identities, exact claim failures, source applicability, commands,
timings and resource intervals. The separate
[second receipt archive](evidence/hosted-second-receipts.tar.xz) retains all 16 job
logs, 34 digest-verified extracted artifacts, complete owner reports, raw streams,
approval/preflight/final metadata and the read-only collection helpers. The large
tested Dev tool archive is identified by its GitHub digest without duplicating it.
An internal SHA-256 manifest covers every retained file; the
[external checksums](evidence/hosted-second-receipts.sha256) cover the archive and
derived record. The first run's archive, summaries and failed observations remain
byte-identical.
The second archive is 14,469,144 bytes and contains 4,680 retained files plus its
manifest (528,313,106 uncompressed bytes). Every member was streamed back through
SHA-256 and matched against the manifest before publication.

The collection extends the prior retained-owner reader; it does not add a
qualification evaluator or dispatch guest execution. `fetch.go` verifies exact
run/attempt/head, GitHub artifact size/digest and safe ZIP paths. The observation
reader compares complete published owner streams and expected manifests, keeping
the owner gate authoritative.

Final local record checks passed: `qualification.py --structural-only --base-ref
699f6fab47661722377cbd0d5a6c012d49cde258 --format json`, historical replay with the
same base and without `--structural-only`, `make format-check`, and
`git diff --check`. The archive retains the exact commands and outputs. Both
transition inventories and the first hosted record/archive were checked against
the trigger and remain byte-identical. These are records-only checks; no new
native pass or source qualification is inferred.

This publication changes records only and uses `[skip ci]`. All 93 active source
bindings remain identical to the tested producer. No third run is requested or
authorized by this record. Another ordinary allocation requires a concrete,
locally validated owner correction, any resulting contract reconciliation, and
separate maintainer authorization. The PR remains draft and unmerged.
