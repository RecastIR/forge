# Forge

Forge inspects Windows PE32+ AMD64 executables and DLLs on macOS. It reports the image layout, imported and exported symbols, base relocations, TLS, AMD64 exception metadata, and the static dependency graph. Function analysis identifies unwind-backed code ranges. The experimental lifter translates statically connected integer functions with a shared guest stack and persistent PE image memory into LLVM IR for native ARM64 compilation. A runtime-enabled lift can execute named KERNEL32 last-error calls on macOS ARM64; checked-memory lifts also support `lstrlenA` over guest image and stack strings. Inspection and lifting both read the PE as a file.

On Apple Silicon, `forge lift --executable` compiles a CRT-free PE entry point and its reachable functions into a standalone ARM64 Mach-O. [Build and run an executable](#compile-and-run-a-native-executable)

## License

Forge-authored material is licensed under the Apache License, Version 2.0, with LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`). This covers the compiler and analysis infrastructure, runtime and compatibility libraries, CLI, Blueprint infrastructure, supporting tools, tests, fixtures, documentation, and examples. Third-party material, including quoted or captured diagnostics, retains its original terms. [Full license](LICENSE) · [Third-party provenance and open rights review](docs/runtime-architecture.md#third-party-source-and-distribution-policy)

Include the root `LICENSE` and applicable third-party notices in each release archive. Stage binary notices separately from the Forge license, using the texts from the exact build inputs. For a CLI release, include the CLI11 license, the LLVM license and applicable notices for code incorporated by LLVM. Check the actual link inputs for transitive dependencies such as statically linked zstd and include their required notices. Keep the notices with the archive and verify its contents before publication.

Review the rights and notices for the translated input and any Forge runtime or third-party material included in a generated artifact before distributing it. Apply the LLVM Exceptions according to their terms and the circumstances of the build.

## Repository layout

The root CMake project builds the `forge_core` compiler library, the independent `forge_runtime` static library and, when `FORGE_BUILD_CLI` is enabled, the `forge` executable. The CLI and core contract tests call the compiler library. Native hosts can link the runtime through its [public C header](runtime/include/forge/runtime.h). See the [standalone build instructions](runtime/README.md).

| Location | Responsibility |
| --- | --- |
| `cli/src/` | Application entry point, argument compatibility, shared analysis input, and report and diagnostic rendering |
| `cli/src/commands/` | Typed options, CLI11 registration, and execution for inspect, analyze, and lift |
| `compiler/src/diagnostic.*`, `compiler/src/diagnostics.def` | Diagnostic model and failure codes shared by compiler stages and CLI renderers |
| `compiler/src/pe/` | File input, PE parsing, image metadata, and DLL dependency resolution |
| `compiler/src/analysis/` | Function discovery, range validation, findings, and optional debug enrichment |
| `compiler/src/lift/` | Translation of supported function instructions to LLVM IR |
| `compiler/src/output/` | LLVM module publication, ARM64 object emission, native executable linking and publication |
| `runtime/` | Native macOS ARM64 runtime, versioned C ABI and guest thread last-error state |
| `cmake/` | Formatting and static-analysis commands |
| `tests/integration/` | Build, CLI, code generation, and native execution suites and their Python helpers |
| `tests/fixtures/` | SDK-free PE fixture sources and their generator |
| `tests/unit/` | Core contracts, parser-free lift command coverage, and native runtime ownership and concurrency tests |
| `tests/benchmarks/` | Informational native runtime-call and lifecycle benchmarks |
| `tests/support/` | C++ harness for calling a lifted function from a test |
| `tests/differential/` | Windows x64 fixtures, manifests, cross-build tooling, and Wine reference capture |

Add new production code to the component that owns it. See the [component responsibilities](docs/design-guide.md#component-responsibilities) when adding a component. Register tests in `tests/CMakeLists.txt`. Build the whole-executable fixtures with `make provision-fixtures` and `./tools/build-windows-fixtures.sh --all`, then capture their Wine references with `./tools/run-windows-references.sh --all`. On Apple Silicon, compare enabled lifted functions with `./tools/run-differential.sh --all --config debug` or `--config release`. See the [fixture guide](tests/differential/README.md).

### Image ownership and stage contracts

`InputFile` validates the opened descriptor and copies its bytes into an owned buffer. `ParsedImage` keeps the physical file identity, that snapshot, its borrowing LLVM COFF object, and the validated PE metadata together. A checked RVA mapping borrows both a section and bytes for the lifetime of the image. The CLI releases the descriptor after acquisition. Replacing the file on disk after that point cannot change what discovery or lifting sees.

Dependency inspection reads import and export tables and retains detached module metadata in its report. Function analysis validates the file-backed extents of the directories it consumes. It skips the import, delay-import and export directories, reads relocations and TLS, and turns recoverable exception-record defects into findings. An `AnalyzedImage` owns its parsed image and the discovered ranges. The analysis command asks for optional DWARF enrichment. The lifter uses the same checked ranges and bytes without opening the path again.

## Build and run

Forge uses Apple Silicon, Apple Clang with C++20, CMake, and a stable **LLVM 23.x** installation. CI pins **23.1.5**. The test suite also uses Python 3.9+, LLVM Clang, `llvm-mc`, `llvm-dlltool`, `lld-link`, `llvm-readobj`, `opt`, and `llc`. Use the complete [LLVM release archive for macOS ARM64](https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.5) to obtain these tools together.

The native build uses CMake 3.20+ and Unix Makefiles, or Xcode for IDE builds. The complete CI-equivalent suite requires CMake 3.21+ for JUnit. LLVM is installed separately. Select the checked release with the following commands.

```sh
# From a directory containing the release archive, extract to a new directory.
echo '503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b  LLVM-23.1.5-macOS-ARM64.tar.zst' | shasum -a 256 -c -
mkdir -p "$HOME/toolchains/llvm-23.1.5"
zstd --long=30 -dc LLVM-23.1.5-macOS-ARM64.tar.zst | tar -xf - --strip-components=1 -C "$HOME/toolchains/llvm-23.1.5"
export LLVM_CONFIG="$HOME/toolchains/llvm-23.1.5/bin/llvm-config"
export LLVM_DIR="$("$LLVM_CONFIG" --cmakedir)"
```

Forge checks that both LLVM selectors identify the same installation. With neither set, discovery checks Homebrew and then `PATH` for stable LLVM 23.x. From the checkout, install the pinned build tools and provision the development preset.

```sh
python3.12 -m venv build/tools/venv
. build/tools/venv/bin/activate
python -m pip install -r requirements-build.txt
make provision
make build
make test
build/dev/forge inspect path/to/game.exe
build/dev/forge inspect path/to/game.exe --dll-path ./bin --dll-path ./plugins --format json
```

### Configurations and dependency updates

The checked-in `CMakePresets.json` defines the workflows. Conan writes generated presets only inside each selected configuration’s `conan/` directory. A developer’s root `CMakeUserPresets.json` stays private. List the configurations before provisioning with `cmake --list-presets`. After provisioning, `cmake --preset dev`, `cmake --build --preset dev`, and `ctest --preset dev` run directly using the generated integration and cached headers. Ordinary CTest skips the Conan provisioning regression. To run it explicitly, activate the pinned build environment and use `FORGE_TEST_PROVISIONING=1 ctest --preset dev -R '^build_provisioning$'`. The full native gate enables it automatically.

| Workflow | Provision | Use | Output |
| --- | --- | --- | --- |
| Development | `make provision` | `make test` | `build/dev/` |
| Release | `make provision PRESET=release` | `make test PRESET=release` | `build/release/` |
| Debug ASan + UBSan | `make provision PRESET=sanitize` | `make sanitize` | `build/sanitize/` |
| Clang analysis | `make provision PRESET=lint` | `make lint` | `build/lint/compile_commands.json` |
| Xcode | `make provision PRESET=xcode` | `make test PRESET=xcode CONFIG=Release` | `build/xcode/Release/` |

Set `CMAKE_RUNTIME_OUTPUT_DIRECTORY` to choose the location of `forge`. Set `CMAKE_ARCHIVE_OUTPUT_DIRECTORY` for `libforge_core.a`, `libforge_startup.a`, and `libforge_runtime.a`. Relative paths such as `bin` resolve from the preset's build directory. A per-configuration setting such as `CMAKE_RUNTIME_OUTPUT_DIRECTORY_DEBUG` takes precedence. If a setting begins with a generator expression, CMake evaluates it in the target's component build directory. The CLI accepts startup and runtime archive paths containing spaces and literal double quotes. With the Xcode generator, choose a path without literal double quotes for `libforge_core.a` because Xcode strips those quotes when linking the CLI itself.

Hosted builds write each configuration under `build/<preset>/`. The cache holds Conan packages; provisioning regenerates the toolchain for the selected preset on each runner. The cache key includes the locked graph, profiles, preset configuration, architecture, compiler, LLVM and macOS SDK identities. A warm run still configures, links and executes the tests. To bound compilation locally, set `CMAKE_BUILD_PARALLEL_LEVEL` before running `make`.

Each configuration has its own `conan/` directory. Conan 2 reads `conanfile.py`, which declares header-only CLI11 2.7.2 for the CLI, and `conan.lock`, which pins its recipe revision. The native build and host profiles in `conan/profiles/` select macOS ARM64, Apple Clang 21, libc++, and C++20. The lint host profile uses Clang 23 from the selected LLVM installation. To use another compatible local compiler installation, set `CONAN_HOST_PROFILE` and, when appropriate, `CONAN_BUILD_PROFILE` to reviewed local profile paths before provisioning an empty directory. The generated toolchain and package descriptions refer to Conan’s shared package cache. Keep the cache available while using those configurations.

`make provision PRESET=dev CACHE_ONLY=1` regenerates integration with remotes disabled and rejects a missing package. Ordinary provisioning can download locked packages. For a dependency update, edit the recipe, run `make update-lock`, review the lockfile diff, provision each affected workflow, and run its checks. Tool versions come from `requirements-build.txt`. LLVM, Xcode, the SDK, and the fixture images have separate provisioning.

The normal build enables the CLI. Use `make build BUILD_TESTING=OFF` to omit tests and `make test BUILD_TESTING=ON` to re-enable them in the same tree. To build core and its applicable tests without provisioning CLI11 or Conan, configure a separate binary directory with `cmake -S . -B build/core -DFORGE_BUILD_CLI=OFF`, then `cmake --build build/core` and `ctest --test-dir build/core --output-on-failure`. For a Conan-managed core build, provision a separate exact directory with `WITH_CLI=OFF`. Native differential harnesses and the standalone MinGW project also work without Conan.

### Output directories and existing checkouts

`BUILD_ROOT` chooses the parent of named configurations. `BUILD_DIR` selects an exact directory for one workflow, including lint and sanitizers. Pass the same location to provisioning and subsequent commands.

```sh
make provision BUILD_ROOT="/tmp/forge checks" PRESET=release
make test BUILD_ROOT="/tmp/forge checks" PRESET=release
make provision BUILD_DIR="/tmp/asan check" PRESET=sanitize
make sanitize BUILD_DIR="/tmp/asan check"
make clean BUILD_DIR="/tmp/asan check"
```

With an exact directory and no selector, generic configure, build, test, and clean commands reuse its recorded workflow. A fresh selection defaults to `dev`. `CONFIG=Release` selects the single-configuration release workflow, or the Release build of an explicitly selected Xcode project. Select `PRESET=sanitize` explicitly when passing `CONFIG=Debug` to a generic command for a sanitizer directory. Reuse requires compatible profiles and settings. Select a fresh directory for a different workflow. `make clean` removes compiled targets from the selected configuration and retains its cache and dependency integration.

If configure stops for a missing toolchain on the first run, use the printed provisioning command. A populated `conan/` directory requires a matching toolchain or a cache recording the original managed configuration. If its ownership is unclear, preserve its contents and provision a fresh `BUILD_DIR`. For a copied or moved build, use the original directory recorded in `CMAKE_CACHEFILE_DIR`, or provision and configure a fresh directory at the intended location.

Older checkouts may contain a CMake cache directly in `build/`. Run `find . -maxdepth 2 -name CMakeCache.txt -print` to identify old top-level caches. Keep any wanted PEs, Wine references, and reports before retiring those generated files deliberately. Start new builds in the named subdirectories. Relocating a configured cache retains absolute paths to its former location. The nested workflows can run alongside the old files.

## Command-line compatibility

Run `forge --help` or `forge -h` for the command list. Use either spelling after a command for its own arguments, for example `forge lift -h`. Help prints to stdout and exits 0. The short alias and command-specific help replace the previous shared usage listing.

| Command | Arguments and defaults | Output and status |
| --- | --- | --- |
| `inspect <image>` | Repeat `--dll-path <directory>` for existing directories in search order. `--format` accepts `text` (default) or `json`. `--verbose` and `--strict` default off. | Reports go to stdout and diagnostics to stderr. Verbose adds detail to text. Exit 0 on completion, or 3 for required dependency failures under strict mode. |
| `analyze <image> --functions` | `--functions` is required. `--format` accepts `text` (default) or `json`. `--strict` defaults off. | The function report goes to stdout and findings to stderr. Exit 0 on completion, or 3 for findings under strict mode. |
| `lift <exe> --rva <rva> --output <file>` | Use an unsigned 32-bit decimal RVA or hexadecimal with `0x` or `0X`. The default entry mode uses register state. The optional `--signature` accepts `i64(i64,i64)`. Add `--runtime` for an explicit runtime instance and thread, or `--checked-memory` to also publish the selected image and active stack for native services. `--diagnostics-format` accepts `text` (default) or `json`. | Success writes the IR file, leaves both streams empty, and exits 0. Handled execution failures exit 1. JSON diagnostics contain one object followed by LF on stderr. An output that aliases the input is a text usage error in either mode. |
| `lift <exe> --executable --output <file>` | Select the PE header entry. Choose `text` or `json` with `--diagnostics-format`. | Publishes a native ARM64 Mach-O and writes a readiness diagnostic to stderr. Exit 0 on successful compilation, 1 on build failure, or 2 for invalid options. |

Each command takes exactly one nonempty input path. Options may appear on either side of it. Use `--` before a filename beginning with a dash. Pass option values as separate, nonempty arguments. Values beginning with `--` are rejected. Repeated flags are idempotent. Each occurrence of a scalar option must be valid, and the last value takes effect. Usage errors print text and usage to stderr and exit 2. Input read and PE errors exit 1.

For command registration, callback lifetimes, and instructions for running the CLI compatibility and executor tests, see [Adding a CLI command](docs/design-guide.md#adding-a-cli-command).

## Development checks

For help choosing a component, tracing ownership, and testing a change to its contract, see the [component design guide](docs/design-guide.md).

After provisioning the [regression prerequisites](tests/differential/README.md#regression-ci-and-local-reproduction), run `./tools/test-forge.sh --all` on Apple Silicon for the complete native, Wine, and differential regression workflow. Stage commands, dependencies, CI artifacts, and the coverage policy are in the [regression guide](tests/differential/README.md#regression-ci-and-local-reproduction).

Install Apple's developer tools with `xcode-select --install`. The LLVM release package also provides `clang-format`, `clang-tidy`, and `llvm-config`. Formatting and linting are opt-in locally. CI runs full Debug and sanitizer suites on separate macOS 26 ARM64 runners. A third runner checks formatting and clang-tidy, builds the Release and Xcode presets, and runs their CLI smoke tests. Each runner uses verified LLVM 23.1.5, and the native suites use Unicorn 2.1.4 for the function-level oracle. See the [regression guide](tests/differential/README.md#regression-ci-and-local-reproduction) for the job dependencies and published evidence.

Forge uses four-space indentation and checks formatting and braces across its C and C++ sources. For naming, readability, IDE setup, and lint scope, see the [C++ style guide](docs/cpp-style.md).

```sh
make format-check   # Check all owned files for formatting and fixtures for braces
make format         # Apply formatting across the same tree
make format-audit   # Run the whole-tree check without writing
make lint           # Check native safety and braces, report whole-function and changed-line advisories
make test CONFIG=Debug
make sanitize       # Run CTest in a separate Debug build with ASan and UBSan
```

`make lint` configures the lint preset in `build/lint/` with Unix Makefiles and refreshes its `compile_commands.json` on each invocation. On macOS it pairs the selected LLVM compiler and clang-tidy with the macOS SDK. This also works alongside an Xcode build. In the full build the quality targets use the selected LLVM package. A runtime-only build finds its formatter on `PATH`, checking for `clang-format-23` first, then `clang-format`, and requires version 23.1.5. The native build uses Apple’s compiler, SDK and linker. When linking LLVM libraries, the Apple linker loads the selected package’s libLTO to read its ThinLTO bitcode.

```sh
make lint LLVM_CONFIG=/path/to/bin/llvm-config
make configure CMAKE_ARGS=-DCMAKE_EXPORT_COMPILE_COMMANDS=ON
make lint LINT_DATABASE=build/dev/compile_commands.json
```

The last two commands regenerate and use a Unix Makefiles or Ninja build's own database. An external database must include the harness, unit tests, and every Forge translation unit. Lint requires Python 3 and uses a temporary clang-tidy overlay for four expressions in LLVM’s operand-storage headers. LLVM allocates these operands before its C++ objects, which the bounds checker models as separate allocations. The overlay annotates only those upstream expressions for that check. The style guide lists blocking and advisory diagnostics.

## Dependency policy

Discovery reads the direct and RVA-based delay import tables and preserves DLL spelling, symbol names, and ordinals. Resolution matches filenames using ASCII lowercase. For each physical DLL, Forge checks the importing module’s directory, then each explicit `--dll-path` in order. Relative command-line paths use the invocation directory. Each lookup considers only immediate directory entries.

The first matching directory wins. Case variants in the same directory produce `ambiguous`. An incompatible file in the winning directory produces `incompatible`. Forge parses each compatible DLL once by file identity. If hard links expose it in two directories, Forge resolves its imports separately from each directory. Aliases within one directory share a traversal. Symlinks use the target’s canonical directory for that module’s imports.

| Kind | Forge policy |
| --- | --- |
| Windows system | `advapi32`, `combase`, `gdi32`, `kernel32`, `kernelbase`, `ntdll`, `ole32`, `shell32`, `shlwapi`, `user32`, and `ws2_32` (each with `.dll`) are recorded as `external_api`. |
| API set | Names beginning with `api-ms-`, `ext-ms-`, `api-win-`, or `ext-win-` are recorded as `unresolved_contract`. Mapping a contract to its host requires a Windows-version-specific mapping. |
| Third-party runtime | `msvcp140`, `msvcp140_1`, `msvcp140_2`, `vcruntime140`, and `vcruntime140_1` (each with `.dll`) require a compatible physical DLL. |
| Other | A compatible match is classified as `application`. A missing file remains `unknown`. |

Forge applies this static policy independently of the Windows loader. Dynamic loads, export-forwarder resolution, API implementations, and symbol binding are outside the dependency resolver. A resolved edge means Forge found and inspected a compatible DLL. Exception results contain runtime-function metadata. Legacy VA-based delay descriptors produce an unsupported-form diagnostic. Metadata records and names require file-backed section data. Import thunk reads can extend into a mapped section’s zero-filled tail. Variable-length tables and names have per-image expansion limits of one million records and 64 MiB of name data.

## Reports and exit codes

Default text shows section layouts and counts for each metadata table and dependency status. Use `--verbose` for individual symbols, relocation entries, exception ranges, callbacks, resolution edges, and search paths. With `--format json`, stdout contains one schema-v1 document for a completed inspection. Human-readable diagnostics go to stderr.

- `schema_version` is the integer `1`. `inspection.root_module` indexes `modules`. Each physical module records its first-discovered canonical path, binary metadata, sections, imports, exports, relocations, TLS, and exceptions. Absent TLS and exception directories are `null`. Empty tables use arrays.
- Fields ending in `_rva` are relative virtual addresses. VA and RVA fields are hexadecimal strings. File offsets and sizes are integers in bytes. Relocation types use PE numeric codes.
- `dependencies` retains one edge per import descriptor for each distinct importing directory. `importer` and `importer_directory` identify the source, and `import_index` indexes that module’s `imports`. A resolved edge’s `target_module` and `target_directory` identify the source of its outgoing edges. `path` preserves the selected filename, and `search_directory` records where Forge found it.
- `diagnostics` associates stable codes with dependency indices. `summary` counts edges by status across all importing directories. Paths are absolute. The same files, locations, and search order produce byte-identical JSON.

| Exit | Meaning |
| --- | --- |
| `0` | Inspection completed, including any dependency findings. |
| `1` | Input read, PE inspection, or internal failure. |
| `2` | Invalid command line or search-directory configuration. |
| `3` | Inspection completed and `--strict` found a required edge with status `missing`, `ambiguous`, `incompatible`, `inaccessible`, or `unresolved_contract`. |

A required edge is reachable from the root via direct imports alone. Requiredness follows the module and directory together. A DLL’s direct imports can therefore be required through one hard link and optional through another. Delay-only subgraphs remain in the report. Strict mode uses the same report and accepts `external_api` as a declared external provider.

## Test and reproduce fixtures

```sh
make test
make fixtures
build/dev/forge inspect build/dev/fixtures/Debug/metadata.exe --strict
```

CTest runs `tests/fixtures/generate.py` to assemble and link SDK-free sources with fixed PE timestamps into the build directory. Tests compare metadata to `llvm-readobj` and create malformed copies in temporary directories. To exercise same-directory case collisions on a case-insensitive Mac, point `TMPDIR` at a writable directory on a case-sensitive volume.

`make fixtures` regenerates the current preset’s test images. `make sanitize` compiles and runs the Debug suite with AddressSanitizer and UndefinedBehaviorSanitizer in `build/sanitize/`. CMake options such as a deployment target can be passed through `CMAKE_ARGS`.

## Discover functions

```sh
build/dev/forge analyze fastgron.exe --functions
build/dev/forge analyze fastgron.exe --functions --format json --strict
```

Analysis reads the root image's PE exception directory, conventionally stored in `.pdata`. Each record reports a half-open interval `[start_rva, end_rva)`, byte count, unwind RVA, original zero-based record indices, and entry-point/TLS-callback membership. Where embedded DWARF is usable, LLVM supplies the enclosing function's linkage name and source location, including when its first instruction comes from an inlined call. Gaps in executable sections remain `unknown_executable_ranges`. These may include leaf functions, padding, or embedded data.

Exact duplicate triples share one row with all their indices. Overlapping, nested, and same-range/different-unwind records share an overlap diagnostic identifying the connected group of records. Each participating row is ineligible for lifting. Invalid bounds, ranges outside file-backed executable sections, and zero, unaligned, or unmapped unwind references produce warnings.

For AMD64 unwind versions 1 and 2, Forge checks the four-byte header and the extent of the declared unwind codes. A record with `UNW_FLAG_CHAININFO` describes a continuation of another function. Forge checks that its aligned chain trailer fits and reports `chained_fragment: true`. A valid disjoint fragment counts as covered code, passes strict analysis, and has `liftable: false`. Both lift interfaces reject that start. An unrecognized version produces `status: "unsupported"` and the numeric `unwind_version`. Its range stays unknown. Strict analysis returns 0 when the only issue is an unrecognized version.

The analysis JSON has its own schema version 1. Rows are sorted by start, end, unwind RVA, and original record index. `liftable` means discovery accepts the range. Instruction and ABI checks run during `lift`. Analysis exits with 0 upon completion, 3 for record findings under `--strict`, 1 for unreadable input or tables, and 2 for usage errors. A trailing partial record produces a finding and preserves the complete records before it.

## Compile and run a native executable

From a provisioned development build on Apple Silicon, compile and run the CRT-free Windows console fixture.

```sh
make
make fixtures
build/dev/forge lift build/dev/fixtures/Debug/hello.exe --executable --output build/dev/hello
file build/dev/hello
build/dev/hello
```

`file` identifies a Mach-O 64-bit arm64 executable. The guest calls the KERNEL32 imports `GetStdHandle`, `WriteFile`, and `ExitProcess`. It writes `Hello from Windows!` and a newline to inherited stdout, checks the returned byte count, and exits with status 0. Redirect `build/dev/hello >hello.txt` to capture the same 20 bytes. The linked program can be moved and run independently of the source PE, Forge CLI, LLVM tools, Wine, and Rosetta.

**Input contract.** The input is an AMD64 PE32+ console or GUI-subsystem image with standard section and file alignment. Sections must occupy adjacent aligned RVAs in section-table order. A section with raw data must declare a nonzero virtual size. Forge rejects embedded application manifests, required load-time signature verification, load configuration, delay or bound imports, and writable sections marked executable or shared. Ordinary resources such as icons can be present. Every eager import needs a supported function binding or a supported DLL data export, including imports used only by error paths. Its header entry RVA must exactly match an eligible unwind-backed function in a complete AMD64 exception directory. The entry can be unexported. Each reachable call must resolve through the existing recovery rules or bind to a supported native service. Startup supplies a Windows x64 stack. A returning entry must define RAX. An entry or nested helper may also end the process through the imported `ExitProcess`. Entry code that reads unspecified input registers is rejected. The launcher supplies an ASCII Windows command line and process-owned guest storage. PE TLS startup, managed images, general DLL loading and exception dispatch remain unsupported. The pinned conventional MinGW-w64 fixtures currently stop during compilation. Their dependency inventory identifies the missing loader, recovery and MSVCRT contracts. [Conventional C startup and differential results](tests/differential/fixtures/startup/README.md)

**Guest headers.** Standalone artifacts register exactly the first `SizeOfHeaders` bytes of the validated PE snapshot as read-only data at the selected, nonzero guest image base. Direct reads, computed reads, and supported read-only service arguments share the same mapping. This includes the DOS stub, NT headers, section table, and file-alignment padding within `SizeOfHeaders`. Bytes between this range and the first section are outside Forge’s mapping. A rebase moves the mapping and preserves the original header contents, including the preferred `ImageBase` field. A relocation or loader write targeting these bytes prevents executable compilation. The header counts toward the aggregate image limits.

**Build.** Use `--executable` in place of `--rva` and the function-wrapper flags. Forge verifies the process module, runs the configured LLVM 23 `opt` O2 pipeline and `llc`, and invokes `xcrun` with the macOS SDK to link the active Forge startup and runtime archives using the native C++ driver. These tools and archives must be available at compile time. Forge checks the resulting architecture, executable type, and macOS platform before replacing the output file.

**Diagnostics and termination.** The compiler writes the PE architecture, entry RVA, recovery status, guest call sites and required imports to stderr. Add `--diagnostics-format json` for the structured report. A successful compilation produces `EXECUTABLE_READY`. A rejection identifies the first blocker and marks incomplete call recovery when applicable. The `tail_transfers` array identifies each admitted cross-function jump by source function, instruction and target RVA. The optional `branch_proofs` array records locally proved conditional edges with their operand definitions. `execution_imports` lists services reached during recovery. The structured context also records the parsed eager and delayed import directories (`load_imports`), TLS metadata (`tls`) and any recovered entry unwind handler (`entry_unwind_handler`). For a proved MSVCRT initializer call, `initializer_tables` records the caller and instruction RVAs, the half-open table bounds and its distinct initial target RVAs. The per-slot flags `catalogued_service` and `catalogued_data_export` identify candidate bindings in Forge’s catalogue. Executable admission separately checks the integrity of its PE slot and metadata. At execution time guest writes go to the selected inherited stream. The runtime retains full RAX on return or the unsigned 32-bit code passed to `ExitProcess`. The host reports the low eight bits in either case. A Forge execution or startup failure exits 125 with a diagnostic on stderr. Normal completion adds no diagnostic. [Runtime ownership and fault results](docs/runtime-architecture.md#12f--process-lifecycle-integration)

## Lift and run a native function

The following example builds a Windows EXE from `tests/fixtures/add.c`. Clang compiles its arithmetic and the generator adds a PE unwind record for the leaf. Forge reads the resulting five bytes at RVA `0x1000`. The native C++ harness reads pairs of hexadecimal integers and prints each result in hexadecimal.

```sh
make test
llvm_bin="$("$LLVM_CONFIG" --bindir)"
build/dev/forge analyze build/dev/fixtures/Debug/add.exe --functions
build/dev/forge lift build/dev/fixtures/Debug/add.exe --rva 0x1000 \
  --signature 'i64(i64,i64)' --output build/dev/add.ll
"$llvm_bin/opt" -passes=verify -disable-output build/dev/add.ll
"$llvm_bin/llc" -filetype=obj build/dev/add.ll -o build/dev/add.o
"$llvm_bin/llvm-readobj" --file-headers build/dev/add.o
xcrun clang++ -arch arm64 -std=c++20 tests/support/native_harness.cpp build/dev/add.o -o build/dev/add-harness
printf 'a 14\nffffffffffffffff 1\n' | build/dev/add-harness
```

The object reports `Mach-O arm64`. The harness prints `1e` and `0` for 10 + 20 and −1 + 1. It accepts empty input and reports failure for an incomplete pair or an input or output error.

The two legacy entry modes retain the internal `forge_lifted_<hex RVA>(ptr)` function through optimization. Its four-byte-aligned state pointer addresses exactly seven 64-bit slots in order — RAX, RCX, RDX, R8, R9, R10, R11. Signatureless callers supply their incoming values and observe writes in place. The other nine register parents and condition flags are local to each invocation. RSP starts at the guest stack entry address. Incoming nonvolatile GPRs may be saved and restored as opaque values. Their bytes cannot supply addresses, arithmetic operands, or observable results until defined by guest instructions. Condition flags start undefined.

Forge follows direct calls and register calls of the form `lea r64, [rip + disp32]` followed by `call r64`. The registers must match and both instructions must belong to the same basic block. Only the one-byte `nop` (90 hex) and supported alignment NOPs may intervene. Forge validates the destination as an exact function start and checks the register against its guest VA before entering the callee. [Register-call recovery](docs/program-architecture.md#statically-resolved-register-calls)

Calls can reach unwind-backed functions, including recursive references. The full recorded range of every lifted function, including the selected entry, must be free of known loader writes. Forge can also recover a called leaf without unwind metadata when its reachable instructions avoid loader writes and preserve the Windows x64 leaf contract. Repeated calls to either kind share one LLVM body. Ambiguous targets produce a call-site diagnostic. A target inside an instruction of the reachable group produces `LIFT_INVALID_CALL_TARGET` regardless of the relative order of the functions in the PE.

The import-free typed wrapper exports `extern "C" int64_t forge_lifted(int64_t, int64_t)`. The caller declares this contract. The wrapper places its native arguments in the RCX and RDX slots, calls the lifted body, and returns RAX. On every incoming path, a read requires the bits it observes to be defined. Returning through this typed entry requires all 64 bits of RAX. Forge verifies the module, writes and closes a sibling temporary file, then publishes it with one rename. A failed lift preserves an existing output file.

| Supported x86-64 forms | Semantics |
| --- | --- |
| MOV, MOVZX, MOVSX, MOVSXD | Register views share their 64-bit parent. Byte and word writes preserve the other bits, including writes to AH, BH, CH and DH. All sixteen GPRs have low-byte, word, doubleword and quadword views. Doubleword writes clear the upper half. Extension instructions read the encoded source width. MOV loads bytes, words, doublewords and quadwords from the stack or supported PE image memory. Stack and writable image stores accept registers and immediates. A quadword immediate store sign-extends its encoded 32-bit immediate. MOVZX and MOVSX accept supported memory sources. MOVSXD loads a doubleword into a 32- or 64-bit destination. The 32-bit form clears the upper half of its parent. The 16-bit destination form is unsupported. |
| ADD, ADC, SUB, SBB, CMP, INC, DEC, NEG | Arithmetic wraps at 8, 16, 32 or 64 bits. CF represents unsigned carry or borrow, OF signed overflow, and AF carry or borrow between bits 3 and 4. INC and DEC preserve CF. CMP only updates flags. Comparing a scratch register with itself sets ZF and PF and clears CF, SF, OF and AF even on first use. SBB of a register with itself produces zero or all ones according to incoming CF. Both idioms require identical register views. |
| AND, OR, XOR, TEST, NOT | Logical results define ZF, SF and even low-byte parity, clear CF and OF, and leave AF undefined. TEST only updates flags. NOT preserves all flags. Same-register XOR and SUB can define zero even on first use of a scratch register. |
| Two-operand IMUL | At 16, 32 and 64 bits the low product is stored. The 64-bit form also accepts a memory source. CF and OF indicate whether the signed product fits. The other four flags become undefined. |
| SHL/SAL, SHR, SAR | Counts of one, an immediate byte or CL use the x86 five-bit mask (six for 64-bit operands). Effective zero preserves flags. Nonzero counts define ZF, SF and PF and invalidate AF. Only a single-bit shift defines OF. SHL and SHR invalidate CF at or beyond the operand width. |
| REP STOSQ, CLD, STD | The 64-bit-address `F3 48 AB` form stores RAX at guest RDI once per RCX count. DF selects a stride of +8 or −8 and starts clear on external entry. A zero count consumes neither RDI nor RAX. A nonzero count requires a concrete RDI and eight initialized RAX bytes on the executed path. A stack destination can preserve opaque saved-register bytes. Each completed qword advances RDI and decrements RCX before the next checked access. The six arithmetic flags are preserved. Forge checks that DF is clear on function return and at native service calls. |
| LOCK CMPXCHG m64,r64 and XCHG m64,r64 | Use a sequentially consistent exchange on checked, readable and writable memory. CMPXCHG sets comparison flags and returns the previous value in RAX. Memory XCHG returns the previous value in the register and preserves flags. This implementation requires eight-byte alignment of the guest address and native backing. A managed run reports an unsupported access on an unaligned operand. |
| SETcc, CMOVcc, LAHF | All sixteen conditions use the architectural flags. SETcc writes a byte. Register-source CMOVcc selects at 16, 32 or 64 bits. A 32-bit CMOVcc clears the upper half on either outcome. LAHF packs SF, ZF, AF, PF and CF into AH. |
| JMP rel8, JMP rel32 outside a recorded function | A direct jump transfers the live guest frame to an eligible unwind-backed guest entry or a validated linker import thunk. A normal return resumes the original caller. [Tail-transfer recovery](docs/program-architecture.md#direct-tail-transfers) |
| CALL rel32, resolved CALL r64, RET | A validated call enters an eligible unwind-backed function or a validated inferred leaf in the same executable. Plain RET returns to the matching guest caller. The [guest stack contract](#guest-stack-memory) describes the call frame, ABI checks and return-address protection. |
| CALL qword ptr [RIP + disp32] | In an unwind-backed caller, an exact ordinary IAT slot can call KERNEL32 `SetLastError`, `GetLastError`, or `Sleep` through the runtime-context entry. In function-only mode, `lstrlenA` additionally requires explicit `--checked-memory` and proven image/stack pointer provenance; its initial scan limit is 1 MiB including NUL. Managed process artifacts also support top-level exception filter registration, standard handles, synchronous writes, process termination and protection changes on private PE data pages. [Guest page protection](docs/runtime-architecture.md#managed-guest-page-protection) [Filter registration](docs/runtime-architecture.md#top-level-exception-filter-registration) · [Process services](docs/runtime-architecture.md#standard-streams-and-process-exit) · [Scalar imports](docs/runtime-architecture.md#lifted-last-error-services) · [Pointer-taking import](docs/runtime-architecture.md#12e--windows-x64-abi-bridge) |
| PUSH, POP, LEAVE | Register pushes and pops transfer eight bytes. Immediate pushes sign-extend the encoded byte or doubleword. PUSH RSP stores its old value. POP RSP installs the popped value. LEAVE sets RSP to RBP and pops the previous RBP. These instructions preserve flags. |
| Memory arithmetic and conversions | ADD and SUB support register or immediate updates to 8-, 16-, 32- and 64-bit memory destinations and register destinations with a memory source. INC and DEC update memory at the same four widths and preserve CF. Supported comparisons include a 16-bit memory operand with a full 16-bit immediate (`66 81 /7 iw`), 32- and 64-bit memory operands with a sign-extended byte immediate, and `cmp r32, dword ptr [mem]`. XOR also supports a 32-bit register destination with a memory source. A read-modify-write reads the original bytes before storing the wrapped result. CMP only sets flags. CWDE sign-extends AX into EAX and CDQE sign-extends EAX into RAX. The unprefixed one-byte NOP and decoded word- and doubleword-sized alignment NOPs have no operand or flag effects. |
| Bounded table CALL | A forward loop may load an aligned slot into a register, skip NULL, and call the loaded value. Reverse constructor loops read the live slot at the call. Each site dispatches only to its recovered targets. [Pointer-table call contract](docs/program-architecture.md#bounded-indirect-calls-through-pointer-tables) |
| Bounded table JMP | In an unwind-backed function, an unsigned range check, RIP-relative base, indexed signed dword load and ADD can prove the destinations of a register JMP. The out-of-range edge and duplicate table entries retain their guest semantics. [Jump-table contract](docs/program-architecture.md#bounded-indirect-branches) |
| LEA, direct JMP/Jcc, plain RET | LEA accepts a 64-bit base/index expression and a 32/64-bit destination. Short and near jumps can target any reachable instruction boundary in the selected function, including its entry. Loops, shared continuations, and multiple return sites use explicit LLVM terminators. |

Register and applicable immediate arithmetic forms use LLVM MC's decoded operands. Forge decodes reachable paths from the entry and rejects conflicting instruction boundaries, out-of-range transfers, and fallthrough beyond the function. Bytes skipped by every edge may contain data or invalid encodings.

Register slots carry values along the path that executes. A backedge to the first guest instruction resumes with the current register values. A worklist intersects register bits and flags until their availability stabilizes, including the initial ABI state at a loop entry. At a join, a register read requires every bit it observes to be defined on every incoming path. For example, one arm can write AL and AH separately and the other can write AX before a shared read of AX. CMOVcc requires a defined source and the previous destination at the operand width, even when an earlier comparison fixes the condition.

Flags follow the same all-path rule. LLVM flag PHIs receive one value per incoming edge, including both edges when a conditional jump targets its own fallthrough. A CL shift can have an effective count of zero, so consuming ZF afterward requires a prior ZF definition. A possible count above one prevents a subsequent SETO, and a possible count at or above the operand width prevents reading CF after an 8- or 16-bit SHL or SHR. A required register or flag that fails the proof produces a lift diagnostic with the consuming instruction’s RVA, opcode and bytes. An overwritten or unused undefined flag is harmless.

The operand-size prefix selects verified 16-bit forms. REP and LOCK are accepted for the string store and compare-exchange forms listed above. Unsupported forms include other prefixed string and atomic updates, memory-operand and 16-bit PUSH/POP, writable executable sections, unmanaged heap access, other memory-indirect calls, virtual dispatch, other indirect branches, indirect and recursive inter-function tail jumps, division, other multiply forms, rotates, and SIMD. Lifting requires an exact discovered start in a PE32+ AMD64 EXE, a file-backed function range of at most 64 KiB, and code bytes free of base relocations. The external entry remains unwind-backed. [Called leaf recovery rules](docs/program-architecture.md#recovering-a-called-leaf-without-unwind-metadata) · [Intel instruction reference](https://cdrdv2-public.intel.com/671110/325383-sdm-vol-2abcd.pdf)

### Guest stack memory

Each external invocation starts with a downward-growing 4 KiB guest stack in `[0x70000000, 0x70001000)`. Entry RSP is `0x70000fd8` (8 modulo 16). The eight bytes at that address are reserved for the synthetic return slot. The next 32 bytes are the caller-provided shadow space and are available for guest stores. Only the protected return slot starts initialized, with an internal return marker. The typed wrapper supplies its two arguments in registers.

Stack memory operands use 64-bit guest addresses. Base and index must be defined GPRs when present. Index scales are 1, 2, 4 or 8 and displacement is signed. Effective-address arithmetic wraps at 64 bits. LEA computes the integer expression without accessing storage. Managed code can read the primary thread’s NT_TIB self pointer through a 64-bit MOV from GS:[0x30]. Other segment overrides, absolute-only data addresses and address-size overrides are unsupported.

Each executed stack load or store must fit entirely in the mapped range and avoid the outer synthetic slot. Unaligned accesses use x86 little-endian byte order. A store initializes exactly its bytes, and a read requires every requested byte to have been written earlier on that execution path. Re-entering a guest block retains its memory. Starting a new invocation resets validity. An access below live RSP uses the same bounds and validity rules. Windows considers this area volatile during asynchronous activity. [Windows x64 stack usage](https://learn.microsoft.com/en-us/cpp/build/stack-usage?view=msvc-170)

A guest CALL requires a 16-byte-aligned RSP and 32 bytes of outgoing shadow space below the current frame's return slot. It pushes the guest virtual address of the following instruction and enters the callee with RSP at 8 modulo 16. The first four integer or pointer arguments use RCX, RDX, R8 and R9. At callee entry the fifth argument is at `[rsp+0x28]`, the sixth at `[rsp+0x30]`. A narrow argument or return requires only the bits its consumer reads. The caller allocates and releases the outgoing argument area. [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention)

Guest code can read live nested return addresses as ordinary guest bytes. When a full-width copy of a return VA is used to read the caller’s code, Forge selects the requested bytes at each possible resolved call continuation. This also covers constant displacements, tracked register and stack copies, and a proved return value carried in RAX. Multiple callers can share a helper. Reading or returning the VA alone embeds no code. Partial reads of the slot produce ordinary numerical values. If a transformation loses the connection to the continuation, subsequent accesses use the existing [PE image memory](#pe-image-memory) checks. The selected code bytes remain read-only and subject to the usual section, relocation, and mapping limits. A write or read-modify-write overlapping any live return slot traps, including through a pointer into an ancestor's frame. RET checks RSP, the stored address, and protection on all eight bytes before it releases the slot, pops eight bytes, and resumes the matching caller. Released bytes retain their value until overwritten. Recursive calls share one bounded stack and have distinct return slots. Exhausting the stack traps on the executed path.

Every nested call and the typed outer entry validate the incoming bits and byte origins of modified nonvolatile GPRs (RBX, RBP, RSI, RDI, R12–R15). The outer signatureless entry permits guest changes to these private registers. The outer return checks its protected synthetic boundary. Unsupported return forms fail during lifting.

A callee can save an incoming nonvolatile on the stack or in another GPR, use the original register for locals, and copy the saved value back. For example, R10 may hold RBX during a typed invocation. A signatureless call must overwrite that opaque R10 value before returning its seven observable slots. Copies carry byte identities, so swapping two saves or overwriting one byte with a literal fails the typed return check even if the backing bits happen to match. Guest code can access all four shadow slots after initializing them. [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention)

### Imported Windows calls

Use `forge lift … --signature 'i64(i64,i64)' --runtime` for an AMD64 function that reaches `call qword ptr [rip + disp32]` through an ordinary eight-byte IAT slot for `KERNEL32.dll!SetLastError` or `GetLastError`. The native export is `forge_lifted_with_runtime(instance, thread, arg1, arg2)`. The first two parameters carry native runtime ABI v1 identity. The guest receives the last two in RCX and RDX. A group requiring a service can only execute through this context-bearing interface.

The setter consumes ECX and has a void guest return. The getter writes EAX and zero-extends RAX. The call invalidates other volatile GPR and flag definitions. A runtime status failure traps. Delay and ordinal imports, API sets, arbitrary function pointers, IAT hooks, and dynamic rebinding are unsupported. Function-wrapper entries retain loader-write protection for ordinary IAT reads and writes. A PE-entry executable can read a validated function IAT slot as a guest address and call through a register when every recovered path proves that binding. [Native build example](runtime/README.md#link-a-lifted-windows-function) · [Service and memory contracts](docs/runtime-architecture.md#lifted-last-error-services)

Use `--checked-memory` with the same signature and host entry to enable checked guest reads and writes. This mode registers the artifact on first entry in each instance and publishes stack storage for each active invocation. [Checked guest buffers](docs/runtime-architecture.md#checked-guest-buffers)

### PE image memory

RIP-relative operands use the selected guest load base plus the **next** instruction RVA and the signed displacement. LEA returns that integer VA, with a 32-bit destination taking its low 32 bits. The CLI uses the preferred PE base. Core callers can set `LiftRequest::guestLoadBase` for deterministic rebasing. A PE marked `IMAGE_FILE_RELOCS_STRIPPED` requires its preferred base. Requesting another base produces `LIFT_IMAGE_MEMORY`.

Readable, non-discardable data sections contribute their virtual extent. The first `min(rawSize, virtualSize)` bytes come from the PE file. Remaining bytes start at zero. Section characteristics determine writability, including for sections with unconventional names. A little-endian unaligned access can cross the initialized-prefix/zero-fill boundary. Each access must fit one permitted interval within one section. [PE section layout](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-table-section-headers)

The native module owns one mutable backing global per selected writable section. Ordinary entries and the module constructor share a one-time initializer for sections that need it. Checked-memory entries synchronize initialization before registration. An early call from another native constructor sees the PE initial state and keeps its writes. Successive calls through either entry interface, including writes through reloaded or indexed pointers, see previous writes. A fresh native artifact supplies a fresh PE initial state. Sections with a large virtual tail use zero-initialized native storage and a module initializer for the materialized bytes. All guest bodies borrow the invocation’s registers, flags and stack, and access the same module-owned PE storage.

A fixed immutable load embeds its requested bytes. For a computed access, Forge can select the immutable byte spans or writable sections reached by up to eight proven guest addresses. It tracks address copies, constant offsets, small masked indices, conditional selections, and complete pointer values saved to known stack slots. It also recognizes a zero index produced by 32- or 64-bit XOR or SUB of a register with itself. For a 32-bit immediate ADD or SUB, the offset wraps at 32 bits and the register write clears the upper half. A load through a pointer selected between two immutable tables can embed only the bytes read from those tables. LEA alone embeds no bytes. Proven stack accesses consume no image budget. Address analysis follows register arguments across resolved calls. Distinct offsets from a nested frame’s entry RSP meet at a branch using ordinary stack/image resolution. A pointer passed to another frame uses its guest address and may reach PE data after arithmetic. Recursive entry addresses and ordinary numeric alternatives widen to unknown once their finite bound is exceeded.

An unknown incoming value, an unbounded index, or more than eight alternatives can require conservative mapping. A guest write that may overlap a saved stack pointer invalidates that proof. The analysis recognizes a full-width load from a validated MSVCRT data import slot as an address of process-owned storage. Other pointers loaded from image fields remain unknown. In particular, a writable pointer initialized by a `DIR64` relocation can change between calls. Scalar reads through unknown pointers select eligible data sections and readable executable literals identified by a reachable RIP-relative LEA. Writes through unknown pointers select eligible writable data. Managed calls and imported tails accept runtime-obtained guest VAs for ordinary checked service buffers. Unknown service inputs select eligible non-executable data, with current mappings and permissions checked at each use. [Managed service data addresses](docs/runtime-architecture.md#managed-service-data-addresses)

The aggregate initialized image-data budget is 32 MiB, and the aggregate writable virtual extent is limited to 256 MiB. Immutable mappings retain a 32 MiB extent limit and an 8 MiB limit per whole executable section. Exceeding a budget produces a lift diagnostic.

At execution, a binary search finds the last mapped interval starting at or below the guest address. The complete access must fit that interval and have the required permission before the resolver returns a native pointer. Protected holes split intervals even within a shared backing. Lookup takes logarithmic time in the number of intervals.

AMD64 `ABSOLUTE` relocation records supply padding. Each applicable `DIR64` field takes its original little-endian 64-bit value plus the difference between the selected and preferred image bases, modulo 2⁶⁴. Reading any part of the field observes those relocated bytes. A relocated pointer remains a guest VA and goes through the usual permission and range checks on dereference. Instruction bytes that overlap a relocation remain ineligible for lifting.

Import address slots, delay-import slots and handles, TLS index storage, the load-config security cookie, recognized Control Flow Guard slots, and unsupported relocation fields remain protected. A fixup in executable bytes or PE directory metadata stays excluded. Overlapping fixups protect the bytes covered by the conflict. Adjacent globals in the same section remain accessible. A direct access that intersects the conflict fails lifting with `INVALID_PE`. A computed access to protected, unmapped, or out-of-bounds bytes traps on the executed path, as does a computed store to immutable memory. Guest stack saves can carry opaque incoming register bytes. Persistent image stores require concrete bytes. Cross-module imports, executable-memory modification, and concurrent guest execution remain outside the supported model.

### Lifting interface and targets

`generateIR(analyzedImage, request, context)` takes an exact discovered start RVA, an explicit runtime opt-in (default false), and an entry mode, `RegisterState` or `WindowsX64I64Pair`. It validates the selected range, unwind and relocation constraints, translates the function, verifies the LLVM module, and returns exclusive ownership of that module. Declare the caller-owned `LLVMContext` before the returned module so the context survives its destruction. Publication serializes the completed module to a sibling temporary, checks writing and closing, and replaces the destination by rename. Publication protects the input directory entry as opened and the captured physical file identity, including when a caller changes working directories. Diagnostics retain the supplied path spelling.

`generateExecutableIR` selects the header RVA and returns a verified process module with an owned readiness report. `publishIR` can save that module for inspection. `publishNativeObject` can emit its ARM64 Mach-O object using the same baseline or O2 code generation used by `publishExecutable`. The final linking step requires an Apple Silicon host. [Compiler interface](compiler/src/lift/lift.h) · [Native output interface](compiler/src/output/executable.h)

The PE machine identifies the guest. Today's decoder uses `x86_64-pc-windows-msvc`, discovery understands AMD64 unwind metadata, and the wrapper uses the Windows x64 register convention. The output module independently selects `arm64-apple-macosx11.0.0` and its data layout. RVAs are 32-bit image-relative quantities, guest virtual addresses and file offsets retain their own widths, and LLVM pointers belong to the generated program. Future x86 work would need PE32 validation and address handling, an appropriate discovery mechanism, 32-bit decoding and state, and a defined guest calling convention. AMD64 is the only implemented guest.

### Lift diagnostics

`forge lift … --rva <rva> --diagnostics-format json` writes one UTF-8 JSON object followed by LF to stderr for a handled execution failure (exit 1). Success leaves both streams empty. The default `text` format retains the human diagnostic. Invalid arguments, including an output alias, produce text and usage with exit 2 in either mode. Inspection and analysis keep their existing report formats.

```json
{"schema_version":1,"stage":"lifting","category":"unsupported","code":"LIFT_UNSUPPORTED_INSTRUCTION","message":"0x1003: PUSH64rmm [ff31]: unsupported instruction or operand form","context":{"input":"example.exe","entry_rva":"0x1000","end_rva":"0x1007","signature":"register-state","block_rva":"0x1000","instruction_rva":"0x1003","opcode":"PUSH64rmm","bytes":"ff31","file_offset":1027}}
```

The version is the integer `1`. The stage, category, code, and human-readable message are strings. Every function-lift diagnostic carries a context object with the input path as supplied and the requested `entry_rva`. The `signature` field identifies the declared wrapper or `register-state`. Instruction failures include the basic block’s `block_rva` when known. A failure in a nested function also identifies its start with `function_rva`. An instruction diagnostic while checking or lifting a leaf candidate or a table-discovered initializer can also carry `caller_rva` and `call_site_rva` identifying its source call. For initializer target failures, `initializer_target_rva` names the guest address from the table. When the diagnostic points to a direct call to the import thunk, `branch_target` names that thunk. A failure inside an initializer retains the failing instruction and any inner import identity. The exclusive `end_rva` describes the selected external entry. The instruction’s file offset comes from its own PE section. A branch failure can include the signed integer `branch_target`, the computed image-relative destination before range checking. For a proved RIP-relative memory call, `iat_slot_rva` identifies the addressed slot candidate. `import_dll` and `import_symbol` identify a resolved descriptor and symbol when available. For an ownership failure, `import_descriptor_rva` identifies the offending descriptor or descriptor terminator and `import_ownership_reason` identifies the conflict (`overlapping_iat`, `overlapping_lookup`, `overlapping_loader_field`) or unstable evidence (`relocated_ownership`, `loader_written_ownership`). Optional fields include the failing `instruction_rva`, LLVM MC `opcode`, and lowercase hex `bytes` (the available prefix for a decode error). RVA fields with the `_rva` suffix are lowercase hexadecimal strings with a `0x` prefix. A `file_offset` is an integer byte offset. Unsupported guest diagnostics identify the detected `architecture`; publication failures include `output`. Paths and messages are rendered as valid UTF-8. Consumers classify the stage, category and code together.

| Stage | Category | Codes and meaning |
| --- | --- | --- |
| `input` | `io` | `INPUT_OPEN` for opening or validating the descriptor, `INPUT_READ` for acquiring the snapshot |
| `pe` | `invalid_input` | `INVALID_PE` for malformed or unmappable container metadata. PE initialization failures during jump-table recovery include the dispatch location and table range. Conflicting fixups within an entry also identify its index. |
| `pe` | `unsupported` | `UNSUPPORTED_ARCHITECTURE` for the PE machine or hybrid image |
| `entry` | `invalid_input` | `ENTRY_INVALID_START` for missing, invalid or ambiguous starts, `ENTRY_UNMAPPED_CODE` for a unique, non-overlapping exact record whose code bytes lack file backing |
| `entry` | `unsupported` | `ENTRY_DLL`, `ENTRY_UNWIND_VERSION`, `ENTRY_CHAINED_FRAGMENT`, `ENTRY_RELOCATION_OVERLAP` |
| `lifting` | `invalid_input` | `LIFT_INVALID_ENCODING` for undecodable or truncated instructions, `LIFT_INVALID_BRANCH_TARGET` for an invalid recovered table destination, `LIFT_INVALID_CALL_TARGET` for a call into a decoded instruction, outside file-backed executable bytes, to a start with malformed or conflicting function metadata, or to a candidate with conflicting instruction boundaries |
| `lifting` | `unsupported` | `LIFT_FUNCTION_SIZE`, `LIFT_IMAGE_MEMORY` (fixed access, collision, or mapping budget), `LIFT_UNSUPPORTED_INSTRUCTION` (including operand forms), `LIFT_UNSUPPORTED_REGISTER`, `LIFT_UNSUPPORTED_PREFIX`, `LIFT_UNSUPPORTED_CONTROL_FLOW`, `LIFT_UNDEFINED_REGISTER`, `LIFT_UNDEFINED_FLAG` |
| `lifting` | `internal` | `LIFT_BACKEND_SETUP` for LLVM decoder setup |
| `verification` | `internal` | `IR_VERIFICATION_FAILED` for LLVM's rejection of generated IR |
| `publication` | `io` | `OUTPUT_CREATE`, `OUTPUT_DESCRIPTOR`, `OUTPUT_WRITE`, `OUTPUT_CLOSE`, `OUTPUT_REPLACE` identify the failed operation |
| Respective stage | `internal` | `INPUT_INTERNAL`, `PE_INTERNAL`, `ANALYSIS_INTERNAL`, `ENTRY_INTERNAL`, `LIFTING_INTERNAL`, `VERIFICATION_INTERNAL`, `PUBLICATION_INTERNAL` cover unexpected handled exceptions |

### Lifting approach

Forge uses LLVM 23 MC for instruction decoding, an explicit translation for each supported form, and LLVM's AArch64 backend via `llc`. The same installed toolchain builds on Apple Silicon, verifies the IR, and produces Mach-O objects. The opcode names and operand layouts follow LLVM 23. Upgrading LLVM requires rerunning the decoder and behavioral tests.

The [binary lifting evaluation](docs/binary-lifting-evaluation.md) compares six projects, follows a Windows x64 carry-flag fixture through Remill and Forge, and explains the recommendation to keep Forge’s LLVM lifter and reuse upstream test and recovery techniques.

RetDec lifts x86-64 for decompilation and documents macOS support. Its modified LLVM 8 dependency and limited maintenance make direct integration into the LLVM 17 ARM64 build used in the evaluation a larger undertaking. Native Apple Silicon integration and executable equivalence were unverified for that option. [RetDec](https://github.com/avast/retdec) · [RetDec LLVM fork](https://github.com/avast/llvm)

### Verification and fastgron

The `codegen` suite checks the exact RVA-named function in both optimized IR interfaces and emits ARM64 objects. On Apple Silicon, `native` compares the C++ harness with arithmetic references before and after IR optimization. It exercises 272 boundary and seeded random input pairs per case. All ten predicates run at both 32 and 64 bits. Their two paths return distinct constants so equal operands reveal a strict/inclusive comparison error. A separate fixture changes SUB to ADD in the linked PE.

The optional `differential` suite uses Unicorn when its Python package is available to CTest's interpreter. It executes the fixture's original x86-64 code bytes with a Windows x64 call frame and compares the resulting RAX with the native harness. This is isolated machine-code differential execution. The standard native run and the generated functions have no emulator dependency. CTest reports a skip when the optional oracle or native host is unavailable.

```sh
ctest --preset dev -R '^differential$' --output-on-failure
```

On Apple Silicon, 30 fixture cases passed all 8,160 source-reference comparisons before optimization and all 8,160 after optimization. The optimized native functions also matched all 8,160 independent Unicorn 2.1.4 results. As a negative check, substituting JL for JLE in the linked PE failed on input `(0, 0)` under both normal Python and `PYTHONOPTIMIZE=1`.

The pinned Windows fastgron v0.7.7 executable (SHA-256 `1c18064f88804a0519fa51d9a4755bd25b7b73d16e28bddf24e3e1688480eb47`) produced 235 valid ranges and no analysis findings. LLVM resolved `0x29c50` to `std::ctype<char>::do_widen(char) const` at `locale_facets.h:1092`. Its bytes `89 d0 c3` lifted and compiled to ARM64. The signatureless form models the EDX-to-EAX move and zero-extension. That C++ member function has a different prototype from the fixture wrapper. [fastgron v0.7.7 release](https://github.com/adamritter/fastgron/releases/tag/v0.7.7)

```sh
build/dev/forge lift fastgron.exe --rva 0x29c50 --output build/dev/fastgron.ll
"$llvm_bin/llc" -filetype=obj build/dev/fastgron.ll -o build/dev/fastgron.o
"$llvm_bin/llvm-objdump" -d build/dev/fastgron.o
```
