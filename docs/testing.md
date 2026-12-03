# Testing Forge

Use the [build guide](building.md) to select LLVM and provision a build.
Run these commands from the repository root on Apple Silicon.

## Development checks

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

`CMAKE_BUILD_PARALLEL_LEVEL` controls the top-level build separately. Hosted CI
sets it to three. CTest's `PROCESSORS` property reserves slots in CTest's own
scheduler. Child processes require their own limits. `build_config` and
`build_provisioning` each reserve two slots, cap child builds at two jobs
(or a lower positive `CMAKE_BUILD_PARALLEL_LEVEL`), and run nested CTest
serially. `cpp_style` reserves one slot and caps child builds at one job.
The fixture generator runs each PE link with one linker thread.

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

`comparison.json` reports test results, evidence checks, resource sampling
completeness, and medians for the requested counts. Qualification requires a
complete passing baseline and complete passing trials at the requested count.
The comparison reports speed against serial separately. Sampled process-tree
RSS can miss short peaks and count shared pages more than once.
Actions retains setup, per-trial, and comparison artifacts for 30 days.
The [CI performance audit](research/ci-performance-audit.md#ci1b-native-qualification)
links the durable measurements and documents the default selection.
Reassess the defaults when runner capacity, the toolchain, the native test
inventory, or nested workload budgets change materially, or if native jobs
show recurring timeouts or memory pressure.

## SDK-free PE fixtures

```sh
make fixtures
build/dev/forge inspect build/dev/fixtures/Debug/metadata.exe --strict
```

CTest runs [the fixture generator](../tests/fixtures/generate.py) to
assemble and link SDK-free sources with fixed PE timestamps under the
selected build directory. `make fixtures` regenerates those images for
the current preset. Tests compare metadata with `llvm-readobj` and create
malformed copies in temporary directories. To exercise case collisions on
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
harness. CTest skips this suite if Unicorn is unavailable to its Python
interpreter or the native host is unavailable. The generated functions
and the standard native comparisons run independently of the emulator.

```sh
ctest --preset dev -R '^differential$' --output-on-failure
```

See [historical verification](research/early-lifting-verification.md) for the
recorded comparison counts, mutation check, and fastgron probe.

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
