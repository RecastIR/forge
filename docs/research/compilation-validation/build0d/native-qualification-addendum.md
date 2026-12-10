# BUILD.0d.1 — Native performance acceptance and qualification

This addendum extends the [BUILD.0d investigation](README.md) using ordinary
[Forge CI run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159),
attempt 1, workflow run number 513. The original investigation, failed
observations, local measurements and regression controls remain unchanged.

## Disposition

**Outcome C: native performance acceptance and qualification remain blocked.**
The existing run completed with failure. Dev's complete summary passed in
**26.7358 seconds**, leaving **3.2642 seconds** before its unchanged watchdog.
Sanitize's summary passed in **13.8613 seconds**, with **16.1387 seconds** of
headroom. Both execute all 257 required unittests without failures or skips.

The descriptive median of these two completed configuration samples is
**20.29855 seconds**. The median-at-most-15-second target and the
every-sample-below-20-second target are both unmet. Sanitize's faster sample
does not establish adequate headroom for Dev.

Separately, Dev's `build_config` fails a nested runtime-only `runtime_contract`
check. The resulting missing native producer prevents complete downstream CPU,
Release/negative differential and managed-memory qualification. This primary
failure is not the summary watchdog and is not an observed CPU semantic mismatch.

The targeted local investigation below does not establish a justified further
implementation correction. The [focused native measurement proposal](native-measurement-proposal.md)
therefore requests the explicit authorization required by task section 8. Its
single allocation is capped at 15 runner-minutes and diagnoses summary cost
only. The [runtime-contract investigation](native-runtime-contract-failure.md)
remains a separate unresolved qualification blocker. Neither investigation has
been replaced by another ordinary run of unchanged source.

No additional implementation change, dedicated native experiment, rerun or
cancellation has been made. This is a preserved failure/acceptance checkpoint,
not closure or a recommendation to merge.

## Source identity

