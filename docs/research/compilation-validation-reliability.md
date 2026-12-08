# Compilation validation reliability (BUILD.0c)

BUILD.0c investigates the `compilation_scalability_summary` CTest watchdog at
baseline `7cfd438fa77baa7feff14261b03a206b8738ffe5`, including merged PR #76.
The test validates retained compilation measurements and exercises negative
controls. It does not run a compiler scalability experiment. Its duration is
not a measurement of Forge compilation performance.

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

Use the profiler from the current checkout with `--repository` pointing at
that worktree. The current implementation source files match the recorded
corrected source hashes; subsequent report-only publication changes are not
new compiler or validator measurements.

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
row validations, 830 raw-run validations, 49 calibration validations, 96
contract resolutions and 45 ledger reconciliations. None of those semantic
operations is omitted to obtain the process-count reduction.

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
reports and partial publication. Twelve profiler controls cover incomplete,
failed, skipped, timed-out and changed-input measurements. All 27 run through
the existing required summary entry; the original 157 controls remain.

Validation completed locally:

- Required summary entry: 184 tests, three ordinary and three contended runs.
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

Corrected hosted Debug, sanitizer, Linux-quality and regression-gate outcomes
are pending the PR run at publication. Local observations above do not stand
in for those outcomes, and no native sanitizer execution is claimed in this
Linux workspace. The PR report records the run/head and each observed result.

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
