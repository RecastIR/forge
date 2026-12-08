# BUILD.1a implementation validation

The production baseline is `7cfd438fa77baa7feff14261b03a206b8738ffe5`.
The tested candidate source checkpoint is
`22702b812bb3fee7601e657c45c53b39d4786cc5`; later evidence/report additions do not
change that measured implementation or harness.
The final source changes were checked on Linux x86_64 with LLVM/Clang/clang-tidy/
clang-format **23.1.5** and CMake **4.5.1**, using the supported standalone
`FORGE_BUILD_CLI=OFF` configuration. That build includes the actual CLI lift
executor in `lift_command`; it does not build or qualify the full CLI application
or run a translated macOS ARM64 executable.

## Results

| Check | Observed result | Evidence and scope |
| --- | --- | --- |
| Release compiler and focused suites | **Passed, 6/6** | [CTest log](validation/release-tests.log): input/publication, generation, CLI executor, new backend lifetime controls, executable admission and ARM64 object generation |
| Debug compiler and focused suites | **Passed, 6/6** | [CTest log](validation/debug-tests.log), with matching no-RTTI host configuration described below |
| AddressSanitizer and UndefinedBehaviorSanitizer | **Passed, 6/6 with leak inspection disabled locally** | [CTest log](validation/address-undefined-tests.log); Forge compiler, executor and test C++ were instrumented and exercised, including real backend child processes and serialization/source-protection failures |
| Default sanitizer execution with LeakSanitizer | **Failed due to environment; leak qualification blocked** | [Unmodified failed run](validation/default-sanitizer-environment-failure.log): the container prohibits the process inspection required by LeakSanitizer |
| `make format-check` | **Passed** | [Whole-tree check](validation/format-check.log), exact pinned formatter and fixture-brace checks |
| `make lint LINT_DATABASE=...` | **Blocked before analysis** | [Failure log](validation/full-lint-environment-failure.log): the standalone database lacks full CLI and macOS harness translation units |
| Configured targeted clang-tidy | **Passed, exit 0, nine translation units** | [Analysis report](validation/targeted-lint-analysis.json) and [diagnostics](validation/targeted-lint.log); uses the repository checks and pinned LLVM operand overlay |
| Python test syntax and `git diff --check` | **Passed** | New/changed Python parsed successfully; no diff whitespace errors |
| Resource evidence negative controls | **Passed, 12/12** | [Unit log](validation/replay-controls.log): release timing, explicit schemas, trial/command attribution and stale build/source rejection |
| Paired Linux object resource capture and independent replay | **Passed, 60/60 invocations** | [Comparison](linux-object-22702b8-comparison.json): 30/30 exact object/count pairs and all candidate release sequences validated; no material residency improvement demonstrated |
| Supplemental textual IR equivalence | **Passed, 10/10 invocations, 5/5 exact byte/count pairs** | [IR evidence](ir-equivalence.md): same immutable inputs and measured binaries; no byte normalization |
| Native macOS ARM64 executable and differential suites | **Not run** | No macOS ARM64 execution environment here; tests remain registered in the existing native suites |
| Native macOS resource comparison | **Not run** | The separate bounded Linux object experiment cannot establish native executable/runtime qualification |

The six focused suites are `input_lifetime`, `lift_contract`, `lift_command`,
`backend_lifetime`, `executable_contract` and `executable_object`. Their PE fixture
setup passed for each configuration. The object integration suite compares
borrowed and detached output bytes for four inputs at both O0 and O2; it also
covers interrupted tools, physical input/output alias replacement, invalid
objects and failed final replacement. The complete failure and lifetime
inventory is in the [implementation report](../compilation-backend-lifetimes.md).

## Reproduction

Select the repository's LLVM 23.1.5 tools and a compatible CMake. For each
configuration use a separate disposable directory beneath `build/tmp`:

