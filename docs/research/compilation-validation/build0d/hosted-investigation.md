# BUILD.0d: retained hosted failure investigation

This investigation read existing GitHub run metadata, job logs and artifacts. It
requested no new CI runs, retries, native experiments or cancellations. These are
historical observations, not qualification of the BUILD.0d implementation.

## Retained receipts

`hosted-receipts.zip` contains 59 members (1,282,204 bytes), SHA-256
`7e4b8b16a34af2a5e01e5b2ce63295dac01ba97140e9a4abe8e07fb0e39c9289`.
The archive contains the complete fetched logs for ten native jobs and the two
failed regression jobs; original run and job API responses; the two original
failure diagnostic archives; exact extracted CTest XML from six native jobs;
passing producer, inventory and stage receipts; artifact metadata; Git tree API
responses; a derived comparison; and the ordered 250-test inventory.

`hosted-receipt-manifest.json` records member sizes and SHA-256 identities,
plus each original artifact's ID, GitHub digest, exact downloaded ZIP digest,
expiration time and selected member identities. All six downloaded archive
digests matched GitHub's recorded digest. The two failure diagnostic ZIPs are
retained whole. For four larger passing timing archives, only the exact
qualification/timing members relevant here are included; unrelated memory-event
binary payloads are not needed to interpret summary timings. The complete six
original downloaded ZIPs remain in scratch.

`hosted-comparison.json` is an analysis record, not a new qualification
ledger. The raw XML, logs and metadata in the receipt bundle are the retained inputs
for the derived comparison. Its member digest index permits offline integrity
checking; it does not authenticate remote API responses.

## Native observations

Durations below are the exact CTest XML values. A timeout duration is censored by
the 30-second watchdog, not the time the full suite would have needed.

| Run / native job | Summary seconds | Summary result | Full CTest result | Unittest output |
| --- | ---: | --- | --- | --- |
| Failure A: `48425406448` / Dev `148739505637` | 25.3320 | Passed | 76/76 passed, no skips | All 250, 24.925 s |
| Failure A: `48425406448` / Sanitize `148739505660` | 30.0507 | Timeout | 75/76 passed, no skips | 231 named records visible; no completion summary |
| Failure B: `48438425888` / Dev `148785348707` | 30.0227 | Timeout | 78/79 passed, no skips | 205 named records visible; no completion summary |
| Failure B: `48438425888` / Sanitize `148785348762` | 23.2432 | Passed | 79/79 passed, no skips | All 250, 22.786 s |
| Exact main: `48426558754` / Dev `148744493268` | 18.0949 | Passed | 79/79 passed, no skips | All 250, 17.809 s |
| Exact main: `48426558754` / Sanitize `148744493185` | 19.1603 | Passed | 79/79 passed, no skips | All 250, 18.639 s |

All four completed suites execute the identical ordered 250-test inventory. Its
newline-delimited SHA-256 is
`fce764b258c18a11b7093efd1538a05b744c099a712f032c909ad1dcc7a4c001`.
The inventory is retained in `authoritative-hosted-suite-inventory.txt`.

The increase from 76 to 79 CTests adds `entry_lifecycle_evidence`,
`entry_lifecycle_observer`, and `windows_entry_lifecycle`, with no removals.
It does not increase the summary's 250 unittest cases. GitHub tree API responses
for both PR merge producers confirm the same
`tests/benchmarks/compilation` subtree as exact main:
`f313ab671eb541928142cf3663414c6e5630425c`. This establishes that subtree's
identity, not identity of the whole repository or every external dependency.

The actual test producers differ from PR heads:

| Run | PR head / push head | Actual tested producer |
| --- | --- | --- |
| A | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | `d827b80919cb776dd08b473cc8f2b180ca3be337` |
| B | `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf` | `0476ca01e6f2a508dec56ed28c8ab5f6dc2f8c00` |
| Exact main | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | same |

Additional successful post-FIFO-correction observations were located and their
full logs and run/job metadata retained:

| Run | Context | Dev summary | Sanitize summary |
| --- | --- | ---: | ---: |
| `48398325448` | Corrected MEM.G10 PR head `c86eb85` | 19.58 s | 18.00 s |
| `48412475259` | Main `9f292d0` | 18.43 s | 18.75 s |

These extra values are rounded job-log values; their timing artifacts were not
downloaded. Both pairs execute 76 CTests successfully. The inspection selected
specific relevant successes and failures; it is not an unbiased reliability
sample and does not establish a timeout probability.

## What the 25-second tracebacks establish

### Failure A: fixture cleanup, followed by continued progress

The diagnostic fires during
`BatchSourceTests.test_object_lookup_resolves_moving_references_again`:

