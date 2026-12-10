# BUILD.0d native profile and cost attribution

The [approved diagnostic](https://github.com/RecastIR/forge/actions/runs/48532833683) completed all six planned measurements on one Apple Silicon runner. The reviewed whole-process median was **14.0896 seconds**, down **0.6985 seconds (4.72%)** from 14.7881 seconds. The three reviewed observations fell within the engineering targets for this diagnostic. **BUILD.0d remains blocked for ordinary qualification.** The profiles do not explain the 26.7358-second ordinary Dev sample or replace the failed mandatory gates.

## Which experiment ran

[The executed workflow and driver](https://github.com/RecastIR/forge/commit/b0de8a7b32d48302b0f76f7c045f2f7908f84525) came from the concurrent BUILD.0d.1 follow-up. They measured baseline `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` and candidate `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` with the unchanged candidate profiler and ownership implementation. This report analyzes that same job. No second dispatch was made.

The [original proposal](https://github.com/RecastIR/forge/blob/7f1ad5bfb533c2cf4a8fef2213369056da17acd9/docs/research/compilation-validation/build0d/native-followup-proposal.md) put the baseline first in all three pairs. The [BUILD.0d.1 plan](https://github.com/RecastIR/forge/blob/81d4b1e0b17845429a0c382af11793e32cc13806/docs/research/compilation-validation/build0d/native-measurement-proposal.md) reversed the middle pair before measurement. The observed order was baseline, reviewed, reviewed, baseline, baseline, reviewed. All six results are retained. Both arms used CPython 3.12.10 from the runner installation and the same outbound-network restriction. Ordinary CI uses a virtual environment and CTest, while this profile uses guarded workers. Filesystem caches were uncontrolled.

| Pair | Baseline process (s) | Reviewed process (s) | Reviewed minus baseline (s) |
| --- | ---: | ---: | ---: |
| 1 | 14.0487 | 14.0896 | +0.0409 |
| 2 | 14.7881 | 13.1387 | −1.6494 |
| 3 | 18.9615 | 14.4039 | −4.5576 |

The largest paired reduction coincided with a slow baseline. Pair one was slightly slower on the reviewed revision. The median difference therefore describes these observations and does not predict the improvement on another allocation. [All six phase profiles](phase-comparison.md) and [machine-readable results](profile-analysis-48532833683.zip) retain the chronology, timings and limits.

## What the measurements explain

* Median per-test setup summed over each suite fell from 3.1396 to 1.3030 seconds. Part of that work moved to class fixtures. Summing both setup intervals within each attempt before taking the median gives **5.9018 to 4.9942 seconds**. Timings include the seven additional required controls.
* Baseline slot 05 took 4.1761 seconds more suite time than baseline slot 04. Setup in `test_validation_budget` accounted for 2.4952 seconds of that difference. Within that interval the `BatchSourceTests` setup component alone grew from 0.8368 to 2.9435 seconds. Its measured own and waited-child CPU grew by only 0.0582 seconds in total. Both slots launched 690 direct Git processes. The timing evidence cannot distinguish command startup, filesystem service time and scheduling. The slowdown supports avoiding repeated fixture construction. It does not reproduce either 30-second timeout.
* The three reviewed `BatchSourceTests` setup totals were 0.2675, 0.2625 and 0.4706 seconds. Direct Git launches fell to 581 in every reviewed sample. Worker and root cleanup each took under 0.002 seconds per sample. A clean owner shutdown was mandatory in every observation.
* The four-capture ledger setup still used a median of 2.8356 seconds, including 2.6928 seconds of own CPU and zero waited-child CPU. This phase exercises reconstruction and validation of historical evidence. A change to Git command volume would not directly address it.

### The next source of measurable work

Three [capture-verification tests](https://github.com/RecastIR/forge/blob/fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184/tests/benchmarks/compilation/test_summary.py) issue four source-applicability comparisons. They check later working-tree edits, recorded workflow identity and a summary-only change followed by a build identity change. Their bodies took 2.8489, 3.3653 and 3.3729 seconds on the reviewed source. The median within-sample shares were **23.67% of suite wall time** and **38.07% of waited-child CPU**. Those bodies also include commits, provenance checks, validation and assertion work. Their full duration cannot be attributed to individual Git commands.

One supplemental Linux run of those three methods observed 311 direct Git launches within the methods. Of these, 270 occurred in the four calls to [compare](https://github.com/RecastIR/forge/blob/fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184/docs/research/evidence_revisions.py). Those 270 include 168 path lookups and 88 commit rechecks on the absent-path fallback. Seven further launches occurred outside the test methods. The [companion trace](https://github.com/RecastIR/forge/blob/ec2666f2a860ce94e0f7802c9da7703d90a35cea/docs/research/compilation-validation/build0d/profile-48532833683.md#disposition-of-the-remaining-cost) records 302 reader calls across the bodies. The count of 311 here includes nine additional Git fixture operations. All three tests passed. [Local call counts](applicability-counts.json) describe a separate Linux observation. [Native phase attribution](control-attribution.json) uses the six original Mac reports.

Repeated path resolution within a single source comparison warrants investigation. The data do not yet justify a change to the shared reader. Any candidate must demonstrate equivalent results for missing revisions or objects, absent and overlapping paths, moving refs and malformed responses. The [prior Git probes](rejected-identity-batching.md) showed specific differences in the simple alternatives. These measurements do not authorize a result cache, relaxed evidence checks or a longer deadline. No shared validator or required test was changed for this experiment.

## Qualification and resources

Both [ordinary run 48457315159](https://github.com/RecastIR/forge/blob/7f1ad5bfb533c2cf4a8fef2213369056da17acd9/docs/research/compilation-validation/build0d/native-qualification.md) and [publication run 48464197662](https://github.com/RecastIR/forge/blob/4baa9924e18a095213d2a8908badc05f6eee6b3b/docs/research/compilation-validation/build0d/publication-48464197662.md) used the same compilation implementation. All four summaries passed 257 tests with zero skips. Their descriptive median was 16.5288 seconds and the maximum was 26.7358 seconds. The Dev nested standalone runtime assertion in the first run and the Sanitize `lift` timeout in the second run independently prevented complete qualification. Both aggregate gates failed. The diagnostic did not exercise these two failing stages.

The single [macOS job](https://github.com/RecastIR/forge/actions/runs/48532833683/job/149104388991) ran from 11:16:26 to 11:18:27 UTC on December 10, 2026. The runner was allocated for **121 seconds** after **302 seconds** queued. The workflow used 23 seconds from job start through preparation, 93 seconds in the campaign step and about 2 seconds in upload. The campaign's initial identity checks took 0.605 seconds and the six complete profiler commands took 91.137 seconds in aggregate. Checkout retirement took 0.337 seconds with no errors. The fine-grained intervals overlap the step timing. These values measure elapsed occupancy. No retry or other dedicated allocation was used.

The pre-dispatch Linux check ran a separate local draft with host validation replaced by explicit Linux identification. One baseline and one reviewed worker passed in 7.8957 and 7.5519 seconds. The draft was never dispatched. Local receipt mutations exposed missing worker cleanup, incompletely retired workers and groups, input changes and missing inventory IDs. The timeout control retained a timeout outcome. The three-method call-count observation took 0.654 seconds. These data are supplementary to the Mac receipts.

## Retention and reproduction

The [primary archive](https://github.com/RecastIR/forge/blob/ec2666f2a860ce94e0f7802c9da7703d90a35cea/docs/research/compilation-validation/build0d/profile-48532833683.zip) retains the exact 680,835-byte GitHub artifact as `observations.zip` alongside the executed workflow, driver, logs and job records. The [analysis archive](profile-analysis-48532833683.zip) supplies the independent scripts, phase results and separate Linux inputs. Its [manifest](profile-analysis-48532833683-manifest.json) binds the analysis to the primary archive by commit, path, member and digest. The original artifact's SHA-256 is `0550d24bae277c1a935d43758e8b6c3e2f3207e651a4a4f85479a435f07db0cf`. All 50 indexed payload files matched their checksums. The independent review checked the ordered inventories and both levels of process retirement in every sample.

Extract the analysis archive, then unpack the primary archive's `observations.zip` into a new directory called `raw` within that analysis directory. Run these commands there with an unused output directory.

```sh
python3 -B analyze.py raw replay
python3 -B analysis/attribute.py raw replay/phase-comparison.json
```

For the local count probe, run `python3 -B analysis/count_calls.py PATH_TO_CLEAN_CANDIDATE` on Linux at the frozen reviewed revision. The native analysis is read-only. The count probe runs only the three named local methods.

This supplement extends the original BUILD.0d evidence branch. It leaves the tested implementation, ordinary workflow and previous captures intact. BUILD.0d.2 incorporates this [independent analysis](https://github.com/RecastIR/forge/commit/7f1ad5bfb533c2cf4a8fef2213369056da17acd9) in PR #98. The two original proposal and qualification links point to their historical versions.
