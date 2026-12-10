# CI.5 native lift qualification

## Execution boundary

[PR #99](https://github.com/RecastIR/forge/pull/99) starts from reviewed source
`77e190165c2fd0dde1b921a60917441f9497885a`. The integration with main
`9e85c3480c8ee4b53716a939a7c674a3bffad593` brings in the accepted INT.2
documentation. Its 62 changed paths from the previously inspected main are
under `docs/`. The INT.2 acceptance record, original decision scopes and
INT2-D05 outcome/settlement distinction are preserved.

Before final review, main advanced to
`c9fac9f21d6004cb6f903c829c00e06c05694b25` through PR #100. Its seven
changes are in documentation. Merge `20933cdf31167cda864670a16859b65db2897ffa`
incorporates them. The canonical architecture files match main byte for
byte. Structural qualification against this base passed with the same
source bindings and proposed successor identities. Architecture planning
can proceed. Entry into the first implementation workload still requires
CI.5 integration and the native and process-owner gates in the
[INT.3 plan](../../architecture-integration/int3/README.md).

[Ordinary attempt 1](https://github.com/RecastIR/forge/actions/runs/48582123207/attempts/1)
tested merge `58980c153065480bb9fd8c3e641b6bc2e2275ba3`. Dev passed 79/79.
Sanitize passed 78/79 and timed out in lift at 90.0316 s. All 27 cases
started and 26 ended. The last case started at +78.4465 s and completed
its inferred-leaf path. The cyclic case took 28.9615 s and attempted 136
direct launches. No individual command was identified as the cause.
Release passed 75/75 fixtures and all 26 negative controls passed. The
runtime contract and independent references passed. Hosted Debug lacked
its producer, 0/13 ordinary claims qualified and managed acceptance lacked
the Sanitize receipt. The run used 5,479 macOS and 6,427 all-platform
job-seconds over 45m35s elapsed. The [manifest](ordinary-48582123207.json)
identifies the seven authenticated source downloads and selected original
[receipt bytes](ordinary-48582123207.zip).

Dev occupied 1,916 s, Sanitize 2,173 s and presets 1,390 s. Adding this
attempt once to the [prior allocation totals](../build0d/closure-resources.md)
gives 24,371 macOS and 28,802 all-platform job-seconds. The seven downloaded
artifacts total 47,694,486 bytes. Job occupancy, workflow elapsed time and archive
sizes are measured separately.

BUILD0D-D01 retains the unresolved runtime assertion, the accepted residual
risk and investigation on recurrence. D02 and the historical 90-second
failures retain their original scope. The maintainer accepted only the
20.9959 s Dev and 18.6750 s Sanitize summary samples and their 19.83545 s
median for this last attempt. Earlier accepted samples have their own
[decisions](../build0d/maintainer-decisions.md). The new group policy
applies to future execution.

## Group membership, fixtures and command owners

The [executable inventory](../../../../tests/integration/lift-inventory.json)
gives the original class and method, every successful unittest subtest in
order (including repetitions), and the required commands or validator calls.
The [original workload analysis](../build0d/lift-inventory.md) expands the
mutation loops and explains the independent decoder and recovery requests.

| Group | Cases | Subtest completions | Direct launches on the retained complete path |
| --- | ---: | ---: | ---: |
| General | 18 | 90 | 193 |
| Cyclic state and reachability | 1 | 117 | 136 |
| Writable code | 8 | 37 | 198 in methods plus one class inspection |
| Full union | 27 | 244 | 528 |

Each group runs the existing Python entry point against the selected Forge
executable and generated PE fixture directory. General cases consume
`add`, `arithmetic`, `cfg`, `executable-guarded-call`, `i386`, `image`,
`import-call`, `leaves` and `metadata` images. Cyclic takes its own copy of
the bytes of `cfg.exe`. Writable cases share only the original
`writable-code.exe` bytes and read-only export, section and permission
coordinates. Their specialized cases read the forward-recorded,
forward-inferred, thunk-call and thunk-tail executable-stable fixtures.
Every unittest receives a separate temporary directory and registers its
cleanup. Mutation, reproducibility and diagnostic checks retain their
within-method order. No case consumes a previous case's output.

The six ordinary writable paths cover the selected root, recorded direct
callee, LEA register target, guarded-cell register target, inferred leaf
and tail target. Five non-root paths each reject a changed target, missing
target, substituted function and contradictory permission report. The four
specialized transfers each use fresh pristine and writable images. The two
independent oracle methods perform 20 analyses, 20 lifts, 29 specific
writable-target validations, 42 caller-decoder constructions and 39 recovery
helper launches. Each decoder uses at least one disassembly. The executable
and managed-process admission controls remain in their original suites.

Group setup adds two Python interpreter startups across the partition.
CTest prepares the PE fixture once per complete configuration. The existing
command owners retain the 15 s CLI deadline, the 30 s decoder/helper
deadlines and the existing differential command and retirement limits.
The CTest watchdog can interrupt a group before a longer command deadline.
Progress records identify the active test and subtest. An assertion,
nonzero command, timeout, fixture failure or failed retirement keeps its
original diagnostic. A completed case record is emitted only after unittest
cleanup. The outer CTest and producer gates independently require completion.
Differential non-reaping observation, signal-before-reap, cancellation and
retirement verification still belong to the BUILD.0d.3a owner. The existing
restriction on moving this path onto self-hosted macOS continues until the
required qualification or an independent safety disposition.

## Budget and scheduling review

| Group | Earlier successful hosted Sanitize case bodies | Latest hosted Sanitize case bodies | Proposed watchdog |
| --- | ---: | ---: | ---: |
| General | 30.8804 s | 40.0641 s | 75 s |
| Cyclic | 20.3939 s | 28.9615 s | 55 s |
| Writable | 23.4961 s | 9.2274 s in seven finished cases plus an incomplete eighth | 50 s |

The first two budgets provide 34.94 s and 26.04 s beyond the highest
complete observed case-body sums. The writable budget provides 26.50 s
above the earlier complete sample and retains time for class setup, oracle
variability and cleanup. Class inspection took 0.1458 s on that successful
Sanitize run and 0.1903 s on the later failure. Watchdogs cover the full
CTest process, including interpreter startup. The 180 s sum bounds scheduled
lift-group time per configuration before fixture, queuing and CTest
teardown. CPU time and stage elapsed time are measured independently.

One named CTest lock prevents the three groups from competing with one
another for sanitizer, compiler and decoder resources on the three-CPU,
7 GiB host. The existing 3/2 Dev/Sanitize worker defaults let unrelated
checks proceed. The 55/65/40-minute job ceilings bound Dev, Sanitize and
presets. The compilation summary remains serial, with all 257 tests, the
30-second watchdog, median target of at most 15 s and individual target
below 20 s. See the [testing guide](../../../testing.md#lift-qualification)
for local reproduction and review of future inventory changes.

## Qualification applicability

The [exact proposed successors](successors.json) cover 13 ordinary and five
managed contracts and 23 form digests. All 18 bind the changed CMake
registration. The successor scopes include the lift runner, CLI support,
reviewed inventory, native gate, producer and workflow dependencies.
The five managed contracts also replace their previous native-action hash.
All 277 previous observation objects remain available byte-for-byte under
their existing identities. Expected input, manifest, configuration,
comparison and semantic observation obligations are preserved. The
structural gate checks transitions against both the previous PR and main.
The prior approvals cover their original identities.

Only the qualification associations and baseline intersect the CPU.3f
campaign source list. Historical captures use their authenticated reader
and recorded source. Their supplemental completion and incomplete native
qualification are retained. The earlier ordinary success, the two lift
timeouts, and the reviewed compound process-owner failures retain their
original producer identities. Fresh Dev and Sanitize producers, both
differential configurations, required controls, independent CPU and Windows
references, deliberate failure-control acceptance, all 13 ordinary claims,
all five managed claims and the aggregate gate are required for readiness.

## Local qualification evidence

The [local report](local-results.json) records the configured inventories,
before/after execution, raw archive digest, control counts and local host.
Its [evidence archive](local-validation.zip) includes both CTest JUnit files,
the matching configured inventories, original diagnostics, comparison suites
and the scripts used to observe the runs. Implementation commit
`62de7b9ce514c341c810458623f26410862af488` supplies the candidate runtime
and gate. Commit `096ceef523970d0cb38536c12eeaa1703568af4b` adds the
final duplicate-assignment, discovery-drift and skip controls. The positive
matrix used a private checkout of the implementation. All timing observations
below are local. Hosted runner consumption for the candidate is zero.

The independent observer compared the original selection, retained complete
selector and three-group partition on Dev and Sanitize. For each preset the
case IDs, ordered subtests, launch counts and oracle counts agree. Both
native configurations gained exactly two CTest entries. The Release
configuration and all four Xcode configurations also registered 81 tests.
Injecting a mandatory skip into a real cyclic group caused that group to
fail. General and writable still passed, and the gate identified cyclic as
the sole missing group.

Fresh local Debug and Release differential comparisons each passed 75/75
eligible fixtures. Sixteen fixtures remain reference-only and two blocked.
All 26 mandatory negatives passed. The first shared-workspace comparisons
stopped at file-identity checks. The private comparison receipts record
the successful executions. The process-owner and batch groups passed 23/23
and 14/14 under Debian GNU/Linux on an emulated amd64 host. Seven of 14
preparation checks had scalar mismatches under the default Docker x86
translator. All 14 passed under explicit QEMU. The archive retains both
GNU outcomes. Historical replay passed the 24 incomplete-evidence and
36 GNU mutation controls. CPU.3f and CPU.3f.1 replay retain their
supplemental results and incomplete native status.

Compilation discovery passed 282 tests, including all 257 summary tests.
An additional standalone summary run under concurrent load took 32.432 s.
Formatting and lint passed, including 154 clang-tidy translation units.
The first sandboxed Dev CTest passed 77/81. The three Unicorn JIT checks
terminated with SIGILL and the Xcode provisioning check failed. Restricted
Python discovery also encountered a denied process-list observation.
The archive preserves these outcomes separately from the full macOS runs.

### Paired resource observations

On the same arm64 Mac14,6 with 12 logical CPUs and 96 GiB of physical RAM,
the observer ran each historical suite and then the three groups serially
using the same preset binary and PE images. Full CTest jobs had finished.
The elapsed and CPU times include Python startup, instrumentation, command
execution and cleanup. VM and load snapshots accompany the raw samples.
Background host load was uncontrolled.

| Preset | Original wall | General | Cyclic | Writable | Partition wall | Original / partition CPU (user + system) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | 11.91 s | 4.91 s | 3.47 s | 3.49 s | 11.87 s | 11.50 / 11.47 s |
| Sanitize | 20.20 s | 8.64 s | 6.17 s | 5.59 s | 20.40 s | 18.85 / 19.05 s |

Maximum RSS reported by `time -l` for the original and largest individual
group was 36,143,104 / 36,274,176 bytes on Dev and 51,200,000 / 51,216,384
bytes on Sanitize. Each side executed 528 direct launches. These single
pairs measure the cost of the same work on this host. The proposed budgets
use the slower historical hosted measurements.

| Full CTest preset | Passed | Stage wall | General / cyclic / writable | 257-test summary | Maximum RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev, three workers | 81/81 | 630.71 s | 4.82 / 3.53 / 3.69 s | 11.53 s | 1,927,856,128 B |
| Sanitize, two workers | 81/81 | 1,223.14 s | 13.12 / 9.34 / 6.36 s | 11.22 s | 2,054,651,904 B |

Both full JUnit files pass the native inventory and oracle verifier. In
each preset the nested runtime-only build and test passed, including its
sanitizer configuration. The build suite reported one conditional skip
for a parent compiler cache because the local presets had none configured.
All five provisioning checks passed in both. The complete Sanitize run
started before the two final inventory-control tests were added. Its
differential-coverage entry ran the original 56 controls. The final
58-control suite was also exercised separately in Sanitize and as part of
the full Dev inventory.

## Integration readiness and review

The local candidate is ready for review of the three execution groups,
their 75/55/50-second budgets, shared lock and 180-second cumulative bound.
The exact proposed successor inventory has SHA-256
`f0baf39035b0ef889c820ddd204737d12094efe087dba90be9bac2e01cc35d43`.
It covers the 13 ordinary and five managed successors. Approval of the
previous inventory remains scoped to that earlier revision.

PR #99 remains draft. After explicit review of the budget policy and
successor identities, request authorization to publish the candidate and
run one ordinary qualification using the existing three macOS allocations.
A failed attempt requires preserving its original receipts and diagnosing
the failure before requesting any further run. The merge decision still
requires complete hosted evidence and separate maintainer authorization.
