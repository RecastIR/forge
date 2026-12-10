# BUILD.0d.2 — Native failure localization

**Open for qualification.** The candidate test implementation is
`4d974b256f661d233f5bc27409a9d3ccffa93c56`. This pre-publication assessment
does not grant acceptance. The PR records the subsequent ordinary run and
any later maintainer decision. No production code, shared observer, workflow,
CTest registration, timeout, worker count or summary implementation changed.

## Preserved sources and performance decision

Starting at `cc591629`, the first-parent history follows `fc8393d1`,
`81d4b1e0`, `4baa9924`, then `ec2666f2`. Both supplementary commits are
included directly. Their nine changed paths are confined to this directory.
The [second publication](publication-48464197662.md) and
[isolated profiles](profile-48532833683.md) retain their original ZIPs,
member digests, producer identities and limitations. The
[independent analysis](profile-analysis-48532833683.md) uses the same
profile artifact. Its 20-member supplement came from `7f1ad5bf`. Only its
two branch-relative links and integration statement were updated.

I checked the original archives against [the digest index](archives.json),
the ZIP members against their manifests, both merge trees and parents, and
the [profile dispatch](https://github.com/RecastIR/forge/commit/b0de8a7b32d48302b0f76f7c045f2f7908f84525)
against the archived driver and workflow. Artifact 16400372002 matched the
680,835-byte digest and all 51 member identities. Both source inventories
matched Git. The six ordered test streams, unchanged input hashes, successful
worker cleanup, 3,957 direct reaps, empty groups and private checkout retirement
were independently rechecked. The sole authorized job used 121 seconds.
The authorization is spent.

| Measurement in seconds | Median | Maximum | Git attempts per suite | Passed cases per suite |
| --- | ---: | ---: | ---: | ---: |
| Isolated baseline | 14.788117 | 18.961477 | 690 | 250 |
| Isolated reviewed | 14.089575 | 14.403919 | 581 | 257 |
| Ordinary reviewed, four CTest samples | 16.5288 | 26.7358 | unavailable | 257 |

**Recommendation pending explicit maintainer acceptance.** Accept the two
historical deviations for the reviewed `fc8393d1` summary implementation only.
The retained savings come from fixture preparation, all 257 ordered IDs passed
in every ordinary sample and all required fresh comparisons remain. Further
shared reader changes lack a demonstrated equivalent shortcut. Keep the median
objective at ≤15 seconds and each observation below 20 seconds. The slowest
sample left only 3.2642 seconds. The 30-second watchdog and rejection on
timeout remain mandatory. These samples cannot bound the probability of
another timeout. Future observations and other failures need separate review.

## F1 — Unresolved native correctness failure

[Dev job 148850135759](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135759)
tested merge `8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`, tree equal to
`fc8393d1`. The second standalone CTest in `build_config` failed after the
sanitizer reconfigure. Eight nested tests passed. The remaining test, `runtime_contract`,
reported only the shared lifetime assertion at 3.96 seconds. This total is
shorter than the five-second child observation deadline. The 60-second CTest
watchdog did not fire. The earlier [failure record](native-runtime-contract-failure.md)
and [raw receipts](native-receipts.zip) preserve everything available, including
the outer 2.83129-second pass. The interrupted test never reached its final
per-command sanitizer assertions.

The [runtime contract](../../../runtime-architecture.md) requires an instance
owner to drain borrowers, rejects retired tokens and preserves last error
through waits. Core serializes each get, set and retirement separately and
never recycles tokens. The latch publishes the reader's initial write.
Removal between a set and get is legal. The reader must reject the old token
after retirement and the replacement starts with zero. The parent joins
before consulting the final reader result. These are standalone operations,
with no managed invocation or guest scheduling transition. The
[HOST boundary](../../../host-architecture.md) releases the runtime lock
before yielding or sleeping. Darwin resumes interrupted finite waits and
repeats an indefinite pause. The first alarm uses a repeating handler, then a
one-shot handler allows a later SIGALRM to end the child.

The old line cannot distinguish any of those predicates, a host setup failure
or final destruction. Neither source inspection nor the later passing run
establishes a runtime defect, a wrong expectation, a synchronization bug,
timer behavior or resource contention. Leave all of them open where applicable.
Do not change production semantics on this evidence.

The [test](../../../../tests/unit/runtime.cpp) now reports actual statuses,
last-error mismatches, original elapsed observations, alarm and wait results,
syscall errors, trial numbers, original and replacement tokens and final
cleanup as applicable. Short-circuited operations stay unobserved. The
reader's two unconditional updates, signal intervals, deadlines, 64 eligible
trials and single final destroy remain. Only if indefinite sleep has already
returned unexpectedly does the child block another alarm before printing,
so diagnostic I/O cannot turn the observed failure into an expected signal.
The [build test](../../../../tests/integration/test_build.py) copies available
evidence before temporary cleanup and propagates the original failure.
See [diagnostic interpretation](../../../testing.md#reading-native-test-failures).
A hard outer kill can still prevent Python from writing a snapshot.

## F2 — Cumulative pressure with an unresolved historical time split

[Sanitize job 148873328347](https://github.com/RecastIR/forge/actions/runs/48464197662/job/148873328347)
tested merge `91050762dd1975189c7a03698898292e845bf810`, tree equal to
`81d4b1e0`. The [original XML and logs](publication-48464197662.zip) end
with 26 successes and no completion for
`test_writable_target_diagnostics_through_independent_oracle`. CTest
terminated the suite at 90.0371 seconds. An individual stall cannot be
identified or excluded. Earlier [retained Sanitize successes](hosted-receipts.zip)
took 88.2228, 73.3741 and 87.9371 seconds across other producers.

| CTest wall seconds | First Dev | Second Dev | First Sanitize | Second Sanitize |
| --- | ---: | ---: | ---: | ---: |
| fixtures | 13.2367 | 14.2469 | 11.7506 | 15.8845 |
| discovery | 2.55626 | 2.61153 | 10.6357 | 12.7745 |
| lift | 20.9234 | 18.9465 | 72.2709 | 90.0371 timeout |
| guest_imports | 7.74854 | 6.14307 | 22.2119 | 30.2609 |
| codegen | 7.07003 | 6.54089 | 13.4017 | 18.2255 |
| native | 13.3709 | 11.2142 | 22.0251 | 30.209 |
| build_config | 480.067 failed | 474.026 | 329.728 | 394.034 |
| compilation_scalability_summary | 26.7358 | 16.0428 | 13.8613 | 17.0148 |

Both two-worker Sanitize logs overlap lift with the same sequence of
executable readiness, guest imports, provider-pair boundary, codegen, native
and differential tests. Three neighbors grew by roughly 36–37%. A 24.54%
increase would exhaust the first Sanitize run's lift margin. Dev uses three
workers and schedules its two-slot nested build early. Sanitize runs that
build after lift and the serial summary. Both summary suites run exclusively.
The macOS 26.7.2 ARM64 image, three CPUs and 7 GiB describe capacity.
Free memory, scheduling delays, filesystem service and per-process startup
or retirement costs were not sampled. Even the first pair's 3.45× lift ratio
mixes instrumentation, host and scheduling differences. The data support
aggregate sensitivity but do not establish a shared cause with F1 or the
summary's variability.

The [27-case work inventory](lift-inventory.md) separates Forge launches from
independent disassembly and recovery. The first 26 historical completions
require 375 Forge launches. The last case covers six roots, both permission
states, five additional positive target checks and twenty adverse checks.
Its modeled 126 direct requests exclude setup. Time spent on individual
operations before the timeout is unavailable. Fixture linking is a separate
CTest. The suite requests fresh IR or explicit rejection, including output
preservation, without a compiler build or historical ledger replay in the
test bodies. There is no evidence of a failed reap.

Only pristine input bytes and read-only coordinates are shared within the
class. One inspection replaces eight. Every test keeps its private directory,
layout, mutable image and output. Failure to initialize the class fails the
suite. Repeated determinism checks, all ten paired paths and every independent
validation remain fresh. Seven fewer invocations alone cannot guarantee
headroom. Each invocation still owns its subprocess, timeout and cleanup.
The updated suite reports per-case time, child CPU, launch attempts and
path progress. No split, scheduling change, automatic retry or increase to
the 90-second deadline was made.

## Local reproduction and limits

The [Linux control archive](local-failure-controls.zip) and
[manifest](local-failure-controls-manifest.json) retain the drivers, selected
logs and source hashes. Extract it under `build/tmp` in a clean checkout.
Use Python 3.12, CMake 4.5.1, Ninja and GCC 14.2 on Linux x86-64. Fetch the
historical BUILD producers specified in the ordinary workflow before replay.

```sh
cmake -G Ninja -S . -B build/tmp/lifetime -DFORGE_RUNTIME_ONLY=ON \
  -DCMAKE_DISABLE_FIND_PACKAGE_LLVM=TRUE -DCMAKE_DISABLE_FIND_PACKAGE_CLI11=TRUE \
  -DCMAKE_DISABLE_FIND_PACKAGE_Python3=TRUE -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Debug
cmake --build build/tmp/lifetime -j4
ctest --test-dir build/tmp/lifetime --output-on-failure --no-tests=error
bash build/tmp/lifetime/controls/run.sh
root=$(mktemp -d "$PWD/build/tmp/check-build-XXXX")
PYTHONPATH=tests/integration CMAKE_BUILD_PARALLEL_LEVEL=2 python3 -B build/tmp/build-controls.py \
  build "$PWD" "$(command -v cmake)" "$root/llvm/lib/cmake" "$root/llvm/bin" "$root/tmp" \
  0 "" Debug Ninja 0 "$root/dev/fixtures/Debug" 2
python3 -B build/tmp/check_lift.py
python3 -B -m unittest discover -s tests/differential -p test_differential.py -k WritableTargetDiagnosticTests -v
python3 -B tests/benchmarks/compilation/test_summary.py
python3 -B -m unittest discover -s tests/benchmarks/compilation
python3 -B tests/differential/qualification.py --structural-only
cmake --build build/tmp/lifetime --target format-check
```

* Debug passed 8/8 in 30.76 seconds, including `runtime_contract` in 0.79.
  Closed stdin and closed stderr executions also passed. The paired GNU
  linker controls took 66.793 seconds. Against the original and revised
  main objects, clean execution made 129 thread creates and destroys.
  Each of 39 synthetic failures failed both versions, preserved selected
  owner call counts and exposed the expected detail only after the change.
  The stopped child was killed and reaped after 5,005,591,919 ns. These
  injections test reporting and ownership, without reproducing the Mac failure.
* Four build controls passed, including real CTest failure, partial capture,
  failed launch and retention failure. The standalone Linux build also passed
  its eight nested tests. Six lift controls and eight existing writable-target
  controls passed. Running `check_lift.py` with the old source path followed by
  `Controls.test_inventory Controls.test_fixture_budget_and_isolation` accepted
  the original inventory and detected eight inspections instead of one.
  The full Forge CLI and Apple Silicon IR case require the hosted toolchain.
* Summary 257/257 in 7.018 seconds, compilation discovery 282/282 in 11.831
  seconds and structural qualification passed. The 18 active observation
  contracts have no changed dependencies. No qualification metadata changed.
* Local `make format-check` lacked the LLVM 23 development package and
  `make lint` lacked the managed preset. The standalone whole-tree format
  target passed with clang-format 23.1.5. Supplemental clang-tidy 23.1.6
  on the changed runtime unit found no remaining user diagnostics.
* **Supplemental sanitizer checks failed.** GCC rejected an existing
  constant expression in `critical_section.cpp` with sanitizers. Clang
  19.1.7 built Debug with the same runtime-only options above and
  `-DFORGE_ENABLE_SANITIZERS=ON`. The instrumented runtime and test units
  ran in an earlier diagnostic revision. Seven tests failed at LeakSanitizer
  shutdown and `runtime_contract` stopped inside the console module before
  the retirement trials. The final runtime test rebuild reproduced the
  latter. The unchanged Linux `SA_RESETHAND` assignment warns on signedness.
  With `clang++-19 -std=c++20 -g -pthread -fsanitize=address,undefined
  -fno-sanitize-recover=all -fno-omit-frame-pointer build/tmp/sanitizer-fd.cpp`,
  invoking the probe with argument `three` reproduced the libstdc++ thread
  vptr report at the same three-descriptor limit without Forge. With no
  argument it joined, then LeakSanitizer reported that thread attachment was
  denied (errno 1). This Linux result cannot explain the macOS fallthrough
  assertion. No sanitizer was disabled.

## Publication boundary

The two failed ordinary runs used 8,708 macOS job-seconds across six
allocations and 10,341 allocated job-seconds overall. The separate profile
used 121 macOS seconds. This work requested no dedicated allocation.
A single ordinary publication check must bind both configurations, native
products, independent references, adverse control and aggregate acceptance
to one applicable producer. Preserve its exact status on PR #98. A passing
run leaves the historical F1 predicate unknown unless separate evidence
identifies it. Withhold the INT.2b handoff while acceptance is open.
