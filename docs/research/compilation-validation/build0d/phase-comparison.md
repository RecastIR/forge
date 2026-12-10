# BUILD.0d paired native summary profiles

**6/6 planned observations** have complete, consistent passing profiler receipts. The recorded campaign status is `passed`. This diagnostic leaves ordinary native and regression qualification requirements in effect.

## Predeclared execution order

The [profile run](https://github.com/RecastIR/forge/actions/runs/48532833683) specified the BUILD.0d.1 order. Pairs one and three start with the baseline. Pair two starts with the reviewed source. The original BUILD.0d proposal put the baseline first in all three pairs.

Each planned row uses one fresh process, a separate output directory and the reviewed profiler. The worker observation has a 30-second limit. Input setup, root settlement and complete process elapsed time cover different intervals.

| Slot | Profiler outcome | Whole process (s) | Suite (s) | Own CPU (s) | Child CPU (s) | Tests / skips | Worker / root cleanup |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 01-before | passed | 14.0487 | 13.9063 | 6.2645 | 7.0729 | 250 / 0 | confirmed / confirmed |
| 02-reviewed | passed | 14.0896 | 13.9460 | 7.1196 | 5.7793 | 257 / 0 | confirmed / confirmed |
| 03-reviewed | passed | 13.1387 | 13.0175 | 6.2122 | 5.5916 | 257 / 0 | confirmed / confirmed |
| 04-before | passed | 14.7881 | 14.6505 | 6.3447 | 6.9372 | 250 / 0 | confirmed / confirmed |
| 05-before | passed | 18.9615 | 18.8266 | 6.5158 | 7.5877 | 250 / 0 | confirmed / confirmed |
| 06-reviewed | passed | 14.4039 | 14.2504 | 6.6619 | 5.6363 | 257 / 0 | confirmed / confirmed |

## Inventory and identity

- The before revision `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` requires 250 ordered IDs with SHA-256 `fce764b258c18a11b7093efd1538a05b744c099a712f032c909ad1dcc7a4c001`.
- The reviewed revision `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` requires 257 ordered IDs with SHA-256 `a00eb4c5a2bb037e60bdb7d7e8a615b5d4afa92222b38ae5f386e0c314874cc3`.

The comparison JSON in the [analysis archive](profile-analysis-48532833683.zip) records every available complete inventory, per-attempt input and test-list digests, host, elapsed measurements, process counts and cleanup. The original artifact retains full unrounded observations, tracebacks and logs. ID digests use one UTF-8 test ID per line with a final newline.

Both sources executed all their required tests without skips. The reviewed suite retains all original IDs in order and adds seven controls. The cost differences include those controls.

## Observed duration and CPU

Each cell gives the median and maximum of three observations. Values are in seconds unless marked in bytes.

| Interval or resource | Before | Reviewed |
| --- | ---: | ---: |
| Whole process | 14.788117 / 18.961477 | 14.089575 / 14.403919 |
| Suite | 14.650477 / 18.826552 | 13.946016 / 14.250357 |
| Input setup outside the timed process | 0.048934 / 0.063279 | 0.067975 / 0.069691 |
| Instrumentation setup | 0.031686 / 0.037407 | 0.028799 / 0.036432 |
| Suite process CPU | 6.344697 / 6.515825 | 6.661895 / 7.119553 |
| Reaped child CPU | 7.072890 / 7.587654 | 5.636254 / 5.779273 |
| Worker cleanup | 0.001154 / 0.001201 | 0.001018 / 0.001109 |
| Root cleanup | 0.001016 / 0.001251 | 0.000502 / 0.001036 |
| Maximum own RSS in bytes | 205717504 / 205815808 | 205717504 / 210010112 |
| Maximum child RSS in bytes | 34635776 / 34865152 | 34078720 / 35127296 |

The two RSS high-water observations need not coincide. Summing them would misstate memory use. Child CPU covers waited children in each interval. Comparing elapsed and CPU time alone cannot identify filesystem latency, contention or an individual system call.

| Pair in planned order | Whole process difference (s) | Suite difference (s) |
| --- | ---: | ---: |
| 01-before → 02-reviewed | +0.0409 | +0.0397 |
| 03-reviewed → 04-before | -1.6494 | -1.6330 |
| 05-before → 06-reviewed | -4.5576 | -4.5762 |

Differences subtract the baseline time from the reviewed time. A negative value means that pair completed faster on the reviewed revision.

## Where the time went

Each row shows the median of three per-attempt sums. The maximum column refers to the slowest reviewed sum. Each table groups the same suite from a different perspective. Adding rows across tables would count work twice. The class and per-test phase totals exclude unassigned runner overhead. Module totals include complete methods and class fixtures.

| Phase | Before elapsed (s) | Reviewed elapsed (s) | Reviewed max (s) | Reviewed own CPU (s) | Reviewed child CPU (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `collection` | 0.0371 | 0.0472 | 0.0475 | 0.0461 | 0.0000 |
| `setUpClass` | 2.8292 | 3.5544 | 3.8007 | 2.9120 | 0.3185 |
| `setup` | 3.1396 | 1.3030 | 1.4398 | 1.0462 | 0.0585 |
| `body` | 8.3379 | 8.4070 | 8.7429 | 2.1853 | 5.2371 |
| `teardown` | 0.0003 | 0.0004 | 0.0004 | 0.0005 | 0.0000 |
| `cleanup` | 0.3234 | 0.3278 | 0.3744 | 0.3131 | 0.0000 |
| `tearDownClass` | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `doClassCleanups` | 0.0000 | 0.0272 | 0.0276 | 0.0262 | 0.0000 |

| Test module | Before elapsed (s) | Reviewed elapsed (s) | Reviewed max (s) | Reviewed own CPU (s) | Reviewed child CPU (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `test_summary` | 5.8400 | 4.8924 | 4.9449 | 1.3332 | 2.8196 |
| `test_ledger_evidence` | 2.7025 | 2.8559 | 3.2323 | 2.7130 | 0.0000 |
| `test_validation_budget` | 2.6825 | 2.2104 | 2.6626 | 0.9552 | 1.1425 |
| `test_profile_validation` | 2.0060 | 2.1659 | 2.1745 | 0.1363 | 1.6457 |
| `test_calibration_evidence` | 0.4350 | 0.5749 | 0.8049 | 0.4748 | 0.0000 |
| `test_inventory` | 0.3179 | 0.3135 | 0.4127 | 0.3119 | 0.0000 |
| `test_observations` | 0.2723 | 0.3072 | 0.3214 | 0.2781 | 0.0000 |
| `test_verification` | 0.5182 | 0.0670 | 0.0851 | 0.0665 | 0.0000 |
| `test_profile_compatibility` | 0.0393 | 0.0382 | 0.0880 | 0.0381 | 0.0000 |

| Class fixture | Before elapsed (s) | Reviewed elapsed (s) | Reviewed max (s) | Reviewed own CPU (s) | Reviewed child CPU (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `test_ledger_evidence.HistoricalLedgerTests` | 2.6835 | 2.8356 | 3.2075 | 2.6928 | 0.0000 |
| `test_summary.CaptureVerifierTests` | 0.0000 | 0.1320 | 0.1331 | 0.0299 | 0.0981 |
| `test_validation_budget.ValidationFailureTests` | 0.0000 | 0.1142 | 0.1142 | 0.0253 | 0.0855 |
| `test_validation_budget.FixtureConstructionTests` | — | 0.1113 | 0.1415 | 0.0248 | 0.0844 |
| `test_validation_budget.BatchSourceTests` | 0.0000 | 0.0986 | 0.2134 | 0.0193 | 0.0513 |
| `test_observations.RawObservationTests` | 0.0740 | 0.0747 | 0.0847 | 0.0745 | 0.0000 |

### Slowest individual method in each sample

Each method includes setup, body, teardown and cleanup. Class preparation is measured separately.

| Slot | Method | Elapsed (s) |
| --- | --- | ---: |
| 01-before | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.4382 |
| 02-reviewed | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.5338 |
| 03-reviewed | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.6833 |
| 04-before | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.6405 |
| 05-before | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.9479 |
| 06-reviewed | `test_summary.CaptureVerifierTests.test_summary_only_source_change_does_not_requalify_or_invalidate` | 1.8507 |

## Direct launches and validation operations

The profiler observes launches from the worker and counts selected validation calls. It does not enumerate all descendants or measure each Git command’s latency. Counts are shown in observation order.

| Operation | Before | Reviewed |
| --- | ---: | ---: |
| `git.add` | 53, 53, 53 | 16, 16, 16 |
| `git.cat-file` | 28, 28, 28 | 34, 34, 34 |
| `git.commit` | 53, 53, 53 | 16, 16, 16 |
| `git.diff` | 2, 2, 2 | 2, 2, 2 |
| `git.init` | 29, 29, 29 | 5, 5, 5 |
| `git.merge-base` | 24, 24, 24 | 25, 25, 25 |
| `git.rev-parse` | 501, 501, 501 | 483, 483, 483 |
| `git_launch_attempts` | 690, 690, 690 | 581, 581, 581 |
| `subprocess_launch_attempts` | 713, 713, 713 | 606, 606, 606 |
| `contracts.resolve_contract` | 116, 116, 116 | 117, 117, 117 |
| `inventory.inspect_inventory` | 108, 108, 108 | 109, 109, 109 |
| `summarize.digest` | 4296, 4296, 4296 | 4339, 4339, 4339 |
| `summarize.summarize` | 27, 27, 27 | 28, 28, 28 |
| `summarize.validate_row` | 815, 815, 815 | 817, 817, 817 |
| `validate_calibration.validate_calibrations` | 55, 55, 55 | 56, 56, 56 |
| `validate_observations.validate_run` | 840, 840, 840 | 842, 842, 842 |
| `verify.historical` | 25, 25, 25 | 26, 26, 26 |
| `verify.reconcile_ledger` | 49, 49, 49 | 50, 50, 50 |
| `verify.verify_capture` | 26, 26, 26 | 27, 27, 27 |

## Interpretation limits

All six samples ran under the existing profiler's process guards. The guarded topology changes how nested worker controls delegate cleanup. Ordinary CTest timings and this profile have distinct execution boundaries. The prior ordinary runs took place on separate runner allocations. They provide independent historical observations and cannot be paired with these samples.

The baseline ran first in two of three pairs. Filesystem caches were uncontrolled and input hashing may warm files. The experiment has one host and three pairs. It cannot establish tail latency, exclude future timeouts, isolate physical-host contention or qualify unrelated mandatory runtime and regression checks.
