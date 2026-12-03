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

Native CTest runs honor `CTEST_PARALLEL_LEVEL`. Set it to `1` for an explicit
serial run or a larger positive integer to bound concurrent CTests, for example
`CTEST_PARALLEL_LEVEL=2 ./tools/test-forge.sh --native-dev`. Local native gate
runs default to one worker. Hosted CI uses three workers for Dev and two for
Sanitize. The repository variable `FORGE_CTEST_PARALLEL_LEVEL` overrides both
hosted defaults.
Keep `CMAKE_BUILD_PARALLEL_LEVEL` bounded separately because build and
provisioning CTests invoke compilers internally. See the
[CI performance audit](research/ci-performance-audit.md) before raising the
hosted value. The gate writes `build/<preset>/stages.tsv` and
`build/<preset>/required-tests.xml`; CI retains both, including on failed runs
when produced.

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
`./tools/test-forge.sh --all`. Its stage and artifact descriptions explain
what executed and which observations were compared.
