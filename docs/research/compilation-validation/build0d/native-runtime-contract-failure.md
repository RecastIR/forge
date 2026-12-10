# BUILD.0d.1 — Native runtime-contract qualification failure

## Disposition and observation identity

Ordinary [Forge CI run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159),
attempt 1, failed a required Dev build-configuration check. The observed failure
is in the sanitizer-enabled runtime-only build's `runtime_contract`, independently
of the summary-suite performance acceptance gap. This failure remains unresolved
and blocks native qualification closure. The retained message does not identify
the failed runtime or test predicate, so no production runtime correction is
justified by these receipts alone.

The actual tested merge revision is
`8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`, whose tree equals the reviewed BUILD.0d
revision `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`. Its implementation baseline is
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`. This note extends the existing
[native qualification addendum](native-qualification-addendum.md); it creates
neither a qualification ledger nor a new architecture decision.

## Exact primary failure

The [Dev job 148850135759](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135759)
completed its native build and recorded 79 executed CTests. Its only failed
CTest was `build_config`. Dev's top-level configured `inventory.json` was not
published after that failure; the observed XML inventory is not a substitute
for that missing receipt.

| Observation | Recorded result |
| --- | --- |
| Outer Dev `runtime_contract` | Passed; exact JUnit duration **2.83129 s** |
| Outer Dev `build_config` | Failed; exact JUnit duration **480.067 s** |
| Python build-configuration suite | **25 tests**, one failure; body duration **479.916 s** |
| Failing unittest | `BuildConfig.test_runtime_only_without_compiler_packages` |
| Failing nested invocation | Second runtime-only CTest invocation, after enabling ASan and UBSan |
| Nested `runtime_contract` | Failed; nested CTest output reports **3.96 s** |
| Nested runtime-only inventory | Nine CTests; eight passed and `runtime_contract` failed |
| Outer Dev summary | Passed; exact JUnit duration **26.7358 s** |
| Separate Sanitize configuration | **79/79 CTests passed**; summary duration **13.8613 s** |

The nested 3.96-second value is the precision printed by its CTest output; an
exact nested JUnit duration was not retained. It is not interchangeable with
the outer JUnit's higher-precision timings.

In the reviewed [build test](../../../../tests/integration/test_build.py), the
failing call is the second `ctest --test-dir ... --output-on-failure
--no-tests=error` invocation, at source line 279. Before this call, the test:

1. Configures and builds a runtime-only tree with compiler, CLI11 and Python
   package discovery disabled, and verifies its original configured inventory.
2. Runs the initial runtime-only CTests and the Darwin closed-descriptor probes.
3. Supplies the optional runtime IR tools, reconfigures the same disposable tree
   with `FORGE_ENABLE_SANITIZERS=ON`, rebuilds, and verifies the expected nine-test
   inventory, including `runtime_ir_smoke`.

Reaching the second CTest invocation establishes that its preceding assertions
and commands returned successfully. It does not supply the missing nested
compile-command or executable identity receipt. The subsequent check that every
compile command contains `-fsanitize=address,undefined` was not reached after the
failed CTest assertion; the configuration request must not be promoted into
that unexecuted validation result.

The only nested runtime diagnostic retained is:

```text
Guest thread access or destruction violated its lifetime contract
```

CTest classifies this as a failed test, not a timeout. The nested runtime test
returned after 3.96 seconds; the enclosing 480.067-second build test includes
configuration, compilation and other nested checks. Neither duration establishes
summary watchdog exhaustion as the cause of this contract failure.

## What the diagnostic can and cannot mean

The final check in the reviewed [runtime contract test](../../../../tests/unit/runtime.cpp)
emits that same line when `passed` is false or final instance cleanup returns a
non-OK status. `passed` first receives the sleep-contract result and then, only
while it remains true, receives up to 64 thread-retirement trial results.

| Possible failed component | Predicates covered by the shared diagnostic |
| --- | --- |
| `sleepContract` setup and finite waits | Invalid-argument/thread results; thread creation; guest last-error preservation; zero-delay yield; finite-sleep status and elapsed lower bound; thread destruction and rejection of the retired token |
| `waitsAcrossSignals` and its child | Fork and signal/timer setup; interrupted finite wait; alarm observation; child last-error preservation; indefinite wait behavior; child exit/signal result; `waitpid` errors or the bounded observation deadline |
| `raceDestruction`, up to 64 trials | Initial cross-thread value transfer; access during removal; rejection after retirement; creation of a distinct replacement; replacement's initial last-error value; successful retirement |
| Final `forge_rt_destroy` | Successful instance cleanup after the other unit-test modules return |

This is a disjunction of possible failures, not a recorded tuple of predicate
outcomes. The line does not prove a thread-retirement race failed, that every
retirement trial executed, or that a native signal/timer failed. A failed sleep
probe prevents the retirement loop from executing at all. The other unit-test
modules have their own assertion diagnostics; the observed fallthrough line
does not identify one of their assertions as the cause.

No child exit code, terminating signal, syscall `errno`, failed retirement
trial, unexpected runtime status, last-error value or sleep elapsed interval was
printed. The 3.96-second total also provides no evidence of the probe's
five-second child-observation deadline expiring. An environmental condition, a
test-fixture issue and a runtime contract defect remain unresolved alternatives.
Calling this runner noise or changing runtime behavior would go beyond the
available observation.

## Unchanged source and bounded source review

The following paths are unchanged between the implementation baseline and the
reviewed BUILD.0d revision:

- `tests/integration/test_build.py`
- `tests/unit/runtime.cpp`
- `tests/CMakeLists.txt`
- `runtime/src/core/runtime.cpp`
- `runtime/src/compat/win32/services.cpp`
- `runtime/src/platform/darwin/wait.cpp`

The inspected thread-retirement path serializes last-error access and thread
removal under the instance mutex. Token allocation does not recycle identities.
The test uses a latch for its initial value transfer and joins the reader before
reading its final result. The sleep service releases the instance lock before
the host wait. This review did not establish a defect in those relationships.
It does not replace native evidence or prove which predicate failed.

No runtime synchronization, admission rule, timer behavior, sanitizer setting,
test selection or expectation has been changed in response to this observation.

## Downstream qualification consequences

The failed Dev native stage correctly prevents recording `producer.json` and
publishing the tested native products. Required dependent qualification remains
incomplete rather than accepting the otherwise built executable.

| Stage | Actual result and interpretation |
| --- | --- |
| Dev independent CPU input preparation | Completed and published inputs independently |
| Dev ordinary CPU target observation | Failed opening `build/dev/producer.json`; target comparison is not established |
| Dev deliberate CPU failure control | Lacked completed baseline observations; this is not a successfully executed adverse control |
| Independent Windows CPU reference | Completed; its receipt records `mode=windows-reference`, `status=completed` |
| Ordinary `windows-integer-reference` stages | `not_run`: the validated Dev producer/native publication prerequisite was absent, although the containing job concluded success |
| Dev Release and negative differential stages | Skipped after failed native verification; required evidence is unavailable |
| Regression independent CPU gate | Failed because the control lacks the required target observations |
| Regression required-execution gate | Failed on missing Dev producer/tools, skipped required differential stages and incomplete ordinary Windows stages |
| Regression managed-memory gate | Failed opening `build/quality/dev/producer.json`; its report contains no qualified forms |

The independent Windows observation is useful evidence that its stage remained
independent. It cannot supply missing target observations or qualify the omitted
ordinary Windows cases. These three aggregate failures are downstream evidence
failures; the receipts do not establish new CPU or managed-memory semantic
mismatches. The successful Sanitize producer and Debug differential stage also
do not substitute for the required Dev producer.

## Retained evidence and missing nested identity

The native addendum's existing evidence bundle retains the following member
paths for this analysis:

- `logs/macos-dev-148850135759.log`
- `logs/windows-integer-reference-148859661583.log`
- `logs/regression-gate-148862040560.log`
- `full-artifacts/native-diagnostics-dev-a1.zip`
- `artifacts/native-timings-dev-a1/required-tests.xml`
- `artifacts/cpu3c-target-outcomes-a1/ordinary/receipt.json`
- `artifacts/cpu3c-target-outcomes-a1/control/receipt.json`
- `artifacts/cpu3c-windows-reference-a1/receipt.json`
- `artifacts/regression-coverage/cpu3c-independent.json`
- `artifacts/regression-coverage/cpu3c-failure-control.json`
- `artifacts/regression-coverage/coverage.json`
- `artifacts/regression-coverage/cpu3e-memory-events.json`
- `metadata/final-jobs.json`

The full diagnostic ZIP retains outer Dev JUnit, `LastTest.log`,
`LastTestsFailed.log` and configure diagnostics. The nested CTest's stdout is
embedded in the outer assertion. The disposable runtime-only directory is
retired by its existing owner, and the archive does not retain that nested
tree's `CMakeCache.txt`, `compile_commands.json`, executable digest or original
`Testing/Temporary/LastTest.log`. Further extraction of this archive cannot
recover predicate-level observations that were never emitted.

## Focused follow-up required before closure

The smallest justified next work is to make the existing failing contract
diagnostic actionable, then obtain applicable native evidence. Preserve every
original predicate, its evaluation order and short-circuit behavior, all 64
eligible retirement trials, the existing deadlines, and every ownership,
retirement and cleanup obligation.

Failure-only diagnostics should distinguish sleep setup, finite/interrupted
waits, child observation, the numbered retirement trial and final cleanup. They
should preserve the actual returned status, relevant elapsed interval, alarm
observation, last-error value, child wait/exit/signal state and syscall error.
Capture those values from the original operation; diagnostic code must not
reissue a runtime operation to reconstruct its result.

The nested build should preserve its real configuration, compiler/sanitizer
commands, executable identity and failing CTest receipt before the temporary
directory is retired. Retention must keep the directory's existing cleanup
ownership and avoid converting failed execution into a success. No production
fix, relaxed assertion, automatic retry or larger watchdog is prescribed by this
note. A correction to runtime or fixture behavior requires the failure to be
localized and the proposed change to be supported by equivalent evidence and
focused regression controls.

The separate 15-runner-minute summary-performance proposal neither budgets this
runtime build/investigation nor qualifies this failed contract. Its results
cannot close the runtime blocker. Any additional dedicated native investigation
needs an explicit environment, source identity, diagnostic scope, repetition
count, resource budget and retention plan, and the authorization required by
BUILD.0d.1. PR #98 remains unmerged and native qualification remains blocked until
the failed required contract and all downstream gates are resolved.
