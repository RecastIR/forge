# Proposed execution and admission contract

**For maintainer decision only.** The current 120-second registration and all
qualification consumers remain unchanged. [Measurements and recommendation](README.md)
and [source impacts](bindings.json) accompany this proposal.

## Decision

Run two mutually exclusive entries in the existing Dev and Sanitize native
CTest runs. Each executes the same Python owner, with its own temporary
state. Retain `guest_process` for the 27 ordinary and retirement methods.
Move only `test_memory_event_qualification` into `guest_process_managed`.
It already owns one independent reference, one recorder, a complete input
matrix and the single memory capture path. Its dependency on the global
metadata cache is an optimization only. A fresh interpreter can reconstruct
the two missed cache hits without transferring mutable state. No test needs
a previous method's process, memory, files or semantic result.

| Alternative | Coverage, resource ownership and failure isolation | Cost and reliability | Maintenance and future growth |
| --- | --- | --- | --- |
| A. Keep one entry and reduce cost | Existing single failure domain. Rewriting the evidence writer requires exact checkpoint and failure equivalence. | Even eliminating the entire measured local save cost would save only about 6 s locally. No measured hosted margin or guarantee of equivalent savings. | Fewest scheduling changes. Every addition still competes for the same deadline. |
| **B. Two independent entries** | Exact union with a shared lock. Each entry has its own result, captures and progress. Both remain mandatory. | One extra interpreter, image and stack metadata inspections. No new semantic occurrence or simultaneous compiler workload. Explicit 160 s combined ceiling. | Separate growth and regression attribution. Only one new native oracle. Keep retirement with ordinary cases unless its measured growth justifies another review. |
| C. Split with shared preparation | Existing generated PEs, harness objects, ABI adapters and runtime already shared read-only. Sharing recorder outputs, observed IR or mutable products risks mixing occurrences. | More coordination to save two cache fills. Local managed metadata in the original suite takes under one second. No demonstrated material saving. | Additional dependency identities, storage, invalidation and failure modes. Defer. |
| D. One larger entry | Keep exact coverage, add the same progress checks and preserve operation deadlines. No independent failure containment. | A 160 s candidate gives the same aggregate allowance without startup cost. A stalled family can consume every other family's reserve. | Simpler gate, but requires separate family deadlines inside Python to achieve equivalent isolation. Avoid a second scheduler. |

Splitting does not make the work intrinsically faster. The benefit is a
separate bound and visible completion for the growing matrix, including when
another family fails. CI.5 supplies a precedent for reviewing a disjoint
inventory and rejecting incomplete records. Its three groups, measurements
and 180 s allowance do not transfer.

## Proposed budget for CI.6b

| Entry | Scheduled work | Estimated normal range across native profiles | Engineering target | Watchdog |
| --- | --- | ---: | ---: | ---: |
| `guest_process` | 27 methods, 162 subtests, 623 calls, 146 native products and 424 guest occurrences, including all 36 retirement records | 20–75 s | ≤ 75 s | 95 s |
| `guest_process_managed` | 1 method, 88 subtests, 29 groups, 283 calls, 58 native products, 206 guest occurrences and 31 independent reference executions | 17–50 s | ≤ 50 s | 65 s |
| Dev or Sanitize combined | Two entries under a common lock, once each | 37–125 s estimate | ≤ 125 s | 160 s sum |
| Release smoke | Ordinary entry alone, as currently exercised without managed capture | 20–37 s | ≤ 45 s | 95 s |

The ranges are engineering estimates. The data cannot establish percentiles.
For the four principal hosted samples, subtract recorder wall time from CTest time as a
proxy for the remaining work. That proxy includes startup and both sides of
the recorder boundary. Sanitize gives 73.23, 59.31, 49.95 and 70.95 s.
The first and last are censored. The upper bound remains unknown.
Dev gives 36.56, 32.86, 20.76 and 40.58 s. Recorded managed intervals span
17.49–49.08 s across these presets and exclude some method setup and return.
The rounded targets include modest boundary overhead. Add 20 s and 15 s
respectively above target for variability and startup. The complete Release
samples already exercise the ordinary path. Use the same ordinary watchdog
there to simplify registration. Raising the combined limit by 40 s (+33⅓%)
requires explicit approval. There is no evidence that merely dividing 120 s
would absorb the two censored failures.

