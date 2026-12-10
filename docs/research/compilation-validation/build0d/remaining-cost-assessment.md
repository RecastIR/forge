# BUILD.0d remaining-cost assessment after ordinary native CI

## Conclusion and evidence boundary

The published correction has not established the requested native reliability
margin. Dev completes the full 257-test summary in **26.7358 seconds**, leaving
**3.2642 seconds** beneath the unchanged watchdog. Sanitize completes the same
257-test inventory in **13.8613 seconds**, leaving **16.1387 seconds**. Neither
summary skips a required test. The differing durations are observations from
different jobs, not a controlled before/after experiment or proof that a
particular Git, filesystem, scheduling or cleanup operation caused the gap.

The retained Dev diagnostic receipt is `16361156482-receipt.json`; the Sanitize
timing receipt is `16360819829-receipt.json`. Their extracted CTest documents
retain the actual inventories and output. Dev's separate `build_config`
failure leaves its complete mandatory native stage failed; Sanitize's complete
79/79 CTests pass. Summary success does not repair the Dev failure or qualify
downstream missing producer/reference evidence.

The implementation is
`fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`, based on
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`. The ordinary run tested merge revision
`8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`. This assessment made no source changes,
ran no suites, and dispatched no native jobs.

## Remaining measured Git and validation work

The final retained Linux profile observes 581 Git launch attempts and 606
direct subprocess launch attempts in its worker. Of the Git operations, 483
are `rev-parse`, 34 `cat-file`, 25 `merge-base`, 16 each `add` and `commit`,
five `init`, and two `diff`. These are worker-local audit counts, not an
exhaustive descendant process inventory and not measured Darwin operation
latencies. The source-bound final comparison is retained as
`local/comparison-final.json` in the published `local-observations.tar.xz`
next to the BUILD.0d pre-publication report.

The candidate cProfile supplies additional attribution, interpreted separately
from ordinary wall-time acceptance:

| Existing boundary | Observed calls | Linux cumulative seconds | Interpretation |
| --- | ---: | ---: | --- |
| `History._git` | 522 | 1.274 | Includes actual validation calls and relevant mocked-control paths; not the complete suite's Git count |
| `History.commit` | 209 | 0.525 | Revision/type checks are required; some repeat within larger operations |
| `History.object_id` | 181 | 0.621 | 168 calls originate in four applicability comparisons |
| `History.read_many` | 48 | 0.308 | Already uses one revision resolution and one bounded batch read per ordinary invocation |
| `History.is_ancestor` | 26 | 0.222 | 25 calls reach `merge-base`; missing history can fail earlier |
| `compare` | 4 | 0.605 | Source-scope identity comparison remains launch-heavy |

The profile's 95 calls from `object_id` into `commit` include its deliberate
failure-path distinction between an absent path and missing/non-commit
history, plus moving-reference handling. They cannot all be described as
redundant revision checks merely because the caller previously saw a valid
commit.

The required four-capture ledger reconstruction remains the largest individual
local phase, with a worst final non-cProfile observation of 2.199 seconds.
Profiler ownership controls are another substantial group. Native phase and
CPU measurements are needed before translating those Linux proportions into
a proposed Darwin correction.

## Narrow candidate with a demonstrated unnecessary operation

`docs/research/evidence_revisions.py`, `History.is_ancestor`, currently queries
`rev-parse --is-shallow-repository` at line 175 after every successful
`merge-base --is-ancestor` command, including return code zero. A positive
ancestry result already proves that a path exists. Shallow history matters to
the interpretation of a negative result, because a missing ancestry path may
be hidden behind the shallow boundary.

A narrowly justified follow-up could move the fresh shallow-state query into
the return-code-one branch. It would retain both commit checks, the bounded
merge-base command, exceptional return-code handling, and a fresh shallow
check whenever absence of ancestry must be interpreted. It requires no cache,
new process owner or changed batch/path protocol.

Required controls would assert the reduced operation count on proven positive
ancestry, while preserving complete-history negatives, shallow-history
uncertainty, a reader reused after an unshallow fetch, missing revisions,
Git errors and deadlines. Existing coverage is in
`docs/research/test_evidence_revisions.py`, including
`test_ancestry_and_shallow_boundaries`.

This can remove at most the successful ancestry checks' shallow queries
(approximately 24 launches in the observed suite). It is a small opportunity,
not evidence of enough improvement to move the observed 26.7358-second Dev
execution below 20 seconds. No implementation is proposed as an established
solution without the missing native cost attribution.

## Checks that should remain unchanged without an equivalent contract

- `History.object_id` (line 84) has a one-query success path for exact commits.
  Its fallback commit check distinguishes an absent path from unavailable or
  non-commit history. Skipping that check based on a prior successful lookup
  weakens the boundary unless a complete invocation-local equivalence contract
  is first established and qualified.
- `compare` (line 217) performs two path-identity lookups per declared tree
  scope. The already-retained rejected-alternative investigation shows why
  `ls-tree` or `cat-file --batch-check` is not a demonstrated drop-in
  replacement for those path and missing-object semantics.
- `verify_capture` resolves a moving requested target before passing its exact
  identity to `compare`. The latter also supports independent callers. Its
  validation cannot simply be deleted because this one caller resolved a
  target earlier. The duplicate constant-cost checks are a small part of the
  remaining work.
- `resolve_contract` already shares an invocation-owned immutable batch
  source snapshot with `resolve_observation_contract`. Reuse across later
  validation invocations would defeat the missing-object and changed-evidence
  controls.
- `historical` hashes retained evidence before source binding, while later
  consumers validate raw observations again. The explicit mutation-after-source-
  loading control requires those later checks to observe changed bytes. Reusing
  an earlier success or parsed/raw snapshot cannot replace that path silently.
- Adding placeholder sources to synthetic histories merely to avoid their
  absent-path branches would change measured validation paths rather than
  correct demonstrated unnecessary work. Removing mandatory ledger or process
  controls would likewise not satisfy the task.

## Proposed bounded native diagnosis: assessment

The proposed **one macOS 26 allocation, capped at 15 minutes, with six planned
attempts and no retries** is a reasonable first diagnostic step. It requires
the maintainer's explicit authorization under task section 11.3 before dispatch.
The proposal is not an authorization to launch it, a change to the ordinary
30-second contract, or a substitute for failed mandatory CI.

Use isolated worktrees at the exact baseline and implementation revisions
above, and the same final implementation profiler for both. Predeclare three
alternating baseline/candidate pairs; each attempt uses a fresh process,
`--suite summary --repetitions 1 --timeout 30`, a unique output directory, and
the existing ownership/retirement mechanisms. Keep cProfile disabled because
its substantial tracing overhead would confound this already narrow deadline.
Do not select ordering or repeat an attempt after seeing its result.

Six 30-second worker watchdogs account for at most 180 seconds of planned
worker execution, plus existing bounded retirement and source/inventory
measurement overhead. A 15-minute job ceiling is therefore a reasonable total
resource cap for checkout, worktree preparation, interpreter availability and
receipt publication without a compiler build. Setup failure or job expiration
must remain an incomplete observation, with no automatic replacement run.

Retain exact source/profiler identities before and after each attempt; Git and
Python versions and interpreter path; macOS/image/architecture/CPU/memory
metadata; requested condition and attempt order; loaded/executed inventories;
per-test and class fixture phases; own and waited-child CPU; observed Git and
direct subprocess counts; complete stdout/stderr; process and suite elapsed
times; and both worker and root cleanup outcomes. Preserve all failures,
timeouts and outliers. If cleanup cannot be confirmed, stop further attempts
in that allocation rather than compound an unsettled resource state.

A failed or timed-out sample must retain its unsuccessful exit and observation
status. Advancing to the next predeclared independent attempt after confirmed
cleanup is not a retry and must not convert the preceding failure into success.
The final campaign receipt must distinguish completed, failed and unexecuted
planned attempts.

This is sufficient to choose a **broad next correction when complete samples
show a repeatable phase cost**: for example, source-applicability tests,
fixture restoration, ledger reconstruction, or worker-lifecycle tests. Paired
same-host observations also reduce the confounding from unrelated hosted
machines and image/tool differences. No success threshold should determine
which samples are retained.

Its limits must remain explicit:

1. Three pairs are a small sample and cannot establish that timeouts never
   recur. Fresh processes do not mean cold filesystem caches, and a fixed
   baseline-first ordering can retain a cache/order bias.
2. The existing non-cProfile observer records operation counts, not latency of
   each individual Git command. Phase and CPU data can prioritize an owner;
   they may not identify the exact slow syscall or command.
3. Final per-test metrics are published after suite completion. A killed
   attempt can retain timeout, logs and the diagnostic traceback without a
   complete timing report. If all useful comparisons are censored, the outcome
   is inconclusive; do not increase the watchdog or dispatch another campaign
   automatically.
4. Profiler guards change the topology of nested ownership controls compared
   with direct ordinary CTest. A controlled profiler run cannot replace Dev
   and Sanitize execution in their actual CI context.
5. Own/child CPU versus elapsed time distinguishes broad waiting from CPU work,
   but does not by itself prove filesystem latency, host scheduling contention,
   or a process-lifecycle defect.

The native campaign can therefore narrow the next decision within an explicit
budget. It cannot precommit to a particular correction or close the current
Dev failure, missing downstream qualification, or insufficient worst observed
watchdog margin.
