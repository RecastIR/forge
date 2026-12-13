# Proposed qualification architecture for review

Keep the current registrations and Python authorities in force. The
first design step is a reviewed inventory and a single cumulative time
account for each original suite. Introduce semantic groups **inside the
original driver first** only after approval. This keeps CTest's existing
outer limit, selected name, process configuration anchor and failure
surface while testing whether extra accounting is affordable.

## Preserve the original observation

1. Review the [101-method application inventory](inventory.md) against
   discovery on the exact proposed tree. Main and #129 have separate
   inventories. Assign each method once. Index nested subtests by ordered
   occurrence, input bytes, base, mode, optimization, independent reference
   and expected disposition. Resolve nulls in the historical profiles
   against source before accepting a manifest. Never learn expected
   results from a candidate run.
2. Keep the same PE fixture dependency and order, private per-method
   workspaces and class setup/teardown. Start with group labels, preserving
   current unittest order even where labels interleave. Keep negative
   probes, readiness checks, compiler failures, failed publication with
   preserved destinations, signals, streams and process effects. Do not
   split a method, convert a fresh launch to a second call or pool an
   observed outcome. Bind every emitted file to its own publication.
3. Bind producer run, revision/tree, configuration, toolchain, canonical
   interpreter and arguments, fixture and binary digests, variant, ordered
   starts and terminals, status, complete stream sizes and digests, effects
   and cleanup. Keep the raw streams available to the verifier. Measure
   storage against the 1 MiB CTest limits before activation. Any additional
   artifact channel needs review of its completeness and publication rules.
4. Extend the existing Python inventory and native oracle paths only after
   approval. Reconcile one disjoint and complete union per original suite
   against independent discovery and the reviewed expectations. Require
   one successful terminal per obligation and a per-suite close after
   cleanup. A duplicate cannot plug a hole. Missing, stale, skipped,
   truncated or unconfirmed observations fail closed. Keep exact process
   command validation, the separate saved-dispatch reader, deterministic
   behavior streams, JUnit and archive verification in host_evidence.
5. An external split is a later option only if the internal approach
   cannot isolate failure well enough. Derive and review exact successor
   counts in both selectors, release filters, process configuration,
   job receipts and reference consumers first. The predecessor remains
   required until an explicit transition. Do not count both a predecessor
   and its replacements as independent coverage.

## Time and scheduling

A single elapsed deadline starts at original suite admission. Charge
interpreter, setup, all children, gaps between groups, cleanup, final
verification within the driver and publication inside that deadline.
Do not reset it after a failure, a switch of family or an external handoff.
Keep existing command timeouts, including shorter trap and negative paths.
Refuse work without room to start and safely settle it. A timeout is a
failure even if later cleanup succeeds. Never declare settlement from a
clock. Track fixture setup outside that test, queue delays, later archive
verification and all job wall time separately.

| Original obligation | Hard cumulative s | Target s |
|---|---:|---:|
| Console Dev | 180 | 144 |
| Native plus EntryLifecycle Dev, Sanitize and selected Release | 180 per preset | 144 |
| Console Sanitize | 300 | 240 |
| Both original suites Dev / Sanitize / selected Release | 360 / 480 / 180 | 288 / 384 / 144 |

The final row sums work ceilings. It grants no borrowing between suites
and does not describe parallel elapsed time. Preserve ordinary 95/75,
managed 65/50, combined 160/125 and Release process 95/45 s hard/target,
the separate lift cumulative 180 s and the differential 10 s execution
limit. No additional job, deadline or concurrency is proposed for activation.

### Why simple partitioning fails

Use observed family wall shares to divide the existing 180 s by largest
remainders. The following are **planning shares only**. All overhead must
still fit. The shared hard deadline stays decisive. Unspent work capacity
within one suite can absorb variation between its families. No group can
obtain a fresh allowance.

| Suite | Groups in inventory order | Observed method s | Shares of 180 s | Shares of 144 s target, approximate |
|---|---|---|---|---|
| Dev console | Control, CRT, I/O | 56.465, 81.258, 41.801 | 57, 81, 42 | 45.3, 65.2, 33.5 |
| Sanitize executable | Publication, execution, lifecycle, saved, entry | 20.942, 52.172, 42.196, 39.642, 6.045 | 24, 58, 47, 44, 7 | 18.7, 46.7, 37.7, 35.5, 5.4 |

Dev CRT already exceeds its share and both suites miss the total target.
As a sensitivity check only, allow 1 s per external group for startup and
settlement, then divide by 0.8 and round each up. Current demand would
be 72 + 103 + 54 = 229 s and 28 + 67 + 54 + 51 + 9 = 209 s. At 25% growth
in all method costs this model gives 286 and 260 s. The 1 s allowance is
illustrative and cannot guarantee cleanup. These figures show infeasibility
under that assumption. They do not request new limits. Do not transfer
weights to unmeasured presets.

[CI.5](../../compilation-validation/ci5/README.md) had reviewed disjoint
groups, explicit ordered observations and a feasible 75 + 55 + 50 s
budget under one lock. Here the measured demand already leaves inadequate
reserve. Retain that reconciliation principle. First measure whether
reducing simultaneous launch pressure can recover margin without consuming
the host job. Require ordinary worker settings 3/2/1, the existing build
limit, untouched process locks and no overlapping exclusive allocations.
Review scheduling for console, executable, stack, image and the process
groups together. Measure companion delay and queued time as well as target
duration. Keep the 55/65/40 minute jobs. Reject a local improvement that
moves a deadline failure elsewhere.

### Interruption and growth

CTest controls the test process. The script owns its direct subprocesses.
Before any scheduling change, define who can prove cleanup after a script
is interrupted. An owner must reserve before dispatch, latch failure, stop
new dispatch, retain partial output, confirm direct consumption and any
required descendant retirement, then explicitly release or quarantine.
CTest resource lock release alone is insufficient. Preserve exclusive
waiting. No parallel waiter, PID inference, background retry or use of
the differential owner's receipt to settle a different driver.

For each proposed capability, review incremental publication, execution,
lift, contract, failure and reference counts against measured path costs.
Report both the target and hard-budget gaps, including constrained
companions. Refresh estimates with independent full-work observations.
If headroom cannot be demonstrated, defer admission and return the
workload/host capacity decision to maintainers. Avoid ad hoc timeout
increases. This architecture makes the growth decision explicit. Its
performance benefit is unproven.
