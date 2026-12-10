# BUILD.0d.1 — Focused native measurement proposal

**Executed once after section 8 authorization.** The [completed report](profile-48532833683.md)
records all six attempts, the two ordinary CI failures and the remaining
acceptance requirements. The original proposal below is preserved as written.

## Proposal at the time of submission

**Status: NOT AUTHORIZED; NOT DISPATCHED.** BUILD.0d.1 section 8 requires
explicit maintainer authorization before this dedicated native experiment.
Publication of this proposal does not authorize its execution. No runner has
been allocated for it; its actual consumption is zero runner-minutes.

This proposal extends the existing BUILD.0d investigation. It adds no workflow,
qualification ledger, permanent CI instrumentation, source correction or test
selection. The [native qualification addendum](native-qualification-addendum.md)
records the ordinary run and its independent qualification blockers.

## Question and reason for measuring

Ordinary [Forge CI run 48457315159, attempt 1](https://github.com/RecastIR/forge/actions/runs/48457315159)
completed with a failure. Both summaries executed all 257 tests with no skips:

| Configuration | Exact CTest summary duration | Remaining 30-second watchdog budget |
| --- | ---: | ---: |
| Dev | 26.7358 s | 3.2642 s |
| Sanitize | 13.8613 s | 16.1387 s |

The descriptive median of these two complete observations is 20.29855 seconds,
with one observation per configuration. Both engineering targets are missed:
the observed median exceeds 15 seconds and the Dev sample exceeds 20 seconds.
Dev's near-watchdog execution establishes **Outcome C**. Sanitize's faster
sample does not provide headroom for Dev or demonstrate sustained reliability.

The unresolved question is:

> On a matched native macOS ARM64 host, which complete-summary phases account
> for the remaining elapsed time: immutable fixture preparation, fresh historical
> validation and Git child execution, evidence parsing and hashing, nested process
> control startup and synchronization, or temporary-directory retirement? How do
> those phases differ between the original baseline and reviewed BUILD.0d source?

The existing ordinary receipts contain whole-summary durations and a
25-second Dev traceback in an `await_ready` call. Execution continued and all
summary tests passed. That snapshot does not establish a lifecycle hang or
identify the cost of preceding work. Retained Linux phase measurements and 581
candidate Git launch attempts do not identify the dominant native cost.

This experiment diagnoses summary performance only. The separate nested
runtime-only `runtime_contract` failure inside Dev's `build_config` remains an
independent merge blocker. Faster summary timings cannot resolve that failure,
restore missing Dev producer evidence or establish aggregate qualification.
Investigation and qualification of that failure are outside this proposal and
its runner-minute budget.

## Frozen source and observer identities

| Role | Exact Git revision |
| --- | --- |
| Before BUILD.0d | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` |
| Reviewed BUILD.0d candidate | `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` |
| Tested ordinary merge | `8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67` |

The candidate and tested merge have the identical tree
`ba7842a345c5ddaa433f72aac93ca5a3b4954aef`. The two measurement checkouts must
remain at their named revisions, with distinct Git storage and no shared mutable
objects, refs, hardlinks or alternates. Prepare them under the existing build
temporary root. Retain the applicable historical objects and archive inputs;
missing objects must fail explicitly.

Run the **same outer reviewed profiler and ownership implementation** from
`fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` against both checkouts, using its
existing `--repository` option. Keep each checkout's tested source unchanged.

| Reviewed observer file | SHA-256 |
| --- | --- |
| `tests/benchmarks/compilation/profile_validation.py` | `0472f78cac24bcce47a29b8561558b728c83f0d5aade1baf8c6b69b15c22891d` |
| `tests/benchmarks/compilation/profile_ownership.py` | `c091dd68b79e2393e2db982030f1ab6426fc011927bcb87067abe38961718cdc` |

The expected inventories differ deliberately:

| Source | Required summary tests | Ordered test-ID SHA-256 |
| --- | ---: | --- |
| Before BUILD.0d | 250 | `fce764b258c18a11b7093efd1538a05b744c099a712f032c909ad1dcc7a4c001` |
| Reviewed BUILD.0d | 257 | `a00eb4c5a2bb037e60bdb7d7e8a615b5d4afa92222b38ae5f386e0c314874cc3` |

The digest convention is UTF-8 test IDs in execution order, one per line,
including the final LF. The original 250 remain an ordered subsequence of the
candidate. All seven added controls stay enabled. This is a comparison of the
complete required suites, whose different inventories limit direct speedup
attribution. No new correction is included. A future corrected candidate needs
its own frozen identity and applicable before/after assessment.

## Required native environment

Use one production-contract `macos-26` ARM64 allocation matching the inspected
ordinary run:

| Property | Required observed value |
| --- | --- |
| Architecture / reported resources | ARM64; 3 CPUs; 7,516,192,768 bytes RAM (7 GiB) |
| OS / build | macOS 26.7.2 / 25G332 |
| Runner image / version | `macos26` / `20261130.0538.1` |
| Python | 3.12.10 |
| Git | 2.56.1 |
| Host profile | `macos-arm64-appleclang`; toolchain `baseline` |
| Host profile SHA-256 | `4bb7b81b8e622b16bdf6af8ff1ffba435447586a212464ff6502bc3c300efc76` |
| Toolchain context | Apple clang 21.0.0; Xcode 26.6 build 17F113; SDK 26.5 build 25F70; CMake 4.5.1 |

Record the actual runner ID, all environment values and source identities before
starting attempts. If the hosted image or required tooling has changed, preserve
the mismatch and stop this matched-environment campaign; do not silently consume
the budget on a different environment or request an automatic replacement.

Provision only the environment needed for the existing Python summary. It does
not require rebuilding Forge or repeating Dev and Sanitize C++ pipelines. The
Python suite itself is not sanitizer-instrumented. Keep unrelated local tests
and builds off the measurement runner. Each invocation uses a fresh Python
process and private synthetic repositories. Filesystem caches remain
uncontrolled; source inventory hashing may warm inputs.

## Six planned complete-suite attempts

Use passive profiling only. The initial proposal contains **six attempts**,
three per revision, in the following fixed paired order:

| Sequence | Source | New output directory suffix |
| ---: | --- | --- |
| 1 | Before BUILD.0d | `01-before` |
| 2 | Reviewed BUILD.0d | `02-reviewed` |
| 3 | Reviewed BUILD.0d | `03-reviewed` |
| 4 | Before BUILD.0d | `04-before` |
| 5 | Before BUILD.0d | `05-before` |
| 6 | Reviewed BUILD.0d | `06-reviewed` |

The order alternates the first revision within each pair. These are planned
observations, not retries of failed attempts. Every attempt runs the full
summary suite. A failure or timeout remains a failed or censored observation;
it is never replaced by an additional attempt. There is no cProfile attempt in
this initial proposal: Dev already has limited watchdog headroom, and the
retained investigation establishes that tracing adds substantial overhead.

After authorization and environment preparation, use this existing command
template once for each row. Set `FORGE_PROFILE_REPOSITORY` to the row's exact
checkout and `FORGE_PROFILE_OUTPUT` to its unique, previously nonexistent
directory beneath a new campaign directory in the build temporary root.
`FORGE_PROFILE_TOOL_ROOT` always names the reviewed candidate checkout;
`FORGE_PROFILE_PYTHON` names the pinned Python 3.12.10 executable.

```sh
"$FORGE_PROFILE_PYTHON" -B \
  "$FORGE_PROFILE_TOOL_ROOT/tests/benchmarks/compilation/profile_validation.py" \
  --repository "$FORGE_PROFILE_REPOSITORY" \
  --suite summary \
  --repetitions 1 \
  --timeout 30 \
  --condition 'BUILD.0d.1 matched native host; fresh process; serial campaign; filesystem caches uncontrolled' \
  --output "$FORGE_PROFILE_OUTPUT"
```

Preserve each command, sequence number, exit status and output directory. The
profiler already observes collection, loaded/executed IDs, test and class phases,
own and reaped-child CPU, operation counts, subprocess launch attempts and
worker/root cleanup. It does not time individual Git invocations. Nested timing
records overlap and must not be added to their enclosing totals.

## Resource and process limits

The requested maximum is **one macOS allocation and 15 runner-minutes total**,
including provisioning, checkout preparation, identity checks, execution,
cleanup and evidence publication. Schedule it only after explicit section 8
approval and while respecting BUILD's existing macOS allocation priority.

Keep the existing 30-second observation bound and existing process owners.
`AttemptOwner` retains its one-second cleanup bound; worker ownership, child
reaping, signal order, Darwin group checks and FIFO retirement are unchanged.
Process creation and pre/post input-identity hashing are outside the observation
bound, so 31 seconds is not a hard end-to-end bound for an attempt.

Stop admitting new attempts at **12 elapsed allocation minutes**, reserving the
remaining three minutes for owner settlement, receipt finalization and upload.
Apply the 15-minute cap to the whole allocation. Preserve partial results if
setup or execution consumes the budget. Stop immediately on failed or uncertain
cleanup, changed/unreadable source identity or an environment mismatch. Record
any unstarted planned rows explicitly. Do not increase timeouts, allocate a
second runner or add automatic retries.

Report actual setup/identity, attempt, cleanup and upload durations separately,
along with job start/end timestamps and actual attempt counts. These diagnostic
costs remain separate from ordinary publication and qualification workflow costs.

## Expected decisions and limits

| Observed native cost | Decision supported |
| --- | --- |
| Class preparation dominates | Assess reuse of immutable input preparation while keeping fresh validation, historical replay and independent mutation controls. |
| Historical-query test bodies and child execution dominate | Inspect unnecessary callers and repeated fixture work before changing the shared identity owner; retain its documented path and missing-object semantics. |
| Evidence-processing bodies dominate own CPU | Identify repeated parsing, hashing or copying whose input preparation can be reused without reusing validation outcomes. |
| Temporary-directory cleanup dominates | Investigate redundant materialization and retirement while preserving complete ownership and cleanup. |
| Nested process controls dominate startup/readiness | Separate required synchronization and intentional timeout work from measured avoidable startup work; keep all lifecycle assertions and bounds. |
| Cost remains broad or inconsistent | Preserve the unresolved native cause; propose any further discriminating measurement separately for authorization. |

The phase/CPU observations can localize work but cannot by themselves prove
filesystem latency or physical-host contention. A high Git launch count alone
does not justify identity batching. No successful validation result may be
cached across independent invocations.

These six observations are a bounded investigation, not a statistically
meaningful timeout-frequency sample. Their guarded worker topology and passive
instrumentation differ from ordinary CTest. They cannot replace ordinary
native qualification or silently redefine the 15-second median and
less-than-20-second sample targets. Compare completed observations separately
from censored attempts, retaining both. Do not infer a timeout probability,
reliable tail latency or elimination of hosted variability.

## Raw retention and completion of this proposal

Retain every planned and actual observation through the existing BUILD.0d
archive and checksum mechanism:

- Exact run, attempt, job and runner metadata; environment probes; command order
  and timestamps; allocated time and actual local resource receipts.
- Frozen before/after source identities, profiler and ownership hashes, archive
  inventories and the profiler's pre/post input-identity records.
- Every `report.json`, `attempt.json`, available `metrics.json`, stdout and
  stderr, including failures, tracebacks, timeouts and incomplete metrics.
- Loaded and executed inventories, all test outcomes and skips, operation and
  launch counts, phase/CPU measurements, and worker/root cleanup results.
- Reasons for any planned attempt that was not started, plus preservation or
  upload failures without substituting successful-looking reports.
- Original artifact identities and exact downloaded ZIP/member hashes, followed
  by an additive retained bundle and manifest under this BUILD.0d directory.

Preserve existing historical archives and outcomes unchanged. Do not add these
diagnostic records to the compilation qualification ledger. The result should
identify a justified next correction or state precisely what remains unknown.
Performance acceptance and the separate `runtime_contract` qualification
blocker remain open until their applicable requirements are satisfied.
