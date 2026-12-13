# Building Forge

## LLVM and host tools

The native toolchain uses Apple Silicon, Apple Clang with C++20, the macOS SDK,
and CMake 3.20 or newer as declared by the root project. Install Apple’s
developer tools with `xcode-select --install`, or select an installed Xcode.
The Xcode preset requires Xcode. The CI-equivalent suite needs CTest’s JUnit output, available in CMake
3.21 and later.

Install a complete stable LLVM 23.x toolchain separately. CI selects LLVM
23.1.5. The [macOS ARM64 release](https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.5)
includes `llvm-config`, `opt`, `llc`, LLVM Clang, `llvm-mc`, `llvm-dlltool`,
`lld-link`, `llvm-readobj`, and the formatter and linter. Use `zstd` and `tar`
to extract the verified archive.

```sh
# From a directory containing the release archive, extract to a new directory.
echo '503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b  LLVM-23.1.5-macOS-ARM64.tar.zst' | shasum -a 256 -c -
mkdir -p "$HOME/toolchains/llvm-23.1.5"
zstd --long=30 -dc LLVM-23.1.5-macOS-ARM64.tar.zst | tar -xf - --strip-components=1 -C "$HOME/toolchains/llvm-23.1.5"
export LLVM_CONFIG="$HOME/toolchains/llvm-23.1.5/bin/llvm-config"
export LLVM_DIR="$("$LLVM_CONFIG" --cmakedir)"
```

When both selectors are set, they must identify the same installation. With
neither set, discovery checks Homebrew and then `PATH` for stable LLVM 23.x.
The native build uses Apple’s compiler, SDK, and linker. The Apple linker
loads the selected LLVM package’s libLTO to read its ThinLTO bitcode.

