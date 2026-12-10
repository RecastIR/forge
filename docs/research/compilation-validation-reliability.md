# Compilation validation reliability (BUILD.0c / BUILD.0c.1 / BUILD.0d)

The [BUILD.0d follow-up](compilation-validation/build0d/README.md) retains the
later INT.1b/INT.2a watchdog receipts, the unchanged 250-case baseline, bounded
before/after measurements and the correction to repeated test-fixture work.
It preserves the earlier contracts below and keeps native acceptance explicit.

BUILD.0c investigates the `compilation_scalability_summary` CTest watchdog at
baseline `7cfd438fa77baa7feff14261b03a206b8738ffe5`, including merged PR #76.
The test validates retained compilation measurements and exercises negative
controls. It does not run a compiler scalability experiment. Its duration is
not a measurement of Forge compilation performance.

BUILD.0c.1 closes the profiler ownership findings on PR #78. Its ownership
contract, new schema and qualification record are described below. Earlier
measurements retain their original implementation identities and outcomes;
they do not establish the new cleanup requirements.

## Baseline and responsibilities

The CTest command is
`python3 -B tests/benchmarks/compilation/test_summary.py`. Its existing
30-second timeout covers 157 unittest cases from six modules: summary/capture
verification, experiment inventory, raw observations, source/provenance
contracts, execution-ledger reconciliation, and calibration evidence.
Capture-verifier tests create isolated Git repositories. Ledger controls
reconstruct all four retained captures before mutating their reconciled
observations. No native compiler, translated program, network lookup, or
process-table scan is part of this entry.

The separate required `quality-linux` step runs
`test_historical_evidence.py` against full history, including the four exact
producer commits fetched explicitly after the BUILD.0 squash merge. It verifies
the complete archives and the coherently reduced-inventory negative control.
This historical authentication is distinct from the hermetic ledger controls.

[Historical hosted observations](compilation-validation/hosted-baseline.json)
retain successful, timed-out, skipped, and unprovisioned attempts. The selected
macOS observations use `macos-26-arm64` image `20261130.0538.1`, macOS 26.7.2,
Python 3.12.10, three CPUs and 7 GiB RAM. Successful summary executions took
16.50–28.25 seconds; several Debug and sanitizer executions reached the
30-second deadline. Those timeouts are censored observations, not completed
runtimes or a measured failure rate. On one unchanged revision, a Debug timeout
was followed by a 21.32-second success in a separate attempt.

Debug CTest uses three workers and sanitizer CTest two. Logs show the summary
overlapping `build_config` or `runtime_memory_qualification`. This establishes
concurrent work, but does not isolate its contribution to the slowdown.
The Python validator is not ASan/UBSan-instrumented in the sanitizer preset;
that job's native tests and its scheduling environment differ.

## Measured work and correction

The initial local cProfile run executed all 157 tests in 12.402 seconds
(12.552 seconds including startup), with profiling overhead. It observed
1,263 subprocess calls, including 1,157 calls through `History._git`, 576
commit resolutions and 355 scalar historical source reads. These are counts
for the complete mutation suite, including test repository setup and
applicability controls, not for one archive.

The same sources were read in `verify.historical` and again in
`contracts.resolve_contract`. Every scalar read first resolved its commit;
diagnostic and workflow bytes were also reread within one contract binding.
This redundant process creation adds work to every fixture and is particularly
exposed to hosted process-launch and scheduling variability.

The [retained function profiles](compilation-validation/local/baseline-profile.json)
rank the original cost centers below. These are cumulative, overlapping
times, including cProfile overhead; they must not be summed.

| Original cost center | Calls | Cumulative seconds | Interpretation |
| --- | ---: | ---: | --- |
| Four-capture ledger fixture reconstruction | 1 class setup | 5.385 | Reads/extracts archives and invokes real summary consumers before ledger mutations |
| Summary validation and aggregation | 23 | 4.899 | Includes the four historical captures and smaller negative controls |
| Subprocess execution | 1,263 | 2.556 | Git setup, historical identity/source access and applicability checks |
| Deep copying | 1,746,048 including recursive calls | 2.192 | Isolates mutable test observations; not a production validation cache |
| JSON decoding | 3,882 | 0.779 | Retained manifests, receipts, raw observations and derived reports |

The Git commands are `rev-parse`, `cat-file`, `merge-base`, and `diff`, plus
`init`, `add`, and `commit` in disposable test repositories. Required full
history is fetched during CI setup, outside the validator. The validator
itself performs no Git fetch or full-repository scan. Summary/capture reports
and profiler reports are written outside the immutable capture trees.

`History.read_many` now resolves the revision once and requests all distinct
source paths through one `git cat-file --batch` process. It validates the
complete length-delimited response, blob types and object content identities
before returning an immutable mapping. `resolve_contract` owns that snapshot
for one call, compares every declared and reviewed digest, and selects the
same historical producer, compiler, diagnostic and workflow contracts.
The verifier retains its required-producer and path/digest-shape guards.

Applicability checks also resolve an exact commit's path with
`REV^{commit}:PATH` in one operation. Failure still checks whether the commit
itself is missing, and movable names retain their explicit resolution step.
The commit-type peel rejects a tree or blob identity used as a revision.

There is no persistent cache, saved acceptance result, or file-path/mtime
cache. A subsequent call reads the repository again. Captures, receipts,
inventories, raw streams, calibration records and artifacts continue to be
read and validated by their existing consumers. Missing or modified evidence
cannot be accepted because an earlier call succeeded.

## Repeated local measurements

