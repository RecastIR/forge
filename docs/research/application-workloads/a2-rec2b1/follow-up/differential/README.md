# A2.REC.2b.1a · Qualification stopped

**F1 is available for independent review. F2 remains open.** The Release
differential stage failed on December 13, 2026. The driver stopped before
Debug differential and the planned fresh Dev, Sanitize, Release and Xcode
aggregate campaign. There was no retry. Publication adds the retained
evidence only. It supplies no new test result or hosted qualification.

## Failed observation

[Original case and cleanup receipts](windows-x64/release/arithmetic/memory_or32rm/result.json)
· [Release suite](windows-x64/release/suite.json)
· [Stage log](release.log.txt)
· [Negative suite](negative-tests/suite.json)

The baseline variant of `arithmetic/memory_or32rm` at RVA `0x7fea`
exceeded the unchanged [10-second execution deadline](../../../../../../tests/differential/reference/docker_wine.py)
in [native.execute](../../../../../../tests/differential/native.py).
Reference validation, analysis, lifting and compilation passed. The owner
classified native execution as an infrastructure failure. Comparison did
not run. Both captured streams were empty. Cleanup confirmed that the
direct child was reaped and group 56152 was empty, with no cleanup error.
The recorded −9 is the cleanup return code. No normal exit was observed.
O2 passed within the same invocation. The baseline obligation remains
unsatisfied.

| Stage | Original run ID | Result |
| --- | --- | --- |
| Negative | `8D5DB8EA-D402-4EE1-8E79-B6030470F8DC` | 26/26 passed |
| Release differential | `D3F98532-DC8B-4814-B6F0-B36143ADD245` | Failed, 81/82 executed functions passed, 16 reference-only and two blocked |

All 100 Release references validated. The stage used Dev Forge with
Windows Release inputs and the [four-worker differential setting](../../../../../../.github/actions/differential-test/action.yml).
The earlier isolated replay used two differential workers. The separate
CTest settings remain Dev 3, Sanitize 2 and Release 1. No watchdog,
engineering target or selection changed.

The [host samples](differential.host) and [sampling code](isolate.py)
record the limits of attribution. The initial check found no competing
heavy tool. At 20:16:05.376 UTC the sampler recorded two TOOL.R7 matches.
The baseline compilation log and empty stream files have modification
times of 20:16:10.771 and 20:16:20.778 UTC. The 20:16:15.455 sample
recorded an unclassified process at 200% CPU. A rustc process was sampled
afterward at 20:16:35.602. No BUILD.1-V.2 match was sampled. The samples
cannot establish continuous isolation or attribute the timeout to
contention. Startup, execution and stream completion remain unresolved.

## Producer and custody

* Integrated base `827e96d753a96bbbc25a75735c802431c7b38947`.
  [PR state at the stop](remote-at-stop.json) records the then-reviewed
  head `3e6105148dd437e97d2b4304b1b361899e0b2557`.
* The production and unit correction is `fd30bef63792dcf47bac99bc71c45b9edc634d2d`.
  The paired recovery evidence is in `840b54ce1503d635f5fb0e830c3f2d8363b98b0e`.
  The checkout at the differential stop was `c5dfdf15f276c0c7bf4a5075b4a23e0ea56c683d`,
  tree `150647e93dcf9ce60e01f8d290580e34758827c5`. The two suite
  receipts retain their original executable hashes and input artifact ID.
* Frozen Windows input artifact `16685765070` had ZIP SHA-256
  `c9442120fbb9581c5266fa654f625fa32e7be4e3d96b4b0a406d03e84aa4877e`.
  The serial driver used copies of the fixtures and references with
  `FORGE_DIFF_INPUT_ARTIFACT=16685765070` and `FORGE_DIFF_JOBS=4`.
  It invoked `./tools/test-forge.sh --differential-negative` followed by
  `./tools/test-forge.sh --differential-release` with the distinct
  `FORGE_TEST_RUN_ID` values above. Release exited 1.
* The JSON receipts are unchanged copies. The published stage log
  substitutes `$BUILD_ROOT` for the local build path. The
  [original manifest excerpt](retained.sha256) identifies local paths
  and hashes before publication, including both native binaries, streams,
  IR, original log, suite reports and focused records. The full
  [archive digest](archive.sha256) identifies the private local
  `build/tmp/rec2b1a/stopped/evidence.tar`. The private archive retains
  all case reports, logs, build outputs, fixtures and the complete manifest.
  Only the failing case's individual report is reproduced here.
* The [original aggregate failures](../../validation.md) remain Dev 85/89
  and Sanitize 88/89. The original Dev root remains quarantined, with
  owner marker, progress, JUnit and memory evidence intact. This
  differential cleanup concerns a separate producer and does not retire
  the original owner.

## Scope of the retained checks

The canonical Python inventory passed 15/15. Focused Dev passed 14/14
and focused Sanitize passed 3/3. Formatting, full lint across 157
translation units, structural and historical checks passed. Both
qualification reports covered 32 forms and 29 active contracts with
zero changes requiring review. The [isolated timings](../diagnosis.md)
leave only 0.354 s of Dev console headroom and 18.890 s for corrected
Sanitize executable. Focused observations cannot complete aggregate
qualification.

The preflight recorded at `c5dfdf15f276c0c7bf4a5075b4a23e0ea56c683d`
selected both capture paths, 16 jobs and all 24 mandatory claims under
the [existing hosted proposal](../../hosted.md). That was a local
selection observation. No hosted campaign ran. Further investigation
of the timeout and any qualification attempt require separate direction.