```text
shutil.py:662 _rmtree_safe_fd
shutil.py:759 rmtree
tempfile.py:934 _rmtree
tempfile.py:954 cleanup
unittest/case.py:597 _callCleanup
unittest/case.py:671 doCleanups
unittest/case.py:638 run
...
test_summary.py:652 <module>
```

The snapshot is in temporary fixture deletion, not source validation. The test
then reports `ok`. Another 33 named test records follow before CTest kills the
suite at 30.0507 seconds. The final visible record is
`test_observer_exception_after_spawn_still_reaps_worker ... ok`.

### Failure B: fixture commit construction, followed by continued progress

The diagnostic fires while setting up
`test_missing_object_after_success_is_not_hidden_by_a_prior_snapshot`:

```text
selectors.py:415 select
subprocess.py:2115 _communicate
subprocess.py:1209 communicate
subprocess.py:550 run
test_validation_budget.py:25 git
test_validation_budget.py:35 commit
test_validation_budget.py:54 setUp
unittest/case.py:586 _callSetUp
unittest/case.py:630 run
...
test_summary.py:652 <module>
```

The active subprocess operation belongs to temporary repository construction.
The missing-history assertion has not yet started at that snapshot. The test
then reports `ok`, followed by ten more named test records before CTest kills
the suite at 30.0227 seconds. The final visible test is
`test_mutation_after_source_loading_still_reaches_raw_evidence_validation ... ok`.

### Passing A Dev also emits the diagnostic

The successful 25.332-second Dev execution reaches the same fixed diagnostic
time during the penultimate process-escape control, in
`profile_ownership.py:213 observe` called by `profile_validation.py:285
run_attempt`. That test and the final process-creation guard test pass. The
traceback is a snapshot of accumulated runtime, not a failure result in itself.

### Confidence and limits

High confidence: both observed failures exhaust the complete-suite deadline;
the suite continues making progress after each diagnostic, and several
successful runs already have limited headroom. The late test names do not
establish a persistent hang in that test. Repeated fixture construction and
deletion are directly observed phases that need local measurement.

Not established by these receipts: per-test latency, whether a particular Git
operation stalled unusually, total Git startup cost, filesystem service time,
CPU versus wait time, or external resource contention. CTest buffers the test
output, so GitHub timestamps on the printed unittest lines are not individual
execution timestamps. Each traceback contains only one thread's instantaneous
stack. Neither failure retains a process-tree snapshot. A `/bin/ps: Operation
not permitted` message appears at the outer watchdog boundary in both job logs;
these receipts do not establish its source or a causal relationship to the
earlier elapsed time.

## Comparable host and execution configuration

All six principal samples use macOS 26.7.2 / build 25G332, ARM64,
`macos-26-arm64` image `20261130.0538.1`, three CPUs and 7 GiB RAM. Tooling is
CPython 3.12.10, Apple clang 21.0.0 (`clang-2100.1.1.101`), Xcode 26.6 build
17F113, SDK 26.5 build 25F70, CMake 4.5.1 and pinned LLVM 23.1.5 (archive
SHA-256 `503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b`).
The passing producer receipts include these identities. Failed jobs retain
the same host probe and tool provisioning details in their logs.

Dev CTest uses three workers and Sanitize two, but the summary runs serially.
In Dev it starts after all other tests finish. In Sanitize it starts after the
ordinary parallel tests settle, then the remaining serial `build_config` and
`guest_image` tests run after it. No same-invocation CTest overlap is visible
during the summary interval. Separate jobs use separately identified runners;
their wall-clock overlap is not evidence of CPU competition on one machine.
The Python validator itself is not sanitizer-instrumented.

Overall CTest wall times reported in the job logs are A Dev 683.97 s,
A Sanitize 1343.65 s, B Dev 668.89 s, B Sanitize 1307.36 s, main Dev
504.51 s and main Sanitize 1201.01 s. These surrounding suites differ in
inventory and preceding work; none is a controlled before/after experiment.

## Primary failures and downstream evidence failures

The only failing CTest in either failed job is the summary timeout.
The required native producer publication is then skipped.

In A, Sanitize does not publish complete tested-native evidence or run its
Debug differential comparison. Independent CPU validation succeeds through
the Dev producer. Aggregate regression and managed-memory qualification fail
because required Sanitize/Debug evidence is missing or incomplete.

In B, Dev fails before publishing `build/dev/producer.json`. The independent
Darwin CPU producer subsequently reports that exact missing file for both its
ordinary and deliberate-failure-control invocations. The control verifier
then reports `independent control lacks forge-baseline/cpuq_add8`. These are
downstream missing-producer failures, not observed CPU semantic mismatches.
Windows independent references still execute. Aggregate regression correctly
rejects missing Dev native/Release differential evidence, and the required
memory-event gate also fails. Sanitize itself passes.

The original failures remain failures. This record does not relabel them as
successful qualification, and a later passing run does not erase them.