The [comparison ledger](compilation-validation/local/comparison.json) links
every original per-attempt report and log. Measurements use Linux x86_64,
Python 3.12.16 and nine available CPUs. Inputs are warmed by inventory hashing;
fresh Python processes do not establish cold filesystem caches. No cache
eviction was attempted on the shared host. The profiler separates inventory
setup, child instrumentation setup, measured suite execution and process
wall time. It checks source/input/profiler identities before and after each
attempt; endpoint checks cannot detect an edit reverted between them.

The apples-to-apples comparison uses the original 157 cases on baseline
`7cfd438` and corrected commit `79457ee`. Commit `f05ce2b` registers all 27 new
controls, for 184 required cases. All three groups use the same profiler
source identity and retain each attempt. Earlier exploratory groups remain
alongside them with their original profiler/source identities; they are not
substituted into the comparison table.

The [source bundle](compilation-validation/local-implementation.bundle) and
[identity record](compilation-validation/source-bundle.json) preserve these
exact local commits. Command-line push credentials were unavailable, so
publication uses the connected GitHub app, whose commit metadata differs.
The observations still name their original source identities. To reproduce
those measured trees from a checkout containing the prerequisite `7cfd438`:

```sh
git bundle verify docs/research/compilation-validation/local-implementation.bundle
git fetch docs/research/compilation-validation/local-implementation.bundle \
  refs/heads/fix/build-0c-validation-budgets:refs/forensics/build-0c-local
git worktree add --detach build/tmp/build-0c-measured f05ce2b
```

For the original paired comparison, use the profiler from that `f05ce2b`
worktree with `--repository` pointing at the selected baseline or corrected
checkout. This preserves the frozen profiler identity used for those records.
The initial published implementation matched the recorded corrected source
hashes. The later macOS repository-alias correction is documented below; it
changes the profiler and adds one regression test. Reproduce the later
185-test observations using implementation `98458fa2` and its profiler.
The original measurements retain their original source identities and are
not relabeled as measurements of that correction.

| Measurement | Original 157 cases | Corrected, same 157 cases | Corrected, all 184 cases |
| --- | ---: | ---: | ---: |
| Suite wall seconds, each repetition | 6.980 / 7.494 / 7.824 | 6.261 / 5.706 / 6.008 | 10.380 / 8.454 / 9.898 |
| Median suite wall seconds | 7.494 | 6.008 | 9.898 |
| Observed Git launches per attempt | 1,263 | 500 | 690 |
| Observed total launches per attempt | 1,263 | 500 | 697 |
| Median user CPU seconds, self + waited children | 6.255 | 5.138 | 7.438 |
| Median system CPU seconds, self + waited children | 1.261 | 0.923 | 1.524 |
| Maximum validator-process RSS, MiB | 100.33 | 101.37 | 101.23 |

For unchanged coverage, Git launch work falls **60.4%** and the observed
median wall time falls **19.8%**. The expanded suite adds real Git-corruption,
deadline, report-publication and measurement-tool controls; it is not faster
than the old smaller suite in the idle-host samples. Its 45.4% reduction in
Git launches is a deterministic work reduction, not a promised percentage
reduction in hosted wall time. RSS is essentially unchanged; no memory saving
is claimed. Audit counts cover launch attempts made by the measured Python
process, not every descendant of the new profiling-test workers. RSS values
are process high-water observations, not simultaneous process-tree peaks.

The exact retained archive inventory is unchanged: four ZIPs, **8,352,789
compressed bytes**, **3,087 retained members**, and **81,338,106 uncompressed
bytes**. These are input inventory sizes, not filesystem read-volume counters.
For the original 157 cases, both implementations perform 23 summaries, 807
row validations, 830 raw-run validations, 49 calibration validations and 45
ledger reconciliations. Contract resolutions increase from 96 to 97 because
one producer-identity rejection now occurs inside contract resolution rather
than in a duplicate earlier read. None of those semantic checks is omitted
to obtain the process-count reduction.

The separate full-history suite has two test methods, each with multiple
capture/mutation observations. Three baseline runs took 6.435 / 7.043 / 7.229
seconds; corrected runs took 6.106 / 6.266 / 5.920 seconds. Its Git count falls
from **381 to 39**, with all four outcomes preserved. This is distinct from
the summary CTest and from hosted native configuration timing.

### Controlled contention

The [control ledger](compilation-validation/local/contention-control.json)
and [exact driver text](compilation-validation/local/controlled-contention-driver.txt)
record one busy-loop competitor and the validator pinned to the same Linux
CPU. The driver owns, terminates and reaps the competitor. This is a bounded
synthetic CPU-contention experiment, not a simulation of hosted macOS.

| Suite | Repeated wall seconds | Maximum | Margin below 30 seconds |
| --- | --- | ---: | ---: |
| Original 157 cases | 16.074 / 16.631 / 15.744 | 16.631 | 13.369 s |
| Corrected 184 cases | 15.783 / 16.274 / 15.637 | 16.274 | 13.726 s |

All planned attempts completed; no attempt was retried or discarded. The
expanded corrected suite fits the existing watchdog under this local load,
but only corrected hosted observations can establish its macOS margin.

### Measurements after the macOS alias correction

The corrected profiler and additional alias control were measured at published
implementation `98458fa2c43e904f24eff8f9e3b9e553714c6fe0`. The
[ordinary runs](compilation-validation/local/corrected-alias-full/report.json)
and [controlled-contention runs](compilation-validation/local/corrected-alias-contention/report.json)
each retain three fresh-process attempts with all 185 tests executed and no
skips. These later observations use their separately recorded profiler identity;
the earlier 184-test records remain unchanged. Their lower observed times are
not attributed to the path-canonicalization fix.

