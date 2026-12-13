# Testing Forge

Use the [build guide](building.md) to select LLVM and provision a build.
Run these commands from the repository root on Apple Silicon.

## Development checks

The [opt-in build owner](research/tooling-architecture/tool-r7/README.md)
uses separate private roots. The commands here use ordinary developer roots
and retain the existing Python gate. Preserve any unsettled directory and its
original reports. Retry only with a fresh root, including for direct CTest.

Give each job its own publication paths outside other jobs’ reserved or
unsettled trees. This includes `GITHUB_STEP_SUMMARY` when running
`tools/run-differential.sh --config debug --all` or the coverage reporter
directly. A protected summary stops the run before previous results are
withdrawn. Choose a fresh, singly linked file. The
[publication checks](research/tooling-architecture/tool-r7/f1.md)
also cover physical aliases. A single-fixture run leaves the summary unused.

```sh
make test CONFIG=Debug
make provision PRESET=sanitize
make sanitize
make format-check
make provision PRESET=lint
make lint
```

The native gate accepts `CTEST_PARALLEL_LEVEL` from `1` through `2147483647`
as decimal digits without leading zeros. Unset or empty selects one worker
locally. Hosted CI uses three workers for Dev and two for Sanitize. The
repository variable `FORGE_CTEST_PARALLEL_LEVEL` overrides both hosted defaults
and follows the same validation rules. For example, run
`CTEST_PARALLEL_LEVEL=2 ./tools/test-forge.sh --native-dev`.
The gate writes `build/<preset>/stages.tsv` and
`build/<preset>/required-tests.xml`. Hosted CI retains both when produced.

The Dev and Sanitize inventory has 89 entries. The 27 ordinary and retirement
methods run in `guest_process` with a 75 s target and 95 s timeout. The
managed method runs in `guest_process_managed` with a 50 s target and 65 s
timeout. The two share the `guest_process` resource lock. The gate checks
both commands before execution and requires both complete receipts from
one run. The 125 s combined target and 160 s ceiling cover test bodies.
Fixture setup, scheduling gaps and forced cleanup are separate. Review any
target overrun. Never transfer time or retry a group to complete a receipt.
Release runs only the ordinary group with a 45 s target and 95 s timeout.

After an interruption, preserve the original build, logs and capture. A
`guest-process.active` marker blocks reuse even after CTest releases its
lock. Investigate settlement independently and use an isolated fresh build
root. Keep the old directory intact while any writer could still be active.
For the last complete diagnostic record and any unfinished method, subtest,
batch or command, run

```sh
python3 -B tests/integration/process_execution.py build/dev/process-progress/*/*/progress.jsonl
```

A truncated tail is flagged and ignored. Progress files never establish
retirement or qualification. The existing `--profile-integration` switch on
`tools/qualify-native-ctest.py` enables detailed timing for local trials.
See the [CI.6b report](research/compilation-validation/ci6b/README.md) for the
review boundary and exact inventory.

The combined presets allocation also runs the Release `guest_process`,
`runtime_process_admission`, `runtime_contract`, `execution_observation` and
`native_executable` suites alongside `cli` and their fixture setup. This includes
the immutable specialized-target execution controls. Its `release` stage checks the
fresh `build/release/required-tests.xml` for every selected test; missing,
duplicate, skipped, failed or errored results fail the stage. The Release
selection and validation read the same [ordered names](../tools/ctest-junit/selections.json) through Python.
`./tools/test-forge.sh --native-presets` runs this selection locally after
provisioning. Hosted diagnostics retain its JUnit and CTest log. Xcode Debug
and Release continue to check their existing CLI preset behavior.

`CMAKE_BUILD_PARALLEL_LEVEL` controls the top-level build separately. Hosted CI
sets it to three. CTest's `PROCESSORS` property reserves slots in CTest's own
scheduler. `build_config` reserves two slots. `build_provisioning` and
`cpp_style` each reserve one. Each suite caps child builds at its reservation
or the caller's lower positive build limit. Nested CTest runs serially.
The Dev fixture setup reserves two slots during generation so its two-slot
dependent `build_config` can start as soon as the PEs are ready. Their CTest
costs give that sequence priority in a fresh build directory. The fixture
generator runs each PE link with one linker thread. Sanitized `guest_image`
reserves two slots to bound process contention during its image and fault
checks.

