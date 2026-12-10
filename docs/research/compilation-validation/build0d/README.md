# BUILD.0d — Compilation qualification cost and reliability

## BUILD.0d.3 — Decisions approved; owner qualification pending

The [closure review](closure.md) integrates the successful ordinary and focused
receipts and records the [maintainer decisions required](maintainer-decisions.md),
[differential-owner corrective handoff](differential-owner-handoff.md),
[local validation](closure-validation.md) and [resource accounting](closure-resources.md).
D01–D04 were explicitly approved in the subsequent maintainer reply; the
[owner correction](owner-correction.md) still needs exact successor review and
native qualification. Merge and INT.2b acceptance handoff remain blocked; PR #98 was externally merged before this correction was published. The
maintainer authorized a successor draft PR in the same BUILD slot; see the
[publication checkpoint](publication.md). Earlier checkpoints below
retain their original scopes and outcomes.

## BUILD.0d.2 — Qualification remains open

The [failure investigation](failure-localization.md) covers the nested
runtime assertion, [lift work inventory](lift-inventory.md), Linux controls,
preserved evidence and scoped performance recommendation. The [PR](https://github.com/RecastIR/forge/pull/98)
records subsequent publication checks and maintainer decisions. The sections
below retain the earlier assessments in their original context.

## Authorized profiling complete, acceptance still blocked

The [authorized native campaign](profile-48532833683.md) ran all six planned
suites in 121 seconds of macOS occupancy. The reviewed worker median was
14.089575 s and its maximum was 14.403919 s. The isolated measurements met the
numerical targets on both revisions. The four ordinary CTest measurements still
have a median of 16.5288 s and a maximum of 26.7358 s. The reviewed setup
savings are measurable. No additional implementation change was justified.

The [second ordinary run](publication-48464197662.md) passed Dev and failed
Sanitize in a separate lift timeout. The first ordinary failure and the earlier
proposal remain historical checkpoints below. Neither ordinary run passed the
full required regression gate. The authorization covered only this one campaign.

## First native assessment — BUILD.0d.1

**Native acceptance remains blocked (Outcome C).** The existing ordinary run
completed the 257-case summary in 26.7358 seconds on Dev and 13.8613 seconds on
Sanitize. Dev has only 3.2642 seconds of watchdog headroom, and the descriptive
two-sample median is 20.29855 seconds. Both performance targets remain unmet.
Dev also failed a separate nested runtime-contract check, preventing complete
producer publication and downstream qualification.

See the [native qualification addendum](native-qualification-addendum.md),
[runtime-contract failure investigation](native-runtime-contract-failure.md),
[derived assessment](native-assessment.json), and
[bounded native measurement proposal](native-measurement-proposal.md). The raw
[native receipts](native-receipts.zip) and their
[member identities](native-receipt-manifest.json) are retained here. The proposal
requires explicit section 8 authorization; no dedicated native experiment or
additional implementation correction has been made.

The sections below preserve the original reviewed, pre-native-CI investigation
checkpoint. Its original archives, measurements, failure receipts and regression
controls are unchanged; the addendum supplies the current acceptance state.

## Scope and acceptance state

This is the locally reviewed, qualification-ready checkpoint based on
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`. It investigates the recurring
`compilation_scalability_summary` timeout and removes demonstrated repeated
fixture work. It does not change compiler behavior, production evidence
validation, historical contracts, process ownership, native runner assignments,
CTest scheduling, the required inventory, or the 30-second watchdog.

**Native acceptance is pending ordinary PR CI at this checkpoint.** The Linux
observations below do not close the Darwin reliability issue. Final native
results must name the actual tested merge producer, Dev and Sanitize summary
durations, complete CTest outcomes, independent reference stages and regression
acceptance. A passing sample does not prove that timeouts cannot recur.

This report extends the existing [BUILD validation investigation](../../compilation-validation-reliability.md)
and its retained evidence directory. It is not another qualification ledger.
INT.2b should consume the correction through normal repository integration;
no architecture documents or shared observation scopes are changed here.

## Hosted failure and comparison evidence

The [full hosted investigation](hosted-investigation.md) and
[exact comparison](hosted-comparison.json) preserve both requested failures,
the exact-main comparison, and two additional relevant successful runs.

| Run | Native configuration | Summary seconds | Complete CTest result |
| --- | --- | ---: | --- |
| [48425406448](https://github.com/RecastIR/forge/actions/runs/48425406448), failure A | Dev | 25.3320 | 76/76 passed |
| Same run | Sanitize | 30.0507, watchdog-censored | 75/76 passed; summary timed out |
| [48438425888](https://github.com/RecastIR/forge/actions/runs/48438425888), failure B | Dev | 30.0227, watchdog-censored | 78/79 passed; summary timed out |
| Same run | Sanitize | 23.2432 | 79/79 passed |
| [48426558754](https://github.com/RecastIR/forge/actions/runs/48426558754), exact main | Dev | 18.0949 | 79/79 passed |
| Same run | Sanitize | 19.1603 | 79/79 passed |

All four completed summaries execute the same ordered 250 unittest IDs, with
no skips. The additional CTests between A and main are entry-lifecycle tests;
they do not enlarge this summary suite. Both actual PR merge producers and
main have the same compilation-harness subtree. The retained inventory is in
[authoritative-hosted-suite-inventory.txt](authoritative-hosted-suite-inventory.txt).

All six samples report the same native image and tooling: macOS 26.7.2 / build
25G332, ARM64, three CPUs, 7 GiB RAM, image `20261130.0538.1`, Python 3.12.10,
Apple clang 21.0.0, Xcode 26.6, CMake 4.5.1 and LLVM 23.1.5. `RUN_SERIAL TRUE`
is already effective: the logs show no overlap with another CTest in the same
invocation during the summary. The Python suite is not sanitizer-instrumented.

The 25-second traceback in A is in `TemporaryDirectory.cleanup` and
`shutil._rmtree_safe_fd`, after a Git-history test. That test subsequently
passes and another 33 named records appear before the watchdog kills the suite.
In B, the traceback is in `subprocess.run` during the initial Git commit in
`BatchSourceTests.setUp`. The missing-object assertion has not started at that
instant. That test then passes, followed by ten more named records. Passing
A Dev also emits the diagnostic, near the final process-ownership controls.

These are snapshots of ongoing aggregate work. They do not identify a
persistent hang in the last printed test. CTest buffers unittest output, so
GitHub line timestamps cannot establish individual test latency. Neither
failed run retains a process-tree snapshot or CPU/I/O contention telemetry.

The summary timeout is the primary failure in both failed jobs. In B, native
publication is skipped and subsequent Darwin CPU execution reports missing
`build/dev/producer.json`; its later independent-control failure is missing
producer evidence, not an observed CPU semantic mismatch. In A, CPU validation
succeeds through Dev, while the aggregate gate lacks required Sanitize/Debug
evidence. The original failures remain failed.

## Cause assessment and correction

| Hypothesis / source | Observation | Confidence and action |
| --- | --- | --- |
| Aggregate required-suite cost | Identical 250-test inventory completes in 18–25 seconds in selected native runs and continues progressing through both watchdog failures | High confidence in deadline exhaustion; the exact source of additional hosted latency remains unisolated |
| Repeated Git fixture construction, `CaptureVerifierTests.setUp` and `BatchSourceTests.setUp` | 17 capture setups each rebuild two commits; 11 batch-source setups each rebuild one commit. Baseline suite launches 29 Git initializations and 53 commits | Directly measured work; reuse only class-owned immutable repository inputs and restore private bytes for each test |
| Excessive mutation-fixture copying, `HistoricalContractTests` | Three controls deep-copy all 188 retained rows while mutating one. Each body costs about 0.17 seconds without cProfile; recursive copying is a measured cost center | Directly measured work; preserve the complete row inventory and deep-copy only the selected mutable row |
| Historical Git reads / applicability | Baseline has 690 Git launches, including real fresh historical checks. `History.read_many` already batches sources within one invocation | Keep the accepted owner and fail-closed read semantics. Broader identity batching is deferred because a naive substitution changes missing-object/path semantics |
| Lifecycle hang or repeated Darwin FIFO EOF | Existing owner and FIFO controls pass locally; hosted snapshots move through different phases after the diagnostic | No new reproduced lifecycle defect. Preserve all retirement, signal-order, exception and FIFO controls |
| Filesystem latency and contention | A snapshots deletion; B snapshots Git fixture creation. Native elapsed times vary even with serial CTest scheduling | Plausible contributors, not quantitatively isolated. Do not attribute all time to disk or contention |
| Import/collection or unbounded inventory growth | Final collection medians are 0.047/0.027 seconds locally; full archive and test inventories remain explicit | Not the dominant local cost. Existing evidence-size and per-operation bounds remain unchanged |

The [rejected identity-batching notes](rejected-identity-batching.md) retain the
small Git behavior probes. `ls-tree` path expansion and `cat-file --batch-check`
missing-path/missing-object ambiguity prevent treating either as an unreviewed
drop-in replacement for the shared history owner. No such change is included.

### Repository fixtures

`evidence_fixtures.GitFixture` is a narrow synthetic-input helper. The existing
five-second `subprocess.run` bound constructs a template once per owning test
class. Cleanup is registered before initialization. Default Git template hooks
are omitted because they are not fixture inputs. Source mappings contain
immutable bytes and use `MappingProxyType` where shared.

Each test registers its private temporary-directory cleanup before restoring
the repository through ordinary file copies. Objects, refs, index and worktree
are independent. There are no hardlinks, alternates, reference clones, shared
Git workers or cached validation results. Loose objects remain loose so the
existing missing-object-after-success test keeps its exact deletion behavior.

Every capture still gets fresh mutable records, source/provenance declarations
and workflow-contract closure. `ValidationFailureTests` owns its own class
template rather than depending on another class's lifetime. Each `History`
reader and validation invocation remains fresh.

### Observer mutation fixtures

`HistoricalContractTests.observer_rows` retains all 188 rows, including every
timeout and the consumer's uniqueness inventory. It shallow-copies the list
and deep-copies the one row the control mutates. The consumer continues reading
all applicable rows; it does not mutate the shared rows. The new control checks
complete value and identity inventory, exactly one independently copied row,
and isolation of a deeply nested mutation on a later fixture.

### Passive measurements

The existing `profile_validation.py` now records loaded and executed test IDs,
test setup/body/teardown/cleanup, class fixtures, collection, wall time and
own/waited-child CPU. It delegates the original unittest operations in their
original order and never uses observations to choose outcomes. Deliberately
nested fixture execution is charged to its containing required test. Class
fixture descriptors retain the runtime class, including inherited fixtures.

The existing worker and `AttemptOwner` remain the process owners. The profiler
still distinguishes measurements from confirmed cleanup and binds source/input
identities before and after each attempt. Its guarded process topology differs
from direct CTest execution, so both measurement modes are retained separately.

## Before/after measurements

The [compact performance record](performance-summary.json) links the complete
source-bound records in [local-observations.tar.xz](local-observations.tar.xz).
The final comparison uses the same enhanced profiler for both revisions.
Baseline is the clean detached baseline worktree; candidate input digests bind
the modified files to this implementation. Each fresh-process attempt is
retained, including earlier investigation versions and deliberate failed
development controls. No observation is relabeled after a source change.

All local measurements use Linux x86-64, Python 3.12.16 and nine reported CPUs.
Filesystem caches were uncontrolled; fresh processes are not a claim of cold
disk caches. Inventory hashing before profiled runs warms inputs. There was no
cache eviction, native macOS reproduction or synthetic contention campaign.

| Complete required summary | Before | After |
| --- | ---: | ---: |
| Executed tests, zero skips | 250 | 257 |
| Direct process wall, three chronological samples (s) | 6.970 / 7.629 / 7.109 | 6.713 / 6.589 / 6.775 |
| Direct process median / maximum (s) | 7.109 / 7.629 | 6.713 / 6.775 |
| Direct median user / system CPU (s) | 5.853 / 1.220 | 5.536 / 1.102 |
| Instrumented suite median / maximum (s) | 7.824 / 8.150 | 6.951 / 7.261 |
| Instrumented whole-process median / maximum (s) | 8.022 / 8.293 | 7.076 / 7.383 |
| Instrumented own / waited-child median CPU (s) | 4.626 / 3.037 | 4.147 / 2.756 |
| Per-test setup, aggregate median (s) | 1.074 | 0.452 |
| Class setup, aggregate median (s) | 2.405 | 2.453 |
| Per-test cleanup, aggregate median (s) | 0.046 | 0.046 |
| Class teardown/cleanup, aggregate median (s) | 0.00003 | 0.00346 |
| Git launch attempts | 690 | 581 |
| All direct subprocess launch attempts | 713 | 606 |
| Own process maximum RSS high-water (decimal MB) | 118.751 | 118.460 |
| Direct observed minimum watchdog headroom (s) | 22.371 | 23.225 |

Direct median improvement is 5.6%; the instrumented process median improves
11.8%. Those modes are not interchangeable. Variation and interpreter/observer
overhead remain visible. There is no material memory reduction claim. Child RSS
is a platform high-water measurement, not a simultaneous tree peak, and must
not be added to the parent maximum. Audit counts cover direct launch attempts
in the observed worker, not every descendant launch.

Git initialization falls from 29 to 5; add and commit each fall from 53 to 16.
`rev-parse` changes from 501 to 483, while `cat-file` rises from 28 to 34 because
new integrity controls perform additional fresh reads. Original validation work
remains: capture verification rises from 26 to 27 calls, raw-run validation from
840 to 842, row validation from 815 to 817, and ledger reconciliation from 49
to 50. No validation path was removed for the timing result.

The cProfile observations are retained separately because tracing adds large
overhead. Recursive `deepcopy` calls fall from 1,759,542 to 668,482, while
primitive invocations rise from 954 to 960: the copied graphs are smaller,
not fewer validation invocations. The three affected mutation bodies fall from
roughly 0.50 seconds to 0.012 seconds each under that profiler. These profiled
durations are not mixed with ordinary timing acceptance.

The remaining largest individual phase is the required four-capture ledger
reconstruction: worst observed ordinary-instrumented class setup is 2.251
seconds before and 2.199 after. It remains fully required. The fixture changes
bound repeated construction work; they do not claim to bound arbitrary future
evidence inventory. Existing validation time/memory still grow with selected
source bytes, archive members, rows and retained samples.

The engineering targets remain a complete-suite median at or below 15 seconds
and observed native qualification samples below 20 seconds. Linux easily meets
them; native applicability remains pending. If native results miss these
targets, retain them and identify the remaining measured limit. A changed
watchdog, decomposition or additional dispatched native repetitions requires
the maintainer's explicit approval under this task.

## Required inventory and local validation

The original inventory is retained without removals, renames or changed
relative order: summary 34, inventory 31, observations 40, verification 15,
ledger 18, calibration 21, compatibility 32, validation-budget 15 and profiler
44. The added controls are four fixture controls, one observer-copy control and
two profiler controls, for **257 required summary cases**. Existing custom-order
and subprocess controls also gain assertions without changing their IDs.

| Command / control | Result |
| --- | --- |
| Three paired direct `python3 -B tests/benchmarks/compilation/test_summary.py -v` runs, each under 30 seconds | Baseline 250 and candidate 257 pass every time, zero skips |
| Same final profiler, three baseline and three candidate repetitions | Complete matching loaded/executed inventories, all passing, all cleanup confirmed |
| `python3 -B -m unittest discover -s tests/benchmarks/compilation -p 'test_*.py' -v` | 282/282 pass in 12.110 seconds, zero skips; includes live observer and full historical replay |
| Focused fixture-budget and observer-fixture modules | 19/19 and 16/16 pass |
| Affected profiler owner suite | 46/46 pass; final complete discovery also exercises it |
| New operation-count controls with original baseline `setUp` methods substituted | Both reject original excessive construction, with one expected assertion failure each and no errors |
| `python3 -B tests/differential/qualification.py --structural-only` | Passed; all active observation identities unchanged |
| `git diff --check` and independent source review | Passed; initial profiler nesting/inheritance findings corrected |
| `make format-check` | Blocked locally: CMake is not installed |
| `make lint` | Blocked locally: lint preset is not provisioned |

The full historical replay fetches the same four exact producer commits as the
existing `quality-linux` job. It retains failed historical observer outcomes as
failed and rejects coherent reductions of the requested inventory. Missing
history, modified evidence, truncated observations, conflicting provenance,
source applicability, lifetime records and cleanup mutation controls all remain
part of the existing suites. No current files replace missing historical objects.

Local C++ build, lint and sanitizer qualification is not claimed. No C++ source
changes; ordinary native presets/quality, Dev, Sanitize, independent references
and aggregate regression acceptance remain mandatory on the PR.

## Memory and resource safety

The fixture's enclosing `TemporaryDirectory` is registered before initialization
or restoration; its owner removes partial construction on failure. A regression
injects a copy failure after bytes have been written and checks actual unittest
failed-setup cleanup. Another changes a loose object in place, moves one copy's
HEAD, removes a historical object after successful validation, and proves other
copies and a later restoration remain independent.

No new process owner is introduced. The existing bounded Git subprocess call
still kills and waits on expiry. `AttemptOwner`, `WorkerOwnership`, the Darwin
group-membership check, lifecycle EOF, signal-before-reaping order, exception
rollback, and exactly-once FIFO descriptor retirement are unchanged. All existing
adverse lifecycle controls remain required. Every profiled attempt reports
confirmed worker child retirement and root-group cleanup; the successful
measurement cannot substitute for those observations. Native Darwin behavior
still needs ordinary CI; Linux mocked Darwin controls are not that evidence.

## Retention, reproduction and resource budget

[archives.json](archives.json) records the exact two retained archive hashes.
The hosted bundle includes both complete failure diagnostic ZIPs, exact relevant
passing timing/producer members, full logs and metadata, and the source-tree
comparison receipts. Its member digest manifest is retained inside and outside
the bundle. The local archive contains every original/preliminary/final attempt,
raw stdout/stderr, cProfile data, source inventories, direct timing receipts,
development failures and final comparisons. Archive inputs and historical
observations are not rewritten.

Reproduce ordinary validation from the repository root:

```sh
python3 -B tests/benchmarks/compilation/test_summary.py -v
python3 -B tests/benchmarks/compilation/profile_validation.py \
  --suite summary --repetitions 3 --timeout 30 \
  --condition 'fresh processes; filesystem caches uncontrolled' \
  --output build/tmp/build0d-reproduction
```

For a comparable baseline use a detached worktree at the stated baseline and
the **same final profiler script** with `--repository` pointing at that worktree.
Use a new output directory for each bounded campaign. The retained
`measure-direct.sh` shows the alternating direct sequence, GNU timeout bound,
bash timing and source identity checks. On Darwin ordinary CTest supplies the
existing watchdog; no extra native repetition is authorized by these examples.

The investigation performed 19 planned profiler attempts (168.348 seconds of
observed child-process wall time) and six final direct attempts (41.785 seconds).
The separate broad discovery took 12.110 seconds. Focused control runs and
receipt processing are additional small local work; exact logs are retained
rather than inferring CPU or resource measurements not recorded. An initial
`/usr/bin/time` command was unavailable and executed no suite. Read-only hosted
retrieval downloaded 88,156,008 bytes of historical artifact ZIPs. At this
checkpoint no hosted run, retry, experiment or cancellation has been dispatched.

Publication requests one ordinary PR qualification run under the existing
three-allocation macOS policy. No retry, dedicated native experiment, extra
runner, watchdog increase, optional gate or test decomposition is introduced.

## Compound execution and cleanup outcomes

[BUILD.0d.3a finding, native results and INT.2b handoff](compound-outcomes.md) follows the original owner correction. The [final inventory](compound-final-transitions.json) and [maintainer decisions](maintainer-decisions.md#build0d3a-exact-successor-decisions) record the reviewed source bindings. [Run 48565946312](ordinary-48565946312-manifest.json) retains the failed ordinary candidate observations.