| Final 185-test suite | Ordinary local load | One owned CPU competitor |
| --- | ---: | ---: |
| Suite wall seconds, each repetition | 7.263 / 7.253 / 7.267 | 14.341 / 14.589 / 14.656 |
| Median suite wall seconds | 7.263 | 14.589 |
| Observed Git / total direct launches | 690 / 697 | 690 / 697 |
| Median user CPU seconds, self + waited children | 5.288 | 5.723 |
| Median system CPU seconds, self + waited children | 1.361 | 1.212 |
| Maximum validator-process RSS, MiB | 101.30 | 101.35 |

The [final contention control ledger](compilation-validation/local/contention-alias-control.json)
and [driver text](compilation-validation/local/controlled-alias-contention-driver.txt)
record the same one-CPU, one-competitor arrangement and successful cleanup.
The slowest final contended sample leaves 15.344 seconds below the existing
30-second watchdog on this Linux host. It remains a synthetic local condition,
not an estimate of hosted macOS margin.

### Output equivalence and negative controls

The retained [baseline](compilation-validation/local/baseline-output-identities.json)
and [corrected](compilation-validation/local/corrected-output-identities.json)
output fingerprints are identical for all four captures after excluding only
the summary/verification producer identity hashes. This compares the complete
summary and verification documents, including numerical aggregates,
scenarios, inventory, calibration and historical qualifications. It does not
normalize validation errors or measurement data. The
[comparison script](compilation-validation/local/compare_outputs.py) is retained.

Canonical `2eeb9eb` and final observer `a36f45f` remain passed; historical
observer failures `177c453` and `673631e` remain failed. Every capture still
accounts for 42 workloads, 188 configured cells and 24 calibration cells.

The 15 source/deadline controls cover constant-query growth, immutable bytes,
moved refs, other repositories/revisions, missing objects after success,
wrong object types, incomplete/malformed batch responses, path injection,
real subprocess expiry, changed evidence after source loading, stale success
reports and partial publication. The initial twelve profiler controls cover incomplete, failed, skipped,
timed-out and changed-input measurements. A thirteenth now covers repository
path aliases and escaping source symlinks, after the first hosted attempt
exposed the macOS alias failure below. All 28 new controls run through the
existing required summary entry, now 185 tests; the original 157 tests remain.

Validation completed locally:

- Initial corrected summary entry: 184 tests, three ordinary and three
  contended runs. After the hosted alias correction, all 185 tests also passed
  locally in three ordinary and three controlled-contention repetitions,
  including all thirteen focused profiler controls.
- Compilation harness: 20 tests passed.
- Live observer: three tests passed on Linux.
- Historical BUILD replay: two test methods passed in each of three runs,
  including all four archives and the coherent reduced-inventory mutation.
- Shared historical-evidence mechanism/RTP controls: 21 tests passed after
  fetching their recorded PR-only revisions.
- Regression-gate coverage controls: 47 tests passed.
- `git diff --check`: passed.
- `make format-check`: could not run because this environment has no CMake.
- `make lint`: could not run because its configured lint environment is not
  provisioned. Production C++ is unchanged; these required checks still run
  in ordinary CI.

## Execution budgets and ownership

| Responsibility | Budget or invariant | Failure behavior |
| --- | --- | --- |
| Semantic validation | Every existing evidence, inventory, source, workflow, ledger and aggregation check remains required | Invalid evidence fails; absent history remains incomplete |
| Source binding complexity | One commit resolution and one batch object read per source snapshot, independent of the number of source paths | Missing, malformed or partial batch output produces no partial mapping |
| Individual BUILD Git operation | Five seconds, including fixture Git commands | A deadline is an explicit failure or incomplete-history result; no retry |
| Summary CTest watchdog | Existing 30 seconds | CTest fails the required native stage on timeout |
| Historical replay | Existing required Linux quality stage; local profiling uses an explicit outer watchdog | Missing history is never skipped or replaced with current files |
| Source snapshot memory | Proportional to the selected source bytes; mapping and bytes belong to one caller invocation | No retained cache or accumulation across captures |
| Compilation resource/performance observations | Unchanged historical experiment configuration and validation contracts | Validator wall time does not redefine compiler scalability guarantees |

The Git timeout is optional in the shared `History` mechanism, preserving
existing callers outside BUILD. BUILD callers supply the explicit five-second
bound. `subprocess.run` owns and reaps its Git child, including timeout paths.
The batch result is published only after every requested object is checked;
the verification CLI retains atomic report replacement. A failure report is
not a successful or partially verified capture.

No test is moved to an optional workflow or removed from an authoritative
gate. The summary keeps the ledger reconstruction: it provides hermetic
reconciliation controls on native hosts, while the separate Linux replay
authenticates full historical source identity. Eliminating repeated Git work
does not require changing `tests/CMakeLists.txt`, its ordinary observation
contracts, test scheduling, or native runner assignments.

## Hosted qualification budget

Declared before publishing the implementation: **zero dedicated experiment
runner-minutes**. Reuse the ordinary PR CI run, its Debug/sanitizer CTest
results, the Linux historical replay, and the required regression gate.
The existing relevant job watchdogs are 55 minutes for Debug, 65 minutes for
sanitizer, 40 minutes for combined presets/quality, and 35 minutes for Linux
quality; these are job limits, not extra research allocations.

Do not launch repeated full matrices solely for timing or automatically retry
a deadline failure. Keep each attempt and its exact head, runner, result and
limitations. Ordinary native timing artifacts already retain
`required-tests.xml`, `stages.tsv`, `inventory.json` and `producer.json`.

### First ordinary hosted attempt: retained failure

