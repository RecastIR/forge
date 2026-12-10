# BUILD.0d.3 — Acceptance and integration-readiness review

Prepared December 10, 2026. **D01–D04 approved within their recorded scopes;
merge and INT.2b acceptance handoff remain blocked by D04 conditions.** See the
[exact approval record](maintainer-decisions.md) and [implemented owner correction](owner-correction.md).
Exact successor review and final ordinary qualification are outstanding. This
report does not correct a historical failure or authorize merge.

## Historical publication blocker: external merge

A fresh GitHub REST read before publication showed PR #98 was merged by `ziflex`
on **2026-12-10 at 13:51:31 UTC**, at original head
`7f8601270e6b475f408456155b251c8c3323566e`, producing merge commit
`14c470735f4421f6de1149c8076a51a7138435c7`. This agent did not merge it, push
the correction, or dispatch ordinary CI. The original draft/unmerged publication
requirement can no longer be fulfilled through that PR. The corrected owner,
integrated receipts and approval records remain local pending a successor
publication target in the same BUILD slot. No third active task was created.
The external merge does not qualify the new owner or satisfy D04. The later
maintainer reply “Yes please” authorizes the [successor publication](publication.md)
and one final ordinary run in the same BUILD slot.

## Preserved qualification

The reviewed source is `7f8601270e6b475f408456155b251c8c3323566e`.
Original implementation `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` and baseline
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401` are ancestors. Ordinary
[run 48538871675, attempt 1](https://github.com/RecastIR/forge/actions/runs/48538871675)
tested merge `5369a7a6f19204d60c8eb9e2fbf0498c7533171b`. Both source and merge
have tree `187d50137faeee692ed60fca2baea4aae47e30c1`.

| Required observation | Dev | Sanitize |
| --- | ---: | ---: |
| CTests | 79/79 | 79/79 |
| Build configuration cases | 27/27 | 27/27 |
| Outer runtime_contract | 2.46669 s | 5.06265 s |
| Lift, 27 cases | 23.4134 s | 75.0182 s |
| Compilation summary, 257 cases | 23.2187 s | 26.5813 s |

Native producer publication, presets/quality, independent CPU and Windows
observations, Debug and Release differential execution, negative suite,
deliberate failure-control acceptance, all thirteen named claims, managed-memory
acceptance and aggregate regression gate passed on this producer. The injected
baseline observation stays failed. This is bounded ordinary qualification, not
broader architecture or application qualification. No separate producers fill
missing cells. The complete retained named claims and gate remain in the nested
`artifacts/regression-coverage.zip` within the [ordinary archive](ordinary-48538871675.zip).

The [ordinary report](ordinary-48538871675.md) and [manifest](ordinary-48538871675-manifest.json)
arrive unchanged through `a1d1f4cea3b12f5dc98260fec07ae964781e81db`, whose parent
is the reviewed source. Its child `7d4e597a32a75d51f01f4668900a214aa1997b23`
adds the [focused report](f1-48547316321.md), [manifest](f1-48547316321-manifest.json)
and [original archive](build0d2-f1-48547316321-a1.zip). Only six evidence files
differ across that chain. All six are included in this review checkout and must
reach PR #98 before acceptance is complete; branch-only links are insufficient.

The focused [run 48547316321](https://github.com/RecastIR/forge/actions/runs/48547316321)
used driver `48d5aa3a612386f52227b4b5cd6484997eaa387f` against the frozen reviewed
source. Three fresh trials passed 51 nested CTest executions, six closed-descriptor
probes, 36 tracked direct-command reaps and three confirmed empty groups. Private
directories were retired. One allocation consumed 538 seconds; no retries or
replacement allocations occurred. This experiment is separate from ordinary CI,
omits its competing workload and does not prove intermittent failure impossible.
Exact environments, original digests, raw observations, selected members and
replay omissions remain in the original reports and archives.

## Residual-risk register

| Risk | Evidence and remaining uncertainty | Disposition |
| --- | --- | --- |
| F1, intermittent correctness | Original nested failure: “Guest thread access or destruction violated its lifetime contract”; exact predicate unknown. Ordinary CI and focused sanitizer reconfiguration passed. | D01 approved, scoped residual risk; original failure remains failed. No actionable runtime defect established by this review. Never label infrastructure noise or corrected. |
| F2, lift deadline | Historical 90.0371 s watchdog-censored failure. Latest Sanitize passed at 75.0182 s, with 14.9818 s headroom. | D02 approved, scoped residual risk; cumulative execution cost is credible, historical time distribution and individual cause unknown. |
| Summary performance | Original four values 26.7358, 13.8613, 16.0428, 17.0148 s; median 16.5288 s. Latest pair median 24.9000 s; all-six median 20.11675 s, maximum 26.7358 s. | D03 approved for the two new values only. Descriptive observations, not a statistically controlled latency distribution. |
| Differential process owner | Successful leader can be reaped before group signalling; retained controlled observation confirms ordering only. | D04 approved blocking correction; [corrective handoff](differential-owner-handoff.md). No observed misdirected signal or leak. |

The complete lift case timings stay in `derived/dev-lift.json` and
`derived/sanitize-lift.json` in the ordinary archive, with original CTest XML.
Each execution recorded 528 launch attempts. Sanitize cyclic state/reachability
took 20.3939 s; final independent writable-target oracle 12.6090 s; inferred leaf
boundaries/effects 8.4994 s; specialized writable-target oracles 8.2645 s.
Attempts are not successful process creation or retirement counts.

## Memory and Resource Safety

Production runtime and compiler sources are unchanged; the differential test owner is corrected separately. Review of core
`withInstance`, thread creation/removal, Win32 last-error access and sleep, and
the runtime test agrees with the [previous lifetime analysis](failure-localization.md):
each access/removal is locked, retirement between set/get is legal, the latch
publishes initial state, and the reader is joined before its result and final
instance destruction. Sleep releases the lock before the host wait. Existing
predicate diagnostics preserve original observations. No newly established
correctness defect justifies changing those semantics. The original receipt
cannot identify which predicate failed, and source inspection is not proof of
absence of an intermittent defect.

Preserve every lifetime assertion, all 64 eligible retirement trials, sleep and
signal semantics, sanitizer and runtime-only configuration requirements,
deadlines, predicate diagnostics and nested failure retention. Any recurrence
is a failed required observation, routed using the new diagnostic to core,
HOST or the test/build owner. No retries, assertion suppression or expected-failure
classification. F1/profile authorizations are exhausted; no new experiment is
authorized. Lift and summary retain every oracle, historical validation and the
90/30-second watchdogs. Future optimization requires new actionable evidence.

## Qualification applicability and publication

1. The original successful tested merge remains immutable historical evidence.
2. The integrated evidence chain and this amendment change research records
   only at `b9b27c0`. The subsequent owner correction changes test infrastructure
   and thirteen active observation contracts. Original source applicability is
   therefore historical, not final-head qualification. The five managed contracts
   are unchanged; exact successors require explicit review.
3. No ordinary workflow on this amended revision has run. It is **not run**,
   not passed or skipped. Historic evidence does not satisfy that requirement.
4. The maintainer selected one final ordinary CI run after all final changes
   in this task's December 10 publication-policy reply. The visible ruleset
   only prohibits deletion/non-fast-forward updates; classic branch protection
   was inaccessible (403). Do not infer absent requirements. Keep existing CI
   and protections, publish once decisions and implementation changes are settled, and verify
   the final head, tested merge, all required stages and aggregate gate.

The original instruction was to keep PR #98 draft and unmerged; the external
merge above supersedes that achievable state. Do not push an intermediate head merely to
start CI. Record eventual final-run results in the PR and existing evidence
authority with precise source applicability; do not mislabel an evidence-only
receipt amendment as the tested commit. A final failure or incomplete required
stage blocks integration. No additional dedicated native experiments.

## INT.2b handoff

**Accepted BUILD revision: none yet.** Candidate implementation is `7f860127`;
the final evidence/correction revision and final-head CI receipt remain pending.
INT.2b may inspect the ordinary and focused receipts above, but must not treat
this review as BUILD acceptance. Required closure: fulfilment of approved D01–D04 conditions, exact owner
successor review, final ordinary CI, and publication of all
acceptance evidence in PR #98. Do not expand the affected differential path
onto self-hosted macOS until corrected or independently established safe.
No INT.3 and no third active development task. Merge requires separate authority.

See [validation](closure-validation.md) and [resource consumption](closure-resources.md).