Compiler configuration also uses that installation's Clang to compile the
authoritative runtime C headers for the resolved native target and retain an
independent LLVM ABI/layout observation. This is a freestanding compile; it
does not execute a target program or derive the target layout from the build
machine. Missing or incompatible observation tooling fails configuration.
Runtime/startup archives carry a private record in every implementation object,
compiled under that object's actual C++ settings. Native output compares the
member observations with the target-C observation and the expected BUILD source
inventory before linking. A current archive-level record cannot conceal a stale
or incompatibly compiled member. See the
[host ABI contract](host-architecture.md#target-sensitive-llvm-and-native-abi) and
[archive compatibility contract](host-architecture.md#runtime-and-startup-archive-compatibility).

## Required tools by consumer

The selected LLVM package is authoritative for its tools. `LLVM_DIR` and
`LLVM_CONFIG`, when both supplied, must identify the same stable LLVM 23.x
installation; its package and `llvm-config` must agree on version and binary
directory. After package selection,
[`forge_llvm_tool`](../cmake/llvm.cmake) searches only that package's binary
directory. An explicit tool path may be an alias of the selected executable;
an unrelated executable is a configuration error. `PATH` is not a fallback
for a required tool missing from the selected package.

| Configuration or operation | Required tools and discovery boundary | Optional consumers and failure behavior |
| --- | --- | --- |
| Compiler core, including `FORGE_BUILD_CLI=OFF`, `BUILD_TESTING=OFF` | Selected LLVM package, `llvm-config`, headers/libraries and package `clang`. [Compiler configuration](../compiler/CMakeLists.txt) uses Clang to compile the freestanding target-C ABI observer. | `opt`, `llc`, fixture tools and `llvm-ar` are not prerequisites for this reduced configuration. Missing Clang fails as a required-tool error; an unsuccessful real probe compile fails as a native ABI observation error. The observer does not execute a target program. |
| CLI build | Core prerequisites, the provisioned CLI11 dependency and native C/C++ build tools. The [CLI settings](../cli/executable_tools.cmake) embed `opt`/`llc` paths from the selected LLVM binary directory. | With testing disabled, embedding those paths does not itself require the executables at CMake configure time. The CLI's enabled test consumers impose their own tool requirements below. |
| Native object generation | The requested operation requires the explicit `llc` path; optimization also requires its explicit `opt` path. [Native publication](../compiler/src/output/executable.cpp) checks and invokes those tools before publishing. | Unoptimized object generation does not acquire an optimizer requirement. An absent or failed tool is a classified native-product failure and preserves the previous output. |
| Native executable linking | Object-generation requirements, `/usr/bin/xcrun`, the selected macOS SDK/linker and compatible runtime/startup archives. | The native C++ compiler and Apple SDK/linker are separate from the target-C observer's LLVM Clang. Missing native tools, incompatible archives and linker failure remain distinct boundaries. |
| Enabled compiler fixture tests | Selected-package `llvm-mc`, `lld-link`, `llvm-dlltool` and `clang`, resolved in [the test configuration](../tests/CMakeLists.txt). | `llvm-readobj` is required for the CLI test inventory. Core-only tests use its provider-pair shape oracle only when the selected package supplies it. Absent oracle facts are not reported as passing shape checks. |
| Native archive admission tests | Selected-package `llvm-ar` and Clang construct real cross-target archives. | Production archive inspection uses LLVM's object/archive libraries; it does not launch `llvm-ar`. A runtime-only build uses its native CMake archiver without discovering the compiler LLVM package. |
| Explicit differential harness configuration | On macOS, selected-package `opt` and `llc`, plus the configured native harness toolchain and SDK. | Both are required even when ordinary CTest registration is disabled. A selected package missing `opt` must fail despite an unrelated `opt` on `PATH`; the controlled fixture supplies Clang so it reaches that intended boundary. |
| Optional ARM64 runtime IR smoke test | Eligible native Darwin ARM64 builds use matching runnable LLVM 23 `opt`/ARM64-capable `llc`. Core-only builds examine the selected package; standalone runtime builds opt in with `FORGE_RUNTIME_IR_TOOLS_DIR`. | Missing or incompatible optional tools omit this test without invalidating the reduced build. The CLI-enabled native test configuration requires the selected tools instead. The standalone runtime does not discover a compiler LLVM package implicitly. |
| Runtime-only build | Native C/C++ compiler, CMake and native archive tools; runtime tests add their existing platform dependencies. | `FORGE_RUNTIME_ONLY=ON` uses a separate build directory and does not require the compiler's LLVM package or target-C observer. Its optional IR test remains explicitly selected. |
| Formatting and lint | [Quality script](../cmake/quality.cmake) resolves its selected-package `clang-format` or `clang-tidy` when that action runs, requiring the pinned 23.1.5 tool version. Managed lint configuration also selects package `clang`/`clang++`, verifies the native compilers, and configures the core observer. | A format-only action does not acquire differential/archive tools. Runtime-only formatting discovers its pinned formatter when invoked without requiring LLVM package metadata. Lint still requires a complete applicable compile-command inventory; a partial analysis is supplemental. |

The [build configuration regression tests](../tests/integration/test_build.py)
exercise actual controlled packages: a core-only package with the selected
Clang, missing Clang with another Clang on `PATH`, a contradictory explicit
Clang launcher, an actual target-C compile failure, and the separate missing
`opt` and archive-tool conditions. Package incompatibility, explicit selector
conflicts, missing tools and failed observation remain independent diagnoses.
The [HOST.1a record](research/host-portability/host1a-validation.md) retains the
original native failure and records the scope of subsequent qualification.

The archive inventories and member configuration headers are generated by
CMake from the runtime/startup target source lists. Source, runtime header and
relevant recipe changes participate in reconfiguration/dependency tracking;
copying an old object into a current archive does not update its retained
identity. These two implementation archives disable unity compilation so each
source remains one independently inspected member. Their records are generated
for each configuration; no additional compiler process is launched per member.
Runtime-only builds use this same producer without requiring Python or the
compiler's LLVM package. Native product admission still requires inspectable
Mach-O members; recording IPO settings does not admit bitcode-only archives.

## Hosted Apple toolchains

The established hosted build uses Xcode 26.6 (17F113), SDK 26.5 (25F70)
and Apple Clang 21.0.0 on ARM64 macOS 26. The matched compatibility
experiment uses Xcode 26.3 (17C529), SDK 26.2 (25C58), Apple Clang 17.0.0
and an explicit macOS 15.0 deployment target on both hosts. This target
describes the qualification binaries. Supported environments are listed in
the [CI performance audit](research/ci-performance-audit.md#ci3e-macos-capacity-and-host-compatibility).

For a matched local experiment with that Xcode installed, export
`DEVELOPER_DIR=/Applications/Xcode_26.3.app/Contents/Developer`,
`FORGE_APPLE_PROFILE=macos-arm64-appleclang17` and
`MACOSX_DEPLOYMENT_TARGET=15.0` before provisioning fresh build directories.
The reviewed profile supplies the Apple build and native host settings.
The lint preset selects the pinned LLVM host profile. The normal developer
default remains the Apple Clang 21 profile.

The common Xcode's C++ sanitizer build requires LLVM type information that
the pinned archive omits. Keep the full sanitizer flags and use the admitted
Xcode 26.6 environment for that build. With Xcode 26.3 on macOS 26.7.2,
the ASan runtime also stalled before entry into a standalone C program.
The manual inventory separately
exercises plain, UBSan, ASan and combined C programs, preserves the SDK and
load commands, and samples any probe that times out. [Host qualification results](research/ci-performance-audit.md#ci3e-macos-capacity-and-host-compatibility)

Hosted Conan and object caches incorporate the observed OS and image build,
architecture, compiler, linker, Xcode/SDK, deployment policy and LLVM archive
identity. Configuration, toolchain definitions, dependency locks and source
inputs further constrain compiled-object reuse. The verified LLVM download
can be reused across compatible ARM64 Macs by archive name and SHA-256.
Runner-local ThinLTO and differential products stay with their producer.

Hosted Dev, Sanitize, and preset verification use the pinned ccache with a
256 MB limit per job. Release uses CMake's C++ compiler launcher. Xcode uses
its compiler-launcher build setting for Debug and Release. Preset checks can
run uncached when cache setup fails. A fresh preset tree still configures,
submits its own compile requests, creates its archives and executables, and
runs CTest. The clang-tidy stage uses its own toolchain and compilation database.

## Python and Conan

Use Python 3.12, as in CI, to install the pinned tool versions from
[requirements-build.txt](../requirements-build.txt). CMake’s test interpreter
requires Python 3.9 or newer. Keep the virtual environment active for
provisioning and testing. Run these commands from the repository root.

```sh
python3.12 -m venv build/tools/venv
. build/tools/venv/bin/activate
python -m pip install -r requirements-build.txt
```

On macOS the grouped Dev, Sanitize and Release process tests also require
`sys.orig_argv` (available in CPython 3.10 and later) and an interpreter that
preserves the exact command identity. Use the Python 3.12 environment above
to include its pinned Unicorn package. For an explicit selection, including
paths with spaces, configure the provisioned preset with the venv active.

```sh
make configure PRESET=dev CMAKE_ARGS="-DPython3_EXECUTABLE=\"$VIRTUAL_ENV/bin/python\""
```

CMake checks its selected Python on every affected configure. An active
venv can guide automatic discovery. An existing cache can keep an earlier
choice. If configuration reports a command binding failure, compare
`Python3_EXECUTABLE` with the probe's `sys.executable`. A versioned macOS
framework launcher can report a different Homebrew path for the same file.
Remove conflicting launcher overrides such as `PYTHONEXECUTABLE` and
reconfigure with the explicit venv path. Wait for a successful configure
before invoking CTest directly, since earlier generated files can remain
after an error. Keep the environment consistent through execution. The
producer and report reader independently verify the command at run time.

Each configuration has its own `conan/` directory. Conan 2 reads `conanfile.py`,
which declares header-only CLI11 2.7.2 for the CLI, and `conan.lock`, which pins
its recipe revision. The native build and host profiles in `conan/profiles/`
select macOS ARM64, Apple Clang 21, libc++, and C++20. The lint host profile uses
Clang 23 from the selected LLVM installation. To use another compatible local
compiler installation, set `CONAN_HOST_PROFILE` and, when appropriate,
`CONAN_BUILD_PROFILE` to reviewed local profile paths before provisioning an empty
directory. The generated toolchain and package descriptions refer to Conan’s
shared package cache. Keep the cache available while using those configurations.

`make provision PRESET=dev CACHE_ONLY=1` regenerates integration with remotes disabled and rejects a missing package. Ordinary provisioning can download locked packages. For a dependency update, edit the recipe, run `make update-lock`, review the lockfile diff, provision each affected workflow, and run its checks. Tool versions come from `requirements-build.txt`. LLVM, Xcode, the SDK, and the fixture images have separate provisioning.

In CI, each preset gets fresh integration under `build/<preset>/`. The cache
holds Conan packages and is keyed by the lockfile and profiles, preset
definitions, and host toolchain identity, including architecture, compiler,
LLVM, and SDK. A warm run still configures, links, and executes the tests.

## Presets and build variants

The checked-in [CMake presets](../CMakePresets.json) define the workflows.
Conan writes generated presets only in the selected build directory’s
`conan/` subdirectory. A developer’s root `CMakeUserPresets.json` stays private.
Run `cmake --list-presets` to see the configurations. After provisioning,
`cmake --preset dev`, `cmake --build --preset dev`, and `ctest --preset dev`
can use the generated integration and cached headers directly.

| Workflow | Provision | Use | Output |
| --- | --- | --- | --- |
| Development | `make provision PRESET=dev` | `make test` | `build/dev/` |
| Release | `make provision PRESET=release` | `make test PRESET=release` | `build/release/` |
| Debug ASan + UBSan | `make provision PRESET=sanitize` | `make sanitize` | `build/sanitize/` |
| Clang analysis | `make provision PRESET=lint` | `make lint` | `build/lint/compile_commands.json` |
| Xcode | `make provision PRESET=xcode` | `make test PRESET=xcode CONFIG=Release` | `build/xcode/Release/` |

The normal build enables the CLI. Use `make build BUILD_TESTING=OFF` to omit tests
and `make test BUILD_TESTING=ON` to re-enable them in the same tree. To build core
and its applicable tests without provisioning CLI11 or Conan, configure a separate
binary directory with `cmake -S . -B build/core -DFORGE_BUILD_CLI=OFF`, then
`cmake --build build/core` and `ctest --test-dir build/core --output-on-failure`.
For a Conan-managed core build, provision a separate exact directory with
`WITH_CLI=OFF`. Native differential harnesses and the standalone MinGW project
also work without Conan.

To bound parallel compilation locally, set `CMAKE_BUILD_PARALLEL_LEVEL`
before invoking Make. Pass CMake overrides such as a deployment target via
`CMAKE_ARGS`.

## Output paths and existing checkouts

Set `CMAKE_RUNTIME_OUTPUT_DIRECTORY` to choose the location of `forge`. Set
`CMAKE_ARCHIVE_OUTPUT_DIRECTORY` for `libforge_core.a`, `libforge_startup.a`, and
`libforge_runtime.a`. Relative paths such as `bin` resolve from the preset's build
directory. A per-configuration setting such as
`CMAKE_RUNTIME_OUTPUT_DIRECTORY_DEBUG` takes precedence. If a setting begins with
a generator expression, CMake evaluates it in the target's component build
directory. The CLI accepts startup and runtime archive paths containing spaces and
literal double quotes. With the Xcode generator, choose a path without literal
double quotes for `libforge_core.a` because Xcode strips those quotes when linking
the CLI itself.

`BUILD_ROOT` chooses the parent of named configurations. `BUILD_DIR` selects an exact directory for one workflow, including lint and sanitizers. Pass the same location to provisioning and subsequent commands.

```sh
make provision BUILD_ROOT="/tmp/forge checks" PRESET=release
make test BUILD_ROOT="/tmp/forge checks" PRESET=release
make provision BUILD_DIR="/tmp/asan check" PRESET=sanitize
make sanitize BUILD_DIR="/tmp/asan check"
make clean BUILD_DIR="/tmp/asan check"
```

With an exact directory and no selector, generic configure, build, test, and clean
commands reuse its recorded workflow. A fresh selection defaults to `dev`.
`CONFIG=Release` selects the single-configuration release workflow, or the Release
build of an explicitly selected Xcode project. Select `PRESET=sanitize` explicitly
when passing `CONFIG=Debug` to a generic command for a sanitizer directory. Reuse
requires compatible profiles and settings. Select a fresh directory for a
different workflow. `make clean` removes compiled targets from the selected
configuration and retains its cache and dependency integration.

If configure stops for a missing toolchain on the first run, use the printed
provisioning command. A populated `conan/` directory requires a matching toolchain
or a cache recording the original managed configuration. If its ownership is
unclear, preserve its contents and provision a fresh `BUILD_DIR`. For a copied or
moved build, use the original directory recorded in `CMAKE_CACHEFILE_DIR`, or
provision and configure a fresh directory at the intended location.

Older checkouts may contain a CMake cache directly in `build/`. Run `find .
-maxdepth 2 -name CMakeCache.txt -print` to identify old top-level caches. Keep
any wanted PEs, Wine references, and reports before retiring those generated files
deliberately. Start new builds in the named subdirectories. Relocating a
configured cache retains absolute paths to its former location. The nested
workflows can run alongside the old files.

### Private CTest build roots

Keep developer configurations separate from [managed CTest jobs](research/tooling-architecture/tool-r7/README.md#quarantine-contract).
Direct CMake and CTest commands in this guide apply to ordinary configurations only.
A managed reservation excludes ordinary Make, cleanup and evidence writers.
If `guest-process.active` or `.ctest-unsettled` remains, preserve the entire
affected build for inspection and choose a fresh root. Never clear the marker
to retry an interrupted operation. Direct tools can write before project checks.

## Offline shared-scalar validation

Install the exact **Go 1.27.4** distribution for your host from the
[official Go downloads](https://go.dev/dl/#go1.27.4), verify its published
checksum, and put its `bin` directory first on `PATH`. The optional Make target
supports native Linux and Darwin on amd64 and arm64. It uses a Git checkout,
Make, a POSIX shell, and `file` to check the executable format and architecture.
With the pinned Go installation and checkout available, the build can run
offline. It uses the existing module and a private Go build cache beneath
`<BUILD_ROOT>/tools/cache`.

From the repository root, set `capture` to the extracted evidence directory and
build before validating.

```sh
make tools-shared-scalar &&
    build/tools/bin/shared-scalar validate --root "$PWD" --evidence "$capture"
```

`BUILD_ROOT` can be absolute or relative to the repository root. Choose a
trusted build directory outside the tracked source trees.

```sh
build_root='build/local tools'
make tools-shared-scalar BUILD_ROOT="$build_root" &&
    "$build_root/tools/bin/shared-scalar" validate --root "$PWD" --evidence "$capture"
```

Reuse the executable for subsequent validations while its sources and pin
remain applicable. Rebuild when they change. Keep the checkout stable during
builds, including concurrent invocations. A failed rebuild returns failure and
retains any previous executable. The `&&` ensures validation only runs after a
successful build in that command sequence. A retained product still represents
its earlier build.

Validation checks the captured source digests against the selected root. Replay
of older evidence may require its matching source snapshot. The validator's
host and the recorded capture host are separate. For example, a Darwin validator
can replay applicable Linux evidence, which retains its blocked native
qualification disposition. `--require-native` prints that report and exits 1.

The existing `go run ./shared-scalar` command in `tools/` remains available and
continues to serve the existing capture and CI workflows. On an application
failure it appends `exit status 1` to stderr. The direct executable emits the
validator's own diagnostic. Ordinary Make and runtime-only builds use their
existing tool requirements. [Evidence and replay](research/shared-scalar-memory/evidence/README.md#validate-current-v2-evidence) · [Accepted tooling decisions](research/tooling-architecture/roadmap.md#accepted-tool1-scope) · [TOOL.1 observations](research/tooling-architecture/validation.md#tool1-offline-build-and-replay)

## Provision the CTest JUnit reader

The combined Go CTest reader is available for [sealed shadow sessions](research/tooling-architecture/tool-r4/README.md)
only. The previous `make tools-ctest-junit`, `verify` and `run` entry points
report this restriction. Replay [mutable v2](research/tooling-architecture/junit-integration/provisioning.md)
in a separate checkout at `3e7fca9a113c5dadccb4b7405dcc48244a5f7440` with
its matching receipt and compiler. Python retains the active gate.

On Darwin arm64, the [completed-stage replay](research/tooling-architecture/tool-r5/README.md#sealed-invocation)
uses that same sealed job with private copies of the original CTest report and
preflight inventory. Keep its timing, output and summary files separate from CI.

## Lint compilation databases

`make lint` configures the `lint` preset with Unix Makefiles and refreshes
`build/lint/compile_commands.json`. It uses the Clang and clang-tidy from the
selected LLVM installation and the native platform's headers. On macOS it
uses the macOS SDK and can run alongside an Xcode build. On Ubuntu 24.04 arm64
the same preset provides analysis-only compilation commands for the Linux
quality checks. The [testing guide](testing.md#qualifying-static-analysis)
describes Linux provisioning and platform assignment. A runtime-only build has its own
[formatter setup](../runtime/README.md#build-and-test).

```sh
make lint LLVM_CONFIG=/path/to/bin/llvm-config
make configure CMAKE_ARGS=-DCMAKE_EXPORT_COMPILE_COMMANDS=ON
make lint LINT_DATABASE=build/dev/compile_commands.json
```

The last two commands regenerate and use a Unix Makefiles or Ninja build’s
own database. An external database must include the harness, unit tests, and
every Forge translation unit. See the [C++ style guide](cpp-style.md#running-the-checks)
for lint scope and advisories.