| Identity | Revision |
| --- | --- |
| Implementation baseline | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` |
| Reviewed BUILD.0d implementation | `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` |
| Actual tested merge revision | `8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67` |
| Reviewed and merge tree | `ba7842a345c5ddaa433f72aac93ca5a3b4954aef` |

The merge commit has the implementation baseline and reviewed BUILD.0d commit
as its parents. Its entire tree equals the reviewed tree. Native execution must
remain attributed to the actual producer revision; a later documentation commit
does not become the revision that executed these tests.

Dev's checkout log, Sanitize's producer and the presets producer agree on this
merge identity. Dev has no complete native `producer.json`; the checkout identity
must not be confused with successful producer publication. The raw commit/tree
comparison is retained in the receipt bundle's `metadata/source-identities.json`.

## Actual native observations

The exact values below come from `required-tests.xml`, not rounded job-log
output. Each configuration contributes one observation.

| Configuration / job | Summary CTest seconds | Watchdog headroom | Unittest body seconds | Native CTest outcome | Native producer |
| --- | ---: | ---: | ---: | --- | --- |
| Dev / `148850135759` | 26.7358 | 3.2642 s / 10.8807% | 26.105 | 78 passed, 1 failed, 0 skipped | Not published |
| Sanitize / `148850135755` | 13.8613 | 16.1387 s / 53.7957% | 13.537 | 79 passed, 0 failed, 0 skipped | Published and verified |

The fraction is the remaining portion of the 30-second watchdog budget. Both
summary durations are completed-suite measurements, even though the enclosing
Dev job failed elsewhere. Neither summary is timeout-censored.

Both verbose execution streams exactly match the reconstructed 257-case loaded
inventory. Dev's 25-second diagnostic interrupts the printed record for
`test_outer_timeout_retires_an_active_nested_worker`; that case subsequently
prints `ok`, all remaining cases execute, and the final result is `OK`. Its
traceback is in `await_ready`, called through the existing synchronized
`run_attempt` control. This identifies the work active at 25 seconds, not the
dominant accumulated cost or a persistent hang.

Sanitize publishes the configured 79-case `inventory.json`, stage outcomes and
complete native producer. The existing `tools/host_evidence.py::verify` accepts
those exact receipts with run identity
`48457315159-1-8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`.
Dev's XML records 79 executed CTests, but its top-level `inventory.json` and
`producer.json` are absent because publication follows successful native
verification. Its observed execution inventory is retained without manufacturing
a configured inventory or treating a nested execution-retirement producer as a
substitute.

### Host and toolchain comparability

Dev's logged host probe and Sanitize's producer report the same admitted profile:

| Property | Observed value |
| --- | --- |
| Runner assignment | `macos-26`, ARM64, baseline toolchain |
| OS | macOS 26.7.2, build `25G332` |
| Image | `macos26`, version `20261130.0538.1` |
| Resources | 3 reported CPUs, 7 GiB RAM |
| Python / Git | CPython 3.12.10 / Git 2.56.1 |
| Compiler | Apple clang 21.0.0, `clang-2100.1.1.101` |
| Xcode / SDK | Xcode 26.6 (`17F113`), SDK 26.5 (`25F70`) |
| Build / LLVM | CMake 4.5.1, LLVM 23.1.5 |
| LLVM archive SHA-256 | `503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b` |
| Python build dependencies | Conan 2.34.0, Unicorn 2.1.4; Dev provisioning also pins Ninja 1.11.1.4 |
| Ordinary scheduling | Three build workers; Dev CTest 3 workers, Sanitize 2; summary remains serial |

The Dev and Sanitize runners are separately identified as `GitHub Actions
1000006388` and `GitHub Actions 1000006387`. Their shared profile does not imply
shared physical resources or a controlled contention comparison. The principal
historical samples use the same recorded image, OS, Python, compiler, SDK,
CMake and LLVM identities. Native CPU/I/O contention telemetry is unavailable.

## Required qualification gates

| Requirement | Actual outcome |
| --- | --- |
| Linux formatting, structural validation and retained BUILD replay | Passed |
| macOS Release/Xcode/layout presets and lint | Passed; producer and analysis receipts retained |
| Dev native build and complete CTest acceptance | Failed: `build_config` is the sole failing outer CTest |
| Sanitize native build, all 79 CTests and native oracle validation | Passed |
| Native publication | Sanitize published; Dev publication skipped after the required failure |
| Debug differential | Completed through Sanitize; 75 passing executions, 16 reference-only and 2 deliberately blocked fixture entries under the existing inventory |
| Release and negative differential | Not executed after Dev failure; required evidence remains absent |
| Independent Windows CPU reference | Completed from independently prepared CPU inputs |
| Darwin CPU ordinary and deliberate failure-control observations | Failed during target setup because Dev `producer.json` is absent |
| Windows executable reference | Required stages completed |
| Ordinary Windows integer/CRT/page/startup comparisons | Not run because the Dev native-tool output is absent, despite the enclosing independent-reference job being green |
| Independent CPU acceptance / original failure control | Aggregate step failed on missing target observations |
| Ordinary regression and required named-claim acceptance | Failed; all existing selections remain required |
| Managed-memory acceptance | Failed on missing Dev native producer |

The ordinary failure-control receipt is not a successful demonstration of its
intended negative case: target setup failed before the requisite independent
observations existed. Windows reference completion cannot replace them.

Failure-only upload steps and source-inapplicable legacy/query captures are
distinct from these missing required stages. Linux lint setup is intentionally
skipped when the ownership calculation assigns it no translation units. None of
the 257 summary unittests or 79 observed native CTests is skipped. The retained
final jobs and aggregate report preserve the exact step dispositions.

### Primary runtime failure and diagnostic limit

`test_runtime_only_without_compiler_packages` fails at its second nested CTest
invocation, after requesting `FORGE_ENABLE_SANITIZERS=ON` and rebuilding the
runtime-only configuration. Its `runtime_contract` returns failure after 3.96
seconds; the other eight nested CTests pass. The outer Dev `runtime_contract`
passed in 2.83129 seconds. `build_config` executes 25 unittests with one failure,
in 480.067 seconds of CTest time; that duration is not a watchdog timeout.

The retained message combines sleep/signal checks, thread-retirement trials and
final instance destruction. The actual failing predicate is not identified.
The later assertions verifying every compile command's sanitizer flags were not
reached. The nested temporary build was retired, so its executable identity,
cache, compile commands and detailed original log are unavailable. The complete
available diagnostic archive and outer captured failure output are preserved.
The [focused failure record](native-runtime-contract-failure.md) identifies the
smallest diagnostic follow-up without guessing a production correction or
weakening the contract.

## Unchanged engineering targets

The watchdog remains 30 seconds. The complete-suite median target remains at
or below 15 seconds, and every observed native qualification sample should be
below 20 seconds. Exact CTest XML elapsed time is used for watchdog headroom;
the unittest body's own elapsed time is recorded separately.

One observation from each configuration supplies a descriptive two-sample
median, not a latency distribution for either configuration. Any missed target
remains explicit and requires the maintainer's acceptance of the stated
deviation before closure.

## Historical comparison

The exact historical inputs remain in [hosted-comparison.json](hosted-comparison.json)
and [hosted-receipts.zip](hosted-receipts.zip), with their original identities.

| Retained observation | Summary CTest seconds | Interpretation |
| --- | ---: | --- |
| INT.1b Dev, run 48425406448 | 25.3320 | Completed 250-case suite |
| INT.1b Sanitize, same run | 30.0507 | Watchdog-censored failure; no complete-suite duration |
| INT.2a Dev, run 48438425888 | 30.0227 | Watchdog-censored failure; no complete-suite duration |
| INT.2a Sanitize, same run | 23.2432 | Completed 250-case suite |
| Exact-main Dev, run 48426558754 | 18.0949 | Completed 250-case suite |
| Exact-main Sanitize, same run | 19.1603 | Completed 250-case suite |

The two timeout durations are excluded from completed-suite medians and speedup
calculations. The completed historical samples have the same ordered 250-case
inventory. The reviewed candidate contains those 250 cases in their original
relative order plus seven required regression controls, for 257 cases.

Matching image and toolchain identities improve the relevance of a comparison;
they do not control preceding CTest work, filesystem cache state, physical host
contention or independently allocated runners. Native elapsed differences must
not be presented as a controlled causal speedup estimate. The selected
historical successes and failures are not an unbiased reliability sample.

## Inventory and correctness preservation

Local collection from the exact reviewed source selects the same nine unittest
modules as `test_summary.py`. The ordered 257-case inventory, one UTF-8 ID per
line with a final LF, has SHA-256
`a00eb4c5a2bb037e60bdb7d7e8a615b5d4afa92222b38ae5f386e0c314874cc3`.
This is a reconstructed loaded inventory, not additional native profiler
telemetry. Each native XML execution inventory must match it exactly.

| Module | Required cases |
| --- | ---: |
| `test_summary` | 34 |
| `test_inventory` | 31 |
| `test_observations` | 40 |
| `test_verification` | 16 |
| `test_ledger_evidence` | 18 |
| `test_calibration_evidence` | 21 |
| `test_profile_compatibility` | 32 |
| `test_validation_budget` | 19 |
| `test_profile_validation` | 46 |
| **Total** | **257** |

The existing seven BUILD.0d additions remain required: private-copy restoration
and mutation isolation; partial-restoration cleanup; capture and batch fixture
construction budgets; complete observer inventory with one copied mutable row;
passive profiler order; and failed-class-fixture inventory/cleanup observation.
The original missing-object-after-success, moving-reference, literal path,
missing-history, mutation and process-ownership controls remain intact.

This addendum changes only research documentation and retained receipts. It
does not alter validators, history readers, fixture behavior, CTest selection,
scheduling, watchdogs, qualification predicates or required reference stages.
All 18 active ordinary observation contracts remain unchanged; no successor or
unrelated qualification metadata regeneration is needed.

## Conditional remaining-cost investigation

The Dev observation activates Outcome C. A bounded local check used the existing
profiler once against the unchanged reviewed implementation and retained all
original inputs and validation outcomes. The new source/input digest is
`4480ddf76b0840430a71cde9d568ad3f4afa67969fb45b0e9762cbf66a14e2c1`
before and after the attempt.

| Supplemental Linux measurement | Observation |
| --- | ---: |
| Complete instrumented suite / whole worker process | 6.833207 / 6.962014 s |
| Loaded / executed / skips | 257 / 257 / 0 |
| Direct Git / all direct subprocess launch attempts | 581 / 606 |
| Four-capture ledger class setup: wall / own CPU / child CPU | 2.070552 / 2.066725 / 0 s |
| Outer-timeout control named in native traceback | 0.207182 s |
| Tracked direct children retired | 606 / 606; root cleanup confirmed |
| Own process RSS high-water | 117,227,520 bytes |

The four-capture reconstruction is about 30% of this local suite, but it already
prepares each distinct capture once. In the previously retained cProfile record,
its 4.804764-second traced class setup contains 0.318645 seconds of archive
extraction and 0.183107 seconds of explicit JSON parsing; fresh contract and
summary/validation calls account for about 4.195499 seconds. These nested
diagnostic intervals overlap and are not additive or ordinary acceptance timings.

Reusing immutable extraction alone has no demonstrated sufficiently large
native benefit. Replacing the four fresh validations with earlier outcomes would
weaken the task's requirements. The largest local class setup launches no Git
children; 581 launches therefore cannot establish the native bottleneck. Shared
identity lookups retain their reviewed literal-path, missing-object and moving-ref
semantics, including the documented rejected batching counterexamples.

Evidence parsing/hashing, path validation, source lookups and process startup
remain legitimate native measurement targets. The local outer-timeout and cleanup
controls pass with confirmed retirement. No additional source change is justified
by these observations alone. The next measured comparison must distinguish these
costs on the native host while preserving every validation invocation and mutation
control.

## Local validation and resource safety

Full compilation discovery passed **282/282** tests, no skips, in 11.594 seconds
of unittest time / 11.853289 seconds of process wall time. It includes live
observer controls and historical replay. The same four exact historical producer
commits required by ordinary CI were fetched before replay; missing history was
not skipped or replaced with current source.

Structural qualification passed with all 18 active observation contracts
unchanged. Exact archive/member digests, the two native execution inventories,
the existing Sanitize/presets producer verifiers and the original archive
identities were checked. An independent read-only review reproduced the timing,
inventory and resource calculations.

Local `make format-check` is blocked because CMake is unavailable; `make lint`
is blocked because the lint preset is not provisioned. The original ordinary
run's Linux formatting and native macOS lint both pass. No local C++ build or
native runtime reproduction is claimed.

No ownership mechanism changed. Private Git fixture storage, fresh readers,
partial-construction cleanup, worker/root group ownership, signal-before-reaping,
and Darwin FIFO retirement remain required. The local profile confirms tracked
child and root cleanup; both native summary inventories exercise the existing
adverse controls. This does not resolve the separate nested runtime-contract
failure or qualify the incomplete Dev producer. The Python summary is not
ASan/UBSan-instrumented simply because it runs in the Sanitize job.

## Retention and reproduction

[native-receipts.zip](native-receipts.zip) and
[native-receipt-manifest.json](native-receipt-manifest.json) extend the existing
BUILD receipt mechanism. [native-assessment.json](native-assessment.json) is the
derived analysis, not a new qualification ledger. [archives.json](archives.json)
adds the new archive identity while retaining both earlier entries unchanged.

The bundle preserves full logs for all 14 allocated jobs; final run, job and
artifact API metadata; exact summary XML and stage receipts; Sanitize's configured
inventory and producer; complete original Dev failure and presets diagnostic
ZIPs; independent reference/CPU and aggregate report bytes; complete new local
discovery/profile observations; source and executed inventories; and source/tree
identity receipts. Original archive ZIP digests match GitHub's metadata.

Generated native memory-event/retirement executables, object files, LLVM IR and
execution stdout/stderr members are omitted from the new bundle, with every
omission identified in its manifest. Their JSON receipts are retained; those
receipts do not substitute for the omitted observations or permit fresh offline
replay of them. The tested Sanitize executable archive and Windows fixture-input
archive were not downloaded; their published identities remain in the retained
artifact metadata. This record preserves timing and gate-failure interpretation,
not a claim that every native binary has been durably retained or that the whole
pipeline can be replayed without rebuilding. Original BUILD historical capture
archives remain unchanged and pass their existing replay checks.

After extracting the bundle, compare each member's SHA-256 and byte count with
`native-receipt-manifest.json`. `required-tests.xml` supplies the exact duration
and verbose execution inventory. For the complete Sanitize receipt, invoke the
existing `host_evidence.verify` with role `sanitize`, label `macos-26`, toolchain
`baseline`, and the exact run/merge identity above. Dev must remain incomplete;
do not synthesize its missing producer or configured inventory. The final
aggregate JSON and log establish the failed required gates independently of the
derived assessment.

## Actual resource consumption

This accounting covers run 48457315159 and local follow-up work through evidence
preparation. Job timestamps measure observed runner occupancy, not billed minutes
or CPU utilization.

| Existing ordinary macOS allocation | Observed elapsed time |
| --- | ---: |
| Dev | 21 min 13 s |
| Sanitize | 26 min 44 s |
| Presets/quality | 19 min 37 s |
| **Three macOS allocations, total** | **67 min 34 s / 4,054 s** |

All 14 allocated jobs total **82 min 30 s / 4,950 s**. The workflow spans
30 min 53 s from its start to final API update. Two source-inapplicable jobs
received no runner allocation and are excluded; their API timestamps have a
negative one-second span and are not treated as consumed time.

This follow-up retrieved **21 artifact ZIPs, 48,587,837 bytes**, and adds one
6.962014-second profiled worker execution plus the 11.853289-second full local
discovery process. Receipt parsing, hashing, packaging and small structural
checks are additional local work and were not separately metered. The original
BUILD.0d's 19 profiler attempts, six direct attempts and historical retrieval
accounting remain intact in its original report.

Dedicated native experiments, requested retries and requested cancellations:
**zero**. Publication of this addendum occurs only after the inspected run has
completed. Its automatically triggered ordinary publication workflow is separate
resource consumption and is reported in the PR status rather than repeatedly
committing equivalent CI receipts. A materially different new observation must
remain visible and cannot erase this failure or supply acceptance by itself.

## Remaining reliability uncertainty

These ordinary native observations cannot establish a statistically meaningful
timeout probability, a high-percentile runtime or immunity to hosted latency.
The Python summary itself is not sanitizer-instrumented; Dev and Sanitize
execute it after different native workloads. Serial CTest registration excludes
overlap inside that invocation, not all external host activity.

Ordinary receipts do not measure per-test native CPU/I/O cost, Git process
startup cost, physical-host contention or complete process-tree peak memory.
The retained Linux count of 581 Git launch attempts is an operation count, not
proof that Git dominates native elapsed time. Additional optimization requires
an actual remaining acceptance problem and measured justification.

## Integration boundary

BUILD.0d.1 continues in the existing BUILD development slot. BUILD keeps macOS
allocation priority through the required qualification and acceptance. INT.2b's
canonical architecture documents are untouched. The accepted BUILD revision,
applicable native results and remaining restrictions can be handed to INT.2b
after maintainer acceptance and separately authorized integration.

PR #98 remains unmerged. Neither this record nor a passing workflow authorizes
merging it or another PR.

The current handoff is **blocked**: there is no final accepted BUILD revision to
promote. INT.2b may consume these exact findings for sequencing, while acceptance,
required native/aggregate qualification and explicit merge authorization remain
outstanding. The next action is the bounded measurement proposal after explicit
approval, together with focused diagnosis of the independent runtime-contract
failure. No additional architecture investigation or production admission change
is introduced.