[Run 48127198432, attempt 1](https://github.com/RecastIR/forge/actions/runs/48127198432)
tested implementation head `44fef3185161e31289a745cabb04d2c2e4352786`.
The [attempt ledger](compilation-validation/hosted-first-attempt.json) retains
job identities, runner details, exact log excerpts and incomplete observations.
The [original sanitizer timing artifact](compilation-validation/hosted-first-sanitize-timings.zip)
retains `required-tests.xml` and `stages.tsv` with its recorded artifact digest.
The [settled first-run statuses](compilation-validation/hosted-first-final-status.json)
separately retain the later cancellation and gate outcomes without overwriting
the original failed observation.

| Required observation | Observed outcome |
| --- | --- |
| Linux quality, job `147693309298` | Passed; historical BUILD replay: 2 methods in 4.839 s; whole-tree formatting: 3.82 s |
| macOS sanitizer, job `147695329478` | Failed; summary completed in 24.357 s, with 184 tests in 24.095 s and one profiler-inventory error |
| macOS Debug and presets/quality | Queued in the original snapshot, then cancelled without runners after the source correction; no validator timing obtained |
| Required regression gate | Failed reconciliation of the failed/incomplete attempt |

The sanitizer runner used `macos-26-arm64`, image `20261130.0538.1`, macOS
26.7.2 and Python 3.12.10. Its other 60 CTest entries passed; none were skipped.
The native stages recorded 8.4 s configuration, 140.3 s build and 987.4 s CTest
execution. These whole-stage times are distinct from the summary duration.
The failed native stage prevented the subsequent producer/inventory recording
step, so this attempt does not claim those missing records or passing native
qualification. Linux static analysis was not selected by the existing ownership
rules; applicable macOS quality validation was still outstanding.

The error was caused by comparing a resolved source path with an unresolved
repository root: macOS temporary directories can use the `/var` alias of
`/private/var`. The profiler now canonicalizes its repository root before
checking containment. A regression test reproduces an aliased root on Linux
and macOS, verifies equal inventories, and still rejects a source symlink
escaping the canonical repository. The failed 24.357-second observation is
retained as a failure, not converted into a pass or replaced by a retry.

The existing watchdog and required CTest registration remain unchanged. In the
retained corrected local profile, profiler self-tests contributed about 1.35 s;
splitting them would make only a modest difference and could add concurrent
work under CTest. Any registration or timeout change also requires the existing
ordinary observation-contract transition because those contracts bind the
complete CMake test file. The narrow path correction does not need that
transition and keeps all controls required.

### Alias-corrected implementation: retained allocation checkpoints

[Run 48134620428, attempt 1](https://github.com/RecastIR/forge/actions/runs/48134620428)
tests implementation `98458fa2c43e904f24eff8f9e3b9e553714c6fe0`, including the
alias correction and all 185 required summary tests. This is a source correction
following a retained failure. This investigation did not request a manual rerun.

The [allocation checkpoint](compilation-validation/hosted-alias-allocation-checkpoint.json)
retains timestamped incomplete observations. Linux quality job `147719828357`
passed: historical BUILD replay ran two methods in 4.821 s and whole-tree
formatting completed in 3.07 s. In that checkpoint, macOS Debug job
`147722698944`, sanitizer job `147722698920` and presets job `147720622644`
had no assigned runners or executed steps. At 2026-12-08 19:39:42 UTC,
Debug and sanitizer had waited 46 minutes 42 seconds; presets had waited
49 minutes 43 seconds. No native timing artifact existed. Queued time is not
validator time, and the queue alone does not identify the capacity cause.
This is an environmental qualification block, not a passing native result.

At that checkpoint, corrected hosted Debug, sanitizer, macOS quality and the
required regression gate still lacked valid outcomes. The
[PR report](https://github.com/RecastIR/forge/pull/78) records each run/head/result;
the local results do not substitute for hosted qualification. The evidence
checkpoint was published separately while these jobs were queued, so recording
that research did not cancel or restart their allocation wait.

The [BUILD.0c.1 pre-mutation snapshot](compilation-validation/hosted-build-0c1-pre-mutation.json)
retains the later status at 2026-12-08 20:29:05 UTC, before the ownership
correction. Presets job `147720622644` was cancelled at 20:23:08 UTC and
Debug job `147722698944` at 20:26:08 UTC, both without a runner or executed
steps. Sanitizer job `147722698920` remained queued without a runner; no
native timing artifacts or regression-gate execution were available. The
accessible evidence does not identify the cancellation cause. No cancellation
or rerun was requested as part of this investigation.

The [retained complete Linux log](compilation-validation/hosted-build-0c1-quality-linux.json)
also establishes that the successful Linux job actually checked out PR merge
commit `6de38146213b2d91a89236c2bf488d6367707ef6`, tree
`404111dbebf71ecc9f5b84df795b304506fb7072`, with parents
`f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5` and `98458fa2c43e904f24eff8f9e3b9e553714c6fe0`.
The workflow head and actual checkout are retained separately. This supplements
the older record without changing its reported result or identity.

The [pre-publication checkpoint](compilation-validation/hosted-build-0c1-pre-publication.json)
records that attempt 1 had completed with failure by 2026-12-08 21:02:06 UTC.
Sanitizer job `147722698920` was cancelled at 20:44:01 UTC, also without
allocation. Regression gate `147799399343` failed at 20:44:16 UTC on absent
native and analysis evidence. Its [original coverage artifact](compilation-validation/hosted-build-0c1-prior-gate-a1.zip)
is retained, with SHA256
`0b05faf783e52a9f858170fa3d29904ba34a5f4aaf4ba5fd4df00d4e2c68f5b6`.
Debug and Release each contain zero executions and 82 missing-evidence error
rows; these are not observed native test failures. Both required qualification
claims remain unavailable. The gate's actual checkout is the same `6de38146`
merge as the Linux job. At that read, no native execution remained to wait for
before publishing the ownership correction.

The [later attempt-2 checkpoint](compilation-validation/hosted-build-0c1-prior-attempt2.json)
records an externally started rerun of the same old `98458fa2` source. The run
metadata identifies `ziflex` as the triggering account and 21:24:40 UTC as the
attempt start. This investigation did not initiate that rerun. At the bounded
read on 2026-12-08 at 21:34:35 UTC, Debug job `147826920898`, sanitizer job
`147826921147` and presets job `147826921153` were queued, with no assigned
runners or executed steps. No new native artifact or attempt-2 regression-gate
result was available.

Linux job `147827024673` is listed as successful under attempt 2, but its
execution timestamps and complete returned log still identify the original
18:48–18:49 UTC attempt-1 execution at merge `6de38146`. The log is byte-for-byte
identical to the already retained Linux log. Its 4.821-second historical replay
and 3.07-second format check are carried outcomes, not new repetitions. All nine
listed artifacts also retain their attempt-1 identities and creation times.
The new record preserves the raw run and attempt-specific job metadata and
references the complete existing log without duplicating it. Neither these
carried outcomes nor queued old-source jobs qualify final implementation
`49a46b2a25497f4a40cf44a4d8ae370282726186`.

## BUILD.0c.1: profiler ownership correction

### Finding and actual process hierarchy

The reviewed profiler at `98458fa2c43e904f24eff8f9e3b9e553714c6fe0`
created a new session in every `run_attempt()`. During an instrumented summary,
the outer worker executes profiler tests that call `run_attempt()` again.
Those nested workers therefore escaped the outer process group. Killing the
outer group and reaping its direct child did not retire them. Normal direct
worker exit also supplied no descendant-retirement evidence, and an unexpected
exception after process creation bypassed the former timeout-only cleanup.

| Execution path | Ownership after the correction |
| --- | --- |
| Ordinary, uninstrumented summary | Each profiler fixture creates and owns its own root worker group |
| Instrumented summary or historical replay | The profiler controller owns one root worker group |
| Nested profiler tests | Nested workers inherit the root group and identify the same root owner |
| Git and other supported subprocesses | The immediate Python worker tracks their direct Popen handles; they remain in the inherited group |
| Identity and inventory setup | Runs in the controller outside measured suite time; identity Git reads retain their five-second timeout |
| cProfile | Adds instrumentation overhead but does not change process topology |

The retained [old-source negative control](compilation-validation/local/build-0c1-negative-control/README.md)
synchronizes on nested-worker readiness before expiring the outer deadline.
After the old `run_attempt()` returned `timeout` and reaped its direct worker,
the escaped nested worker answered a new pipe ping. This proves active
survival rather than merely a zombie or an uncertain PID probe. The
reproduction explicitly retired its owned processes afterwards. Its
Linux-only disposable subreaper belongs to that diagnostic fixture, not to
the profiler implementation or its runtime requirements.

### Owner, borrowers and retirement

[`profile_ownership.py`](../../tests/benchmarks/compilation/profile_ownership.py)
owns the process and lifecycle-descriptor lifetime for each attempt. The
profiler borrows that owner while observing execution and calls its idempotent
cleanup path in `finally`, including normal completion, timeout and unexpected
observer exceptions. Logs remain regular files and cannot keep an observer
waiting for a descendant's stdout pipe to close.

One outer attempt is the sole owner of a process group. The inherited owner
identifier and group are checked when a worker starts and when it launches
children. Nested attempts inherit the group; they cannot silently create
another session. Worker-side guards reject new-session and explicit group
changes, `preexec_fn`, shell launches, descriptor inheritance that would copy
the lifecycle writer, and unsupported direct Python process-creation or
detachment APIs. Explicit child environments retain the owner identity.
The guards and audit instrumentation live only in the disposable worker and
remain installed through operating-system exit, including Python shutdown
callbacks. Once retirement begins, later process creation is rejected.

Each immediate worker tracks its supported `Popen` children and retires and
reaps outstanding handles before it returns, under a shared cleanup deadline.
Normal synchronous Git calls already wait for their children. A stopped
profiler worker is first asked to unwind, allowing nested owners and direct
children to be settled. The outer owner then enforces the group boundary and
records any failure to establish retirement.

Each cleanup has a one-second monotonic budget, including a cooperative
grace period of at most 250 ms. Worker child cleanup uses one common deadline
across all tracked handles, not one timeout per child. The root deadline can
enforce termination even when a nested cooperative unwind does not finish.
Execution timeout and cleanup time are reported separately; the profiler's
process wall time includes cleanup. Operating-system calls are not claimed
to have real-time scheduling guarantees.

A dedicated lifecycle pipe observes direct-worker exit without reaping the
group leader. Its writer stays open until operating-system process exit and
is not inherited by ordinary descendants. EOF is a direct-worker observation,
not a claim that the group is empty. The still-unreaped leader reserves its
PID through the root's final destructive cleanup. After the
bounded direct-child wait, the owner makes only nondestructive kernel
`killpg(group, 0)` probes. It never signals that numeric group again after
releasing the leader. Repeated cleanup returns the retained result.

This ordering avoids signalling an unrelated group after PID reuse. The
alternative `waitid(..., WNOWAIT)` is unavailable on the hosted Python 3.12
macOS version; Python documents macOS support beginning in 3.13.
([Python 3.12](https://docs.python.org/3.12/library/os.html#os.waitid),
[Python 3.13](https://docs.python.org/3.13/library/os.html#os.waitid))

Only a reaped direct child, kernel-reported root-group absence and successful
required cleanup operations can confirm root cleanup. A group that remains
present, a denied probe or missing evidence is unconfirmed. A failed required
termination operation is retained as a cleanup failure even if later probes
show absence. The mechanism never invokes `ps` or `pgrep` or terminates an
unrelated discovered PID. The Darwin correction below uses a bounded kernel
query restricted to the still-owned process group.

### Supported boundary and limits

`run_attempt()` accepts only this profiler's guarded worker entry and the
attempt's own metrics path, with optional cProfile instrumentation. The
supported child-creation paths are guarded Python `subprocess.Popen`/`run`,
nested profiler entry points, and ordinary synchronous external commands that
remain in the inherited group and retire their own descendants. The current
summary and historical validator use these paths. Raw Python fork/spawn/exec,
shells, and session/group detachment through the guarded APIs are unsupported
and rejected. The direct child's owner has exclusive reaping responsibility;
default SIGCHLD handling is required. Worker signal guards reserve SIGCHLD and
the cooperative SIGTERM handler. Child creation, waiting and signalling belong
to the worker's main thread; no new launch is accepted after cleanup begins.
The root group leader cannot be polled or waited before its owner's final
destructive signals. These restrictions keep ownership exclusive and cleanup
work finite. No general process supervisor, privilege,
new runtime dependency or process-table fallback is introduced.

These guards enforce the profiling infrastructure's creation contract; they
are not a security sandbox for arbitrary native code, deliberately bypassed
Python guards, or external executables that detach themselves. Group cleanup
does not claim ownership of such escaped descendants. Abruptly orphaned
grandchildren can also remain visible as zombies until the host reaps them.
When kernel evidence cannot establish absence within the cleanup budget,
cleanup remains unconfirmed and the measurement cannot pass. The code does
not silently treat an inaccessible or occupied group as empty.

CI.4's reference lifecycle supplied the separation of execution, cleanup and
observer failures and the fail-closed kernel-probe principle. Importing its
owner would still create independent nested sessions and would introduce an
occupied-group `ps` dependency. The small profiler owner therefore remains
local to this tool; Windows and Wine lifecycle code is unchanged.

### Schema transition and qualification

New reports use `forge.validation-profile.v2`; worker measurements use
`forge.validation-attempt.v2`. No retained v1 report is rewritten. The reader
can retain a v1 measured result, but absence of the new cleanup evidence cannot
qualify it under v2.

| Field | Meaning |
| --- | --- |
| Worker `status`, parent `measurement_status` | Measured test outcome, independent of cleanup and later input-identity checks |
| Parent `execution` | Completion, timeout, worker exit failure, launch failure or observer exception, with the actual return code when available |
| Worker `cleanup` | Retirement of tracked direct child handles; this scope alone does not prove group absence |
| Parent `cleanup` | Confirmed, failed or unconfirmed retirement, with owner/scope information and operation errors |
| Parent `status` | Attempt outcome; `passed` requires complete passing metrics, successful execution and both applicable cleanup checks. Planned report attempts additionally require unchanged input identities. |
| `metrics_error` | Missing, partial or invalid metrics, kept separately from execution and cleanup |

A nested observer cannot establish that the shared group is empty while its
ancestor is alive. Its cleanup is therefore explicitly **delegated and
unconfirmed**, and an otherwise passing nested measurement remains
`incomplete` as an independently qualified attempt. Its measured result remains
available. The outer summary can qualify its own measurement after all tests
finish and its root owner confirms group retirement. Tests that intentionally
exercise failed or delegated child attempts do not turn those child records
into successful measurements.

A timeout remains `execution.status = timeout` even if cleanup subsequently
fails. Otherwise valid metrics remain available when cleanup fails. Input
identity checking preserves the already qualified-or-unqualified attempt
outcome; equal source endpoints cannot promote delegated or failed cleanup to
success. The existing 30-second CTest watchdog, five-second BUILD Git bounds,
fresh source snapshots, batched Git reads and complete historical validation
contracts are unchanged.

### Regression coverage and evidence consolidation

The profiler module now contains 34 required controls, retaining the original
13 controls' coverage and adding 21 ownership and schema controls. The complete
summary entry contains 206 tests; no CTest registration or historical
validation test was removed. FIFO readiness handshakes precede the deliberately
short test deadlines. FIFO EOF establishes retirement of the blocked fixture;
test cleanup releases and reaps its captured handles on failure as well.

Real-worker controls cover outer and nested deadlines, an active nested worker
at outer expiry, ordinary completion with an outstanding managed child,
observer and constructor exceptions after spawning, cleanup failure combined
with a timeout, repeated cleanup, and legacy or incomplete metrics. Mocked
kernel operations separately exercise occupied groups, denied termination,
unavailable group probes and exact signal-before-reap ordering without
targeting host processes. Contract controls reject unsupported launch,
descriptor, environment, signal-policy and thread-lifecycle operations.
The same profiler controls also run within an actual instrumented worker to
exercise the inherited ownership context.

The [evidence audit](compilation-validation/build-0c1-evidence-audit.json)
maps all BUILD.0c.1 F4 requirements to retained files and identities. All 116
evidence files in checkpoint `d721732977016123657e3d8453f1a84e40fee97c`
are preserved byte for byte. The four existing historical corpus archives and
the original implementation source bundle retain their recorded hashes; no
duplicate archive or bundle is added. Baseline, matched corrected, 184-test,
185-test, contention, equivalence, historical hosted and first failed hosted
records remain distinct. The final PR incorporates the checkpoint in its
ancestry and contents, so required evidence does not depend on that temporary
branch or an expiring Actions artifact.

### Final source and repeated measurements

The ownership implementation is retained at
`501d5a2c2afadaebdf7d07462b89d8aa1bf36b30`, tree
`a910cff636be4fd5d3aec97b2c6c923eeed14bb0`. Its three complete measurements
precede the main-branch reconciliation and remain separately identified.
Current main had advanced to `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`,
creating a real conflict in the summary entry point. Reconciled source
`cbfaa72cd428bd5645e0c64881d89667f1241a38`, tree
`8cd0a0ff437137f4f2ae20dce88eafc43ca4f262`, merges that main revision and
retains its 25-second traceback diagnostic and `finally` cancellation together
with both required BUILD test modules. The diagnostic does not interrupt
execution. The PR does not change main's CMake or CI definitions; the summary
watchdog remains 30 seconds. The incoming CMake/workflow hashes are recorded
as new input identities, not attributed to the ownership correction.

Final source `49a46b2a25497f4a40cf44a4d8ae370282726186`, tree
`b71aedea6becd966163c0e73b3f3bbae0d7cd8de`, additionally retains guards through
Python shutdown. Final lifetime review found that restoring those guards
before `atexit` could allow a detached late launch. The retained
[shutdown negative control](compilation-validation/local/build-0c1/shutdown-negative-control/result.json)
fails against the earlier owner with `blocked = false`; its harmless leaf
child was explicitly reaped. The new control passes with the guards retained
through OS exit. The earlier measurements remain observations of their exact
source revisions and are not relabeled as final-implementation qualification.

The [BUILD.0c.1 comparison ledger](compilation-validation/local/build-0c1/comparison.json)
links every new report, attempt and raw log, including development-only
observations that lack endpoint source binding. The final profiler SHA256 is
`08abe035ea09a03e1e5cafdbeb7af736df0edb5a76b1e90fa4b434a14cec247f`;
the reports also inventory the owner module, tests, source contracts, CMake,
workflow and evidence. All nine planned full-summary attempts completed with
zero failures, errors or skips; no attempt was retried or discarded.

| Observation | Prior alias correction | Before main merge | After main merge | Final measured source |
| --- | ---: | ---: | ---: | ---: |
| Source | `98458fa2` | `501d5a2c` | `cbfaa72c` | `49a46b2a` |
| Required tests per repetition | 185 | 205 | 205 | 206 |
| Suite wall seconds | 7.263 / 7.253 / 7.267 | 8.525 / 7.709 / 9.250 | 8.339 / 7.654 / 8.194 | 8.475 / 8.164 / 8.059 |
| Median suite wall seconds | 7.263 | 8.525 | 8.194 | 8.164 |
| Whole-process seconds, including cleanup | See retained v1 report | 8.741 / 7.856 / 9.380 | 8.485 / 7.783 / 8.315 | 8.609 / 8.325 / 8.215 |
| Observed Git / total direct launches | 690 / 697 | 690 / 712 | 690 / 712 | 690 / 713 |
| Root cleanup | Not recorded under v2 rules | Confirmed in all three | Confirmed in all three | Confirmed in all three |
| Worker direct children | No v2 receipt | 712 tracked / reaped, each | 712 tracked / reaped, each | 713 tracked / reaped, each |
| Maximum validator-process RSS, MiB | 101.30 | 105.83 | 105.99 | 106.42 |

The 21 additional required profiler controls account for the 16 additional
direct launches. The focused profiler module has 22 direct launches, compared
with six in the earlier module. Git launches and the complete selected
semantic-operation count mapping are unchanged from the retained 185-test
suite. This is evidence that the validator workload reduction is preserved;
it is not an isolated timing estimate for the owner or a claim of equivalent
runtime across different test inventories and observation windows. The shared
Linux host's caches and background load were uncontrolled. The retained earlier
contention observations remain v1 observations of their own source revisions;
they are not relabeled as cleanup-qualified observations of this correction.

The final [full-history replay](compilation-validation/local/build-0c1/historical-final/report.json)
ran both test methods in 4.862 seconds, with 39 Git/direct launches, all tracked
children reaped and root cleanup confirmed. It preserves both passed captures
and both historical failed outcomes. The
[corrected nested-timeout control](compilation-validation/local/build-0c1-negative-control/corrected-control-final.json)
records an active nested worker in the same owner/group, retains the expected
outer timeout, observes retirement EOF, and confirms direct reaping, root-group
absence and fixture cleanup. The diagnostic control passes; its embedded timed
attempt remains a timeout, not a successful performance measurement. The
[control reproduction instructions](compilation-validation/local/build-0c1-negative-control/corrected-control.md)
keep the earlier source-bound controls separate.

Final local verification includes 34 focused profiler controls, the ordinary
206-test summary in 7.977 seconds, the three final source-bound summary repetitions and the
full-history replay. `git diff --check origin/main HEAD` passes. Local
`make format-check` is blocked by missing CMake, and `make lint` by the
unprovisioned lint environment; neither is reported as passed. Ordinary PR
quality checks remain required. Native Debug, sanitizer, presets/quality,
native timing margins and successful regression-gate reconciliation are not
established by these local observations. The final
[PR qualification checkpoint](https://github.com/RecastIR/forge/pull/78)
records the exact ordinary-CI head, jobs and accessible outcomes without
launching a dedicated experiment or retry. Implementation completion and
native qualification remain separate decisions; leave the PR unmerged until
the required native evidence is complete.

## PR #92 pipeline correction: Darwin retirement and CTest scheduling

The [Dev job in Forge CI #505](https://github.com/RecastIR/forge/actions/runs/48345571786/job/148490775841)
again reached the unchanged 30-second summary watchdog. The 25-second Python
trace was inside a synthetic-history Git commit, and the output later recorded
the nested-timeout profiler control as failed before the watchdog cut off its
failure detail. The summary overlapped `build_config` for its entire execution:
17:16:15–17:16:45 UTC versus 17:16:04–17:27:17 UTC on December 9, 2026.
This is evidence of concurrent launch-heavy work, not a measured attribution of
all elapsed time to contention.

There is also a Darwin-specific retirement defect. Apple's
[`killpg1` implementation](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c)
filters zombie members from process-group signalling and can return `EPERM`
when a group contains only the exited, unreaped leader. The profiler purposely
retains that leader to reserve its PID, so an unconditional group signal can
report a failure for its own already-exited worker. This kernel behavior does
not require a sandbox denial; a denied `ps` launch is a separate observation.

After lifecycle EOF, the Darwin owner now asks system `libproc` for at most two
PIDs in its still-owned group. Apple's
[kernel query](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/proc_info.c)
includes both active and zombie processes under the process-list lock, and the
[library wrapper](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/libsyscall/wrappers/libproc/libproc.c)
returns the number of copied PIDs. Exactly one PID matching the unreaped leader
therefore permits omitting the unnecessary group signal. Two entries, another
PID, or an unavailable query preserves the original enforced-cleanup path.
The query diagnostic is retained; lookup failure is never interpreted as an
empty group. No process-listing executable, extra dependency or broader host
process inventory is introduced.

The direct child still receives its final signal before reaping, and root
cleanup still requires direct reaping followed by a kernel-reported absent
group. Real signal failures remain failures even if the group later disappears.
No destructive signal follows reaping, and all prior timeout, incomplete
measurement, delegated ownership and failed-cleanup distinctions remain intact.
Focused controls exercise the sole exited leader, additional or wrong members,
lookup refusal, invalid API counts and the live-worker path. Existing real
worker tests exercise the native query when run on Darwin; Linux-only execution
cannot establish native qualification of that call.

The complete summary CTest now uses `RUN_SERIAL`, preventing other tests in the
same CTest invocation from competing for its short execution window. All
existing controls remain in the same entry, the 30-second timeout remains
unchanged, and the number of hosted allocations is unchanged. Linux execution
at PR head `0f2bf7a` passed all 242 baseline cases in 7.485 seconds.
The corrected working tree passed all 246 cases in 7.990 seconds; an independent
profiler invocation retained all 246 cases in 8.600 seconds with no skipped
tests and confirmed worker/root cleanup. These Linux runs include mocked Darwin
API controls, not native Darwin execution. Hosted
timing and native retirement results must be established by the corrected CI
run; the baseline's timeout is not relabeled as a success.

## PR #92 sanitizer follow-up: FIFO retirement observation

The [sanitizer job in Forge CI #506](https://github.com/RecastIR/forge/actions/runs/48387392022/job/148603739831)
executed PR head `29c15f45ed39ce441229f03372421dd221010b41` through merge producer
`7d4e21de91be9860ef3cfb46b3c86da8ec0f35c7`. Its retained CTest XML reports
75 passing tests and one failure, with no skipped tests. The only failing
CTest was `compilation_scalability_summary`: 26.7468 seconds, within its
unchanged 30-second deadline. Its Python suite ran 246 tests in 26.386 seconds
and reported four failures, all in `WorkerPipes.close()` during test cleanup.
The [native diagnostics artifact](https://github.com/RecastIR/forge/actions/runs/48387392022/artifacts/16330212164)
has ZIP SHA-256 `9a2fff72952487b4ad0a7ab9f99a19c6ccf17ed1da68a8f362b93425957ab24a`.

Each affected test had already observed a zero-byte read in its explicit
`await_retired()` call. Cleanup then called the same observer again. Apple's
[`fifo_read` and `fifo_select` implementations](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/miscfs/fifofs/fifo_vnops.c)
explain the difference from Linux: the first EOF read clears the backing
socket's `SS_CANTRCVMORE` state, and subsequent FIFO readiness comes from that
socket. A second `select()` can therefore time out after retirement has
already been established. These four teardown failures do not establish
that the workers remained alive, and they are not sanitizer findings.

The fixture now retains its successful retirement observation. It sets that
state only after readiness and an actual zero-byte read; a timeout, unexpected
data or read exception cannot set it. Repeated observations reuse that fact,
and cleanup still releases the fixture's owned descriptors. This is a
single-worker fixture whose ready writer remains open until process exit;
the observation does not apply to a reopened FIFO or another worker.
The production `AttemptOwner` already retains lifecycle EOF and is unchanged.
Its independent reaping, group-absence and cleanup-error requirements remain
in force, as do all existing timeouts and CTest scheduling rules.

The new consumed-EOF regression fails against the helper at `29c15f4` in the
same `close()` to `await_retired()` path. With the correction, all four new
controls pass; they cover a real FIFO EOF with single-use readiness, an active
writer without EOF, unexpected bytes/read errors, and descriptor release after
a failed retirement check. On Linux x86-64 the focused module passes all 44
tests in 1.961 seconds, and the full summary passes all 250 tests in 7.726
seconds. One instrumented full-summary attempt also passes all 250 tests with
zero skips in 7.969 seconds of measured suite time, with direct reaping,
root-group absence and cleanup confirmed and no cleanup errors. These are
local controls, not a native macOS rerun or a controlled performance comparison.
`make format-check` remains blocked locally by missing CMake, and `make lint`
by the unprovisioned lint preset. The existing hosted workflow must establish
native verification of the corrected helper.

## Future BUILD experiments

The source-read subprocess count is independent of source-file count; payload
time and memory still grow with selected source bytes. Evidence validation
continues to scale with experiment cells, retained samples and archive bytes.
BUILD.1 and BUILD.A1 must budget those dimensions and retain their own
source/configuration identities. A growing artifact inventory may eventually
justify streaming or separate required stages, but this correction introduces
neither artifact caching nor a compilation-unit implementation.

The authoritative BUILD.0/0a/0b
[evidence contracts and historical outcomes](compilation-scalability/evidence-validation.md)
and the [compilation architecture conclusions](compilation-scalability-architecture.md)
remain unchanged.