The sanitizer preset runs Debug CTest with AddressSanitizer and
UndefinedBehaviorSanitizer under `build/sanitize/`. Formatting and linting
are opt-in locally. The [style guide](cpp-style.md#running-the-checks)
covers `make format`, `make format-audit`, lint scope, and IDE setup.
The [build guide](building.md#lint-compilation-databases) covers external
compilation databases.

Ordinary CTest skips the provisioning regression. With the pinned Python
environment active and Conan packages cached, run it explicitly with
`FORGE_TEST_PROVISIONING=1 ctest --preset dev -R '^build_provisioning$' --output-on-failure`.
The full native gate enables it automatically.

### Reading native test failures

When the standalone runtime build in `build_config` fails, inspect
`Testing/Temporary/runtime-only-*.log` in the outer preset's failed native
diagnostics. The JSON record captures the original commands, separate output
streams and exit codes, including the configured CTest inventories. It also
records selected cache entries, compiler and link rules, compile commands,
test executable hashes and available CTest logs before the private build is
removed. Files describe the state at failure. Use the ordered commands to
distinguish the initial build from the sanitizer reconfiguration. A null
return code means no completed command was observed. Missing files and
capture errors leave those observations unavailable.

The `runtime_contract` failure lines identify the operation, expected and
observed result, and applicable timer, process or last-error details. A
retirement trial number is one-based. An output slot from a failed getter
does not establish guest state. The final line reports instance destruction
even when an earlier check failed.

### Lift qualification

Dev and Sanitize run three required CTests. Each takes the generated
`pe_images` fixture and the same `lift_cli` resource lock. Unrelated tests
can occupy the remaining CTest slots. A failed group leaves its siblings
eligible to run. Each case owns and cleans its temporary directory.
`WritableCode` inspects the pristine image once in class setup and creates
a fresh layout per case. Each changed image still goes through its own analysis.

| CTest | Membership | Watchdog |
| --- | --- | ---: |
| `lift_general` | 18 lifting, diagnostic and publication cases | 75 s |
| `lift_cyclic_state` | Cyclic state and reachability, including 136 CLI calls | 55 s |
| `lift_writable_code` | Eight writable-code cases and their independent oracles | 50 s |

Run all three with `ctest --preset dev -C Debug -R '^lift_(general|cyclic_state|writable_code)$' --output-on-failure`.
For the original complete invocation, generate the fixtures with
`make fixtures PRESET=dev CONFIG=Debug` and run:

```sh
python3 -B tests/integration/test_functions.py lift build/dev/forge \
  build/dev/fixtures/Debug "$(llvm-config --bindir)/llvm-readobj"
```

The [lift inventory](../tests/integration/lift-inventory.json) associates
each original unittest ID with its required group, successful subtests and
command or oracle operations. Dev and Sanitize producers validate actual
case completions against this inventory and the configured fixture and lock.
In `required-tests.xml` or `LastTest.log`, read the group selection, case
start, entering-subtest line, case outcome and terminal group record. A
case end reports elapsed time through cleanup, waited-child CPU and direct
Python subprocess attempts. The underlying command or unittest diagnostic
and the CTest status determine the failure. A missing terminal record makes
the group incomplete. Failed CTests retain evidence in the native timings
and diagnostic artifacts.

The three watchdogs bound cumulative group execution to 180 seconds per
configuration. Fixture preparation, queueing and CTest teardown are additional
wall time. The existing Dev, Sanitize and presets job limits are 55, 65 and
40 minutes. Add a case to the reviewed inventory and measure its group on
equivalent inputs. A budget amendment needs timings, operational headroom,
a resource assessment and maintainer review before hosted qualification.
Apply the same inventory and timing analysis before proposing a future
compilation-summary split. Its 257 cases retain serial scheduling, a 30-second
watchdog and the existing performance targets.
See the [CI.5 assessment and policy review](research/compilation-validation/ci5/README.md).

## Hosted qualification preflight

Before triggering a hosted campaign, record the event, base and candidate
commits and the exact integration tree. Evaluate the authoritative workflow's
job conditions and path filters on that integration using the same comparison
as the workflow. Record which jobs must run, which skips are expected and why.
For conditions that depend on producer outputs, record the deciding outputs
and the expected jobs for each outcome. Repeat the evaluation if the base,
candidate content or integration tree changes before launch.

After the run, reconcile the actual checkout, producer outputs and job
outcomes with the preflight. A skipped job supplies no execution evidence.
Investigate unexpected skips and missing applicable jobs before accepting
the campaign. [A2.REC.1 capture selection](research/application-workloads/a2-rec1/hosted/README.md#why-two-jobs-did-not-run)
shows how two path filters affected a 16-job workflow.

## Hosted macOS runners

`compilation_scalability_summary` retains a 30-second infrastructure watchdog.
It runs evidence validation and mutation controls, not compiler performance
experiments. BUILD source-history queries and their Git test fixtures have
five-second subprocess deadlines. The [validation reliability investigation](research/compilation-validation-reliability.md)
records the workload, retained measurements, budget rationale and historical
contract guarantees. A timeout fails the required native stage; retrying or
skipping it cannot establish a passing validation result.

Ordinary Forge CI budgets three standard Apple Silicon allocations per PR. GitHub
documents a shared ceiling of five concurrent macOS jobs on Free, Pro and Team.
Other workflows and PRs use the same capacity. A fourth mandatory allocation
requires a measured justification in the CI performance audit. [GitHub Actions limits](https://docs.github.com/en/actions/reference/limits)

| Repository variable | Workload | Production or dispatch default |
|---|---|---|
| `FORGE_MACOS_DEV_RUNNER` | Dev CTest, Release differential, negative suite | `macos-26` |
| `FORGE_MACOS_SANITIZE_RUNNER` | Sanitize CTest, Debug differential | `macos-26` |
| `FORGE_MACOS_PRESETS_RUNNER` | Release, Xcode Debug/Release and macOS lint | `macos-26` |
| `FORGE_MACOS_QUALIFICATION_RUNNER` | Manual dispatch when `runner=configured` | `macos-26` |

The Linux selector checks each production label against the reviewed role
assignments before requesting a Mac. Each producer validates the observed OS,
ARM64 architecture, selected Xcode, SDK, compiler, linker and Conan profile.
The gate reopens the downloaded evidence, reconciles every mandatory CTest
against its configured inventory and JUnit, and checks each producer against
the checkout and its actual workflow attempt. Successful siblings can supply
their original artifacts during a targeted rerun of the same workflow and SHA.
A new Windows fixture publication requires corresponding differential evidence.
Python checks the [57 mandatory names](../tools/ctest-junit/selections.json) and
separately requires the [complete configured suite](../tools/native_oracles.py)
of 89 native tests. Each must appear once in
the dev and sanitize JUnit and inventory, and must have run and passed.
A configured but skipped, failed or missing oracle fails the gate.

All three production roles currently admit only `macos-26` with Xcode 26.6.
The `macos-15` label is available for manual qualification. With the common
Xcode 26.3 toolchain, the Sanitize build on both hosts requires LLVM C++
type information absent from the pinned archive. On macOS 26.7.2, this
Xcode's ASan runtime also stalls before entering `main`. See the
[host qualification results](research/ci-performance-audit.md#host-inventory-and-production-decision).

For qualification, dispatch `Native CTest qualification` on the feature ref.
Select `mode=inventory` to inspect the runner or `mode=compatibility` and
`workload=full` for a promotion trial. Select `runner=both` to use one
immutable guest fixture and reference publication for both hosts. The matrix
allocates at most one Mac at once. Dev, Sanitize and presets can also be
selected individually for diagnosis. If fixture publication fails in a full
trial, the matrix still runs presets and lint on each selected host. The
comparison retains those results, reports Dev and Sanitize as blocked, and
fails the trial. A Dev-only or Sanitize-only trial with failed fixtures
requests no Mac. Presets-only trials skip fixture publication.
For each role, matched hosts must report the same CMake version. Matched native runs give
CTest cases without a declared timeout a 900-second default so a stalled
case can fail and the other cases can still publish observations. The
comparison checks the complete CTest oracle streams. It reopens both
native variants of every enabled guest case and checks their output against
the same reference bytes. Inventory mode records the outputs, exit status and
timeout samples of plain, UBSan, ASan and combined runtime controls. The
existing `mode=ctest` worker-count experiment remains available. Coordinate full trials around active PRs.
Requalify on changes to Xcode, the SDK, LLVM packaging or the deployment
contract. A periodic full run can be reconsidered after measuring its cost.

Classify a job with no runner and no executed steps as an allocation failure.
Use provisioning logs for package or download failures, preflight and loader
diagnostics for unsupported environments, and stage timings and resource
evidence for contention or timeout. Investigate differing native observations
on the same fixture and compiler as compatibility or Forge regressions.
A missing or inconsistent receipt fails verification independently. Retry an
allocation failure on the originally selected image. Retain behavioral
failures for investigation. [Qualification and timing records](research/ci-performance-audit.md#ci3e-macos-capacity-and-host-compatibility)

## Qualifying static analysis

Linux formatting and portable static analysis start independently of Dev and
Sanitize. The combined preset job waits for `quality-linux` to publish its
runner image. The Mac producer and the gate use that same image to assign lint
coverage. An unknown or missing Linux image sends all units to macOS. A Linux
job failure still allows the preset checks to run and fails the final gate.
The `macos-presets` runner provisions tools once and configures one Xcode
project for both Debug and Release. Each preset check builds and links its
own outputs and runs the CLI CTest with fresh fixtures. The runner completes
preset verification before running macOS lint. Each stage publishes its own
outcome. The aggregate `regression-gate` checks quality step outcomes and matches fresh clang-tidy
completion records to the source assignments and changed lines for the
revision. Quality jobs retain worker logs, including partial results after
failure. Use `FORGE_LINT_JOBS_MACOS` and `FORGE_LINT_JOBS_LINUX` as hosted
repository variable overrides.

The ownership fingerprint includes the sorted working-tree paths under the
native source and include roots, including untracked, nonignored paths and
symlink destinations. Adding a header can change an existing include's
resolution. A path change sends all portable units back to macOS until
requalification, even after the introducing change has merged. Content edits
to an existing dependency invalidate the units that recorded it.

For sources compiled into multiple targets, the ownership manifest records
the CMake targets and their distinguishing preprocessor definitions. Hosted
lint checks each expected command exactly once in the database and runs
clang-tidy on the source with all its commands. The aggregate gate compares
the reported command counts, targets, and definitions with the manifest.
Local external databases may supply `arguments`, `command`, or both. When
both are present, clang-tidy uses `arguments`.

On macOS, use `make provision PRESET=lint` and `make lint` with the pinned
LLVM installation. On Ubuntu 24.04 arm64, use the
[official LLVM 23.1.5 Linux ARM64 archive](https://github.com/llvm/llvm-project/releases/expanded_assets/llvmorg-23.1.5)
and its published SHA-256. Install a native C and C++ system toolchain, Git,
GNU Make, CMake, Python 3, and the zlib and libxml2 development headers.
Activate a Python virtual environment with `requirements-build.txt` installed.
Set `LLVM_CONFIG` to the extracted `bin/llvm-config` and run from the repository
root.

```sh
make provision PRESET=lint
make format-check
make lint
FORGE_LINT_SCOPE=probe FORGE_LINT_JOBS=1 make lint
python3 -B tools/lint-inventory.py build/lint/compile_commands.json
```

The Linux probe checks all first-party translation units with real Linux
compile commands and reports missing units. It is used for qualification.
Compare inventories from both platforms at the same revision and
`FORGE_STYLE_BASE`. For profiling, set `FORGE_LINT_EVIDENCE` to a fresh
directory and `FORGE_CI_TIMING_FILE` to a timing file. Repeat the same
analysis with a fresh evidence directory for each worker count.
The [performance audit](research/ci-performance-audit.md#ci3b-platform-aware-quality)
records the evidence and scope of the comparison.

## Qualifying native CTest concurrency

Activate the pinned build environment and provision the preset as described
in the [build guide](building.md). Use a separate build root for simultaneous
experiments. The runner rebuilds the fixture tree each trial and writes into
a fresh evidence directory outside the preset build directory.

```sh
make provision PRESET=dev CACHE_ONLY=1
python -B tools/qualify-native-ctest.py dev \
  --workers 1,3 --repetitions 1 --evidence-dir build/ctest-qualification/dev-focused
```

For a focused Sanitize run, provision `sanitize` and use workers `1,2`.
For a complete experiment, run both presets with `--workers 1,2,3,4
--repetitions 3` and separate evidence directories. In GitHub Actions, dispatch
**Native CTest qualification** with the corresponding preset, worker counts,
and repetitions. Worker lists include the serial baseline `1`. Every trial
runs the full CTest inventory and mandatory oracles inside the offline sandbox.

Each v3 trial reserves the preset build and evidence roots with
`.ctest-unsettled`. If either root remains reserved, preserve both for
inspection. Use a fresh `BUILD_ROOT` and a new evidence directory. Retrying a
round, removing a marker or reusing the old build can destroy evidence.
The independent [trial reader](../tools/trial_evidence.py) checks the v3
plan, `retirement.json`, `resources.json` and `processes.jsonl.gz` together.
It reconstructs group and parent membership, continuity of detached processes,
observer shutdown and clearance before final artifact collection. A direct
absence observation closes only the corresponding obligation. Failure or
uncertainty keeps both roots protected until clearance is established.

An in-flight probe abandoned at execution completion contributes no sample.
Preserve any family observations it already made. A failed measurement or
zero completed samples prevents qualification. A safely settled diagnostic
trial can still release its claims. Partial trials have no final artifact
identities. Actions can upload released trials and a comparison with confirmed
safety across the schedule. Keep the original paths for replay and use the
original producer's reader for older generations. See the [v3 evidence
contract](research/tooling-architecture/tool-r7-q1a/README.md) and
[retirement budgets](research/tooling-architecture/tool-r7-q1/README.md).

`comparison.json` reports bound execution records, evidence checks, family
clearance, resource sampling completeness and medians for the requested
counts. Qualification requires confirmed retirement and clearance across
the schedule, a complete passing serial baseline and complete passing trials
at the requested count.
The comparison reports speed against serial separately. Sampled process-tree
RSS can miss short peaks and count shared pages more than once.
Actions retains setup, per-trial, and comparison artifacts for 30 days.
The [CI performance audit](research/ci-performance-audit.md#ci1b-native-qualification)
links the durable measurements and documents the default selection.
Reassess the defaults when runner capacity, the toolchain, the native test
inventory, or nested workload budgets change materially, or if native jobs
show recurring timeouts or memory pressure.

### Profiling native integration tests

Add `--profile-integration` to a local qualification run to write JSON Lines
under each trial's `integration-profile/`. The observer records Python process
and test CPU time, elapsed test and subtest time, synchronous child commands,
temporary setup and cleanup, and file copies. Start times use the same host
monotonic clock. Nested wrapper and fixture processes carry the calling test
and subtest through their environment. Captured CMake build output contributes
Make/Ninja object and link/archive counts. `ccache-stats.log` records launcher
outcomes when the configured builds use ccache. Nested durations overlap.
The qualifier also retains the CTest inventory, oracle streams and sampled
process-tree memory for each worker count.

CTest gives each build test a private tree. The eligible child builds can use
the parent configuration's single absolute ccache executable. Compiler flags,
headers, SDK and generated sources participate in its normal object lookup.
The decoy CLI11 test preprocesses even on cache hits. Direct, unmanaged runtime
and optional-tool builds use Ninja when available. Managed trees follow the
Conan generator. The integration suites borrow parent harness objects, runtime
archives and PE inputs read-only. Each test owns its mutations, translated
objects, executables, diagnostics and processes. See the [CI.3c
measurements](research/ci-performance-audit.md#ci3c-native-integration-and-nested-builds).

## SDK-free PE fixtures

```sh
make fixtures
build/dev/forge inspect build/dev/fixtures/Debug/metadata.exe --strict
```

CTest runs [the fixture generator](../tests/fixtures/generate.py) to
assemble and link SDK-free sources with fixed PE timestamps under the
selected build directory. `make fixtures` regenerates those images for
the current preset. Tests compare metadata with `llvm-readobj` and create
malformed copies in temporary directories. For the provider-pair multi-image
fixture, the generator itself checks the linked shape with `llvm-readobj` and
writes the facts its reference harness consumes. It fails if a toolchain change
breaks that shape. [Multi-image reference qualification](research/multi-image-reference-qualification.md) To exercise case collisions on
a case-insensitive Mac, set `TMPDIR` to a writable directory on a
case-sensitive volume.

## Function-level verification

`codegen` checks the exact RVA-named function in both optimized IR interfaces
and emits ARM64 objects. On Apple Silicon, `native` compares the C++ harness
against arithmetic expectations before and after IR optimization. The
integer-predicate fixtures exercise all ten predicates at 32 and 64 bits
with distinct branch results to expose strict versus inclusive comparisons.
A separate test substitutes ADD for SUB in the linked PE.

The `differential` CTest suite uses Unicorn to execute the original x86-64
fixture bytes with a Windows x64 call frame and compares RAX with the ARM64
harness independently for baseline and O2 IR. Both use explicit `llc -O=2`
machine-code generation; baseline describes the input IR, not unoptimized
machine code. Each successful reference and target configuration is printed
separately in the CTest log. CTest skips this suite if Unicorn is unavailable to its Python
interpreter or the native host is unavailable. The generated functions
and the standard native comparisons run independently of the emulator.

The reference creates a fresh pinned Unicorn 2.1.4 engine for every input,
initializes all general registers, flags and stack bytes, and requires the
expected completion address and final RSP within bounded execution. The
`unicorn_reference_reset` controls execute on any host with the pinned package;
the native gate requires this suite to execute. They cover retained registers,
flags, stack locals, input order and execution after a failed invocation. See
the [CPU.3c reset audit and measurements](research/cpu3c-reference-reset.md).

```sh
ctest --preset dev -R '^differential$' --output-on-failure
```

See [historical verification](research/early-lifting-verification.md) for the
recorded comparison counts, mutation check, and fastgron probe.

## Guest memory qualification

`runtime_memory_qualification` checks the guest address space against an
independent reference model and counted allocation failures. It runs in the
Dev, Sanitize and runtime-only builds and needs no Python. The
[architecture document](guest-memory-architecture.md#implemented-transactional-boundary)
records what each part establishes.

```sh
ctest --preset dev -R '^runtime_memory_qualification$' --output-on-failure
build/dev/tests/runtime_memory_qualification tests/unit/memory_traces
build/dev/tests/runtime_memory_qualification --trace tests/unit/memory_traces/protection.trace
```

A run sweeps every allocation ordinal of each transaction, and every host-mapping
ordinal of a sparse reservation, fails standard-handle
capture at each of its three positions, replays every trace in
[`tests/unit/memory_traces`](../tests/unit/memory_traces/) and its
`regressions` directory at four guest bases, and replays the recorded property
seeds. Registration and service sweeps compare the complete observable state of
the occurrence, as the
[architecture document](guest-memory-architecture.md#service-observation)
describes. A run prints the ordinals and native acquisitions of each sweep, the
descriptor positions, the trace and sequence counts, and how often each
operation reached each outcome with the fault's access. A managed retirement
check refuses one host-mapping return and requires the close to report it.
A direct-destroy check refuses the return of the first, middle or last of three
mappings and requires destroy to report it and keep a closed handle. It also
requires a repeated destroy to release the handle without retrying the range.
The reservation rollback sweep fails every bookkeeping allocation of one
reservation in turn. It compares the complete records, output and native
ownership, then retries in the same address space and requires the
independent reference's placement and identities.
MEM.2b.1 measured about 12 seconds in Debug and 47 seconds with sanitizers, in a
runtime-only build, on an Apple M2 Max. MEM.2a.4 measured about
7 seconds in Debug and 28 seconds with sanitizers on an Apple M2 Max. At
MEM.2a.4a a runtime-only Debug build took about 11 seconds on a Linux x86-64
container. The CTest timeout is 120 seconds.

The descriptor sweep lowers the `RLIMIT_NOFILE` soft limit while it registers
and restores it before it checks anything. It opens `/dev/null` for any closed
standard handle and keeps it open for the rest of the run.

### Sparse reservations and the native seam

`runtime_reservation` checks the structure and lifecycle of sparse private
reservations: their records, geometry, admission, release, refused returns
and retirement, with extents from one guest page to 8 GiB and an
attempted 64 GiB. It prints the host page and, for information only, each
reservation's host address and resident-size change. It runs in the Dev,
Sanitize and runtime-only builds, with a 60-second CTest timeout, and is a
mandatory native oracle. The every-ordinal rollback and retry sweep is in
`runtime_memory_qualification`.

```sh
ctest --preset dev -R '^runtime_reservation$' --output-on-failure
```

`runtime_reservation` and `runtime_memory_qualification` link the test-only
[native seam](../tests/support/native_injection.h). Each compiles its own copy
of the Darwin host-memory backend with `mmap`, `munmap` and `sysconf` renamed to
the seam's substitutes, so the archive's copy is never linked. The substitutes
pass through to the host unless a control fails one acquisition ordinal,
refuses one return or reports another host page size. They record every mapping
without allocating, and abort the test on a return of a range they did not
issue. A test that refuses a return releases the abandoned range itself before
it ends. The controls are process-wide, so only one test thread may use the
backend. [Architecture](guest-memory-architecture.md#native-acquisition-seam)

### Trace format

A trace is line-oriented text, and `#` starts a comment that runs to the end
of its line. The first line is `forge-memory-trace 1`, and a reader rejects any
other version. A change to the meaning of an existing line needs a new version.
Declarations precede operations.

| Line | Meaning |
| --- | --- |
| `name <text>` | The trace name, used in failure messages |
| `alignment <bytes>` | Optional, before `image`. The section alignment of a v7 image, a power of two from 4 KiB to 64 KiB. It places the image at each base and lets the header padding be reserved. |
| `image <version> <size> [headers <bytes>]` | The occurrence's image: descriptor version 6 or 7, its size and, for v7, `SizeOfHeaders` |
| `section <rva> <size> <r\|rw>` | One section and its attributes |
| `template <size> <writable\|immutable> [fill <byte>]` | One backing template and its initial byte |
| `row <rva> <size> <template> <offset> <r\|rw>` | One row lending template bytes at an RVA, with its permission ceiling |
| `write <address> <hex bytes>` | A checked write |
| `read <address> <size>` | A checked read |
| `resolve <address> <size> <r\|w>` | Scalar resolution, for a read or a write |
| `protect <address> <size> <protection> <output>` | `VirtualProtect` |
| `query <address> <output> <length>` | `VirtualQuery` |
| `malloc <name> <size>` | A CRT heap block, which later addresses can name |
| `free <address>` | `free` |
| `reserve <name> <size> [at <address>]` | A sparse private reservation, at the lowest vacant 64 KiB base or at the requested base, which later addresses can name. The replay calls core directly, because no guest service exists. |
| `release <address>` | Release of a whole reservation |
| `limit [+]<bytes>` | Sets the commit ceiling, or the current account plus the bytes with `+` |
| `identities <count>`, `backing-identities <count>` | Leaves only this many allocation or backing identities |
| `inject <ordinal>` | Fails that allocation ordinal of the next operation |
| `inject-native <ordinal>` | Fails that host-mapping ordinal of the next operation with `ENOMEM` |

An address is a number, `image+<offset>`, `image-<offset>` or the name of a
heap block or reservation with an optional offset, so a trace means the same at
every base. A refused block or reservation names address zero. An
operation may end with `-> <outcome>`: `ok`, `fault <address>
<unmapped|permission>`, `exhausted`, `enomem`, `invalid`, `pointer`, `null`,
`changed <old protection>`, `lost`, `unsupported`, `described`, `conflict` or
`failed <Windows error>`. The replay checks it in addition to the model's
prediction. After every operation the replay compares the outcome and every
address-space record with the model, and requires the occurrence's live host
mappings to equal its reservations. After the occurrence is destroyed, none
may remain. Outcomes that depend on the base, such as a reservation at the
image's own address, omit `->` and rely on the model.

### Outcome rules

The replay reads each result in full. Before every operation, outside the
counted window, it sets the last error, CRT `errno`, the fault record, every
host output and the read buffer to sentinels, and leaves the execution result
pending. A fault's access is implied by its operation, so traces keep version 1:
read for `read`, write for `write` and for the result bytes of `query`, and the
declared access for `resolve`.

| Outcome | Requires |
| --- | --- |
| `pointer` | A `resolve` pointer equal to the canonical byte its view places, with the execution result still pending |
| `fault` | `FORGE_RT_GUEST_FAULT` with the address, implied access and reason. For `resolve`, a null pointer and an execution fault with `FORGE_RT_GUEST_FAULT` and that memory fault. |
| `unsupported` | For `resolve`, a null pointer and an unsupported result with `FORGE_RT_OK`. For `protect` and `query`, their unsupported status. |
| `exhausted` | `FORGE_RT_RESOURCE_EXHAUSTED`. For `resolve`, a null pointer and a runtime failure with that status. |
| `null` | A null `resolve` with any of the three diagnostics above, its version 1 meaning |
| `described` | A `VirtualQuery` result of exactly 48 and the 48 result bytes the model predicts |
| `changed` and `failed` | A `VirtualProtect` result of 1 with the stored old protection, or of 0 with the last error the call set. `failed` is also a `VirtualQuery` result of 0 with its last error. |
| `ok`, `invalid`, `conflict` and `exhausted` for `reserve` and `release` | `FORGE_RT_OK`, `FORGE_RT_INVALID_ARGUMENT`, `FORGE_RT_MAPPING_CONFLICT` or `FORGE_RT_RESOURCE_EXHAUSTED`. A successful `reserve` returns the model's base. |

Any other result, such as a `VirtualQuery` length other than 0 or 48, is a
contract violation reported with the trace and operation. So is a host output
changed under a status other than `FORGE_RT_OK`, a fault record changed under
a status other than `FORGE_RT_GUEST_FAULT`, a last error changed by an outcome
other than `failed`, or an `errno` changed by an outcome other than `enomem`.

### Reproducing a property failure

A failing property sequence is shrunk, then printed with its seed as a
version 1 trace. The run then aborts.

```sh
FORGE_MEMORY_PROPERTY_SEED=0x4d454d32a4000003 build/dev/tests/runtime_memory_qualification tests/unit/memory_traces
FORGE_MEMORY_TRACE_OUTPUT=build/tmp/failure.trace build/dev/tests/runtime_memory_qualification tests/unit/memory_traces
FORGE_MEMORY_TRACE_VERBOSE=1 build/dev/tests/runtime_memory_qualification --trace build/tmp/failure.trace
```

`FORGE_MEMORY_PROPERTY_SEED` replays one seed and prints its generated trace.
`FORGE_MEMORY_TRACE_OUTPUT` also writes the minimized trace to a file.
`FORGE_MEMORY_TRACE_VERBOSE` prints the records after registration and each
operation's outcome, allocation count and injected failure. Establish whether
the runtime or the model is wrong before changing either. Keep the minimized
trace under `tests/unit/memory_traces/regressions/` with the fix, so every run
replays it. Never edit an expectation only to make a trace pass.

## Wine and Windows reference workflows

The [differential fixture guide](../tests/differential/README.md) covers
Windows cross-builds, Wine reference capture, and baseline and O2 ARM64
comparisons. Follow its
[CI and local reproduction instructions](../tests/differential/README.md#regression-ci-and-local-reproduction)
to provision the full Apple Silicon regression workflow and run
`./tools/test-forge.sh --all`. After provisioning the matching inputs and
native tools, use `--differential-debug`, `--differential-release` or
`--differential-negative` with the same script to reproduce an individual
stage. The fixture guide describes the evidence each stage publishes.

Every ordinary Windows reference ends through process exit, and
`reference_process_exit` checks it. Fixtures that return from their entry point
on purpose are admitted only through the entry-lifecycle manifest and run only in
the manual research workflow, never as a required check. The CTests
`windows_entry_lifecycle`, `entry_lifecycle_observer` and `entry_lifecycle_evidence`
check that workflow's plan, identity binding, observer classification and retained
archive locally; they are not native observations.
[Entry-lifecycle admission](research/entry-lifecycle-semantics.md#3-fixture-admission)
[Experiment integrity](research/entry-lifecycle-semantics.md#12-experiment-integrity-ci4c1)
