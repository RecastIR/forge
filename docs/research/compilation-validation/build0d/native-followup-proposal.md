# BUILD.0d — Proposed focused native measurement

## Status and decision

**Proposed only. Not dispatched. Explicit maintainer authorization is required.**
BUILD.0d sections 11.3 and 14 require approval before an additional dedicated
native experiment. The original ordinary PR run has completed; it is not being
retried. This proposal does not close the failed qualification or change its
observations.

Ordinary run `48457315159`, attempt 1, measured the same ordered 257-case summary
at 26.7358 seconds in Dev and 13.8613 seconds in Sanitize. Both summaries passed
without skips. The Dev sample leaves only 3.2642 seconds below the unchanged
30-second watchdog. These are different runner allocations, not paired
before/after observations. Ordinary CI did not collect per-phase CPU and Git
latency data, so it cannot identify the cause of the approximately twofold
difference.

The existing Linux measurements establish reduced fixture work, but do not
justify treating another shared-history rewrite as the solution to this native
variability. A focused native profile should determine which remaining costs
are material before another implementation change.

## Requested resource bound

- One existing `macos-26` runner allocation, with a hard 15-minute job limit.
- One planned execution, with no automatic or manual retry in this authorization.
- Six planned profiler attempts: three alternating baseline/candidate pairs.
- Every attempt retains the existing 30-second execution watchdog and the
  existing owner cleanup requirements.
- No C++ build, broad CTest matrix, instruction campaign, synthetic contention,
  runner-assignment change, or additional production capability.
- Stop the campaign if required process cleanup cannot be confirmed. Retain
  remaining planned attempts explicitly as unexecuted; do not claim completion.

The 15-minute job limit includes checkout, matching the Python environment,
identity capture, bounded measurement and artifact publication. It is an upper
bound, not a prediction of billable time. Record actual allocation duration.

## Exact inputs and execution

Use isolated worktrees at:

- Baseline: `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.
- Candidate: `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`.

Use the candidate's unchanged `profile_validation.py` and `profile_ownership.py`
for both repositories, as in the retained local comparison. Verify their Git
object identities before execution. Do not modify either measured worktree.

Match the ordinary CI Python version, 3.12.10, and record the actual runner image,
macOS build, architecture, CPU count, memory, Python executable/version, and Git
version. Use the existing supported macOS host selection. An environment mismatch
must be reported instead of silently relabeling the result as equivalent.

For each of the six predeclared attempts, invoke the existing profiler with a
new output directory:

```sh
python -B "$BUILD0D_CANDIDATE/tests/benchmarks/compilation/profile_validation.py" \
  --repository "$BUILD0D_MEASURED_REPOSITORY" \
  --suite summary --repetitions 1 --timeout 30 \
  --condition 'native paired fresh processes; filesystem caches uncontrolled' \
  --output "$BUILD0D_ATTEMPT_OUTPUT"
```

Declare the order before execution: baseline 1, candidate 1, baseline 2,
candidate 2, baseline 3, candidate 3. Every output directory is distinct.
Retain each exit status and complete report, including timeout, failed,
incomplete, and unconfirmed-cleanup observations. A failed observation is not
rerun or replaced. The campaign's final status must retain any failed attempt.

The profiler already records input identities, full ordered loaded/executed
inventories, test and class-fixture phases, collection, own/waited-child CPU,
direct subprocess/Git launch counts, validation operation counts, memory
high-water values and cleanup observations. Preserve raw stdout and stderr.
Do not enable cProfile for these acceptance-adjacent measurements; its larger
observer overhead is a separate experiment.

Fresh processes do not establish cold filesystem caches. Preserve the actual
order and cache uncertainty. Do not clear caches, remove required tests, alter
their order, change deadlines or cache independent validation success.

## What this observation can decide

The result should identify the expensive tests/phases on Darwin and show whether
their elapsed time greatly exceeds observed process CPU. Compare operation
counts and phase costs under the same observer on the same allocated host.
These measurements may still leave process-startup, scheduling and filesystem
latency indistinguishable; they do not constitute host contention telemetry.
Preserve that limitation and all outliers.

This is an instrumented diagnostic comparison. Its elapsed times must remain
separate from ordinary CTest timings. It cannot prove that intermittent hosted
stalls will never recur or, by itself, qualify a later source correction. This
standalone job also does not recreate the preceding full native CTest workload
or prove reproduction of the slow Dev allocation.

## Separate current qualification blocker

The Dev failure in the second standalone sanitized `runtime_contract` invocation
remains unresolved. Its generic diagnostic does not identify the failing
lifetime subcondition. This profiling job neither executes nor waives that
runtime control. Any subsequent correction still needs the complete applicable
ordinary PR CI, independent references and regression acceptance. Do not use a
green profiling job to replace those requirements.

After reviewing the observations, choose the smallest demonstrated correction
or present a precisely scoped revised contract for approval. Do not dispatch a
second experiment under this proposal without further authorization.