```sh
cmake -S . -B build/tmp/lifetimes-release \
  -DFORGE_BUILD_CLI=OFF -DBUILD_TESTING=ON \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DLLVM_CONFIG=/absolute/llvm23/bin/llvm-config \
  -DCMAKE_C_COMPILER=/absolute/llvm23/bin/clang \
  -DCMAKE_CXX_COMPILER=/absolute/llvm23/bin/clang++

cmake --build build/tmp/lifetimes-release \
  --target input_lifetime backend_lifetime executable_contract lift_command lift_contract \
  --parallel 2

ctest --test-dir build/tmp/lifetimes-release --output-on-failure \
  -R '^(input_lifetime|backend_lifetime|lift_contract|lift_command|executable_contract|executable_object)$'

make format-check LLVM_CONFIG=/absolute/llvm23/bin/llvm-config

make lint LLVM_CONFIG=/absolute/llvm23/bin/llvm-config \
  LINT_DATABASE=build/tmp/lifetimes-release/compile_commands.json
```

The LLVM package reports `llvm-config --has-rtti` as `NO`. Initial standalone
Debug/sanitizer links encountered an undefined LLVM `ErrorInfoBase` typeinfo
symbol in unchanged analysis code. The retained
[Debug](validation/debug-initial-rtti-failure.log) and
[sanitizer](validation/sanitize-initial-rtti-failure.log) logs preserve those
failures. The successful local builds used `-DCMAKE_CXX_FLAGS=-fno-rtti` to match
that installed library, plus `-DCMAKE_BUILD_TYPE=Debug`; the sanitizer build also
used `-DFORGE_ENABLE_SANITIZERS=ON`. This did not change toolchain pins or repository
production build settings. The new test's LLVM `CallbackVH` subclass separately
uses the installed LLVM RTTI setting in its target configuration.

The default sanitizer invocation was attempted first and retained. Its failure
is not classified as a passing leak check. For the distinct local ASan/UBSan run:

```sh
ASAN_OPTIONS=detect_leaks=0 ctest --test-dir build/tmp/lifetimes-sanitize \
  --output-on-failure \
  -R '^(input_lifetime|backend_lifetime|lift_contract|lift_command|executable_contract|executable_object)$'
```

No repository test, sanitizer default, assertion, timeout or CI gate was disabled
or changed for that environment limitation. The prebuilt LLVM library and the
external LLVM executables are not sanitizer-instrumented by Forge's build;
translated ARM64 code was not executed on this Linux host. The allocation-record
tests independently check actual release of the four observed owner allocations,
but do not substitute for a process-wide leak scan.

The full lint command correctly rejects an incomplete standalone database. The
supplemental targeted run uses the same configured checks and LLVM overlay:

```sh
FORGE_LINT_JOBS=2 python3 -B cmake/lint.py /absolute/llvm23/include \
  /absolute/llvm23/bin/clang-tidy -p build/tmp/lifetimes-release \
  cli/src/commands/lift_execution.cpp compiler/src/compilation_profile.cpp \
  compiler/src/output/executable.cpp compiler/src/output/publication.cpp \
  tests/unit/input.cpp tests/unit/backend_lifetime.cpp tests/unit/executable.cpp \
  tests/unit/lift_command.cpp tests/benchmarks/compilation/driver.cpp
```

All selected analyses exited successfully. Remaining advisories were inspected:
the native constructor keeps its destination/host/archive guards, acquisition,
rollback and error annotation together; its nested guard is a size-review signal,
not an ownership defect. The test argument parser retains the explicit guest-base
validation branch. Existing pragma/enum-size and unrelated source advisories were
not rewritten. Existing temporary-cleanup return values are deliberately discarded
while preserving the original failure. No analyzer suppression was added.

## Review and preserved evidence

Self-review traced input snapshot ownership, generated-module independence,
module-before-context destruction on success and unwinding, copied diagnostics,
private staging acquisition and cleanup, and checks before final replacement.
An independent agent reviewed production ownership/source protection and found
no remaining concrete defect after the profile-last and wrapper-copy diagnostic
corrections. Another review checked the new lifetime/failure tests.

The resource capture/replay received a separate review of source/build identity,
trial selection and command attribution. Its recorded results and limitations
belong to the main report; successful compiler tests do not pre-qualify those
measurements. [Retained validation file hashes](validation/files.json)

Native macOS execution, its applicable sanitizer checks, full repository lint and
independent guest reference comparisons remain explicit external qualification
obligations. A successful native link or byte-identical object does not replace
those observations.