- Retain the existing 10 s rejection probes, 30 s explicit tool and target
  calls and independent Unicorn 100-instruction / one-second execution bound.
  Git and incidental Python host queries without explicit deadlines remain
  subject to the outer watchdog. Preserve existing deadlines everywhere.
  A CTest timeout can preempt a longer command.
- Keep the differential process owner's **one-second cleanup deadline**,
  exclusive direct-child reap, pre-release signaling discipline, independent
  primary and cleanup outcomes and fail-closed settlement. This Python
  integration suite mostly calls `subprocess.run` and `check_output` directly.
  Do not infer differential process-group confirmation from those calls.
- Keep three Dev and two Sanitize workers and the existing job assignments.
  Require both entries to use `FIXTURES_REQUIRED pe_images` and the same
  `RESOURCE_LOCK guest_process`. No additional inner workers. Validate the
  configured lock, group membership and exact deadlines along with the
  cumulative 160 s sum before execution. Enforce the sum by construction
  with one invocation of each entry and no retries, borrowing or transferred
  allowance. At admission require finite positive durations for both entries
  within their individual limits and a sum ≤ 160 s. Reject missing durations
  and configuration drift. Report both the sum and elapsed span. Fixture
  setup, queue gaps and CTest termination are separate. Resource locks
  serialize bodies. Forced cleanup latency is outside this sum.
- Fail closed on any missing result, timeout, cancellation, interrupted
  evidence write, incomplete stream or unresolved cleanup. On a normal
  assertion failure retain the other group's independent diagnostics. Never
  start replacement work on a process or artifact whose settlement is unknown.
  Preserve CTest's failure even if all rows that survived are correct.
- Leave the 55/65/40-minute Dev/Sanitize/presets limits and three ordinary
  allocations unchanged. Track each duration and the sum on ordinary runs.
  Any target miss prompts review, without automatic budget increases.
  Before adding cases, submit the exact inventory delta, costs on both presets,
  potential overlap, receipt/source impacts and remaining headroom. Seek
  review for every change to the limits or admission rules.

## Current admission path

The native action supplies the run, configuration and fresh memory path.
The shell wrapper runs CTest and the Python oracle. Its native and Release
lists both require one successful `guest_process`. The JUnit projection
checks name, status, failure, skip, error and stream truncation. It validates
detailed output for the CI.5 groups. It currently has no equivalent internal
process-case or elapsed-time check. Host evidence compares configured and
executed names, rejects any incomplete native inventory and ties products
to the run. Only the native action can publish its hosted tested package.
The presets action runs the exact Release selector separately.

The managed gate additionally reopens the configured command and capture.
The ordinary comparison consumes tested products, host and reference
records. The final regression job requires the paired configurations and
negative controls. A raw capture, a JUnit result and a native producer each
establish different facts. None alone qualifies a form. Main includes the
TOOL.2b Go projection work. The active acceptance path remains Python.

## Implementation and consumer reconciliation after approval

1. Keep `tests/integration/test_process.py` as the only semantic owner. Use a
   reviewed selector in the configured command immediately after the script
   name (`--group=process` or `--group=managed`), before the existing product
   arguments. Preserve the no-selector invocation for direct imports and
   local replay. Bind the two
   selectors explicitly, reject skips and unknown selections and verify disjoint
   discovery, ordered subtests, operations, fixture identities and terminal
   completion. Adapt the CI.5 inventory checks in the existing integration
   test infrastructure. Freeze expected membership and ordered case digests
   in reviewed test data derived from the existing definitions. Reject
   changes to the expected realization counts, modes or negative controls.
   Track incidental platform queries separately from semantic requirements.
   The CI.6a snapshot is a baseline for comparison only.
2. Register both entries for native Dev/Sanitize and select the ordinary
   entry for Release smoke. Preserve the existing full-selection behavior
   for other local configurations. For the managed entry, require explicit
   matching configuration and a fresh evidence destination in mandatory
   native runs. Update the local native runner and worker trials to provide
   fresh paths per invocation where missing. Keep the managed capture out
   of Release. The current 88 native entries become 89. Release smoke stays
   at seven. Validate the actual configured list, never a count alone.
3. Extend `tools/native_oracles.py` required lists and exact selector output,
   result validation, truncation checks for **both** streams and diagnostic
   projection. Keep both entries out of deterministic behavior comparisons.
   Extend `tools/host_evidence.py` to reconcile configured groups, command,
   fixtures, lock, watchdogs and executed inventory before recording and on
   verification. Preserve inventory collection on failure, independent stage
   receipts and the rule withholding the tested tool package on any failure.
   Reject missing, duplicate, failed, skipped or unexpected entries and
   mismatches between the configured list and the actual JUnit inventory.
   A successful observation can survive a failed group. Producer success
   requires the entire native run. Each claim still needs all independent
   references, configurations and gates.
4. Keep existing JUnit, inventory, stage TSV, memory capture and artifact
   tree, retirement files and CTest logs. Emit small newline-terminated,
   flushed records for method start/end after cleanup, subcase and phase
   transitions, monotonic offsets, completed counts, last observed owner
   state, open obligations and a checked terminal summary. Bound output by
   the reviewed operation count and actual 1 MiB per-stream CTest limits.
   Use a separate bounded last-progress file under the existing diagnostic
   artifact path if needed. Keep method, case and operation sequence IDs,
   last completed method, open case, phase, observed child return or timeout,
   manifest and capture state. Never infer reaping or signaling from silence.
   Accept only complete lines for diagnosis and identify any truncated tail.
   Retain original output on failure. Never accept a progress file, partial
   JSON line, unittest return or passing sibling as evidence of completion.
   Keep detailed per-call profiling opt-in. Measure the compact progress
   stream against an uninstrumented run before enabling it. Emit a terminal
   inventory digest only after all cleanups, with zero failures, errors or
   skips. Verify this against the reviewed selection and CTest outcome.
5. The managed reader currently locates **one** `guest_process` command,
   expects `-B` and script at positions 1 and 2, matches tool paths at 3,
   5–10 and linker arguments from 11 onward. Bind the new managed selector,
   both exact configured commands and the shifted identities, including
   fixtures. Retain the original layout for historical producers only.
   Update the recognized emitter pair **and** the ten-family dispatch in
   `qualification_evidence.py`. Merely allowlisting an emitter would select
   the five legacy families. Match the new exact emitter pair to the
   ten-family catalogue and the 31-case schema. Keep the previous pair
   mapped to that same scope and the legacy identities to their old scope.
   Preserve all historical schemas and reject unknown or downgraded
   identities. Reconcile retirement v3 source hashes
   and full `native_run` replay with the changed test owner.
6. Keep `qualify-native-ctest.py`, `compare_hosts.py` and the native and
   presets actions on the same Python oracle and host verification paths.
   Show each group and the cumulative duration in the existing stage summary.
   Keep the original Dev/Release and Sanitize/Debug pairings, Windows and
   Wine references, all 26 mandatory negatives, failure control, 19 ordinary
   and five managed selections. Both `coverage_report.py` and the separate
   managed evaluation must reopen complete current producer evidence.
   No Go authority transition or dependency on unmerged tooling.
   Recheck the active owners after any intervening tool migration before
   preparing implementation diffs.

## Source review and regressions

[The binding matrix](bindings.json) lists exact current hashes, 29 proposed
`.ci6.v1` IDs and all 29 affected form IDs with their current digests and
dependent contracts. The shared CMake, host and oracle changes each touch
all 29. The integration owner and recorder each touch ten, and the managed
reader touches 16. These sets overlap. Include the native wrapper and action
if their implementation changes and review new dependencies, including any
inventory or observer import. Recompute against the final diff. Obtain a
separate review of exact replacement digests before activation. No hash
exists yet for unimplemented sources. Retain the original 372 objects and
all 29 approved EXEC successors byte-for-byte. Append only reviewed
successors, preserving inputs, obligations, reference strengths, comparisons
and admitted scope. Recheck both main and the previous PR revision.
CI.6a changes only research files and documentation. Its intersection with
the 96 active bindings is empty. Both qualification JSON authorities and the
29 approved dependent form transitions are unchanged.

Use existing integration, memory, native oracle, coverage, qualification,
host and retirement tests. Require exact positive union and negative controls
for missing/extra/duplicate groups or cases, reassignment, changed counts or
mandatory order, skipped or wrong configuration, method failure, timeout,
cumulative budget violation, interruption, partial diagnostics and absent
completion. Exercise wrong source, producer, product and oracle identities,
successful raw observations inside failed groups and unconfirmed retirement.
Retain direct-child single-reap, no late destructive signals, cancellation,
stream and cleanup outcome controls. Verify failed summaries and retained
reports through actual consumers. Keep CI.6c and any native allocation
separately authorized.
